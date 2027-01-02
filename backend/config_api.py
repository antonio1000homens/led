"""Cloudflare Access authenticated runtime control API for the LED service."""

from __future__ import annotations

import copy
import json
import os
import re
from typing import Any

from queue_times import QueueTimesProvider
from object_storage import create_json_object_store
from runtime_config import (
    FEED_REGISTRY,
    RuntimeConfigConflict,
    RuntimeConfigStore,
    RuntimeConfigValidationError,
    default_runtime_config,
    schema_metadata,
)

STATE_KEY = "state/feed-cache.json"
SCREENS_KEY = "api/screens"
MAX_BODY_BYTES = 32768
JWK_FETCH_TIMEOUT_SECONDS = 5
RIDE_OPTIONS_FETCH_TIMEOUT_SECONDS = 5
_JWK_CLIENTS: dict[str, Any] = {}
_SAFE_ERROR_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$")


class AuthenticationError(RuntimeError):
    pass


class StatusStore:
    """Read-only access to publisher state required by status/options endpoints."""

    def __init__(self, bucket: str, client=None, object_store=None):
        self.bucket = bucket
        self.object_store = object_store or create_json_object_store(
            bucket, s3_client=client
        )

    def feed_state(self) -> dict[str, Any]:
        payload = self.object_store.get_json(STATE_KEY, {"feeds": {}})
        feeds = payload.get("feeds") if isinstance(payload, dict) else None
        return feeds if isinstance(feeds, dict) else {}

    def screens_state(self) -> dict[str, Any]:
        payload = self.object_store.get_json(SCREENS_KEY, {})
        return payload if isinstance(payload, dict) else {}


class PublisherInvoker:
    def __init__(self, function_name: str, client=None):
        self.function_name = function_name
        if client is None:
            import boto3

            client = boto3.client("lambda")
        self.client = client

    def invoke(self, payload: bytes = b'{"source":"runtime-control-api"}') -> None:
        self.client.invoke(
            FunctionName=self.function_name,
            InvocationType="Event",
            Payload=payload,
        )


def _headers(event: dict[str, Any]) -> dict[str, str]:
    return {str(name).lower(): str(value) for name, value in (event.get("headers") or {}).items()}


def _response(status: int, payload: Any = None, *, version: int | None = None):
    headers = {"content-type": "application/json", "cache-control": "no-store"}
    if version is not None:
        headers["etag"] = f'"{version}"'
    body = "" if payload is None else json.dumps(payload, separators=(",", ":"))
    return {"statusCode": status, "headers": headers, "body": body}


def _redirect(location: str):
    return {
        "statusCode": 302,
        "headers": {"location": location, "cache-control": "no-store"},
        "body": "",
    }


def _request_method(event: dict[str, Any]) -> str:
    request_context = event.get("requestContext") or {}
    return str((request_context.get("http") or {}).get("method") or event.get("httpMethod") or "").upper()


def _request_path(event: dict[str, Any]) -> str:
    request_context = event.get("requestContext") or {}
    return str(event.get("rawPath") or (request_context.get("http") or {}).get("path") or event.get("path") or "")


def _request_id(event: dict[str, Any]) -> str:
    request_context = event.get("requestContext") or {}
    return str(request_context.get("requestId") or (request_context.get("http") or {}).get("requestId") or "unknown")


def _jwt_client(team_domain: str):
    try:
        import jwt
    except ImportError as error:  # pragma: no cover - packaging failure guard
        raise AuthenticationError("JWT validation dependency is unavailable") from error
    certs_url = team_domain.rstrip("/") + "/cdn-cgi/access/certs"
    client = _JWK_CLIENTS.get(certs_url)
    if client is None:
        client = jwt.PyJWKClient(
            certs_url,
            cache_keys=True,
            lifespan=3600,
            timeout=JWK_FETCH_TIMEOUT_SECONDS,
        )
        _JWK_CLIENTS[certs_url] = client
    return client


def authenticate_access(event: dict[str, Any], env: dict[str, str] | None = None) -> tuple[str, dict[str, Any]]:
    """Validate the Access application JWT and return an audit-safe identity."""
    env = dict(os.environ if env is None else env)
    team_domain = env.get("CF_ACCESS_TEAM_DOMAIN", "").strip().rstrip("/")
    audience = env.get("CF_ACCESS_AUD", "").strip()
    if not team_domain or not audience:
        raise AuthenticationError("Cloudflare Access validation is not configured")
    token = _headers(event).get("cf-access-jwt-assertion", "").strip()
    if not token:
        raise AuthenticationError("missing Cloudflare Access assertion")
    try:
        import jwt

        signing_key = _jwt_client(team_domain).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=audience,
            issuer=team_domain,
            options={"require": ["exp", "iss", "aud"]},
        )
    except Exception as error:
        raise AuthenticationError("invalid Cloudflare Access assertion") from error

    email = str(claims.get("email") or "").strip().lower()
    if email:
        return f"human:{email}", claims
    service_id = str(claims.get("service_token_id") or claims.get("common_name") or "").strip()
    if service_id:
        return f"machine:{service_id}", claims
    raise AuthenticationError("Access assertion does not contain an attributable identity")


def _expected_version(event: dict[str, Any], body: dict[str, Any]) -> int:
    raw = _headers(event).get("if-match", "").strip()
    if raw:
        raw = raw.removeprefix("W/").strip().strip('"')
    elif "config_version" in body:
        raw = str(body.pop("config_version"))
    else:
        raise RuntimeConfigValidationError("If-Match or config_version is required")
    try:
        version = int(raw)
    except (TypeError, ValueError) as error:
        raise RuntimeConfigValidationError("configuration version must be an integer") from error
    if version < 0:
        raise RuntimeConfigValidationError("configuration version must be non-negative")
    return version


def _known_rides_from_state(feed_id: str, status_store: StatusStore) -> list[str]:
    feed = status_store.feed_state().get(feed_id) or {}
    data = feed.get("data") if isinstance(feed, dict) else None
    rides = data.get("rides") if isinstance(data, dict) else None
    if not isinstance(rides, list):
        return []
    return [
        str(ride.get("name") or "").strip()
        for ride in rides
        if isinstance(ride, dict) and str(ride.get("name") or "").strip()
    ]


def _provider_ride_names(feed_id: str, provider_factory) -> list[str]:
    definition = FEED_REGISTRY[feed_id]
    if provider_factory is QueueTimesProvider:
        provider = provider_factory(definition["park_id"], timeout=RIDE_OPTIONS_FETCH_TIMEOUT_SECONDS)
    else:
        provider = provider_factory(definition["park_id"])
    return [
        str(ride.get("name") or "").strip()
        for ride in provider.fetch()
        if isinstance(ride, dict) and str(ride.get("name") or "").strip()
    ]


def ride_options(
    feed_id: str,
    config: dict[str, Any],
    status_store: StatusStore,
    provider_factory=QueueTimesProvider,
    *,
    allow_live_lookup: bool = True,
) -> list[str]:
    definition = FEED_REGISTRY.get(feed_id) or {}
    if not definition.get("rides"):
        raise RuntimeConfigValidationError(f"{feed_id} does not expose ride choices")

    choices = _known_rides_from_state(feed_id, status_store)
    if allow_live_lookup and not choices:
        try:
            choices = _provider_ride_names(feed_id, provider_factory)
        except Exception:
            choices = []

    # Always retain currently configured names in the option/validation set.
    # A ride disappearing upstream must not make an unrelated edit impossible.
    choices.extend(list(config["feeds"][feed_id].get("rides") or []))

    seen = set()
    ordered = []
    for name in choices:
        key = name.casefold()
        if key not in seen:
            seen.add(key)
            ordered.append(name)
    return ordered


def _config_payload(config: dict[str, Any], status_store: StatusStore) -> dict[str, Any]:
    metadata = schema_metadata()
    for feed_id, definition in FEED_REGISTRY.items():
        if definition.get("rides"):
            # Normal config reads must remain fast and deterministic. The
            # dedicated options endpoint may perform one bounded live lookup.
            metadata["feeds"][feed_id]["available_rides"] = ride_options(
                feed_id,
                config,
                status_store,
                allow_live_lookup=False,
            )
    return {**config, "schema": metadata}


def _fallback_config_payload(config: dict[str, Any]) -> dict[str, Any]:
    metadata = schema_metadata()
    for feed_id, definition in FEED_REGISTRY.items():
        if definition.get("rides"):
            metadata["feeds"][feed_id]["available_rides"] = list(config["feeds"][feed_id].get("rides") or [])
    return {**config, "schema": metadata}


def _feed_health(enabled: bool, state: dict[str, Any]) -> str:
    if not enabled:
        return "disabled"
    if not state or state.get("data") is None:
        return "unavailable"
    if state.get("stale"):
        return "stale"
    return "ok"


def _status_payload(config: dict[str, Any], status_store: StatusStore) -> dict[str, Any]:
    feed_state = status_store.feed_state()
    feeds = {}
    for feed_id, definition in FEED_REGISTRY.items():
        effective = config["feeds"][feed_id]
        if definition.get("settings_only"):
            feeds[feed_id] = {
                "enabled": True,
                "provider": definition["provider"],
                "health": "settings",
                "last_successful_refresh": None,
                "last_attempted_refresh": None,
                "stale": False,
                "poll_seconds": None,
            }
            continue
        state = feed_state.get("weather" if feed_id == "today" else feed_id) or {}
        health = (
            "disabled" if not effective["enabled"] else "unavailable"
        ) if feed_id in ("recycling", "lessons") else (
            ("disabled" if not effective["enabled"] else "ok")
            if definition.get("virtual") and feed_id != "today"
            else _feed_health(effective["enabled"], state)
        )
        feeds[feed_id] = {
            "enabled": effective["enabled"],
            "provider": definition["provider"],
            "health": health,
            "last_successful_refresh": state.get("last_success_at"),
            "last_attempted_refresh": state.get("last_attempt_at"),
            "stale": bool(state.get("stale")) if effective["enabled"] else False,
            "poll_seconds": effective.get("poll_seconds"),
        }
        # These fields are private control-plane diagnostics. Project only
        # known bounded values; never return provider exception text or cache data.
        if state.get("error_class") in {
            "TimeoutError", "HTTPError", "URLError", "ConnectionError", "OSError",
            "SSLError", "JSONDecodeError", "ValueError", "TypeError", "KeyError",
            "RuntimeError", "ProviderFailure", "ProviderError",
        }:
            feeds[feed_id]["last_error_class"] = state["error_class"]
        if state.get("error_stage") in {
            "download", "http_rejection", "parse", "normalize", "soap_connect",
            "soap_request", "soap_normalize", "provider",
        }:
            feeds[feed_id]["last_error_stage"] = state["error_stage"]
        if (isinstance(state.get("error_at"), str)
                and _SAFE_ERROR_TIMESTAMP.fullmatch(state["error_at"])):
            feeds[feed_id]["last_error_at"] = state["error_at"]
        if (isinstance(state.get("http_status"), int)
                and not isinstance(state.get("http_status"), bool)
                and 100 <= state["http_status"] <= 599):
            feeds[feed_id]["last_http_status"] = state["http_status"]
        if state.get("error_source") in ("sporting_cp", "millwall", "portugal", "england", "soap"):
            feeds[feed_id]["last_error_source"] = state["error_source"]
    screens = status_store.screens_state()
    return {
        "config_version": config["config_version"],
        "feeds": feeds,
        "screens": {
            "generated_at": screens.get("fetched_at"),
            "config_version": screens.get("config_version"),
        },
    }


def _audit(identity: str, feed_id: str, fields: list[str], previous_version: int, new_version: int, request_id: str) -> None:
    print(
        json.dumps(
            {
                "event": "runtime_config_mutation",
                "identity": identity,
                "feed_id": feed_id,
                "fields": fields,
                "previous_config_version": previous_version,
                "new_config_version": new_version,
                "request_id": request_id,
            },
            separators=(",", ":"),
        )
    )


def lambda_handler(event, context):
    del context
    event = event or {}
    try:
        identity, _claims = authenticate_access(event)
    except AuthenticationError as error:
        return _response(401, {"error": str(error)})

    method = _request_method(event)
    path = _request_path(event).rstrip("/") or "/"
    if method == "GET" and path == "/api/control/v1/session":
        return _redirect("/admin?access=1")

    table_name = os.environ.get("RUNTIME_CONFIG_TABLE", "").strip()
    bucket = os.environ.get("STATE_BUCKET", "").strip()
    publisher_name = os.environ.get("PUBLISHER_FUNCTION_NAME", "").strip()
    if not table_name or not bucket or not publisher_name:
        return _response(500, {"error": "control plane is not fully configured"})

    store = RuntimeConfigStore(table_name, defaults=default_runtime_config())
    status_store = StatusStore(bucket)

    try:
        if method == "GET" and path == "/api/control/v1/config":
            config = store.ensure()
            return _response(200, _config_payload(config, status_store), version=config["config_version"])

        if method == "GET" and path == "/api/control/v1/status":
            config = store.ensure()
            return _response(200, _status_payload(config, status_store), version=config["config_version"])

        if method == "POST" and path == "/api/control/v1/maintenance/gc":
            try:
                body = json.loads(event.get("body") or "")
            except (TypeError, json.JSONDecodeError):
                return _response(400, {"error": "body must be valid JSON"})
            if not isinstance(body, dict) or body.get("confirm") is not True:
                return _response(400, {"error": "explicit confirmation is required"})
            try:
                PublisherInvoker(publisher_name).invoke(
                    b'{"source":"runtime-control-api","action":"garbage_collect"}'
                )
            except Exception:
                print(json.dumps({"event": "garbage_collection_request_failed", "identity": identity}))
                return _response(503, {"error": "garbage collection could not be requested"})
            return _response(202, {"message": "Garbage collection requested."})

        options_match = re.fullmatch(r"/api/control/v1/feeds/([^/]+)/options", path)
        if method == "GET" and options_match:
            feed_id = options_match.group(1)
            config = store.ensure()
            choices = ride_options(feed_id, config, status_store)
            return _response(
                200,
                {"feed_id": feed_id, "options": [{"value": name, "label": name} for name in choices]},
                version=config["config_version"],
            )

        patch_match = re.fullmatch(r"/api/control/v1/feeds/([^/]+)", path)
        is_display_patch = path == "/api/control/v1/display"
        if method == "PATCH" and (patch_match or is_display_patch):
            body_text = event.get("body") or ""
            if len(body_text.encode("utf-8")) > MAX_BODY_BYTES:
                return _response(413, {"error": "request too large"})
            try:
                body = json.loads(body_text)
            except (TypeError, json.JSONDecodeError):
                return _response(400, {"error": "body must be valid JSON"})
            if not isinstance(body, dict):
                return _response(400, {"error": "body must be a JSON object"})
            expected = _expected_version(event, body)
            config = store.ensure()
            if is_display_patch:
                feed_id = "display"
                updated, fields = store.patch_display(
                    body,
                    expected_version=expected,
                    updated_by=identity,
                )
            else:
                feed_id = patch_match.group(1)
                choices = ride_options(feed_id, config, status_store) if "rides" in body else None
                updated, fields = store.patch_feed(
                    feed_id,
                    body,
                    expected_version=expected,
                    updated_by=identity,
                    available_rides=choices,
                )
            request_id = _request_id(event)
            _audit(identity, feed_id, fields, expected, updated["config_version"], request_id)

            rebuild_triggered = True
            try:
                PublisherInvoker(publisher_name).invoke()
            except Exception:
                # The configuration write is already durable. A trigger failure
                # must not be reported as a failed mutation or cause a stale-ETag retry.
                rebuild_triggered = False
                print(
                    json.dumps(
                        {
                            "event": "publisher_rebuild_trigger_failed",
                            "request_id": request_id,
                            "config_version": updated["config_version"],
                        },
                        separators=(",", ":"),
                    )
                )

            try:
                payload = _config_payload(updated, status_store)
            except Exception:
                # Preserve the successful mutation response even if the optional
                # status projection is temporarily unavailable after the commit.
                payload = _fallback_config_payload(updated)
            payload["rebuild_triggered"] = rebuild_triggered
            return _response(200, payload, version=updated["config_version"])

        return _response(404, {"error": "not found"})
    except RuntimeConfigConflict as error:
        return _response(412, {"error": str(error)})
    except RuntimeConfigValidationError as error:
        return _response(400, {"error": str(error)})
    except Exception:
        # Do not leak provider/AWS responses or credentials to control clients.
        print(json.dumps({"event": "control_api_failure", "request_id": _request_id(event)}))
        return _response(500, {"error": "control request failed"})
