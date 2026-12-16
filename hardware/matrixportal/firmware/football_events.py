"""Bounded, nonblocking football transition overlays (issue #358)."""
from football_screens import _normalize, _same_match_session, FOOTBALL_TEAM_COLORS, FOOTBALL_TEAMS
from football_ball import ROWS as BALL_ROWS
from math import sin, pi

LABELS = {
    "goal": "GOAL! GOAL! GOAL!", "started": "GAME STARTED", "half_time": "HALF TIME",
    "second_half": "SECOND HALF", "extra_time": "EXTRA TIME",
    "penalties": "PENALTIES", "finished": "FULL TIME",
    "correction": "SCORE CORRECTED", "goal_cancelled": "GOAL CANCELLED",
    "postponed": "POSTPONED", "suspended": "SUSPENDED",
    "resumed": "GAME RESUMED", "cancelled": "GAME CANCELLED",
}
# Only explicit normalized producer phases; do not infer from minute/clock.
PHASES = ("half_time", "second_half", "extra_time", "penalties",
          "postponed", "suspended", "resumed", "cancelled")
MAX_AGE = 45
MAX_PENDING = 8
GAP_SECONDS = 2
OPPONENT_FLASH_SECONDS = 3

def _score(snapshot):
    if snapshot is None:
        return None
    pair = (snapshot.get("home_score"), snapshot.get("away_score"))
    return pair if all(type(v) is int for v in pair) else None

def _side(before, after):
    if before is None or after is None:
        return None
    if after == (before[0] + 1, before[1]):
        return "home"
    if after == (before[0], before[1] + 1):
        return "away"
    return None

class FootballEventQueue:
    def __init__(self, enabled=True, goal_seconds=4, status_seconds=3, disabled=()):
        self.enabled = enabled
        self.goal_seconds = max(1, min(8, int(goal_seconds)))
        self.status_seconds = max(1, min(8, int(status_seconds)))
        self.disabled = tuple(disabled)
        self.pending = []
        self.active = None
        self.started = None
        self.hidden_since = None
        self.next_start = 0
        self.sessions = {}
        self.sequence = 0

    def _discard(self, team, goals_only=False):
        self.pending = [e for e in self.pending if not (
            e["team_key"] == team and (not goals_only or e["event_kind"] == "goal"))]
        if (self.active is not None and self.active["team_key"] == team
                and (not goals_only or self.active["event_kind"] == "goal")):
            self.active = None
            self.started = self.hidden_since = None

    def clear(self):
        self.pending = []
        self.active = None
        self.started = self.hidden_since = None
        self.next_start = 0
        # Keep semantic dedup history over transient MQTT disconnects.

    def observe(self, topic, payload, before, after, now_epoch, prefix="led/football/"):
        """Call only after the authoritative firmware state accepted this packet."""
        if not self.enabled or now_epoch is None:
            return
        incoming = _normalize(topic, payload, prefix)
        if incoming is None:
            return
        source = incoming.get("_source_epoch")
        if source is None or not -5 <= now_epoch - source / 1000 <= MAX_AGE:
            return
        team = incoming["team_key"]
        if team not in FOOTBALL_TEAMS:
            return
        status = incoming["status"]
        current = incoming if status == "POST" else after
        if current is None:
            return
        old = self.sessions.get(team)
        if old is None or not _same_match_session(old["fixture"], current):
            self._discard(team)
            old = {"fixture": current, "seen": [], "phase": None,
                   "revoked": None, "finished": False}
            self.sessions[team] = old
        same = before is not None and _same_match_session(before, current)
        prior = _score(before) if same else None
        score = _score(current)
        explicit = incoming.get("provider") == "goalapi"
        event = incoming.get("event_type")
        if status == "POST":
            if not old["finished"] and same and before.get("status") == "IN":
                self._enqueue(old, team, "finished", score, None, source, current)
            old["finished"] = True
            return
        if status != "IN" or old["finished"]:
            return
        if same and before.get("status") == "PRE":
            kickoff = incoming.get("_kickoff_epoch")
            # A cached calendar PRE is not proof of a fresh kickoff on a
            # mid-match reconnect. Require the live event near kickoff.
            if kickoff is not None and -60 <= (source - kickoff) / 1000 <= 120:
                self._enqueue(old, team, "started", score, None, source, current)
        elif explicit and event == "match.started":
            self._enqueue(old, team, "started", score, None, source, current)
        # Future producers may expose an explicit normalized phase. Baseline
        # snapshots only establish phase, unless a phase transition is observed.
        phase = current.get("phase")
        if (phase in PHASES and incoming.get("phase") == phase
                and current.get("_phase_epoch") == source):
            if same and phase != old["phase"]:
                self._enqueue(old, team, phase, score, None, source, current)
            old["phase"] = phase
        if explicit and event == "score.changed":
            if prior is not None and score is not None and prior != score:
                self._discard(team, goals_only=True)
                if any(a < b for a, b in zip(score, prior)):
                    old["revoked"] = prior
                    old["seen"] = [key for key in old["seen"]
                                   if key[0] != "goal" or key[1] is None
                                   or all(a <= b for a, b in zip(key[1], score))]
                self._enqueue(old, team, "correction", score, None, source, current)
            return
        if explicit and event == "goal.scored":
            event_before = (incoming.get("previous_home_score"), incoming.get("previous_away_score"))
            if (score is None or not all(type(v) is int for v in event_before)
                    or _side(event_before, score) is None):
                return
            # Team Tracker can publish a goal score before Goal API delivers
            # the matching event. Celebrate that explicit event when the
            # board already has exactly its resulting score, while rejecting
            # it if the accepted score has moved somewhere else meanwhile.
            if prior is not None and prior not in (event_before, score):
                return
            prior = event_before
        elif score is None or score == prior:
            return
        elif explicit or not same or before.get("status") != "IN":
            return
        side = _side(prior, score)
        if side is None:
            return
        if old["revoked"] == score and not explicit:
            return
        if explicit:
            old["revoked"] = None
        self._enqueue(old, team, "goal", score, side, source, current)

    def _enqueue(self, session, team, kind, score, side, source, snapshot):
        if kind in self.disabled:
            return
        key = (kind, score if kind in ("goal", "correction") else None)
        if key in session["seen"]:
            return
        session["seen"].append(key)
        if len(session["seen"]) > 24:
            del session["seen"][0]
        self.sequence += 1
        tracked_side = str(snapshot.get("team_homeaway") or snapshot.get("homeaway") or "").lower()
        tracked_side = {"h": "home", "a": "away"}.get(tracked_side, tracked_side)
        score_only = kind == "goal" and tracked_side != side
        color = FOOTBALL_TEAM_COLORS.get(team, (255, 255, 255))
        if score_only:
            color = (255, 85, 0)
        if kind == "correction":
            color = (255, 85, 0)
        scorer = (snapshot.get(side + "_team") if side else None)
        item = {"id": "football-overlay-{}".format(self.sequence), "kind": "football_event",
                "team_key": team, "title": "SCORE FLASH" if score_only else LABELS[kind],
                "event_kind": kind, "score_only": score_only, "goal_side": side,
                "score": score, "scorer": scorer, "color": color,
                "source_epoch": source / 1000,
                "duration_seconds": (OPPONENT_FLASH_SECONDS if score_only else
                                     self.goal_seconds if kind == "goal" else self.status_seconds)}
        if len(self.pending) >= MAX_PENDING:
            del self.pending[0]
        self.pending.append(item)

    def current(self, now, epoch, hidden=False):
        """Return visible screen and monotonic phase; flash pauses visible dwell."""
        if epoch is None:
            return None, 0
        if self.active is not None:
            if epoch - self.active["source_epoch"] > MAX_AGE:
                self.active = None
                self.started = self.hidden_since = None
            elif hidden:
                if self.hidden_since is None:
                    self.hidden_since = now
                return None, 0
            else:
                if self.hidden_since is not None:
                    self.started += now - self.hidden_since
                    self.hidden_since = None
                elapsed = now - self.started
                if elapsed < self.active["duration_seconds"]:
                    return self.active, elapsed
                self.active = None
                self.started = None
                self.next_start = now + GAP_SECONDS
        while self.pending and epoch - self.pending[0]["source_epoch"] > MAX_AGE:
            del self.pending[0]
        if not hidden and self.pending and now >= self.next_start:
            self.active = self.pending.pop(0)
            self.started = now
            return self.active, 0
        return None, 0

# Compact 5x7 glyphs shared by real matrix and fixture preview.
GLYPHS = {
    "A": (14,17,17,31,17,17,17), "B": (30,17,17,30,17,17,30),
    "C": (14,17,16,16,16,17,14), "D": (30,17,17,17,17,17,30),
    "E": (31,16,16,30,16,16,31), "F": (31,16,16,30,16,16,16),
    "G": (14,17,16,23,17,17,14), "H": (17,17,17,31,17,17,17),
    "I": (31,4,4,4,4,4,31), "J": (7,2,2,2,18,18,12),
    "K": (17,18,20,24,20,18,17), "L": (16,16,16,16,16,16,31),
    "M": (17,27,21,21,17,17,17), "N": (17,25,21,19,17,17,17),
    "O": (14,17,17,17,17,17,14), "P": (30,17,17,30,16,16,16),
    "Q": (14,17,17,17,21,18,13), "R": (30,17,17,30,20,18,17),
    "S": (15,16,16,14,1,1,30), "T": (31,4,4,4,4,4,4),
    "U": (17,17,17,17,17,17,14), "V": (17,17,17,17,17,10,4),
    "W": (17,17,17,21,21,27,17), "X": (17,17,10,4,10,17,17),
    "Y": (17,17,10,4,4,4,4), "Z": (31,1,2,4,8,16,31),
    "0": (14,17,19,21,25,17,14), "1": (4,12,4,4,4,4,14),
    "2": (14,17,1,2,4,8,31), "3": (30,1,1,14,1,1,30),
    "4": (2,6,10,18,31,2,2), "5": (31,16,16,30,1,1,30),
    "6": (14,16,16,30,17,17,14), "7": (31,1,2,4,8,8,8),
    "8": (14,17,17,14,17,17,14), "9": (14,17,17,15,1,1,14),
    "!": (4,4,4,4,4,0,4), "-": (0,0,0,31,0,0,0),
    " ": (0,0,0,0,0,0,0),
}

def overlay_color(screen, phase):
    base = screen["color"]
    alternate = (255, 170, 0) if base == (255, 255, 255) else (255, 255, 255)
    return alternate if int(max(0, phase) * 2) % 2 else base

def celebration_position(screen, phase):
    """Move the whole celebration card; other event cards remain stationary."""
    if screen.get("event_kind") != "goal" or screen.get("score_only"):
        return (0, 0)
    duration = max(1, screen.get("duration_seconds", 4))
    progress = min(1.0, max(0.0, phase / duration))
    if progress < 0.2:
        return (int(256 * (1 - progress / 0.2)), 0)
    if progress >= 0.8:
        return (-int(256 * (progress - 0.8) / 0.2 + 0.000001), 0)
    # Two gentle bounces while the words are centred. Reserve one pixel
    # above/below the artwork so the text and score never get cropped.
    bounce = (progress - 0.2) / 0.6
    return (0, int(round(sin(bounce * 4 * pi))))


def draw_overlay(pixel, screen):
    """Emit indexed pixels into the same 256x32 bitmap used by the hardware."""
    def text(value, y, sx, sy, ink):
        x = (256 - (len(value) * 6 - 1) * sx) // 2
        for char in value:
            for dy, bits in enumerate(GLYPHS.get(char, GLYPHS[" "])):
                for dx in range(5):
                    if bits & (16 >> dx):
                        for yy in range(sy):
                            for xx in range(sx):
                                pixel(x + dx*sx+xx, y+dy*sy+yy, ink)
            x += 6*sx
    title = screen["title"]
    score = screen.get("score")
    sx = min(6, max(1, 216 // (6 * len(title))))
    moving = screen.get("event_kind") == "goal" and not screen.get("score_only")
    text(title, 2 if moving or not score else 1, sx, 3 if score else 4, 1)
    if score:
        scorer = str(screen.get("scorer") or "").upper()[:24]
        footer = (scorer + " " if scorer else "") + "{} - {}".format(*score)
        text(footer, 24 if moving else 25, 1, 1, 2)
    if len(title) <= 8:
        for y, row in enumerate(BALL_ROWS):
            for x, ch in enumerate(row):
                if ch == "W":
                    pixel(x+3, y+7, 2)
                elif ch != "." and ch != " ":
                    pixel(x+3, y+7, 3)
