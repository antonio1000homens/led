"""Validation and prompt snapshots for football MQTT providers."""

import json
import re
import time

from mqtt_screens import _epoch


FOOTBALL_TEAMS = ("sporting_cp", "millwall")
FOOTBALL_STATUSES = ("PRE", "IN", "POST", "BYE", "NOT_FOUND", "UNKNOWN", "UNAVAILABLE")
FOOTBALL_TEAM_NAMES = {
    "sporting_cp": "Sporting CP", "millwall": "Millwall FC",
    "england": "England", "portugal": "Portugal",
}
FOOTBALL_TEAM_COLOUR_NAMES = {
    "sporting_cp": "Sporting CP", "millwall": "Millwall FC",
    "england": "England", "portugal": "Portugal",
}
# Full-intensity RGB primaries survive the MatrixPortal's one-bit-per-channel
# output. Only the tracked team's name receives this color; the rest is white.
FOOTBALL_TEAM_COLORS = {
    "sporting_cp": (0, 255, 0),
    "england": (255, 255, 255),
    "millwall": (0, 0, 255),
    "portugal": (255, 0, 0),
}
FOOTBALL_FIXTURE_TEXT_COLOR = (255, 255, 0)
FOOTBALL_TEAM_NAME_MAX_LENGTH = 16
LIVE_STALE_SECONDS = 600
GOALAPI_LIVE_STALE_SECONDS = 10 * 60
GOAL_FLASH_SECONDS = 8
SCREEN_DURATION_SECONDS = 20
FOOTBALL_DEFAULT_ANIMATION_SPEED = 80
FOOTBALL_PRE_CLEAR_SECONDS = 0.5
FOOTBALL_MIN_ANIMATION_SPEED = 20
FOOTBALL_MAX_ANIMATION_SPEED = 160
FOOTBALL_START_X = 256
FOOTBALL_END_X = 2
FOOTBALL_BALL_WIDTH = 16
FOOTBALL_TEXT_X = FOOTBALL_END_X + FOOTBALL_BALL_WIDTH + 4
FOOTBALL_LIVE_RIGHT_X = 184
FOOTBALL_LIVE_TEXT_MAX_CHARS = (FOOTBALL_LIVE_RIGHT_X - FOOTBALL_TEXT_X) // 6
FOOTBALL_VS_COLUMN = 10


def football_team_name_span(screen, line):
    """Return the tracked team-name span in a row, or None if absent."""
    team_key = screen.get("team_key")
    name = FOOTBALL_TEAM_COLOUR_NAMES.get(
        team_key, screen.get("team_name") or FOOTBALL_TEAM_NAMES.get(team_key, "")
    )
    if not isinstance(name, str) or not name.strip():
        return None
    row = str(line)
    row_upper = row.upper()
    name = name.strip().upper()
    candidates = (name, name.split(" ", 1)[0]) if " " in name else (name,)
    for candidate in candidates:
        start = row_upper.find(candidate)
        if start >= 0:
            return start, candidate, FOOTBALL_TEAM_COLORS.get(team_key)
    return None


def kickoff_countdown(kickoff, now_epoch):
    if not kickoff:
        return "FIXTURE TIME TBC"
    if now_epoch is None:
        return "CLOCK SYNCING"
    try:
        remaining = (_epoch(kickoff) // 1000) - int(now_epoch)
    except (TypeError, ValueError):
        return "FIXTURE TIME TBC"
    if remaining < 0:
        return "AWAITING LIVE UPDATE"
    if remaining < 60:
        return "KICKOFF IN {}S".format(remaining)
    minutes = (remaining + 59) // 60
    if minutes < 60:
        return "KICKOFF IN {}M".format(minutes)
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return "KICKOFF IN {}H {:02d}M".format(hours, minutes)
    days, hours = divmod(hours, 24)
    return "KICKOFF IN {}D {}H".format(days, hours)


def _days_since_epoch(year, month, day):
    prior = year - 1
    ordinal = prior * 365 + prior // 4 - prior // 100 + prior // 400
    month_days = (31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                  31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    ordinal += sum(month_days[:month - 1]) + day - 1
    epoch_prior = 1969
    epoch_ordinal = epoch_prior * 365 + epoch_prior // 4 - epoch_prior // 100 + epoch_prior // 400
    return ordinal - epoch_ordinal


def _civil_from_days(days):
    """Convert days since 1970-01-01 to Gregorian year/month/day."""
    shifted = days + 719468
    era = (shifted if shifted >= 0 else shifted - 146096) // 146097
    day_of_era = shifted - era * 146097
    year_of_era = (day_of_era - day_of_era // 1460 + day_of_era // 36524
                   - day_of_era // 146096) // 365
    year = year_of_era + era * 400
    day_of_year = day_of_era - (365 * year_of_era + year_of_era // 4 - year_of_era // 100)
    month_part = (5 * day_of_year + 2) // 153
    day = day_of_year - (153 * month_part + 2) // 5 + 1
    month = month_part + (3 if month_part < 10 else -9)
    year += 1 if month <= 2 else 0
    return year, month, day


def _last_sunday(year, month):
    month_days = (31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
                  31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    last_day = month_days[month - 1]
    weekday = (_days_since_epoch(year, month, last_day) + 3) % 7
    return last_day - ((weekday + 1) % 7)


def kickoff_local_label(kickoff):
    """Format a timezone-aware kickoff in Europe/London without zoneinfo."""
    try:
        epoch_seconds = _epoch(kickoff) // 1000
        utc_days = epoch_seconds // 86400
        utc_year, _, _ = _civil_from_days(utc_days)
        dst_start = _days_since_epoch(utc_year, 3, _last_sunday(utc_year, 3)) * 86400 + 3600
        dst_end = _days_since_epoch(utc_year, 10, _last_sunday(utc_year, 10)) * 86400 + 3600
        is_bst = dst_start <= epoch_seconds < dst_end
        local_seconds = epoch_seconds + (3600 if is_bst else 0)
        local_days, seconds_today = divmod(local_seconds, 86400)
        year, month, day = _civil_from_days(local_days)
        hour, seconds_today = divmod(seconds_today, 3600)
        minute = seconds_today // 60
        weekday = (local_days + 3) % 7
        weekdays = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
        months = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
                  "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
        return "{} {:02d} {} {:02d}:{:02d}".format(
            weekdays[weekday], day, months[month - 1], hour, minute
        )
    except (TypeError, ValueError, IndexError, OverflowError):
        return "TIME TBC"


def football_slide_seconds(animation_speed=None):
    """Return slide duration from the configured pixel-per-second speed."""
    try:
        speed = int(animation_speed)
    except (TypeError, ValueError, OverflowError):
        speed = FOOTBALL_DEFAULT_ANIMATION_SPEED
    if not FOOTBALL_MIN_ANIMATION_SPEED <= speed <= FOOTBALL_MAX_ANIMATION_SPEED:
        speed = FOOTBALL_DEFAULT_ANIMATION_SPEED
    return FOOTBALL_START_X / float(speed)


def football_presentation_position(phase, animate=True, animation_speed=None):
    """Return the ball x coordinate and whether match text can be shown."""
    if not animate:
        return FOOTBALL_END_X, True
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    travel = FOOTBALL_START_X - FOOTBALL_END_X
    duration = football_slide_seconds(animation_speed)
    x = max(FOOTBALL_END_X, FOOTBALL_START_X - int(travel * elapsed / duration))
    return x, x == FOOTBALL_END_X


def football_entry_phase(phase, status):
    """Leave a short clear gap before a PRE card starts sliding in."""
    if status != "PRE":
        return phase
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    return max(0.0, elapsed - FOOTBALL_PRE_CLEAR_SECONDS)



def football_due_in(kickoff, now_epoch):
    """Compact absolute-time PRE countdown for the right side of the board.

    Show whole days at or above 24 hours; below that, show the clock
    countdown without days. Seconds appear only above 60 seconds.
    """
    if not kickoff or now_epoch is None:
        return "TBC"
    try:
        remaining = max(0, (_epoch(kickoff) // 1000) - int(now_epoch))
    except (ValueError, TypeError):
        return "TBC"
    if remaining == 0:
        return "DUE NOW"
    if remaining <= 60:
        return "UNDER 1 MIN"
    if remaining >= 86400:
        days = remaining // 86400
        return "{} {}".format(days, "DAY" if days == 1 else "DAYS")
    if remaining > 3600:
        hours, rest = divmod(remaining, 3600)
        minutes, seconds = divmod(rest, 60)
        return "{:02d}H {:02d}M {:02d}S".format(hours, minutes, seconds)
    minutes, seconds = divmod(remaining, 60)
    return "{:02d}M {:02d}S".format(minutes, seconds)


def football_countdown_x(value, width=256, cell_width=6):
    """Right-align countdown glyphs without a fixed x minimum.

    Character cell width matches the display's 5x7 label font with its
    one-pixel spacing. A large day count may reach further left, but must
    never be clipped at the right edge.
    """
    return max(0, int(width) - len(str(value)) * int(cell_width))


def football_slide_offset(phase, animation_speed=None):
    """Translate whole 256x32 match scene from the right to x=0."""
    x, settled = football_presentation_position(
        phase, animate=True, animation_speed=animation_speed,
    )
    return x - FOOTBALL_END_X, settled


def football_roll_frame(phase, animation_speed=None):
    """Eight orientations, two full turns during the slide; frozen on arrival."""
    _, settled = football_slide_offset(phase, animation_speed)
    if settled:
        return 0
    try:
        elapsed = max(0.0, float(phase or 0))
    except (ValueError, TypeError):
        elapsed = 0.0
    return int(elapsed * 16 / football_slide_seconds(animation_speed)) % 8


def _normalize_fixture_separator(fixture):
    """Align VS at one character column and preserve a clear right-side gap."""
    fixture = fixture.upper()
    separator = re.search(r"\s*VS\s*", fixture)
    if separator is None:
        return fixture
    left = fixture[:separator.start()].strip()
    right = fixture[separator.end():].strip()
    padding = max(1, FOOTBALL_VS_COLUMN - len(left))
    return "{}{}VS {}".format(left, " " * padding, right)


def football_screen_lines(screen, now_epoch):
    """Return status-specific text rows for the 256x32 display."""
    team = str(screen.get("team_name") or screen.get("team_key") or "FOOTBALL").upper()
    opponent = str(screen.get("opponent_long_name") or screen.get("opponent") or "").upper()
    fixture = screen.get("display_fixture")
    if not isinstance(fixture, str) or not fixture.strip():
        fixture = "{} VS {}".format(team, opponent) if opponent else team
    fixture = _normalize_fixture_separator(fixture)
    status = screen.get("status")
    competition = str(screen.get("competition") or "")
    if status == "PRE":
        team_side = str(screen.get("team_homeaway") or screen.get("homeaway") or "home").lower()
        if not isinstance(screen.get("display_fixture"), str) or not screen.get("display_fixture", "").strip():
            if opponent:
                fixture = ("{} VS {}".format(opponent, team) if team_side in ("away", "a")
                           else "{} VS {}".format(team, opponent))
            else:
                fixture = team
        return _normalize_fixture_separator(fixture), kickoff_local_label(screen.get("kickoff"))
    elif status in ("IN", "POST"):
        home = str(screen.get("home_team") or "HOME").upper()
        away = str(screen.get("away_team") or "AWAY").upper()
        home_score, away_score = screen.get("home_score"), screen.get("away_score")
        if home_score is None or away_score is None:
            detail = "SCORE UNAVAILABLE"
        else:
            detail = "{} {} - {} {}".format(home, home_score, away_score, away)
    elif status == "BYE":
        detail = "NO FIXTURE"
    elif status == "NOT_FOUND":
        detail = "NO FIXTURE FOUND"
    elif status == "UNKNOWN":
        detail = "STATUS UNKNOWN"
    else:
        detail = "SCORE UNAVAILABLE"
    if status == "IN":
        live_clock = screen.get("clock")
        footer = "LIVE {}".format(live_clock) if live_clock else "LIVE"
    elif status == "POST":
        footer = "FULL TIME"
    elif status == "UNAVAILABLE" and screen.get("stale"):
        footer = "LIVE DATA STALE"
    else:
        footer = competition
    return team, fixture, detail, footer


def _short_text(value, maximum=100):
    return isinstance(value, str) and 0 < len(value.strip()) <= maximum


def _valid_team_key(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 48:
        return False
    for char in value:
        if not ("a" <= char <= "z" or "0" <= char <= "9" or char in "_-"):
            return False
    return True


def _score(value):
    return (value is None or
            (type(value) is int and 0 <= value <= 99))


def _has_fixture_data(screen):
    fixture = screen.get("display_fixture")
    if isinstance(fixture, str) and fixture.strip():
        return True
    return bool(
        isinstance(screen.get("team_name"), str) and screen["team_name"].strip()
        and isinstance(screen.get("opponent_long_name") or screen.get("opponent"), str)
        and (screen.get("opponent_long_name") or screen.get("opponent")).strip()
    )


def _live_stale(snapshot, now_ms):
    if now_ms is None:
        return True
    # Goal API webhooks carry the event's creation time as well as the time
    # this bridge published the snapshot. An old event can be delivered late;
    # freshness must describe the bridge delivery, while score/clock ordering
    # continues to use the source event timestamp.
    if snapshot.get("source") == "nrwindsor" and snapshot.get("provider") == "goalapi":
        source_updated = snapshot.get("_published_epoch")
    else:
        source_updated = snapshot.get("_source_epoch")
    if source_updated is None:
        return True
    stale_after = LIVE_STALE_SECONDS
    if snapshot.get("source") == "nrwindsor" and snapshot.get("provider") == "goalapi":
        stale_after = GOALAPI_LIVE_STALE_SECONDS
    return now_ms - source_updated > stale_after * 1000


def _clock_phase(value):
    """Coarse phase key used to recognize meaningful clock transitions."""
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    words = text.replace("-", " ").replace("'", " ").replace(".", " ").split()
    if "ft" in words or "ended" in words or ("full" in words and "time" in words):
        return "FT"
    if "ht" in words or "break" in words or ("half" in words and "time" in words):
        return "HT"
    if "et" in words or ("extra" in words and "time" in words):
        return "ET"
    if "penalties" in words or "penalty" in words or "pens" in words:
        return "PEN"
    if "2h" in words or ("second" in words and "half" in words):
        return "2H"
    if "1h" in words or ("first" in words and "half" in words):
        return "1H"
    return "live"


def _name_key(value):
    if not isinstance(value, str):
        return ""
    words = []
    word = ""
    for char in value.lower():
        if "a" <= char <= "z" or "0" <= char <= "9":
            word += char
        elif word:
            words.append(word)
            word = ""
    if word:
        words.append(word)
    while words and words[-1] in ("fc", "cf", "afc", "football", "club"):
        words.pop()
    return " ".join(words)


def _names_match(left, right):
    left, right = _name_key(left), _name_key(right)
    if not left or not right:
        return False
    if left == right:
        return True
    synonym_groups = (
        ("sporting cp", "sporting clube de portugal", "sporting lisbon", "scp"),
        ("benfica", "sl benfica", "benfica lisbon", "ben"),
        ("millwall", "millwall fc"),
    )
    for group in synonym_groups:
        if left in group and right in group:
            return True
    # Accept common short/full provider aliases while avoiding one-letter and
    # very short collisions (for example, "United" alone is not an identity).
    shorter, longer = sorted((left, right), key=len)
    if " " not in shorter:
        return len(shorter) >= 8 and longer.startswith(shorter + " ")
    return shorter in longer.split()


def _goalapi_team_key(payload, topic_team_key):
    home = payload.get("home_team") or payload.get("team_name")
    away = payload.get("away_team") or payload.get("opponent_long_name") or payload.get("opponent")
    matches = []
    aliases = {
        "sporting_cp": ("Sporting CP", "Sporting Clube de Portugal", "Sporting Lisbon"),
        "millwall": ("Millwall",),
    }
    for key, names in aliases.items():
        if any((home and _names_match(home, name)) or
               (away and _names_match(away, name)) for name in names):
            matches.append(key)
    return matches[0] if len(matches) == 1 else topic_team_key


def _fixture_matches(previous, incoming):
    """Compare fixture evidence without treating provider IDs or aliases as truth alone."""
    old_kickoff, new_kickoff = previous.get("_kickoff_epoch"), incoming.get("_kickoff_epoch")
    old_home = previous.get("home_team") or previous.get("team_name")
    old_away = previous.get("away_team") or previous.get("opponent_long_name") or previous.get("opponent")
    new_home = incoming.get("home_team") or incoming.get("team_name")
    new_away = incoming.get("away_team") or incoming.get("opponent_long_name") or incoming.get("opponent")
    if old_home and new_home and not _names_match(old_home, new_home):
        return False
    if old_away and new_away and not _names_match(old_away, new_away):
        return False
    if old_kickoff is not None and new_kickoff is not None:
        # For one tracked club, matching kickoff is strong evidence that
        # independent providers are describing the same match.
        return abs(old_kickoff - new_kickoff) <= 6 * 60 * 60 * 1000
    old_id, new_id = previous.get("match_id"), incoming.get("match_id")
    if old_id and new_id and old_id == new_id:
        return True
    old_date = previous.get("_source_epoch") or previous.get("_published_epoch")
    new_date = incoming.get("_source_epoch") or incoming.get("_published_epoch")
    if old_date is not None and new_date is not None:
        # Provider IDs differ across feeds. Close timestamps and compatible
        # participants are enough to bridge the same live fixture; a later
        # match is distinguished by its date, not by a spelling variation.
        return abs(old_date - new_date) <= 36 * 60 * 60 * 1000
    # Missing evidence is inconclusive. Keep the team-key session stable and
    # let the score/event ordering rules below prevent an unsafe rollback.
    return True


def _score_timestamp(item):
    """Best available event time for ordering score semantics, never receipt time."""
    return item.get("_event_epoch") or item.get("_source_epoch")


def _normalize(topic, payload, prefix="led/football/"):
    if isinstance(payload, (bytes, bytearray)):
        try:
            payload = payload.decode("utf-8")
        except UnicodeError:
            return None
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except (ValueError, UnicodeError):
            return None
    if not isinstance(payload, dict) or type(payload.get("schema_version")) is not int:
        return None
    if payload.get("schema_version") != 1:
        return None
    source = payload.get("source")
    provider = payload.get("provider")
    homeassistant_teamtracker = source == "homeassistant" and provider == "teamtracker"
    nrwindsor_goalapi = source == "nrwindsor" and provider == "goalapi"
    if not (homeassistant_teamtracker or nrwindsor_goalapi):
        return None
    if not isinstance(topic, str) or not topic.startswith(prefix):
        return None
    topic_team_key = topic[len(prefix):]
    if not _valid_team_key(topic_team_key) or payload.get("team_key") != topic_team_key:
        return None
    if homeassistant_teamtracker and topic_team_key not in FOOTBALL_TEAMS:
        return None
    status = payload.get("status")
    if status not in FOOTBALL_STATUSES:
        return None
    try:
        published = _epoch(payload.get("published_at"))
        source_updated = payload.get("source_updated_at")
        if source_updated is not None:
            _epoch(source_updated)
        kickoff = payload.get("kickoff")
        if kickoff is not None:
            _epoch(kickoff)
        post_expires_at = payload.get("post_expires_at")
        if post_expires_at is not None:
            _epoch(post_expires_at)
    except (TypeError, ValueError):
        return None
    match_id = payload.get("match_id")
    if match_id is not None and not _short_text(match_id, 128):
        return None
    event_id = payload.get("event_id") or payload.get("id")
    if event_id is not None and not _short_text(event_id, 128):
        return None
    for name in ("event", "event_type", "source_event_at", "createdAt"):
        value = payload.get(name)
        if value is not None and (not isinstance(value, str) or len(value) > 128):
            return None
    for name in ("team_name", "opponent", "opponent_long_name", "display_fixture",
                 "home_team", "away_team", "homeaway", "team_homeaway",
                 "competition", "clock"):
        value = payload.get(name)
        if value is not None and (not isinstance(value, str) or len(value) > 120):
            return None
    for name in ("home_score", "away_score", "team_score", "opponent_score"):
        if not _score(payload.get(name)):
            return None
    result = dict(payload)
    team_key = (_goalapi_team_key(payload, topic_team_key)
                if nrwindsor_goalapi else topic_team_key)
    result["team_key"] = team_key
    result["_topic_team_key"] = topic_team_key
    result["_provider_match_id"] = match_id
    event_time = payload.get("source_event_at") or payload.get("createdAt")
    try:
        result["_event_epoch"] = _epoch(event_time) if event_time is not None else None
    except (TypeError, ValueError):
        return None
    result["_published_epoch"] = published
    result["_source_epoch"] = _epoch(source_updated) if source_updated is not None else None
    result["_kickoff_epoch"] = _epoch(kickoff) if kickoff is not None else None
    return result


def football_post_expired(screen, now_epoch):
    """Return whether a POST event has passed its optional local expiry."""
    expiry = screen.get("post_expires_at")
    if screen.get("status") != "POST" or expiry is None or now_epoch is None:
        return False
    try:
        return int(now_epoch * 1000) >= _epoch(expiry)
    except (TypeError, ValueError):
        return True


class FootballScreenState:
    """Keep each topic's latest valid snapshot without affecting MQTT cycle screens."""

    def __init__(self, topic_filter="led/football/+", enabled=True):
        if (not isinstance(topic_filter, str) or not topic_filter.endswith("/+")
                or "+" in topic_filter[:-1] or "#" in topic_filter):
            raise ValueError("MQTT_FOOTBALL_TOPIC must be a single-level wildcard")
        self.prefix = topic_filter[:-1]
        self.enabled = bool(enabled)
        self._teams = {}
        self._dynamic_flags = {}
        # Small, per-team ledgers survive provider hand-offs while a fixture is
        # active. They are intentionally in-memory only on this device.
        self._accepted_scores = {}
        self._accepted_clocks = {}
        self._goal_transitions = {}
        self._provider_epochs = {}
        self._provider_event_epochs = {}
        self._recent_event_ids = {}
        self._revoked_scores = {}
        self._terminals = {}
        self._provider_match_ids = {}

    @staticmethod
    def _log_decision(item, reason, raw_score, accepted):
        score = (item.get("home_score"), item.get("away_score"))
        print("FOOTBALL {} provider={}/{} event={} id={} source={} publish={} "
              "receive={} raw={} accepted={} clock={} status={} reason={} animation={}".format(
                  "ACCEPT" if accepted else "REJECT", item.get("source"),
                  item.get("provider"), item.get("event") or item.get("event_type") or "snapshot",
                  item.get("event_id") or item.get("id") or "-",
                  item.get("source_updated_at") or "-", item.get("published_at") or "-",
                  item.get("_received_epoch") or "-", raw_score, score,
                  item.get("clock") or "-", item.get("status"), reason,
                  item.get("_goal_id") or "-"))

    def _prune_goalapi(self, now_ms):
        if now_ms is None:
            return
        for team_key, snapshot in tuple(self._teams.items()):
            if snapshot.get("source") != "nrwindsor" or snapshot.get("provider") != "goalapi":
                continue
            updated = snapshot.get("_published_epoch")
            if updated is not None and now_ms - updated > GOALAPI_LIVE_STALE_SECONDS * 1000:
                del self._teams[team_key]
                self._dynamic_flags.pop(team_key, None)

    def accept(self, topic, payload):
        if not self.enabled or not isinstance(topic, str) or not topic.startswith(self.prefix):
            return False
        item = _normalize(topic, payload, self.prefix)
        if item is None:
            return False
        self._prune_goalapi(item["_published_epoch"])
        team_key = item["team_key"]
        item["_received_epoch"] = time.time()
        raw_score = (item.get("home_score"), item.get("away_score"))
        item["_goal_id"] = None
        previous = self._teams.get(team_key)
        provider_key = (item.get("source"), item.get("provider"))
        provider_epochs = self._provider_epochs.setdefault(team_key, {})
        if item["_published_epoch"] <= provider_epochs.get(provider_key, -1):
            self._log_decision(item, "provider_publish_time_not_newer", raw_score, False)
            return False
        event_id = item.get("event_id") or item.get("id")
        event_kind = str(item.get("event") or item.get("event_type") or "").lower()
        event_epochs = self._provider_event_epochs.setdefault(team_key, {})
        prior_event_epoch = event_epochs.get(provider_key)
        recent_ids = self._recent_event_ids.setdefault(team_key, [])
        if event_id is not None and event_id in recent_ids:
            self._log_decision(item, "duplicate_event_id", raw_score, False)
            return False
        same_fixture_as_previous = previous is not None and _fixture_matches(previous, item)
        terminal = self._terminals.get(team_key)
        same_terminal_fixture = terminal is not None and _fixture_matches(terminal, item)
        if previous is not None and not same_fixture_as_previous:
            old_kickoff = previous.get("_kickoff_epoch")
            new_kickoff = item.get("_kickoff_epoch")
            if (old_kickoff is not None and new_kickoff is not None and
                    new_kickoff <= old_kickoff):
                self._log_decision(item, "fixture_not_newer_than_current", raw_score, False)
                return False
        if item.get("status") == "IN" and same_terminal_fixture:
            # A late tracker poll cannot resurrect a fixture after a verified
            # final. A later fixture must carry distinct kickoff evidence.
            self._log_decision(item, "late_live_after_final", raw_score, False)
            return False
        if terminal is not None and not same_terminal_fixture:
            old_kickoff = terminal.get("_kickoff_epoch")
            new_kickoff = item.get("_kickoff_epoch")
            if (old_kickoff is not None and new_kickoff is not None and
                    new_kickoff <= old_kickoff):
                self._log_decision(item, "fixture_older_than_terminal", raw_score, False)
                return False
        if item.get("status") == "POST":
            if (item.get("provider") == "goalapi" and
                    (event_kind != "match.finished" or item.get("_event_epoch") is None)):
                self._log_decision(item, "unverified_goalapi_final", raw_score, False)
                return False
            accepted = self._accepted_scores.get(team_key)
            final_score = (item.get("home_score"), item.get("away_score"))
            if (same_fixture_as_previous and accepted is not None and
                    all(value is not None for value in final_score) and
                    all(value is not None for value in accepted["score"]) and
                    final_score != accepted["score"] and item.get("provider") == "teamtracker"):
                final_time = _score_timestamp(item)
                if (final_time is None or accepted.get("time") is None or
                        final_time <= accepted["time"] or
                        final_score[0] < accepted["score"][0] or
                        final_score[1] < accepted["score"][1]):
                    self._log_decision(item, "conflicting_unverified_final", raw_score, False)
                    return False
            if terminal is not None and same_terminal_fixture:
                terminal_score = (terminal.get("home_score"), terminal.get("away_score"))
                final_score = (item.get("home_score"), item.get("away_score"))
                final_correction = (any(token in event_kind for token in ("correct", "amend")) or
                                    event_kind == "score.changed")
                old_event_time = terminal.get("_event_epoch")
                new_event_time = item.get("_event_epoch")
                if final_score != terminal_score and not (
                        final_correction and new_event_time is not None and
                        old_event_time is not None and new_event_time > old_event_time):
                    self._log_decision(item, "conflicting_unordered_final", raw_score, False)
                    return False
                if (new_event_time is not None and old_event_time is not None and
                        new_event_time < old_event_time):
                    self._log_decision(item, "stale_final_event_time", raw_score, False)
                    return False
            # POST is a one-shot display event. Keep no per-team copy after
            # handing it to the presentation queue.
            self._teams.pop(team_key, None)
            self._dynamic_flags.pop(team_key, None)
            if same_fixture_as_previous:
                self._accepted_scores[team_key] = {
                    "score": (item.get("home_score"), item.get("away_score")),
                    "match_id": item.get("match_id"),
                    "time": _score_timestamp(item),
                }
            self._terminals[team_key] = item
            provider_epochs[provider_key] = item["_published_epoch"]
            self._provider_match_ids.setdefault(team_key, {})[provider_key] = item.get("_provider_match_id")
            if item.get("_event_epoch") is not None:
                event_epochs[provider_key] = max(
                    item["_event_epoch"], prior_event_epoch or item["_event_epoch"])
            if event_id is not None:
                recent_ids.append(event_id)
                if len(recent_ids) > 16:
                    del recent_ids[0]
            self._log_decision(item, "verified_terminal", raw_score, True)
            return True
        item["_goal_until"] = None
        item["_goal_side"] = None
        old_score = self._accepted_scores.get(team_key)
        current_score = (item.get("home_score"), item.get("away_score"))
        correction = event_kind
        explicit_correction = ("correct" in correction or "cancel" in correction or
                               correction == "score.changed")
        same_fixture = (old_score is not None and same_fixture_as_previous)
        if previous is not None and not same_fixture:
            self._goal_transitions[team_key] = []
            self._revoked_scores[team_key] = []
            self._accepted_clocks.pop(team_key, None)
            old_score = None
        revoked_scores = self._revoked_scores.setdefault(team_key, [])
        correction_time = _score_timestamp(item)
        correction_ordered = (explicit_correction and old_score is not None and
                              correction_time is not None and old_score.get("time") is not None and
                              correction_time > old_score["time"] and event_id is not None)
        if (same_fixture and not explicit_correction and
                all(value is not None for value in current_score) and
                all(value is not None for value in old_score["score"]) and
                (current_score[0] < old_score["score"][0] or
                 current_score[1] < old_score["score"][1])):
            # A poll catching up behind an event feed must not revoke an
            # already accepted goal. Keep fresh non-score fields from the poll.
            item["home_score"], item["away_score"] = old_score["score"]
            current_score = old_score["score"]
        elif same_fixture and explicit_correction and not correction_ordered:
            item["home_score"], item["away_score"] = old_score["score"]
            current_score = old_score["score"]
        elif same_fixture and correction_ordered:
            if all(value is not None for value in old_score["score"]):
                revoked_scores.append(old_score["score"])
                if len(revoked_scores) > 4:
                    del revoked_scores[0]
            # Allow a later genuine re-score to animate after an explicit
            # correction revoked the old transition.
            transitions = self._goal_transitions.get(team_key, [])
            for revoked in tuple(transitions):
                if revoked != current_score:
                    transitions.remove(revoked)

        is_goal_event = any(word in event_kind for word in ("goal.scored", "goal_scored", "score.increased"))
        if current_score in revoked_scores:
            # A tracker poll can replay a revoked score after refreshing its
            # own timestamp. Only a new, ordered Goal API goal event can
            # confirm that the same score has genuinely happened again.
            if (item.get("provider") == "goalapi" and is_goal_event and
                    correction_time is not None and old_score is not None and
                    old_score.get("time") is not None and correction_time > old_score["time"] and
                    event_id is not None):
                revoked_scores.remove(current_score)
            elif old_score is not None:
                item["home_score"], item["away_score"] = old_score["score"]
                current_score = old_score["score"]

        clock = self._accepted_clocks.get(team_key)
        clock_is_older = False
        if item.get("clock") is not None and clock is not None and same_fixture:
            incoming_time = _score_timestamp(item)
            accepted_time = clock.get("time")
            # Clock text is a display value, not an ordering key. Compare its
            # source timestamps so a delayed webhook cannot move the display
            # backwards. A phase transition remains authoritative.
            ambiguous_time = incoming_time is None or accepted_time is None
            older_time = (incoming_time is not None and accepted_time is not None and
                          incoming_time <= accepted_time and item.get("clock") != clock["clock"])
            same_provider_clock = (item.get("source"), item.get("provider")) == clock.get("provider")
            if older_time or (ambiguous_time and not same_provider_clock):
                item["clock"] = clock["clock"]
                clock_is_older = True
        if item.get("clock") is not None and not clock_is_older:
            self._accepted_clocks[team_key] = {
                "clock": item["clock"],
                "time": _score_timestamp(item),
                "phase": _clock_phase(item["clock"]),
                "provider": (item.get("source"), item.get("provider")),
            }

        transition = current_score
        seen = self._goal_transitions.setdefault(team_key, [])
        if (transition in seen and previous is not None and same_fixture_as_previous and
                previous.get("_goal_until") is not None):
            item["_goal_until"] = previous["_goal_until"]
            item["_goal_side"] = previous.get("_goal_side")
            item["_goal_id"] = previous.get("_goal_id")
        is_goal_event = any(word in event_kind for word in ("goal.scored", "goal_scored", "score.increased"))
        goal_event_is_ordered = (
            item.get("provider") == "goalapi" and is_goal_event and event_id is not None and
            item.get("_event_epoch") is not None and
            (prior_event_epoch is None or item["_event_epoch"] > prior_event_epoch)
        )
        if previous is not None and (
            previous.get("status") == "IN"
            and item.get("status") == "IN"
            and same_fixture_as_previous
            and previous.get("home_score") is not None
            and previous.get("away_score") is not None
            and item.get("home_score") is not None
            and item.get("away_score") is not None
            and (goal_event_is_ordered or (
                _score_timestamp(item) is not None
                and _score_timestamp(previous) is not None
                and _score_timestamp(item) > _score_timestamp(previous)
            ))
        ):
            baseline = old_score["score"] if same_fixture else (
                previous["home_score"], previous["away_score"])
            home_delta = item["home_score"] - baseline[0]
            away_delta = item["away_score"] - baseline[1]
            if home_delta == 1 and away_delta == 0:
                if transition not in seen:
                    item["_goal_until"] = item["_published_epoch"] + GOAL_FLASH_SECONDS * 1000
                    item["_goal_side"] = "home"
            elif away_delta == 1 and home_delta == 0:
                if transition not in seen:
                    item["_goal_until"] = item["_published_epoch"] + GOAL_FLASH_SECONDS * 1000
                    item["_goal_side"] = "away"
            if item.get("_goal_until") is not None:
                item["_goal_id"] = "{}:{}:{}-{}".format(
                    team_key, item.get("_kickoff_epoch") or item.get("match_id") or "session",
                    current_score[0], current_score[1])
                item["_goal_id"] += ":{}".format(
                    event_id or item.get("_event_epoch") or item["_published_epoch"])
        if all(value is not None for value in current_score):
            if old_score is None or current_score != old_score["score"]:
                self._accepted_scores[team_key] = {
                    "score": current_score,
                    "match_id": item.get("match_id"),
                    "time": _score_timestamp(item),
                    "provider": provider_key,
                    "event_id": event_id,
                }
            if transition not in seen and item.get("_goal_side"):
                seen.append(transition)
                if len(seen) > 8:
                    del seen[0]
        self._teams[team_key] = item
        self._provider_match_ids.setdefault(team_key, {})[provider_key] = item.get("_provider_match_id")
        if item.get("status") == "IN" and terminal is not None and not same_terminal_fixture:
            self._terminals.pop(team_key, None)
        provider_epochs[provider_key] = item["_published_epoch"]
        if event_id is not None:
            recent_ids.append(event_id)
            if len(recent_ids) > 16:
                del recent_ids[0]
        if item.get("_event_epoch") is not None:
            event_epochs[provider_key] = max(
                item["_event_epoch"], prior_event_epoch or item["_event_epoch"])
        if (previous is None or not same_fixture_as_previous or current_score != raw_score or
                item.get("_goal_until") is not None):
            self._log_decision(item, "score_or_fixture_reconciled", raw_score, True)
        return True

    def accept_for_presentation(self, topic, payload, now_epoch=None):
        """Accept a snapshot and return its display event without storing POST."""
        item = _normalize(topic, payload, self.prefix)
        if item is None or not self.accept(topic, payload):
            return False, None
        if item.get("status") == "POST":
            screen = self._screen_from_snapshot(item, now_epoch)
            return True, screen
        return True, self.screen_for_team(item["team_key"], now_epoch)

    @staticmethod
    def _screen_from_snapshot(snapshot, now_epoch):
        status = snapshot["status"]
        if status not in ("PRE", "IN", "POST"):
            return None
        if status == "PRE" and not _has_fixture_data(snapshot):
            return None
        if football_post_expired(snapshot, now_epoch):
            return None
        now_ms = int(now_epoch * 1000) if now_epoch is not None else None
        screen = {key: value for key, value in snapshot.items() if not key.startswith("_")}
        stale_live = status == "IN" and _live_stale(snapshot, now_ms)
        if stale_live:
            screen["status"] = "UNAVAILABLE"
            screen["home_score"] = None
            screen["away_score"] = None
            screen["clock"] = None
            screen["stale"] = True
            return None
        screen["stale"] = False
        goal_until = snapshot.get("_goal_until")
        if snapshot.get("_goal_id") is not None:
            screen["semantic_animation_id"] = snapshot["_goal_id"]
        if goal_until is not None and now_ms is not None and now_ms < goal_until:
            screen["goal_side"] = snapshot.get("_goal_side")
            screen["goal_flash_active"] = True
        screen.update({
            "id": "football-" + snapshot["team_key"],
            "kind": "football_score",
            "title": screen.get("team_name") or FOOTBALL_TEAM_NAMES.get(snapshot["team_key"], "FOOTBALL"),
            "duration_seconds": SCREEN_DURATION_SECONDS,
            "source": "{}_{}".format(screen.get("source"), screen.get("provider")),
        })
        return screen

    def screens(self, now_epoch):
        if not self.enabled:
            return []
        result = []
        now_ms = int(now_epoch * 1000) if now_epoch is not None else None
        self._prune_goalapi(now_ms)
        for team_key, snapshot in self._teams.items():
            screen = self._screen_from_snapshot(snapshot, now_epoch)
            if screen is not None:
                result.append(screen)
        return result

    def screen_for_team(self, team_key, now_epoch):
        for screen in self.screens(now_epoch):
            if screen.get("team_key") == team_key:
                return screen
        return None

    def staleness_changed(self, now_epoch):
        """Signal only when a retained IN snapshot crosses the stale boundary."""
        if not self.enabled or now_epoch is None:
            return False
        now_ms = int(now_epoch * 1000)
        self._prune_goalapi(now_ms)
        current = {}
        for team_key, snapshot in self._teams.items():
            stale = False
            if snapshot.get("status") == "IN":
                stale = _live_stale(snapshot, now_ms)
            goal_until = snapshot.get("_goal_until")
            goal_active = goal_until is not None and now_ms < goal_until
            current[team_key] = (stale, goal_active)
        if current == self._dynamic_flags:
            return False
        self._dynamic_flags = current
        return True


class FootballPresentationQueue:
    """Queue live team refreshes and one-shot POST screens deferred by a flash."""

    def __init__(self):
        self._pending = []

    def accept_snapshot(self, state, topic, payload, now_epoch=None):
        """Accept updates, retaining POST only until it is displayed or expires."""
        accepted, screen = state.accept_for_presentation(topic, payload, now_epoch)
        if not accepted:
            return False
        team_key = screen.get("team_key") if isinstance(screen, dict) else topic[len(state.prefix):]
        if screen is None:
            self.discard(team_key)
        elif screen.get("status") == "POST":
            self.schedule_screen(screen)
        else:
            self.schedule(team_key)
        return True

    def discard(self, team_key):
        """Remove deferred prompts for a club whose fixture is unavailable."""
        before = len(self._pending)
        self._pending = [
            pending for pending in self._pending
            if (pending.get("team_key") if isinstance(pending, dict) else pending) != team_key
        ]
        return len(self._pending) != before

    def schedule_screen(self, screen):
        """Keep the latest pending result once per team/match until eligible."""
        team_key = screen.get("team_key")
        if not _valid_team_key(team_key):
            return False
        match_id = screen.get("match_id")
        for index, pending in enumerate(self._pending):
            if (isinstance(pending, dict)
                    and pending.get("team_key") == team_key
                    and pending.get("match_id") == match_id):
                try:
                    pending_epoch = _epoch(pending.get("published_at"))
                    incoming_epoch = _epoch(screen.get("published_at"))
                except (TypeError, ValueError):
                    return False
                if incoming_epoch >= pending_epoch:
                    self._pending[index] = screen
                return True
        self._pending.append(screen)
        return True

    def schedule(self, team_key):
        if not _valid_team_key(team_key):
            return False
        self._pending.append(team_key)
        return True

    def pop(self, now_epoch=None):
        while self._pending:
            pending = self._pending.pop(0)
            if isinstance(pending, dict) and football_post_expired(pending, now_epoch):
                continue
            return pending
        return None

    def __len__(self):
        return len(self._pending)

