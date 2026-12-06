"""Hardware-independent validation and lifecycle for transient flash events."""

from __future__ import annotations

import json


ASSISTANT_MESSAGE_CHARS_PER_LINE = 42
ASSISTANT_MESSAGE_LINES_PER_PAGE = 3
ASSISTANT_MESSAGE_LINE_SECONDS = 2.5


def hp_overlay_allowed(timer_active, football_active):
    """Keep HP overlays queued behind active timers and live football screens."""
    return not bool(timer_active or football_active)


def assistant_message_lines(label, max_chars=ASSISTANT_MESSAGE_CHARS_PER_LINE):
    """Wrap an assistant reply to fit the board's compact text font."""
    try:
        limit = max(1, int(max_chars))
    except (TypeError, ValueError):
        limit = ASSISTANT_MESSAGE_CHARS_PER_LINE
    words = str(label or "").split()
    lines = []
    current = ""
    for word in words:
        if len(word) > limit:
            if current:
                lines.append(current)
                current = ""
            for start in range(0, len(word), limit):
                lines.append(word[start:start + limit])
            continue
        candidate = word if not current else current + " " + word
        if len(candidate) > limit:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


def assistant_message_page(label, phase):
    """Return the current three-line page index and text for an assistant reply."""
    lines = assistant_message_lines(label)
    pages = (len(lines) + ASSISTANT_MESSAGE_LINES_PER_PAGE - 1) // ASSISTANT_MESSAGE_LINES_PER_PAGE
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    index = int(elapsed / ASSISTANT_MESSAGE_LINE_SECONDS) % pages
    start = index * ASSISTANT_MESSAGE_LINES_PER_PAGE
    return index, lines[start:start + ASSISTANT_MESSAGE_LINES_PER_PAGE]


def _days_before_year(year):
    years = year - 1
    return years * 365 + years // 4 - years // 100 + years // 400


def _iso_epoch(value):
    if not isinstance(value, str) or len(value) < 20:
        raise ValueError("timestamp must be ISO-8601")
    try:
        year, month, day = int(value[0:4]), int(value[5:7]), int(value[8:10])
        hour, minute, second = int(value[11:13]), int(value[14:16]), int(value[17:19])
        if value[19] == ".":
            zone_start = len(value)
            for marker in ("Z", "+", "-"):
                end = value.find(marker, 20)
                if end >= 0:
                    zone_start = min(zone_start, end)
            value = value[:19] + value[zone_start:]
        zone = value[19:]
        if zone == "Z":
            offset = 0
        elif len(zone) == 6 and zone[0] in ("+", "-") and zone[3] == ":":
            offset = (int(zone[1:3]) * 60 + int(zone[4:6])) * 60
            if zone[0] == "-":
                offset = -offset
        else:
            raise ValueError
        if not 1 <= month <= 12 or not 1 <= day <= 31 or hour > 23 or minute > 59 or second > 59:
            raise ValueError
    except (TypeError, ValueError, IndexError):
        raise ValueError("timestamp must be ISO-8601")
    days = _days_before_year(year) - _days_before_year(1970)
    month_days = (31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                  31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    days += sum(month_days[:month - 1]) + day - 1
    return days * 86400 + hour * 3600 + minute * 60 + second - offset


def parse_flash_event(payload, now=None):
    """Return a safe normalized event, or ``None`` for invalid/expired input."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except (ValueError, UnicodeError):
            return None
    if isinstance(payload, (bytes, bytearray)):
        try:
            payload = json.loads(payload.decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    if not isinstance(payload, dict):
        return None
    event_id = payload.get("id")
    label = payload.get("label")
    if (
        not isinstance(event_id, str)
        or not event_id.strip()
        or payload.get("type") != "reminder"
        or payload.get("event") not in ("due", "scheduled")
    ):
        return None
    if not isinstance(label, str) or not label.strip():
        return None
    try:
        expires_at = _iso_epoch(payload.get("expires_at"))
        due_at = payload.get("due_at")
        if due_at is not None:
            due_epoch = _iso_epoch(due_at)
            if expires_at <= due_epoch:
                return None
        elif payload.get("event") == "scheduled":
            return None
        if now is not None and expires_at <= int(now):
            return None
    except (TypeError, ValueError):
        return None
    return {
        "id": event_id.strip(),
        "type": "reminder",
        "label": label.strip(),
        "due_at": due_at,
        "expires_at": payload["expires_at"],
        "source": str(payload.get("source") or "unknown"),
    }


def parse_assistant_response(payload, now=None):
    """Validate the versioned Home Assistant reply contract."""
    if isinstance(payload, (str, bytes, bytearray)):
        try:
            payload = json.loads(payload if isinstance(payload, str) else payload.decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    if not isinstance(payload, dict):
        return None
    if (type(payload.get("schema_version")) is not int
            or payload.get("schema_version") != 1
            or payload.get("type") != "assistant_response"
            or payload.get("event") != "due"
            or payload.get("source") != "homeassistant"
            or payload.get("room") != "living_room"):
        return None
    event_id, label = payload.get("id"), payload.get("label")
    try:
        due = _iso_epoch(payload.get("due_at"))
        published = _iso_epoch(payload.get("published_at"))
        expires = _iso_epoch(payload.get("expires_at"))
    except (TypeError, ValueError):
        return None
    if (not isinstance(event_id, str) or not event_id.strip()
            or not isinstance(label, str) or not label.strip()
            or due != published or payload.get("due_at") != payload.get("published_at")
            or expires - published != 120
            or (now is not None and expires <= int(now))):
        return None
    return {"id": event_id.strip(), "type": "assistant_response",
            "label": label.strip(), "due_at": payload["due_at"],
            "expires_at": payload["expires_at"], "source": "homeassistant"}


def parse_hp_printer_event(payload, now=None):
    """Validate the direct MQTT HP allowance notification contract."""
    if isinstance(payload, (str, bytes, bytearray)):
        try:
            payload = json.loads(payload if isinstance(payload, str) else payload.decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    if not isinstance(payload, dict) or (
        type(payload.get("schema_version")) is not int
        or payload.get("schema_version") != 1
        or payload.get("type") != "hp_printer"
        or payload.get("event") != "due"
        or payload.get("source") != "homeassistant"
    ):
        return None
    event_id, reason = payload.get("id"), payload.get("reason")
    if not isinstance(event_id, str) or not event_id.strip() or reason not in (
        "printed", "daily", "low_balance", "exhausted", "renewed", "rollover_adjusted",
        "allowance_adjusted", "correction", "overprint",
    ):
        return None
    try:
        published = _iso_epoch(payload.get("published_at"))
        expires = _iso_epoch(payload.get("expires_at"))
        if expires <= published or expires - published > 120:
            return None
        if now is not None and expires <= int(now):
            return None
    except (TypeError, ValueError):
        return None
    screen = payload.get("screen")
    if not isinstance(screen, dict) or screen.get("id") != "hp-printer" or screen.get("kind") != "hp_printer":
        return None
    try:
        from mqtt_screens import _valid_hp_printer
        if not _valid_hp_printer(screen):
            return None
        status_at = _iso_epoch(screen.get("status_at"))
    except (ImportError, TypeError, ValueError):
        return None
    delta = payload.get("delta_pages")
    if delta is not None and type(delta) is not int:
        return None
    if reason == "printed" and (type(delta) is not int or delta <= 0):
        return None
    return {"id": event_id.strip(), "type": "hp_printer", "reason": reason,
            "delta_pages": delta, "expires_at": payload["expires_at"],
            "published_epoch": published, "status_epoch": status_at, "screen": screen}


class FlashState:
    """Deduplicate events and keep the active event's replacement semantics."""

    def __init__(self, duration_seconds=5, enabled=False, seen_limit=32, queue_concurrent=False,
                 hp_duration_seconds=10):
        self.enabled = bool(enabled)
        self.duration_seconds = max(1, int(duration_seconds or 5))
        self.hp_duration_seconds = max(1, int(hp_duration_seconds or 10))
        self.active_duration_seconds = self.duration_seconds
        self.seen_limit = max(1, int(seen_limit))
        self.seen = []
        self.event = None
        self.started_at = None
        self.pending = None
        self.hp_pending = None
        self.hp_priority_queue = []
        self.hp_latest_revision = None
        self.last_published = None
        self.queue_concurrent = queue_concurrent
        self.queued = []
        self.queue_limit = 8
        self.next_queued_at = 0

    def accept(self, payload, now, epoch_now=None, allow_hp_immediate=True):
        if not self.enabled:
            return False
        if isinstance(payload, (str, bytes, bytearray)):
            try:
                payload = json.loads(payload if isinstance(payload, str) else payload.decode("utf-8"))
            except (ValueError, UnicodeError):
                return False
        if not isinstance(payload, dict):
            return False
        if payload.get("type") == "hp_printer":
            event = parse_hp_printer_event(payload, epoch_now if epoch_now is not None else now)
            if event is None or self._event_key(event) in self.seen:
                return False
            revision = (event["status_epoch"], event["published_epoch"])
            if self.hp_latest_revision is not None and revision <= self.hp_latest_revision:
                return False
            self.hp_latest_revision = revision
            self.seen.append(self._event_key(event))
            del self.seen[:-self.seen_limit]
            if event["reason"] == "printed":
                if self.hp_pending is None:
                    self.hp_pending = {"event": event, "first_at": float(now),
                                       "ready_at": float(now) + 5.0}
                else:
                    previous = self.hp_pending["event"]
                    delta, next_delta = previous.get("delta_pages"), event.get("delta_pages")
                    event["delta_pages"] = delta + next_delta if delta is not None and next_delta is not None else None
                    self.hp_pending["event"] = event
                    self.hp_pending["ready_at"] = min(float(now) + 5.0,
                                                       self.hp_pending["first_at"] + 15.0)
                return False
            # A newer priority event supersedes an older ordinary balance.
            self.hp_pending = None
            if (not allow_hp_immediate or self.pending is not None or self.active(now)
                    or self.queued or (self.queue_concurrent and now < self.next_queued_at)):
                self.hp_priority_queue.append(event)
                del self.hp_priority_queue[:-4]
                return False
            return self._start(event, now, queued=True)
        if payload.get("type") == "assistant_response":
            event = parse_assistant_response(payload, epoch_now if epoch_now is not None else now)
            event_key = self._event_key(event) if event is not None else None
            if event is None or event_key in self.seen:
                return False
            if not self.queue_concurrent and self.active(now) and self.event.get("type") == "reminder":
                self.seen.append(event_key)
                del self.seen[:-self.seen_limit]
                return False
            return self._start(event, now)
        snapshot = payload.get("event") in ("scheduled", "clear")
        if snapshot:
            if payload.get("type") != "reminder" or epoch_now is None:
                return False
            try:
                published = _iso_epoch(payload.get("published_at"))
            except ValueError:
                return False
            if self.last_published is not None and published < self.last_published:
                return False
            if payload.get("event") == "clear":
                self.last_published = published
                self.pending = None
                return False
        event = parse_flash_event(payload, epoch_now if epoch_now is not None else now)
        if event is None:
            return False
        if snapshot:
            self.last_published = published
            self.pending = event if self._event_key(event) not in self.seen else None
            return self.tick(now, epoch_now)
        if self._event_key(event) in self.seen:
            return False
        # Legacy due messages also obey due_at whenever a clock is available.
        if epoch_now is not None and event["due_at"] is not None:
            self.pending = event
            return self.tick(now, epoch_now)
        return self._start(event, now)

    def tick(self, now, epoch_now, allow_hp=True, hp_current_screen=None):
        """Fire the cached occurrence using the local clock, without network I/O."""
        if not self.enabled or epoch_now is None:
            return False
        if self.queued and not self.active(now) and now >= self.next_queued_at:
            while self.queued:
                event = self.queued.pop(0)
                if _iso_epoch(event["expires_at"]) > epoch_now:
                    return self._start(event, now, queued=True)
        if self.pending is not None:
            event = self.pending
            if _iso_epoch(event["expires_at"]) <= epoch_now:
                self.pending = None
            elif _iso_epoch(event["due_at"]) <= epoch_now:
                self.pending = None
                if self._event_key(event) not in self.seen:
                    return self._start(event, now)
        if not allow_hp or self.active(now) or self.queued:
            return False
        if self.queue_concurrent and now < self.next_queued_at:
            return False
        while self.hp_priority_queue:
            event = self.hp_priority_queue.pop(0)
            if _iso_epoch(event["expires_at"]) > epoch_now:
                event = self._refresh_hp_event(event, hp_current_screen)
                if event is None:
                    continue
                return self._start(event, now, queued=True)
        if self.hp_pending is not None:
            pending = self.hp_pending
            event = pending["event"]
            if _iso_epoch(event["expires_at"]) <= epoch_now:
                self.hp_pending = None
            elif float(now) >= pending["ready_at"]:
                self.hp_pending = None
                event = self._refresh_hp_event(event, hp_current_screen)
                if event is None:
                    return False
                return self._start(event, now, queued=True)
        return False

    @staticmethod
    def _refresh_hp_event(event, current_screen):
        """Use the newest retained balance when a queued event reaches display."""
        if not isinstance(current_screen, dict):
            return event
        try:
            current_epoch = _iso_epoch(current_screen.get("status_at"))
        except (TypeError, ValueError):
            return event
        if current_epoch > event["status_epoch"]:
            event = dict(event)
            event["screen"] = current_screen
            event["status_epoch"] = current_epoch
        return event

    def _start(self, event, now, queued=False):
        if not queued:
            if self.queue_concurrent and (self.active(now) or self.queued or now < self.next_queued_at):
                if len(self.queued) < self.queue_limit:
                    self.queued.append(event)
                    self.seen.append(self._event_key(event))
                    del self.seen[:-self.seen_limit]
                return False
            self.seen.append(self._event_key(event))
            del self.seen[:-self.seen_limit]
        self.event = event
        self.started_at = float(now)
        self.active_duration_seconds = self._event_duration(event)
        self.next_queued_at = now + self.active_duration_seconds + 6
        return True

    def _event_duration(self, event):
        if event.get("type") == "hp_printer":
            return self.hp_duration_seconds
        if event.get("type") == "assistant_response":
            lines = assistant_message_lines(event.get("label"))
            pages = (len(lines) + ASSISTANT_MESSAGE_LINES_PER_PAGE - 1) // ASSISTANT_MESSAGE_LINES_PER_PAGE
            return max(
                self.duration_seconds,
                pages * ASSISTANT_MESSAGE_LINE_SECONDS,
            )
        return self.duration_seconds

    @staticmethod
    def _event_key(event):
        if event.get("type") == "hp_printer":
            return "hp_printer:" + event["id"]
        if event.get("type") == "assistant_response":
            return "assistant_response:" + event["id"]
        return event["id"]

    def configure(self, enabled=None, duration_seconds=None, hp_duration_seconds=None):
        """Apply public runtime settings without changing transport settings."""
        if enabled is not None:
            self.enabled = bool(enabled)
        if duration_seconds is not None:
            try:
                self.duration_seconds = max(1, int(duration_seconds))
            except (TypeError, ValueError):
                pass
            if self.event is not None:
                self.active_duration_seconds = self._event_duration(self.event)
        if hp_duration_seconds is not None:
            try:
                self.hp_duration_seconds = max(1, int(hp_duration_seconds))
            except (TypeError, ValueError):
                pass
            if self.event is not None and self.event.get("type") == "hp_printer":
                self.active_duration_seconds = self._event_duration(self.event)
        if not self.enabled:
            self.clear()
            self.pending = None
            self.queued = []
            self.hp_pending = None
            self.hp_priority_queue = []
            self.hp_latest_revision = None

    def active(self, now):
        return (
            self.event is not None
            and float(now) - self.started_at < self.active_duration_seconds
        )

    def screen(self):
        if self.event is None:
            return None
        event = self.event
        if event.get("type") == "hp_printer":
            result = dict(event["screen"])
            result.update({"kind": "hp_printer_flash", "id": "hp-flash-" + event["id"],
                           "reason": event["reason"], "delta_pages": event["delta_pages"],
                           "duration_seconds": self.active_duration_seconds})
            return result
        return {
            "id": "flash-" + event["id"],
            "kind": "flash",
            "title": "ASSISTANT" if event.get("type") == "assistant_response" else "REMINDER",
            "label": event["label"],
            "due_at": event.get("due_at"),
            "duration_seconds": self.active_duration_seconds,
            "source": event.get("source", "unknown"),
        }

    def clear(self):
        self.event = None
        self.started_at = None
        self.active_duration_seconds = self.duration_seconds
