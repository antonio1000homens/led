"""Validation and expiry state for retained MQTT cycle screens."""

import json


def recycling_policy(payload):
    """Read namespaced MQTT policy, accepting the previous payload shape."""
    if not isinstance(payload, dict):
        return None
    mqtt = payload.get("mqtt")
    if isinstance(mqtt, dict) and isinstance(mqtt.get("recycling"), dict):
        return mqtt["recycling"]
    legacy = payload.get("recycling")
    return legacy if isinstance(legacy, dict) else None


def lesson_policy(payload):
    mqtt = payload.get("mqtt") if isinstance(payload, dict) else None
    return mqtt.get("lessons") if isinstance(mqtt, dict) and isinstance(mqtt.get("lessons"), dict) else None


def hp_printer_policy(payload):
    if not isinstance(payload, dict):
        return None
    mqtt = payload.get("mqtt")
    return mqtt.get("hp_printer") if isinstance(mqtt, dict) and isinstance(mqtt.get("hp_printer"), dict) else None


def energy_budgets_policy(payload):
    """Read board-local energy budgets from the runtime configuration."""
    if not isinstance(payload, dict):
        return None
    mqtt = payload.get("mqtt")
    if isinstance(mqtt, dict) and isinstance(mqtt.get("energy_budgets"), dict):
        return mqtt["energy_budgets"]
    return None



def _leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _calendar_day(value):
    """Return a date-only ordinal, rejecting malformed calendar dates."""
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        return None
    try:
        year, month, day = int(value[:4]), int(value[5:7]), int(value[8:10])
    except ValueError:
        return None
    month_days = (31, 29 if _leap(year) else 28, 31, 30, 31, 30,
                  31, 31, 30, 31, 30, 31)
    if not (1 <= year <= 9999 and 1 <= month <= 12 and 1 <= day <= month_days[month - 1]):
        return None
    years = year - 1
    ordinal = years * 365 + years // 4 - years // 100 + years // 400
    ordinal += sum(month_days[:month - 1]) + day
    return ordinal


def _days_until_date(target, today):
    target_day = _calendar_day(target)
    today_day = _calendar_day(today)
    if target_day is None or today_day is None or target_day < today_day:
        return None
    return target_day - today_day


def _epoch(value):
    """Parse ISO-8601 timestamps with Z or an offset into UTC milliseconds.

    Home Assistant's Team Tracker emits kickoff at minute precision (for
    example ``2026-10-31T15:00Z``) and serializes ``last_update`` with a space
    between the date and time. Both are valid source representations.
    """
    if not isinstance(value, str) or len(value) < 17:
        raise ValueError("timestamp")
    try:
        year, month, day = int(value[:4]), int(value[5:7]), int(value[8:10])
        hour, minute = int(value[11:13]), int(value[14:16])
        if (value[4] != "-" or value[7] != "-" or value[10] not in ("T", " ")
                or value[13] != ":"):
            raise ValueError("timestamp")
        if len(value) >= 19 and value[16] == ":":
            second = int(value[17:19])
            suffix = value[19:]
        else:
            second = 0
            suffix = value[16:]
        days_month = (31, 29 if _leap(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        if not (1 <= year <= 9999 and 1 <= month <= 12 and 1 <= day <= days_month[month - 1]
                and 0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
            raise ValueError("timestamp")
        fraction_ms = 0
        if suffix[:1] in (".", ","):
            index = 1
            while index < len(suffix) and suffix[index].isdigit():
                index += 1
            fraction = suffix[1:index]
            if not fraction:
                raise ValueError("timestamp")
            fraction_ms = int((fraction + "00")[:3])
            suffix = suffix[index:]
        offset = 0
        if suffix == "Z":
            pass
        elif len(suffix) == 6 and suffix[0] in ("+", "-") and suffix[3] == ":":
            oh, om = int(suffix[1:3]), int(suffix[4:6])
            if oh > 23 or om > 59:
                raise ValueError("timestamp")
            offset = (oh * 3600 + om * 60) * (1 if suffix[0] == "+" else -1)
        else:
            raise ValueError("timestamp")
        years = year - 1
        days = years * 365 + years // 4 - years // 100 + years // 400
        days += sum(days_month[:month - 1]) + day - 1
        epoch_years = 1969
        epoch_days = epoch_years * 365 + epoch_years // 4 - epoch_years // 100 + epoch_years // 400
        seconds = (days - epoch_days) * 86400 + hour * 3600 + minute * 60 + second - offset
        return seconds * 1000 + fraction_ms
    except (TypeError, ValueError, IndexError):
        raise ValueError("timestamp")


def _positive_finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        number = float(value)
        return number > 0 and number == number and number != float("inf")
    except (TypeError, ValueError, OverflowError):
        return False


def _lesson_timestamp_order(value):
    """Order lesson timestamps to microseconds without changing expiry units."""
    milliseconds = _epoch(value)
    suffix = value[19:] if len(value) >= 19 and value[16] == ":" else value[16:]
    if suffix[:1] not in (".", ","):
        return milliseconds, 0
    end = 1
    while end < len(suffix) and suffix[end].isdigit():
        end += 1
    fraction = suffix[1:end]
    return milliseconds, int((fraction[3:] + "000")[:3])


def _valid_screen(screen, slot):
    if not isinstance(screen, dict):
        return False
    if not isinstance(screen.get("id"), str) or not screen["id"].strip() or screen["id"] != slot:
        return False
    if screen.get("kind") == "lesson_sessions":
        return slot == "homeassistant-next-lessons" and _valid_lessons(screen)
    if screen.get("kind") == "electricity":
        return slot == "electricity" and _valid_electricity(screen)
    if screen.get("kind") == "hp_printer":
        return slot == "hp-printer" and _valid_hp_printer(screen)
    if screen.get("kind") != "bin_collection" or not _positive_finite(screen.get("duration_seconds")):
        return False
    if not _positive_finite(screen.get("slide_speed")):
        return False
    date = screen.get("collection_date")
    if not isinstance(date, str) or len(date) != 10:
        return False
    try:
        _epoch(date + "T00:00:00Z")
    except ValueError:
        return False
    collections = screen.get("collections")
    if not isinstance(collections, list) or not 1 <= len(collections) <= 2:
        return False
    collection_ids = []
    for item in collections:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
            return False
        if not isinstance(item.get("label"), str) or not item["label"].strip():
            return False
        if item["id"] in collection_ids:
            return False
        collection_ids.append(item["id"])
    return isinstance(screen.get("title"), str) and bool(screen["title"].strip())



def _valid_lessons(screen):
    if (not _positive_finite(screen.get("duration_seconds")) or
            not isinstance(screen.get("title"), str) or not screen["title"].strip()):
        return False
    sessions = screen.get("sessions")
    if not isinstance(sessions, list) or not 1 <= len(sessions) <= 2:
        return False
    seen = set()
    for item in sessions:
        if not isinstance(item, dict) or item.get("id") not in ("swimming", "trampolining"):
            return False
        if item["id"] in seen or not isinstance(item.get("label"), str) or not 1 <= len(item["label"]) <= 20:
            return False
        if type(item.get("stale")) is not bool:
            return False
        try:
            if _lesson_timestamp_order(item.get("starts_at")) <= _lesson_timestamp_order(item.get("observed_at")):
                return False
        except ValueError:
            return False
        seen.add(item["id"])
    return True


def _lesson_deadline(item):
    return min(_epoch(item["starts_at"]), _epoch(item["observed_at"]) + 48 * 3600000)

def _valid_electricity(screen):
    """Validate independent readings; unknown is never a numeric zero."""
    if (screen.get("source") != "homeassistant" or
            not _positive_finite(screen.get("duration_seconds")) or
            not isinstance(screen.get("title"), str) or not screen["title"].strip()):
        return False
    for field in ("power_at", "history_at"):
        if field not in screen:
            return False
        if screen[field] is not None:
            try:
                _epoch(screen[field])
            except ValueError:
                return False
    for field, timestamp, statuses in (
        ("power_w", "power_at", ("ok", "stale", "unavailable")),
        ("today_kwh", "history_at", ("ok", "partial", "stale", "unavailable")),
        ("week_kwh", "history_at", ("ok", "partial", "stale", "unavailable")),
    ):
        status = screen.get(field + "_status")
        if field not in screen or status not in statuses:
            return False
        value = screen[field]
        if status == "unavailable":
            if value is not None:
                return False
        elif (screen[timestamp] is None or isinstance(value, bool) or
              not isinstance(value, (int, float)) or
              not (value == 0 or _positive_finite(value))):
            return False
    hourly_cost = screen.get("power_cost_gbp_per_hour")
    if hourly_cost is not None and (
        screen["power_w"] is None or isinstance(hourly_cost, bool) or
        not (hourly_cost == 0 or _positive_finite(hourly_cost))
    ):
        return False
    cost_fields = (
        ("today_electricity_cost_gbp", "today_electricity_cost_at"),
        ("week_electricity_cost_gbp", "week_electricity_cost_at"),
        ("today_gas_cost_gbp", "today_gas_cost_at"),
        ("week_gas_cost_gbp", "week_gas_cost_at"),
    )
    present = [field in screen or timestamp in screen or _electricity_status_field(field) in screen
               for field, timestamp in cost_fields]
    if any(present) and not all(present):
        return False
    for field, timestamp in cost_fields:
        if not any(present):
            break  # Keep replay of legacy #385 retained snapshots compatible.
        status = screen.get(_electricity_status_field(field))
        value = screen.get(field)
        at = screen.get(timestamp)
        if timestamp not in screen or (at is not None and not _valid_timestamp(at)):
            return False
        if status not in ("ok", "partial", "stale", "unavailable"):
            return False
        if status == "unavailable":
            if value is not None:
                return False
        elif (at is None or isinstance(value, bool) or
              not isinstance(value, (int, float)) or
              not (value == 0 or _positive_finite(value))):
            return False
    return True


def _electricity_status_field(field):
    return (field[:-4] if field.endswith("_cost_gbp") else field) + "_status"


def _valid_timestamp(value):
    try:
        _epoch(value)
        return True
    except ValueError:
        return False


def electricity_metric_status(screen, field, now_epoch=None):
    """Source age is independent of the retained publication timestamp."""
    status = screen.get(_electricity_status_field(field), "unavailable")
    if status == "unavailable" or screen.get(field) is None:
        return "unavailable"
    if field == "power_w":
        timestamp = "power_at"
        stale_after = 300
    elif field.endswith("_cost_gbp"):
        timestamp = field[:-4] + "_at"
        # Gas normally reports every 30 minutes; tolerate one missed interval.
        stale_after = 3600 if field.endswith("_gas_cost_gbp") else 300
    else:
        timestamp = "history_at"
        stale_after = 300
    if now_epoch is not None:
        try:
            age = now_epoch - _epoch(screen.get(timestamp)) / 1000
        except (ValueError, TypeError):
            return "unavailable"
        if age < -60:
            return "unavailable"
        if age > stale_after:
            return "stale"
    return status


def _valid_hp_printer(screen):
    """Validate a complete Home Assistant allowance snapshot."""
    def integer(name, nullable=False):
        value = screen.get(name)
        return (nullable and value is None) or (
            type(value) is int and value >= 0
        )

    def date(name, nullable=False):
        value = screen.get(name)
        if nullable and value is None:
            return True
        if not isinstance(value, str) or len(value) != 10:
            return False
        try:
            _epoch(value + "T00:00:00Z")
            return True
        except ValueError:
            return False

    required = ("monthly_allowance", "monthly_remaining", "rollover_remaining", "total_remaining")
    if not all(integer(name, True) for name in required):
        return False
    for name in ("low_threshold", "overprint_pages"):
        if not integer(name, True):
            return False
    if not integer("days_to_cycle", True):
        return False
    if screen.get("monthly_remaining") is not None and screen.get("monthly_allowance") is not None and screen["monthly_remaining"] > screen["monthly_allowance"]:
        return False
    known = [screen.get(name) for name in ("monthly_remaining", "rollover_remaining")]
    if screen.get("total_remaining") is not None and all(value is not None for value in known) and screen["total_remaining"] != sum(known):
        return False
    if not date("period_start", True) or not date("renewal_date", True):
        return False
    if not isinstance(screen.get("status_at"), str):
        return False
    if screen.get("status") not in ("ok", "low", "exhausted", "unknown"):
        return False
    for name in ("status_at", "counter_read_at"):
        if screen.get(name) is not None:
            try:
                _epoch(screen[name])
            except ValueError:
                return False
    return (screen.get("source") == "homeassistant" and
            isinstance(screen.get("title"), str) and bool(screen["title"].strip()) and
            type(screen.get("stale")) is bool and
            _positive_finite(screen.get("duration_seconds")))


class MqttScreenState:
    """Keep per-slot ordering metadata and active renderer payload snapshots."""

    PREFIX = "led/screens/"

    def __init__(self, topic_filter="led/screens/+"):
        if (
            not isinstance(topic_filter, str)
            or not topic_filter.endswith("/+")
            or "+" in topic_filter[:-1]
            or "#" in topic_filter
        ):
            raise ValueError("MQTT_SCREENS_TOPIC must be a single-level wildcard")
        self.prefix = topic_filter[:-1]
        self._slots = {}
        self._published = {}
        # Keep per-activity ordering even when an activity is omitted from an
        # upsert, or the slot is cleared or expires. A newer envelope alone
        # does not make an older observation authoritative.
        self._lesson_observations = {}
        # A clear is authoritative for both activities. A session observation
        # already known when it arrived must not resurrect the cleared screen.
        self._lesson_cleared_observations = {}
        self._lesson_published_order = None
        self._recycling = {
            "enabled": True, "screen_duration_seconds": 20,
            "slide_speed": 15, "schedule_windows": [],
        }
        self._lesson_visibility = None
        self._lessons = {"enabled": True, "screen_duration_seconds": 20, "visibility_days": 7, "schedule_windows": []}
        self._hp_printer = {"enabled": True, "screen_duration_seconds": 20, "schedule_windows": []}
        self._energy_budgets = {
            "daily_electricity_budget_gbp": None,
            "daily_gas_budget_gbp": None,
            "weekly_electricity_budget_gbp": None,
            "weekly_gas_budget_gbp": None,
        }

    def configure_recycling(self, config):
        """Set safe board-local policy; never overwrite retained MQTT messages."""
        defaults = {
            "enabled": True, "screen_duration_seconds": 20,
            "slide_speed": 15, "schedule_windows": [],
        }
        policy = dict(defaults)
        if isinstance(config, dict):
            if isinstance(config.get("enabled"), bool):
                policy["enabled"] = config["enabled"]
            for key, minimum, maximum in (
                ("screen_duration_seconds", 2, 300),
                ("slide_speed", 1, 120),
            ):
                value = config.get(key)
                if isinstance(value, int) and not isinstance(value, bool) and minimum <= value <= maximum:
                    policy[key] = value
            if isinstance(config.get("schedule_windows"), list):
                policy["schedule_windows"] = config["schedule_windows"]
        self._recycling = policy

    def configure_lessons(self, config):
        policy = {"enabled": True, "screen_duration_seconds": 20, "visibility_days": 7, "schedule_windows": []}
        if isinstance(config, dict):
            if isinstance(config.get("enabled"), bool):
                policy["enabled"] = config["enabled"]
            for key, low, high in (("screen_duration_seconds", 2, 300), ("visibility_days", 0, 365)):
                value = config.get(key)
                if type(value) is int and low <= value <= high:
                    policy[key] = value
            if isinstance(config.get("schedule_windows"), list):
                policy["schedule_windows"] = config["schedule_windows"]
        self._lessons = policy

    def configure_hp_printer(self, config):
        policy = {"enabled": True, "screen_duration_seconds": 20, "schedule_windows": []}
        if isinstance(config, dict):
            if isinstance(config.get("enabled"), bool):
                policy["enabled"] = config["enabled"]
            value = config.get("screen_duration_seconds")
            if isinstance(value, int) and not isinstance(value, bool) and 2 <= value <= 300:
                policy["screen_duration_seconds"] = value
            if isinstance(config.get("schedule_windows"), list):
                policy["schedule_windows"] = config["schedule_windows"]
        self._hp_printer = policy

    def configure_energy_budgets(self, config):
        """Apply validated GBP thresholds without changing retained readings."""
        fields = (
            "daily_electricity_budget_gbp", "daily_gas_budget_gbp",
            "weekly_electricity_budget_gbp", "weekly_gas_budget_gbp",
        )
        budgets = {field: None for field in fields}
        if isinstance(config, dict):
            for field in fields:
                value = config.get(field)
                if (isinstance(value, (int, float)) and not isinstance(value, bool)
                        and 0 <= value <= 10000
                        and abs(value * 100 - int(value * 100 + 0.5)) < 0.000001):
                    budgets[field] = value
        self._energy_budgets = budgets

    def accept(self, topic, payload, now_epoch):
        """Accept a slot update; invalid or expired messages leave state intact."""
        if not isinstance(topic, str) or not topic.startswith(self.prefix):
            return False
        slot = topic[len(self.prefix):]
        if not slot or not slot.strip() or any(char in slot for char in ("/", "+", "#", "\x00")):
            return False
        # SL7 is exclusively an HTTPS backend feed, never an MQTT slot.
        if slot.startswith("sl7-"):
            return False
        try:
            if isinstance(payload, (bytes, bytearray)):
                payload = payload.decode("utf-8")
            message = json.loads(payload) if isinstance(payload, str) else payload
            version = message.get("schema_version") if isinstance(message, dict) else None
            if not isinstance(message, dict) or isinstance(version, bool) or not isinstance(version, int) or version != 1:
                return False
            event = message.get("event")
            if event not in ("upsert", "clear"):
                return False
            published = _epoch(message.get("published_at"))
            if slot in self._published and published < self._published[slot]:
                return False
            if slot == "homeassistant-next-lessons" and message.get("source") != "homeassistant":
                return False
            lesson_published = None
            if slot == "homeassistant-next-lessons":
                lesson_published = _lesson_timestamp_order(message.get("published_at"))
                if self._lesson_published_order is not None and lesson_published <= self._lesson_published_order:
                    return False
            screen = None
            expires = None
            if event == "upsert":
                screen_kind = message.get("screen", {}).get("kind") if isinstance(message.get("screen"), dict) else None
                if slot == "homeassistant-next-lessons" and screen_kind != "lesson_sessions":
                    return False
                persistent = "expires_at" not in message or message.get("expires_at") is None
                if persistent and screen_kind not in ("bin_collection", "hp_printer", "electricity"):
                    return False
                expires = None if persistent else _epoch(message.get("expires_at"))
                if (expires is not None and now_epoch is not None and expires <= int(now_epoch) * 1000) or not _valid_screen(message.get("screen"), slot):
                    return False
                screen = message["screen"]
                if slot == "homeassistant-next-lessons":
                    if expires != max(_lesson_deadline(item) for item in screen["sessions"]):
                        return False
                    if any(_lesson_timestamp_order(item["observed_at"]) > lesson_published for item in screen["sessions"]):
                        return False
                    for item in screen["sessions"]:
                        observed = _lesson_timestamp_order(item["observed_at"])
                        starts = _lesson_timestamp_order(item["starts_at"])
                        previous_observation = self._lesson_observations.get(item["id"])
                        cleared_observation = self._lesson_cleared_observations.get(item["id"])
                        if cleared_observation is not None and observed <= cleared_observation:
                            return False
                        if previous_observation is not None and (
                            observed < previous_observation[0] or
                            (observed == previous_observation[0] and starts != previous_observation[1])
                        ):
                            return False
            previous = self._slots.get(slot)
            if event == "upsert" and previous is not None and previous[1] == screen:
                self._slots[slot] = (expires, screen)
                self._published[slot] = published
                if lesson_published is not None:
                    self._lesson_published_order = lesson_published
                return False
            if slot != "homeassistant-next-lessons" and published == self._published.get(slot) and (
                previous is None and screen is None
                or previous is not None and previous == (expires, screen)
            ):
                return False
            self._published[slot] = published
            if lesson_published is not None:
                self._lesson_published_order = lesson_published
            if event == "clear":
                self._slots.pop(slot, None)
                if slot == "homeassistant-next-lessons":
                    for activity, observation in self._lesson_observations.items():
                        self._lesson_cleared_observations[activity] = observation[0]
            else:
                self._slots[slot] = (expires, screen)
                if slot == "homeassistant-next-lessons":
                    for item in screen["sessions"]:
                        self._lesson_observations[item["id"]] = (
                            _lesson_timestamp_order(item["observed_at"]), _lesson_timestamp_order(item["starts_at"])
                        )
            return True
        except (ValueError, TypeError, UnicodeError, OverflowError):
            return False

    def lesson_visibility_changed(self, now_epoch, london_today):
        """Detect per-session start, freshness and visibility-window boundaries."""
        entry = self._slots.get("homeassistant-next-lessons")
        visible = ()
        if entry and now_epoch is not None and london_today and self._lessons["enabled"]:
            now_ms = int(now_epoch * 1000)
            visible = tuple(item["id"] for item in entry[1]["sessions"]
                            if now_ms < _lesson_deadline(item)
                            and _epoch(item["starts_at"]) <= now_ms + self._lessons["visibility_days"] * 86400000)
        changed = visible != self._lesson_visibility
        self._lesson_visibility = visible
        return changed

    def expire(self, now_epoch, expire_lessons=True):
        removed = []
        for slot, (expires, _) in tuple(self._slots.items()):
            if slot == "homeassistant-next-lessons" and not expire_lessons:
                continue
            if expires is not None and int(now_epoch) * 1000 >= expires:
                del self._slots[slot]
                removed.append(slot)
        return removed

    def screens(self, now_epoch, expire_lessons=True):
        """Expose retained validated MQTT snapshots, without presentation edits."""
        if now_epoch is not None:
            self.expire(now_epoch, expire_lessons)
        return [self._slots[slot][1] for slot in sorted(self._slots)]

    def effective_screens(self, now_epoch, london_today):
        """Apply presentation policy without altering MQTT state or expiry."""
        policy = self._recycling
        result = []
        for screen in self.screens(now_epoch, bool(london_today)):
            if screen.get("kind") == "lesson_sessions":
                if not self._lessons["enabled"] or now_epoch is None or not london_today:
                    continue
                now_ms = int(now_epoch * 1000)
                sessions = [item for item in screen["sessions"]
                            if now_ms < _lesson_deadline(item)
                            and _epoch(item["starts_at"]) <= now_ms + self._lessons["visibility_days"] * 86400000]
                if not sessions:
                    continue
                effective = dict(screen)
                effective["sessions"] = sessions
                effective["duration_seconds"] = self._lessons["screen_duration_seconds"]
                effective["schedule_windows"] = self._lessons["schedule_windows"]
                result.append(effective)
                continue
            if screen.get("kind") == "hp_printer":
                if not self._hp_printer["enabled"]:
                    continue
                screen = dict(screen)
                # Retained snapshots can outlive HA connectivity. Recalculate
                # only the presentation countdown from the cached renewal date
                # and synchronized London date; page balances remain untouched.
                screen["days_to_cycle"] = _days_until_date(
                    screen.get("renewal_date"), london_today
                )
                screen["duration_seconds"] = self._hp_printer["screen_duration_seconds"]
                screen["schedule_windows"] = self._hp_printer["schedule_windows"]
                result.append(screen)
                continue
            if screen.get("kind") != "bin_collection":
                if screen.get("kind") == "electricity":
                    screen = dict(screen)
                    if any(value is not None for value in self._energy_budgets.values()):
                        screen["_energy_budgets"] = dict(self._energy_budgets)
                result.append(screen)
                continue
            if not policy["enabled"]:
                continue
            if not isinstance(london_today, str) or len(london_today) != 10:
                continue
            if screen.get("collection_date", "") < london_today:
                continue
            effective = dict(screen)
            effective["duration_seconds"] = policy["screen_duration_seconds"]
            effective["slide_speed"] = policy["slide_speed"]
            effective["schedule_windows"] = policy["schedule_windows"]
            result.append(effective)
        return result
