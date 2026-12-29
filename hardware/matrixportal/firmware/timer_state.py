"""Validated controller for retained Alexa timer snapshots (contract v1)."""

from timer_semantic import TIMER_THEME_IDS

SCHEMA_VERSION = 1
MAX_TIMERS = 8
MAX_LABEL_LENGTH = 40
MAX_ID_LENGTH = 80
MAX_DURATION_SECONDS = 7 * 24 * 60 * 60
MAX_OVEN_PAYLOAD_CHARACTERS = 256
PREHEAT_STALE_AFTER_SECONDS = 24 * 60 * 60
COMPLETION_HOLD_SECONDS = 5
UPSTREAM_STALE_AFTER_SECONDS = 600
THEME_PENDING_TIMEOUT_SECONDS = 5
MAX_PAYLOAD_CHARACTERS = 4096
TIMER_ID_PUNCTUATION_CODES = (45, 46, 58, 95)  # - . : _


def format_countdown(remaining_seconds):
    from math import ceil
    remaining = max(0, int(ceil(remaining_seconds)))
    hours, tail = divmod(remaining, 3600)
    minutes, seconds = divmod(tail, 60)
    if hours:
        return "{}:{:02d}:{:02d}".format(hours, minutes, seconds)
    return "{:02d}:{:02d}".format(minutes, seconds)


def format_minute_countdown(remaining_seconds):
    """Format oven timers at minute precision, rounding up while time remains."""
    from math import ceil
    remaining_minutes = max(0, int(ceil(max(0, remaining_seconds) / 60)))
    hours, minutes = divmod(remaining_minutes, 60)
    if hours:
        return "{}:{:02d}".format(hours, minutes)
    return "{:02d}".format(minutes)


def timer_page_index(timer_count, now_monotonic, page_size=3, dwell_seconds=6):
    """Fairly page bounded timer overviews using monotonic time only."""
    page_count = (max(0, int(timer_count)) + max(1, int(page_size)) - 1) // max(1, int(page_size))
    if page_count <= 1:
        return 0
    return int(max(0.0, float(now_monotonic or 0)) / max(1, int(dwell_seconds))) % page_count


def timer_overview_slot(timer_count, now_monotonic, page_size=3, dwell_seconds=6):
    """Alternate overview and full-width focus for each page of timers."""
    count = max(0, int(timer_count))
    if count < 3:
        return (0, None)
    page_size = max(1, int(page_size))
    pages = (count + page_size - 1) // page_size
    slot = int(max(0.0, float(now_monotonic or 0)) / max(1, int(dwell_seconds)))
    page = (slot // 2) % pages
    return (page, page * page_size if slot % 2 else None)


def timer_presentation_view(timers, now_monotonic):
    """Return the current overview page and optional focused timer view."""
    page, focus = timer_overview_slot(len(timers), now_monotonic)
    return page, timers[focus] if focus is not None else None


# Ten apples are eaten at evenly spaced milestones of the actual timer.
# The final apple is reserved for the explicit completed state.
TIMER_APPLE_COUNT = 10
TIMER_CATERPILLAR_START_X = 12
TIMER_CATERPILLAR_CLOCK_GAP = 22


def _timer_progress(progress):
    return min(1.0, max(0.0, float(progress or 0)))


def caterpillar_position(clock_left, progress):
    progress = _timer_progress(progress)
    start_x = TIMER_CATERPILLAR_START_X
    finish_x = max(start_x, int(clock_left) - TIMER_CATERPILLAR_CLOCK_GAP)
    if progress >= 1.0:
        return finish_x
    # Never allow pixel rounding to display the finish before expiry.
    return min(max(start_x, finish_x - 1),
               int(round(start_x + (finish_x - start_x) * progress)))


def timer_apples_eaten(progress):
    progress = _timer_progress(progress)
    return min(TIMER_APPLE_COUNT, int(progress * TIMER_APPLE_COUNT))


def timer_apple_center(clock_left, index):
    # Each apple is located where the head reaches its next 10% milestone.
    if not 0 <= index < TIMER_APPLE_COUNT:
        raise ValueError("apple index outside range")
    start_x = TIMER_CATERPILLAR_START_X
    finish_x = max(start_x, int(clock_left) - TIMER_CATERPILLAR_CLOCK_GAP)
    return int(round(start_x + (finish_x - start_x)
                     * ((index + 1) / TIMER_APPLE_COUNT)))


def _number(value, minimum, maximum, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("{} must be numeric".format(name))
    value = float(value)
    if value != value or value < minimum or value > maximum:
        raise ValueError("{} outside bounds".format(name))
    return value


def _timer_id_character_allowed(character):
    """Validate timer ID characters using operations available in CircuitPython."""
    codepoint = ord(character)
    return (
        48 <= codepoint <= 57
        or 65 <= codepoint <= 90
        or 97 <= codepoint <= 122
        or codepoint in TIMER_ID_PUNCTUATION_CODES
    )


def iso_epoch(value):
    """Parse an ISO-8601 timestamp with an explicit UTC offset."""
    if not isinstance(value, str) or len(value) < 20 or len(value) > 35:
        raise ValueError("timestamp must include an offset")
    try:
        year, month, day = int(value[:4]), int(value[5:7]), int(value[8:10])
        hour, minute, second = int(value[11:13]), int(value[14:16]), int(value[17:19])
        if (value[4] != "-" or value[7] != "-" or value[10] != "T"
                or value[13] != ":" or value[16] != ":"
                or value[19] not in ("+", "-", "Z", ".", ",")
                or not 1 <= year <= 9999):
            raise ValueError("timestamp must include an offset")
        offset_start = 19
        if value[offset_start:offset_start + 1] in (".", ","):
            offset_start += 1
            fraction_start = offset_start
            while offset_start < len(value) and value[offset_start].isdigit():
                offset_start += 1
            if offset_start == fraction_start:
                raise ValueError("invalid fractional seconds")
        offset = value[offset_start:]
        if offset == "Z":
            offset_seconds = 0
        else:
            if len(offset) != 6 or offset[3] != ":":
                raise ValueError("invalid offset")
            offset_hours, offset_minutes = int(offset[1:3]), int(offset[4:6])
            if offset_hours > 23 or offset_minutes > 59:
                raise ValueError("invalid offset")
            offset_seconds = offset_hours * 3600 + offset_minutes * 60
            if offset[0] == "-":
                offset_seconds = -offset_seconds
        if not (1 <= month <= 12 and 0 <= hour <= 23 and 0 <= minute <= 59
                and 0 <= second <= 59):
            raise ValueError("invalid timestamp fields")
        days_in_month = (31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
                         else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        if not 1 <= day <= days_in_month[month - 1]:
            raise ValueError("invalid calendar date")
        years = year - 1
        days = years * 365 + years // 4 - years // 100 + years // 400
        days += sum(days_in_month[:month - 1]) + day - 1
        epoch_years = 1969
        epoch_days = epoch_years * 365 + epoch_years // 4 - epoch_years // 100 + epoch_years // 400
        return (days - epoch_days) * 86400 + hour * 3600 + minute * 60 + second - offset_seconds
    except (TypeError, IndexError):
        raise ValueError("invalid ISO-8601 timestamp")


def validate_snapshot(payload, topic_device):
    if (not isinstance(payload, dict)
            or isinstance(payload.get("schema_version"), bool)
            or payload.get("schema_version") != SCHEMA_VERSION):
        raise ValueError("unsupported timer schema")
    if not set(payload).issubset({"schema_version", "event", "source", "device", "published_at", "timers"}):
        raise ValueError("unexpected timer snapshot field")
    if payload.get("source") != "homeassistant" or payload.get("device") != topic_device:
        raise ValueError("timer source does not match topic")
    published_at = iso_epoch(payload.get("published_at"))
    event = payload.get("event")
    if event == "clear":
        if "timers" in payload:
            raise ValueError("clear snapshots must not include timers")
        return {"event": "clear", "published_at": published_at, "timers": []}
    if event != "upsert":
        raise ValueError("unknown timer event")
    timers = payload.get("timers")
    if not isinstance(timers, list) or not timers or len(timers) > MAX_TIMERS:
        raise ValueError("upsert timers must be a non-empty bounded list")
    normalized = []
    seen = set()
    for item in timers:
        if not isinstance(item, dict):
            raise ValueError("timer must be an object")
        if not set(item).issubset({"timer_id", "state", "ends_at", "started_at", "remaining_seconds", "duration_seconds", "label", "theme", "theme_status"}):
            raise ValueError("unexpected timer field")
        timer_id = item.get("timer_id")
        if not isinstance(timer_id, str) or not timer_id or len(timer_id) > MAX_ID_LENGTH:
            raise ValueError("invalid timer id")
        if any(not _timer_id_character_allowed(character) for character in timer_id):
            raise ValueError("timer id contains unsupported characters")
        if timer_id in seen:
            raise ValueError("duplicate timer id")
        seen.add(timer_id)
        state = item.get("state")
        if state not in ("running", "paused"):
            raise ValueError("invalid timer state")
        timer = {"timer_id": timer_id, "state": state}
        if "started_at" in item:
            timer["started_epoch"] = iso_epoch(item["started_at"])
        label = item.get("label", "")
        if not isinstance(label, str) or len(label) > MAX_LABEL_LENGTH:
            raise ValueError("invalid timer label")
        timer["label"] = label
        theme_status = item.get("theme_status")
        theme = item.get("theme")
        if theme_status is not None and theme_status not in ("pending", "ready"):
            raise ValueError("invalid theme status")
        if theme is not None and (not isinstance(theme, str) or
                                  theme not in TIMER_THEME_IDS):
            raise ValueError("invalid timer theme")
        if theme_status == "pending" and theme is not None:
            raise ValueError("pending timer must not include theme")
        if theme_status == "ready" and theme is None:
            raise ValueError("ready timer requires theme")
        if theme is not None:
            timer["theme"] = theme
        if theme_status is not None:
            timer["theme_status"] = theme_status
        duration = item.get("duration_seconds")
        if duration is not None:
            timer["duration_seconds"] = _number(duration, 1, MAX_DURATION_SECONDS, "duration_seconds")
        if state == "running":
            if "remaining_seconds" in item or "ends_at" not in item:
                raise ValueError("running timer requires ends_at only")
            timer["ends_epoch"] = iso_epoch(item.get("ends_at"))
        else:
            if "ends_at" in item or "remaining_seconds" not in item:
                raise ValueError("paused timer requires remaining_seconds only")
            timer["remaining_seconds"] = _number(
                item.get("remaining_seconds"), 0, MAX_DURATION_SECONDS, "remaining_seconds"
            )
        normalized.append(timer)
    return {"event": event, "published_at": published_at, "timers": normalized}


class TimerState:
    """Complete-snapshot store and deterministic visible timer selection."""

    def __init__(self, device="living-room-alexa"):
        self.device = device
        self.published_at = None
        self.timers = []
        self.completed_id = None
        self.completed_label = ""
        self.completed_theme = None
        self.completed_until = None
        self.completed_until_monotonic = None
        self.completed_at_epoch = None
        self.completed_at_monotonic = None
        self.observed_durations = {}
        self.epoch_anchor = None
        self.monotonic_anchor = None
        self.received_at = None
        self.selection = {}
        self.pending_started = {}
        self.revision = 0
        self.clear_generation = 0

    def accept(self, payload, now_epoch, now_monotonic=None):
        import json
        try:
            if isinstance(payload, (bytes, bytearray)):
                if len(payload) > MAX_PAYLOAD_CHARACTERS:
                    return False, "payload_too_large"
                payload = payload.decode("utf-8")
            if isinstance(payload, str):
                if len(payload) > MAX_PAYLOAD_CHARACTERS:
                    return False, "payload_too_large"
                payload = json.loads(payload)
            snapshot = validate_snapshot(payload, self.device)
        except (ValueError, TypeError, UnicodeError) as error:
            return False, str(error)
        if self.published_at is not None and snapshot["published_at"] <= self.published_at:
            return False, "out_of_order"
        reference_epoch = now_epoch
        if reference_epoch is None and self.epoch_anchor is not None and now_monotonic is not None:
            reference_epoch = self.epoch_anchor + now_monotonic - self.monotonic_anchor
        if reference_epoch is not None and snapshot["published_at"] > reference_epoch + 300:
            return False, "published_at_in_future"
        if snapshot["event"] == "upsert":
            for timer in snapshot["timers"]:
                if timer["state"] == "running":
                    if reference_epoch is None:
                        return False, "clock_not_synchronized"
                    if timer["ends_epoch"] <= reference_epoch:
                        return False, "expired_running_timer"
                    if timer["ends_epoch"] - reference_epoch > MAX_DURATION_SECONDS:
                        return False, "timer_end_outside_bounds"
                    if now_monotonic is not None:
                        timer["ends_monotonic"] = now_monotonic + (timer["ends_epoch"] - reference_epoch)
        self.published_at = snapshot["published_at"]
        self.timers = snapshot["timers"]
        self.revision += 1
        self.received_at = now_monotonic
        # Reconciliations must not restart the initial pending timeout.
        self.pending_started = {
            timer_id: t for timer_id, t in self.pending_started.items()
            if any(entry["timer_id"] == timer_id and
                   entry.get("theme_status") == "pending" for entry in self.timers)
        }
        for entry in self.timers:
            if (entry.get("theme_status") == "pending" and
                    entry["timer_id"] not in self.pending_started):
                self.pending_started[entry["timer_id"]] = now_monotonic
        active_ids = {timer["timer_id"] for timer in self.timers}
        self.observed_durations = {
            timer_id: duration for timer_id, duration in self.observed_durations.items()
            if timer_id in active_ids
        }
        if now_epoch is not None and now_monotonic is not None:
            self.epoch_anchor = now_epoch
            self.monotonic_anchor = now_monotonic
        if snapshot["event"] == "clear":
            self.clear_generation += 1
            self.observed_durations = {}
            self.completed_id = self.completed_until = self.completed_until_monotonic = None
            self.completed_label = ""
            self.completed_theme = None
            self.completed_at_epoch = self.completed_at_monotonic = None
        return True, "accepted"

    def advance(self, now_epoch, now_monotonic=None):
        """Remove and return every running timer that expired this pass.

        Records are detached from the mutable snapshot so selection can queue
        all finishes observed in one pass. An explicit clear still cancels
        that device's queued completions through its clear generation.
        """
        expired = []
        remaining = []
        stale = (self.received_at is not None and now_monotonic is not None
                 and now_monotonic - self.received_at >= UPSTREAM_STALE_AFTER_SECONDS)
        for timer in self.timers:
            if timer["state"] != "running":
                remaining.append(timer)
                continue
            deadline = timer.get("ends_monotonic") if now_monotonic is not None else None
            current = now_monotonic if deadline is not None else now_epoch
            if deadline is None:
                deadline = timer.get("ends_epoch")
            if deadline is None or current is None or deadline > current:
                remaining.append(timer)
                continue
            theme = timer.get("theme")
            if timer.get("theme_status") == "pending":
                theme = "generic"
            duration = timer.get("duration_seconds")
            if duration is None:
                duration = self.observed_durations.get(timer["timer_id"])
            expired.append({
                "device": self.device,
                "timer_id": timer["timer_id"],
                "label": timer.get("label", ""),
                "theme": theme,
                "theme_status": "ready",
                "state": "complete",
                "remaining_seconds": 0,
                "duration_seconds": duration or 1,
                "progress": 1.0,
                "completion_elapsed_seconds": 0.0,
                "stale": stale,
                "ends_epoch": timer.get("ends_epoch", 0),
            })
            self.observed_durations.pop(timer["timer_id"], None)
            self.pending_started.pop(timer["timer_id"], None)
        if expired:
            self.timers = remaining
            self.revision += 1
        return expired

    def selected(self, now_epoch, now_monotonic=None, preferred_id=None):
        stale = (self.received_at is not None and now_monotonic is not None
                 and now_monotonic - self.received_at >= UPSTREAM_STALE_AFTER_SECONDS)
        if self.completed_id is not None:
            use_monotonic = now_monotonic is not None and self.completed_until_monotonic is not None
            hold_until = self.completed_until_monotonic if use_monotonic else self.completed_until
            hold_now = now_monotonic if use_monotonic else now_epoch
            if hold_until is not None and hold_now is not None and hold_now < hold_until:
                result = self.selection
                result["timer_id"] = self.completed_id
                result["label"] = self.completed_label
                result["theme"] = self.completed_theme
                result["theme_status"] = "ready"
                result["state"] = "complete"
                result["remaining_seconds"] = 0
                result["duration_seconds"] = 1
                result["progress"] = 1.0
                # Preserve the label to keep legacy artwork stable at zero.
                result["label"] = self.completed_label
                result["stale"] = stale
                origin = (self.completed_at_monotonic if use_monotonic
                          else self.completed_at_epoch)
                result["completion_elapsed_seconds"] = max(0.0, hold_now - origin)
                return result
            self.completed_id = self.completed_until = self.completed_until_monotonic = None
            self.completed_label = ""
            self.completed_theme = None
            self.completed_at_epoch = self.completed_at_monotonic = None

        timer = None
        running_end = None
        for candidate in self.timers:
            if candidate["state"] != "running":
                continue
            end = candidate.get("ends_monotonic") if now_monotonic is not None else None
            if end is None:
                end = candidate["ends_epoch"]
            if timer is None or end < running_end:
                timer, running_end = candidate, end
        if timer is not None:
            current = now_monotonic if "ends_monotonic" in timer and now_monotonic is not None else now_epoch
            remaining = max(0, running_end - current)
            if remaining == 0:
                self.completed_id = timer["timer_id"]
                self.completed_label = timer.get("label", "")
                self.completed_theme = timer.get("theme") or "generic"
                self.completed_at_epoch = now_epoch
                self.completed_at_monotonic = now_monotonic
                if now_monotonic is not None:
                    self.completed_until_monotonic = now_monotonic + COMPLETION_HOLD_SECONDS
                    self.completed_until = now_epoch
                else:
                    self.completed_until = now_epoch + COMPLETION_HOLD_SECONDS
                self.timers = [item for item in self.timers if item["timer_id"] != timer["timer_id"]]
                self.observed_durations.pop(timer["timer_id"], None)
                result = self.selection
                result["timer_id"] = timer["timer_id"]
                result["state"] = "complete"
                result["remaining_seconds"] = 0
                result["duration_seconds"] = timer.get("duration_seconds")
                result["progress"] = 1.0
                result["label"] = self.completed_label
                result["theme"] = self.completed_theme
                result["theme_status"] = "ready"
                result["stale"] = stale
                result["completion_elapsed_seconds"] = 0.0
                return result
        else:
            for candidate in self.timers:
                if candidate["state"] == "paused" and (
                        timer is None or candidate["remaining_seconds"] < timer["remaining_seconds"]):
                    timer = candidate
            if timer is None:
                return None
            remaining = timer["remaining_seconds"]

        # Preserve completion priority, but allow any non-completed timer.
        if preferred_id is not None and timer["timer_id"] != preferred_id:
            for candidate in self.timers:
                if candidate["timer_id"] != preferred_id:
                    continue
                timer = candidate
                if timer["state"] == "paused":
                    remaining = timer["remaining_seconds"]
                else:
                    end = timer.get("ends_monotonic")
                    current = now_monotonic
                    if end is None or current is None:
                        end, current = timer["ends_epoch"], now_epoch
                    if current is None:
                        return None
                    remaining = max(0, end - current)
                break

        duration = timer.get("duration_seconds")
        if duration is None:
            duration = self.observed_durations.get(timer["timer_id"])
            if duration is None:
                # A zero-second paused snapshot has no historical duration;
                # use a one-second visual baseline so progress stays defined.
                duration = max(1, remaining)
                if remaining > 0:
                    self.observed_durations[timer["timer_id"]] = duration
        else:
            self.observed_durations[timer["timer_id"]] = duration
        result = self.selection
        result["timer_id"] = timer["timer_id"]
        result["state"] = timer["state"]
        result["completion_elapsed_seconds"] = 0.0
        result["remaining_seconds"] = remaining
        result["duration_seconds"] = duration
        progress = min(1.0, max(0.0, 1.0 - remaining / duration))
        if timer["state"] == "running" and remaining > 0:
            # Keep sub-second time from floating-point rounding at the finish
            # before TimerState has entered its explicit completion state.
            progress = min(progress, 0.999999)
        result["progress"] = progress
        result["label"] = timer.get("label", "")
        status = timer.get("theme_status")
        if status == "pending":
            started = self.pending_started.get(timer["timer_id"])
            if (started is None or now_monotonic is None or
                    now_monotonic - started >= THEME_PENDING_TIMEOUT_SECONDS):
                status = "ready"
                result["theme"] = "generic"
            else:
                result["theme"] = None
        else:
            result["theme"] = timer.get("theme")
        result["theme_status"] = status
        result["stale"] = stale
        return result

    def active_views(self, now_epoch, now_monotonic=None):
        """Project every active timer without changing lifecycle or selection state.

        Expiry transitions remain owned by ``selected`` and are advanced once
        by TimerRotation. This projection is safe to use for pane rendering.
        """
        stale = (self.received_at is not None and now_monotonic is not None
                 and now_monotonic - self.received_at >= UPSTREAM_STALE_AFTER_SECONDS)
        views = []
        for timer in self.timers:
            if timer["state"] == "running":
                end = timer.get("ends_monotonic")
                current = now_monotonic
                if end is None or current is None:
                    end, current = timer.get("ends_epoch"), now_epoch
                if end is None or current is None:
                    continue
                remaining = max(0.0, end - current)
            else:
                remaining = timer["remaining_seconds"]
            duration = timer.get("duration_seconds")
            if duration is None:
                duration = self.observed_durations.get(timer["timer_id"])
            if duration is None:
                duration = max(1.0, remaining)
            progress = min(1.0, max(0.0, 1.0 - remaining / duration))
            if timer["state"] == "running" and remaining > 0:
                progress = min(progress, 0.999999)
            status = timer.get("theme_status")
            theme = timer.get("theme")
            if status == "pending":
                started = self.pending_started.get(timer["timer_id"])
                if (started is None or now_monotonic is None or
                        now_monotonic - started >= THEME_PENDING_TIMEOUT_SECONDS):
                    status, theme = "ready", "generic"
                else:
                    theme = None
            views.append({
                "device": self.device,
                "timer_id": timer["timer_id"],
                "state": timer["state"],
                "remaining_seconds": remaining,
                "duration_seconds": duration,
                "progress": progress,
                "label": timer.get("label", ""),
                "theme": theme,
                "theme_status": status,
                "stale": stale,
                "completion_elapsed_seconds": 0.0,
            })
        views.sort(key=lambda view: (view["device"], view["timer_id"]))
        return views


def select_timer(timer_states, now_epoch, now_monotonic=None):
    """Select a visible timer across independent device snapshot stores."""
    candidates = []
    for device, state in timer_states.items():
        timer = state.selected(now_epoch, now_monotonic)
        if timer is not None:
            timer = dict(timer)
            timer["device"] = device
            candidates.append(timer)
    if not candidates:
        return None
    # Running timers and their completion holds take precedence over paused
    # timers. Within each group, show the timer closest to its end.
    candidates.sort(key=lambda timer: (
        0 if timer["state"] in ("running", "complete") else 1,
        timer.get("remaining_seconds", 0),
        timer["device"],
    ))
    return candidates[0]


class OvenTimerState:
    """Retained oven countdown and independent, persistent preheat snapshot."""
    def __init__(self, device="oven", timer_id="primary", label="Oven", theme="cooking", allow_preheat=None):
        self.device = device
        self.timer_id = timer_id
        self.label = label
        self.theme = theme
        self.allow_preheat = timer_id != "kitchen" if allow_preheat is None else allow_preheat
        self.ends_epoch = None
        self.ends_monotonic = None
        self.preheat_active = False
        self.preheat_current = None
        self.preheat_target = None
        self.preheat_observed_at = None
        self.selection = {}
        self.revision = 0

    def accept(self, payload, now_epoch, now_monotonic=None):
        import json
        try:
            if isinstance(payload, (str, bytes, bytearray)):
                if len(payload) > MAX_OVEN_PAYLOAD_CHARACTERS:
                    raise ValueError("oven payload too large")
                if not isinstance(payload, str):
                    payload = payload.decode("utf-8")
                payload = json.loads(payload)
            if not isinstance(payload, dict):
                raise ValueError("invalid oven snapshot")
            allowed = {"state", "ends_at"}
            if self.allow_preheat:
                allowed.add("preheat")
            if not set(payload).issubset(allowed) or not {"state", "ends_at"}.issubset(payload):
                raise ValueError("invalid oven snapshot")
            state, end = payload["state"], payload["ends_at"]
            if state == "idle":
                if end is not None:
                    raise ValueError("idle oven snapshot requires null ends_at")
            elif state == "active":
                if type(end) is not int or end < 1000000000:
                    raise ValueError("invalid oven deadline")
            else:
                raise ValueError("invalid oven state")

            preheat = payload.get("preheat", {"active": False, "current": None, "target": None})
            if (not isinstance(preheat, dict)
                    or not set(preheat).issubset({"active", "current", "target", "observed_at"})
                    or not {"active", "current", "target"}.issubset(preheat)
                    or type(preheat["active"]) is not bool):
                raise ValueError("invalid oven preheat snapshot")
            preheat_active = preheat["active"]
            current, target = preheat["current"], preheat["target"]
            observed_at = preheat.get("observed_at")
            if observed_at is not None and (type(observed_at) is not int or observed_at < 1000000000):
                raise ValueError("invalid preheat observation timestamp")
            if preheat_active:
                if current is None or target is None:
                    raise ValueError("active preheat requires current and target temperatures")
                current = self._temperature(current, "current")
                target = self._temperature(target, "target")
            elif current is not None or target is not None:
                raise ValueError("inactive preheat requires null temperatures")

            # Validate the full structure first. An expired retained countdown
            # is independently discarded, while valid preheat still restores.
            if state == "active" and now_epoch is not None and end > now_epoch and end - now_epoch > MAX_DURATION_SECONDS:
                return False, "expired_or_out_of_bounds"
            if (state == "active" and now_epoch is not None and end <= now_epoch
                    and "preheat" not in payload):
                return False, "expired_or_out_of_bounds"
            if state == "active" and (now_epoch is None or end > now_epoch):
                if self.ends_epoch != end:
                    self.ends_epoch = end
                    self.ends_monotonic = None
            else:
                self.ends_epoch = self.ends_monotonic = None
            self.preheat_active = preheat_active
            self.preheat_current = current
            self.preheat_target = target
            self.preheat_observed_at = observed_at if preheat_active else None
            self.revision += 1
            self.selected(now_epoch, now_monotonic)
            return True, "accepted"
        except (ValueError, TypeError, UnicodeError, OverflowError) as error:
            return False, str(error)

    @staticmethod
    def _temperature(value, name):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("{} temperature must be numeric".format(name))
        value = float(value)
        if value != value or value < -100 or value > 1000:
            raise ValueError("{} temperature outside bounds".format(name))
        return value

    def selected(self, now_epoch, now_monotonic=None):
        remaining = None
        if self.ends_epoch is not None:
            if self.ends_monotonic is None:
                if now_epoch is None:
                    remaining = None
                else:
                    remaining = self.ends_epoch - int(now_epoch)
                    if remaining <= 0 or remaining > MAX_DURATION_SECONDS:
                        self.ends_epoch = self.ends_monotonic = None
                        remaining = None
                    elif now_monotonic is not None:
                        self.ends_monotonic = now_monotonic + remaining
            else:
                remaining = (self.ends_monotonic - now_monotonic
                             if now_monotonic is not None else
                             self.ends_epoch - int(now_epoch) if now_epoch is not None else None)
            if remaining is not None and remaining <= 0:
                self.ends_epoch = self.ends_monotonic = None
                remaining = None
        if remaining is None and not self.preheat_active:
            return None
        result = self.selection
        result["timer_id"] = self.timer_id
        result["device"] = self.device
        result["state"] = "running" if remaining is not None else "preheating"
        result["remaining_seconds"] = remaining
        result["label"] = self.label
        result["theme"] = self.theme
        result["theme_status"] = "ready"
        result["progress"] = 0
        result["preheat_active"] = self.preheat_active
        result["preheat_current"] = self.preheat_current
        result["preheat_target"] = self.preheat_target
        result["preheat_observed_at"] = self.preheat_observed_at
        if self.preheat_active:
            if self.preheat_observed_at is None or now_epoch is None:
                preheat_stale = True
            else:
                preheat_age = int(now_epoch) - self.preheat_observed_at
                preheat_stale = (preheat_age < -300 or
                                 preheat_age > PREHEAT_STALE_AFTER_SECONDS)
        else:
            preheat_stale = False
        result["preheat_stale"] = preheat_stale
        return result


def accept_timer_message(topic, payload, timer_topic, oven_topic,
                         timer_states, oven_timer, oven_epoch,
                         alexa_epoch, now_monotonic, kitchen_topic=None, kitchen_timer=None):
    """Route one MQTT timer snapshot to the independent oven or Alexa store.

    Returns (handled, is_oven, accepted, reason). An unrelated topic is not
    handled, allowing the caller to continue routing other MQTT families.
    """
    if kitchen_topic is not None and topic == kitchen_topic and topic != oven_topic:
        device = "oven-kitchen"
        store = kitchen_timer
        epoch_now = oven_epoch
        is_oven = True
    elif topic == oven_topic:
        device = "oven"
        store = oven_timer
        epoch_now = oven_epoch
        is_oven = True
    else:
        timer_topic = str(timer_topic)
        timer_prefix = timer_topic[:-1] if timer_topic.endswith("/+") else ""
        if not timer_prefix:
            return True, False, False, "subscription_must_end_in_slash_plus"
        if not isinstance(topic, str) or not topic.startswith(timer_prefix):
            return False, False, False, "unhandled_topic"
        device = topic[len(timer_prefix):]
        store = timer_states.get(device)
        epoch_now = alexa_epoch
        is_oven = False
    if store is None or "/" in device:
        return True, is_oven, False, "unsupported_device"
    accepted, reason = store.accept(payload, epoch_now, now_monotonic)
    return True, is_oven, accepted, reason


class TimerRotation:
    """Fair, monotonic dwell across independent timer IDs and the oven."""
    def __init__(self, dwell_seconds=6):
        self.dwell_seconds = max(1, dwell_seconds)
        self.key = None
        self.until = None
        self.hidden_since = None
        self.completion_hidden_since = None
        self.completion_queue = []
        self._cache_key = None
        self._cache_result = None
        self._presentation_membership = None
        self._presentation_elapsed = 0.0
        self._presentation_last = None

    def _reset_presentation_schedule(self):
        self._presentation_membership = None
        self._presentation_elapsed = 0.0
        self._presentation_last = None

    def _advance_presentation_clock(self, now_monotonic, visible):
        if now_monotonic is None:
            self._presentation_last = None
            return
        now = float(now_monotonic)
        if self._presentation_last is not None:
            self._presentation_elapsed += max(0.0, now - self._presentation_last)
        self._presentation_last = now if visible else None

    def presentation_slot(self, timers, now_monotonic, visible=True):
        """Return the active overview/focus slot, paused while another scene wins.

        Timer membership is the session identity. A membership change starts at
        overview page zero; snapshot, countdown, and theme changes do not.
        """
        membership = tuple(sorted(
            (timer.get("device", ""), timer.get("timer_id", ""))
            for timer in timers
        ))
        if membership != self._presentation_membership:
            self._presentation_membership = membership
            self._presentation_elapsed = 0.0
            self._presentation_last = None
        self._advance_presentation_clock(now_monotonic, visible)
        page, focus_index = timer_overview_slot(
            len(timers), self._presentation_elapsed,
            dwell_seconds=self.dwell_seconds,
        )
        if focus_index is None:
            return page, None
        identity = membership[focus_index]
        for timer in timers:
            if (timer.get("device", ""), timer.get("timer_id", "")) == identity:
                return page, timer
        return page, None

    def presentation_screen(self, active_timer, now_monotonic, visible=True):
        """Build the exact timer scene consumed by code.py's display path."""
        if active_timer is None:
            self._reset_presentation_schedule()
            return None

        if active_timer.get("state") == "complete":
            # Completion holds are owned by select(); pause the multi-timer
            # cycle for the full-width animation and resume after the queue.
            self._advance_presentation_clock(now_monotonic, False)
            timer_views = [active_timer]
            timer_page, focused_timer = 0, None
        else:
            timer_views = sorted(
                active_timer.get("timers") or [active_timer],
                key=lambda timer: (timer.get("device", ""),
                                   timer.get("timer_id", "")),
            )
            timer_page, focused_timer = self.presentation_slot(
                timer_views, now_monotonic, visible
            )

        active_state = ("running" if any(
            timer.get("state") == "running" for timer in timer_views
        ) else active_timer["state"])
        shown_timer = focused_timer or active_timer
        active_timer_key = "|".join(
            "{}:{}".format(timer["device"], timer["timer_id"])
            for timer in timer_views
        )
        screen = {
            "id": "alexa-timer-{}".format(active_timer_key),
            "kind": "alexa_timer",
            "timer_id": shown_timer["timer_id"],
            "device": shown_timer.get("device"),
            "remaining_seconds": shown_timer.get("remaining_seconds", 0),
            "duration_seconds": shown_timer.get("duration_seconds"),
            "progress": shown_timer.get("progress"),
            "state": shown_timer.get("state") if focused_timer else active_state,
            "upstream_stale": shown_timer.get("stale", False),
            "label": shown_timer.get("label", ""),
            "theme": shown_timer.get("theme"),
            "theme_status": shown_timer.get("theme_status"),
            "completion_elapsed_seconds": active_timer.get(
                "completion_elapsed_seconds", 0
            ),
            "timers": [focused_timer] if focused_timer else timer_views,
            "timer_page": timer_page,
            "timer_focus": focused_timer is not None,
            "timer_alternating": len(timer_views) >= 3,
            "preheat_active": active_timer.get("preheat_active", False),
            "preheat_current": active_timer.get("preheat_current"),
            "preheat_target": active_timer.get("preheat_target"),
            "preheat_stale": active_timer.get("preheat_stale", False),
        }
        phase = (float(now_monotonic)
                 if active_state in ("running", "preheating")
                 else active_timer.get("completion_elapsed_seconds", 0))
        return screen, phase

    def select(self, states, oven, now_epoch, now_monotonic, oven_epoch=None, hidden=False, kitchen=None):
        cache_key = (now_epoch, now_monotonic, bool(hidden),
                     tuple((device, getattr(store, "revision", 0))
                           for device, store in sorted(states.items())),
                     getattr(oven, "revision", 0),
                     getattr(kitchen, "revision", 0) if kitchen is not None else 0)
        if cache_key == self._cache_key:
            return self._cache_result
        # Count dwell only while timers are visible.
        if hidden and self.hidden_since is None:
            self.hidden_since = now_monotonic
        elif not hidden and self.hidden_since is not None:
            if self.until is not None:
                self.until += now_monotonic - self.hidden_since
            self.hidden_since = None
        keys = []
        views = []
        newly_expired = []
        for device, store in states.items():
            # Expiry is a lifecycle step, not a side effect of selecting one
            # timer. Capture the whole due set before a clear can replace the
            # store snapshot, then render only its active timers.
            newly_expired.extend(store.advance(now_epoch, now_monotonic))
            views.extend(store.active_views(now_epoch, now_monotonic))
        newly_expired.sort(key=lambda item: (
            item.get("ends_epoch", 0), item["timer_id"], item["device"]))
        queued_ids = {(item["device"], item["timer_id"])
                      for item in self.completion_queue}
        per_device_counts = {}
        for item in self.completion_queue:
            per_device_counts[item["device"]] = per_device_counts.get(item["device"], 0) + 1
        for item in newly_expired:
            identity = (item["device"], item["timer_id"])
            if identity in queued_ids:
                continue
            if per_device_counts.get(item["device"], 0) >= MAX_TIMERS * 2:
                continue
            queued = dict(item)
            queued["clear_generation"] = getattr(states[item["device"]], "clear_generation", 0)
            queued["hold_until_epoch"] = None
            queued["hold_until_monotonic"] = None
            self.completion_queue.append(queued)
            queued_ids.add(identity)
            per_device_counts[item["device"]] = per_device_counts.get(item["device"], 0) + 1

        # Explicit clears keep their established cancellation behavior. A
        # completion already promoted by a prior pass is canceled along with
        # any later records from that device.
        self.completion_queue = [
            item for item in self.completion_queue
            if item["device"] in states and
            item.get("clear_generation", 0) ==
            getattr(states[item["device"]], "clear_generation", 0)
        ]

        if hidden and self.completion_queue and now_monotonic is not None:
            self.completion_hidden_since = now_monotonic
        elif self.completion_hidden_since is not None and now_monotonic is not None:
            paused = max(0, now_monotonic - self.completion_hidden_since)
            current = self.completion_queue[0] if self.completion_queue else None
            if current is not None and current["hold_until_monotonic"] is not None:
                current["hold_until_monotonic"] += paused
            self.completion_hidden_since = None
        if self.completion_queue:
            current = self.completion_queue[0]
            hold_now = now_monotonic if now_monotonic is not None else now_epoch
            hold_until = (current["hold_until_monotonic"]
                          if now_monotonic is not None
                          else current["hold_until_epoch"])
            if hold_until is not None and hold_now is not None and hold_now >= hold_until:
                self.completion_queue.pop(0)
                current = self.completion_queue[0] if self.completion_queue else None
            if current is not None:
                if current["hold_until_monotonic"] is None and current["hold_until_epoch"] is None:
                    current["hold_until_monotonic"] = (
                        now_monotonic + COMPLETION_HOLD_SECONDS
                        if now_monotonic is not None else None)
                    current["hold_until_epoch"] = (
                        now_epoch + COMPLETION_HOLD_SECONDS
                        if now_epoch is not None else None)
                elif hidden:
                    if now_monotonic is not None:
                        current["hold_until_monotonic"] = now_monotonic + COMPLETION_HOLD_SECONDS
                    elif now_epoch is not None:
                        current["hold_until_epoch"] = now_epoch + COMPLETION_HOLD_SECONDS
                result = dict(current)
                origin = (current["hold_until_monotonic"] - COMPLETION_HOLD_SECONDS
                          if now_monotonic is not None
                          else current["hold_until_epoch"] - COMPLETION_HOLD_SECONDS)
                result["completion_elapsed_seconds"] = max(0, hold_now - origin)
                result.pop("ends_epoch", None)
                result.pop("hold_until_epoch", None)
                result.pop("hold_until_monotonic", None)
                self._cache_key, self._cache_result = cache_key, result
                return result
        if views:
            labels = {}
            rooms = {}
            for timer in views:
                normalized = (timer.get("label") or "").strip().upper()
                labels[normalized] = labels.get(normalized, 0) + 1
                room = {"living-room-alexa": "Living", "hall-alexa": "Hall"}.get(
                    timer["device"], timer["device"])
                room_key = (normalized, room)
                rooms[room_key] = rooms.get(room_key, 0) + 1
            duplicates = {}
            for timer in views:
                label = timer.get("label") or "Timer"
                normalized = (timer.get("label") or "").strip().upper()
                if labels[normalized] > 1:
                    room = {"living-room-alexa": "Living", "hall-alexa": "Hall"}.get(
                        timer["device"], timer["device"])
                    duplicate_key = (normalized, room)
                    duplicates[duplicate_key] = duplicates.get(duplicate_key, 0) + 1
                    suffix = room
                    if rooms[duplicate_key] > 1:
                        suffix += " {}".format(duplicates[duplicate_key])
                    timer["display_label"] = "{} {}".format(label, suffix)
                else:
                    timer["display_label"] = label
            keys.append(("alexa", "group"))
        oven_result = oven.selected(oven_epoch, now_monotonic)
        if oven_result is not None:
            keys.append(("oven", "primary"))
        kitchen_result = kitchen.selected(oven_epoch, now_monotonic) if kitchen is not None else None
        if kitchen_result is not None:
            keys.append(("oven-kitchen", "kitchen"))
        if not keys:
            self.key = self.until = self.hidden_since = None
            self._reset_presentation_schedule()
            self._cache_key, self._cache_result = cache_key, None
            return None
        keys.sort()
        if self.key not in keys:
            self.key = keys[0]
            self.until = now_monotonic + self.dwell_seconds
        elif not hidden and now_monotonic >= self.until:
            self.key = keys[(keys.index(self.key) + 1) % len(keys)]
            self.until = now_monotonic + self.dwell_seconds
        device, timer_id = self.key
        if device == "alexa":
            result = dict(views[0])
            result["timers"] = views
            self._cache_key, self._cache_result = cache_key, result
            return result
        if device == "oven":
            self._cache_key, self._cache_result = cache_key, oven_result
            return oven_result
        if device == "oven-kitchen":
            self._cache_key, self._cache_result = cache_key, kitchen_result
            return kitchen_result
        self._cache_key, self._cache_result = cache_key, None
        return None
