"""Anonymous TfL live predictions for New Malden Fountain Roundabout J and L."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from urllib.parse import quote
from urllib.request import Request, urlopen

TFL_API = "https://api.tfl.gov.uk"
TFL_USER_AGENT = "led-new-malden-bus/1.0 (https://github.com/antonio1000homens/led)"
DEFAULT_STOPS = {
    "j": {"name": "New Malden J", "stop_id": "490015206J"},
    "l": {"name": "New Malden L", "stop_id": "490015206L"},
}


def _iso(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except (ValueError, OverflowError):
        return None


class TflBusProvider:
    def __init__(self, stops=None, base_url=TFL_API, timeout=10, opener=None):
        self.stops = dict(DEFAULT_STOPS if stops is None else stops)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = opener or urlopen

    def fetch_stop(self, key, now=None):
        definition = self.stops[key]
        current = now or datetime.now(timezone.utc)
        stop_id = definition["stop_id"]
        request = Request(
            f"{self.base_url}/StopPoint/{quote(stop_id, safe='')}/Arrivals",
            headers={"Accept": "application/json", "User-Agent": TFL_USER_AGENT},
        )
        with self.opener(request, timeout=self.timeout) as response:
            rows = json.loads(response.read().decode("utf-8"))
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("TfL arrivals must be a list of objects")
        if rows and not any(row.get("naptanId") == stop_id for row in rows):
            raise ValueError("TfL arrivals response did not contain the requested stop")
        departures = []
        for item in rows:
            if item.get("naptanId") != stop_id:
                continue
            expected = _iso(item.get("expectedArrival"))
            line = item.get("lineName")
            destination = item.get("destinationName") or item.get("towards")
            if (not expected or not isinstance(line, str) or not line.strip()
                    or not isinstance(destination, str) or not destination.strip()):
                continue
            if datetime.fromisoformat(expected.replace("Z", "+00:00")) < current:
                continue
            identity = item.get("vehicleId") or item.get("tripId") or item.get("id")
            # Vehicle identity is scoped to the line and stop, not the whole feed.
            trip_id = f"{line}:{identity}" if identity else None
            departures.append({
                "planned": expected, "estimated": expected,
                "trip_id": trip_id, "route": line.strip().upper()[:8],
                "destination": destination.strip()[:64], "cancelled": False,
                "alerts": False, "time_basis": "live_prediction",
                "time_to_station_seconds": item.get("timeToStation"),
            })
        departures.sort(key=lambda row: row["estimated"])
        seen = set()
        unique = []
        for row in departures:
            identity = row["trip_id"]
            if identity and identity in seen:
                continue
            if identity:
                seen.add(identity)
            unique.append(row)
        return {"stop_name": definition["name"], "stop_id": stop_id,
                "source": "tfl", "observed_at": _iso(current.isoformat()),
                "departures": unique}

    def fetch(self, now=None):
        return {key: self.fetch_stop(key, now) for key in self.stops}
