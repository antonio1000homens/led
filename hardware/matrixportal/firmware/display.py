"""Display backends: MatrixPortal S3 hardware and Wokwi visual fixture."""

from monotonic_clock import elapsed_seconds, ticks_ms

import board

from matrix_config import (
    MATRIX_ANIMATION_PROFILE,
    MATRIX_ANIMATION_PROFILES,
    MATRIX_BIT_DEPTH,
    MATRIX_DIAGNOSTIC_COLOR_COUNTER,
    MATRIX_SCENE_DIAGNOSTICS_ENABLED,
    MATRIX_EXPERIMENT_PRESET,
    MATRIX_RAIL_AUTO_REFRESH_EXPERIMENT,
    MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT,
    MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES,
    MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES,
    MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT,
    CALLING_SCROLL_SPEED_OVERRIDE,
    MATRIX_PRESENTATION_MODE,
    MATRIX_RAIL_ROWS_SCROLL,
    MATRIX_REFRESH_FPS,
    MATRIX_STATS_INTERVAL_SECONDS,
    MATRIX_TELEMETRY_ENABLED,
    STEAM_TRAIN_TEST_FPS,
    TODOIST_MARQUEE_PAUSE_SECONDS,
    TODOIST_MARQUEE_SPEED,
)

from brightness import BrightnessState, pixel_is_blocked
from bus_departures import normalise_bus_screen
from flash_events import assistant_message_page
from mqtt_screens import _epoch, electricity_metric_status
from timer_visuals import (
    OVEN_ROWS, OVEN_SYMBOLS, OVEN_COLORS, OVEN_COLORS_2BIT,
    OVEN_HEAT_ROWS, oven_heat_positions, KITCHEN_TIMER_ROWS,
    OVEN_LABEL_ROWS, OVEN_LABEL_SCALE, oven_label_position,
    oven_preheat_label_text, oven_preheat_label_scale,
    oven_preheat_label_position, oven_preheat_label_y,
)
from timer_state import (caterpillar_position, timer_apples_eaten,
                         timer_apple_center, TIMER_APPLE_COUNT, format_countdown,
                         format_minute_countdown, timer_page_index)
from timer_visuals import (
    TIMER_THEMES, CLOCK_FONT, SCENE_WIDTH, BACKGROUND_COLORS_2BIT,
    ACCENT_COLORS_2BIT,
    TIMER_ACTOR_SCALE, TIMER_APPLE_SCALE, actor_position,
    theme_for_timer, clock_layout, finish_pose, rotate_sprite,
    SPRITE_ROWS, SPRITE_COLORS, SPRITE_COLORS_2BIT, SPRITE_SYMBOLS,
    BACKGROUND_COLORS, background_index,
    ACCENT_ROWS, ACCENT_COLORS, accent_positions,
)
from timer_semantic import (
    SEMANTIC_THEMES, CAPTION_GLYPHS, timer_caption,
    PENDING_COLOURS, CHARACTER_ROWS, CHARACTER_COLORS,
    CHARACTER_COLORS_2BIT, CHARACTER_SYMBOLS,
    DESTINATION_ROWS, DESTINATION_COLORS, DESTINATION_COLORS_2BIT, DESTINATION_SYMBOLS,
    SEMANTIC_BACKGROUND_COLORS, SEMANTIC_BACKGROUND_COLORS_2BIT,
    SEMANTIC_ACCENT_COLORS, SEMANTIC_ACCENT_COLORS_2BIT,
    SEMANTIC_ACCENT_ROWS, destination_position, semantic_character_position,
    semantic_marker_x, semantic_background_index, semantic_accent_positions,
)
from christmas_tracker import (
    SLEIGH_SLIDE_SECONDS, SLEIGH_START_X, SNOW_FLAKE_X,
    SNOW_FLAKE_SPEED, SNOW_FLAKE_START_Y, days_until_christmas,
)
from christmas_sleigh import HEIGHT as CHRISTMAS_SLEIGH_HEIGHT
from christmas_sleigh import PALETTE as CHRISTMAS_SLEIGH_PALETTE
from christmas_sleigh import PALETTE_INDEX as CHRISTMAS_SLEIGH_PALETTE_INDEX
from christmas_sleigh import WIDTH as CHRISTMAS_SLEIGH_WIDTH
from christmas_sleigh import draw as draw_christmas_sleigh
from christmas_sleigh import draw_indexed as draw_christmas_sleigh_indexed
from double_decker_bus import PALETTE_8 as DOUBLE_DECKER_BUS_PALETTE_8
from double_decker_bus import PALETTE_64 as DOUBLE_DECKER_BUS_PALETTE_64
from double_decker_bus import PALETTE_INDEX as DOUBLE_DECKER_BUS_PALETTE_INDEX
from double_decker_bus import WIDTH as BUS_WIDTH
from double_decker_bus import HEIGHT as BUS_HEIGHT
from double_decker_bus import draw_indexed as draw_double_decker_bus_indexed
from double_decker_bus import draw as draw_double_decker_bus
from football_ball import (
    HEIGHT as FOOTBALL_BALL_HEIGHT,
    PALETTE as FOOTBALL_BALL_PALETTE,
    PALETTE_2BIT as FOOTBALL_BALL_PALETTE_2BIT,
    PALETTE_INDEX as FOOTBALL_BALL_PALETTE_INDEX,
    WIDTH as FOOTBALL_BALL_WIDTH,
    draw_indexed as draw_football_ball_indexed,
    draw_rolling_indexed as draw_football_rolling_indexed,
)
from football_events import draw_overlay, overlay_color, celebration_position
from football_screens import (
    FOOTBALL_END_X as FOOTBALL_RENDER_END_X,
    FOOTBALL_START_X,
    FOOTBALL_TEXT_X,
    FOOTBALL_LIVE_RIGHT_X,
    football_presentation_position,
    football_entry_phase,
    football_slide_offset,
    football_roll_frame,
    football_due_in,
    football_countdown_x,
    football_screen_lines,
    football_team_name_span,
    FOOTBALL_TEAM_COLORS,
    FOOTBALL_FIXTURE_TEXT_COLOR,
)
from weather_sprites import PALETTE_8 as WEATHER_SPRITE_PALETTE_8
from weather_sprites import PALETTE_64 as WEATHER_SPRITE_PALETTE_64
from weather_sprites import WEATHER_14 as WEATHER_SPRITES_14
from weather_sprites import CELESTIAL_21 as WEATHER_CELESTIAL_21

from formatting import (
    AGENDA_SLIDE_SECONDS,
    AGENDA_TITLE_X,
    AGENDA_VISIBLE_ROWS,
    QUEUE_VISIBLE_ROWS,
    agenda_scroll_state,
    agenda_marquee_x,
    agenda_title_marquee_x,
    calendar_due_text,
    todoist_due_label,
    calendar_row_parts,
    calendar_row_text,
    CALLING_LABEL,
    RAIL_MARQUEE_DELAY_SECONDS,
    CALLING_MARQUEE_PAUSE_SECONDS,
    calling_marquee_x,
    calling_color_segments,
    calling_text,
    rail_calling_timing,
    departure_scroll_state,
    DEPARTURE_SLIDE_SECONDS,
    DEPARTURE_RESET_GAP_SECONDS,
    DEPARTURE_RESET_SLIDE_SECONDS,
    RAIL_ROW_Y,
    RAIL_CALLING_SECONDS,
    RAIL_SUMMARY_SECONDS,
    rail_marquee_elapsed,
    rail_phase,
    rail_rows,
    ordinal_label,
    format_row,
    queue_scroll_state,
    row_slide_phase,
    service_status_text,
)


DISPLAY_WIDTH = 256

# Two tiny four-colour sprite definitions, stored once and reused by all
# TileGrids. DisplayIO shares each Bitmap and Palette across the ten apples.
TIMER_CATERPILLAR_ROWS = (
    ".....................D......",
    ".....................DG...D.",
    "...................GGGGGGD..",
    ".........G........GGGGGGGGG.",
    "......GGGGGGG...DGGGGGGGGGGG",
    "...D.GGGGGGGGDDDDGGGGGGGGEGG",
    ".DDDDGGGGGGGDDDDDGGGGGGGGEEG",
    "DDDDDGGGGGGGDDDDGGGGGGGGGGGG",
    "DDDDGGGGGGGGDDDDDGGGGGGGGGGG",
    "DDDDDGGGGGGDDDDDDGGGGGGGGGDG",
    "DDDDDGGGGGGGDDDDDGGGGGGGGDGG",
    "DDDDDGGGGGGGDDDDDDGGGGGGGGG.",
    ".DDDDDGGGGGGDDDDDDDGGGGGGG..",
    "...D.....D...DDDGDDD..G.....",
)
TIMER_APPLE_ROWS = (
    "...G....",
    "...GG...",
    "...RRG..",
    "..RRRR..",
    ".RRRRRR.",
    ".DRRRRR.",
    ".RDRRRR.",
    ".RRRRRR.",
    "..RRRR..",
)
TIMER_CATERPILLAR_COLORS = (0, 0x8CEE63, 0x3DA94A, 0x172E29)
TIMER_CATERPILLAR_COLORS_2BIT = (0, 0x55FF55, 0x00AA00, 0x005500)
TIMER_APPLE_COLORS = (0, 0xF4514A, 0xAC2C37, 0x6CE573)
TIMER_APPLE_COLORS_2BIT = (0, 0xFF5555, 0xAA0000, 0x55FF55)
TIMER_CATERPILLAR_PALETTE = {".": 0, "G": 1, "D": 2, "E": 3}
TIMER_APPLE_PALETTE = {".": 0, "R": 1, "D": 2, "G": 3}

REMINDER_CLOCK_SIZE = 29
REMINDER_TEXT_X = 37
REMINDER_TEXT_SCALE = 3
REMINDER_SCROLL_SPEED = 64.0
REMINDER_SCROLL_GAP = 24
ASSISTANT_MESSAGE_TEXT_SCALE = 1
ASSISTANT_MESSAGE_TEXT_Y = 9
ASSISTANT_MESSAGE_CHAR_ADVANCE = 6  # font5x7 glyphs advance by five pixels plus one gap


def reminder_scroll_x(screen, phase):
    """Continuously move the clock/text train from right to left and wrap it."""
    label = str(screen.get("label") or "")
    if screen.get("title") == "ASSISTANT":
        label = "ASSISTANT: " + label
    width = REMINDER_TEXT_X + len(label) * WEATHER_FONT_WIDTH * REMINDER_TEXT_SCALE
    travel = DISPLAY_WIDTH + width + REMINDER_SCROLL_GAP
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    distance = int(elapsed * REMINDER_SCROLL_SPEED) % max(1, travel)
    return DISPLAY_WIDTH - distance


def reminder_clock_pixel(x, y):
    dx, dy = x - 14, y - 14
    return (156 <= dx * dx + dy * dy <= 205
            or (13 <= x <= 15 and 5 <= y <= 15)
            or (14 <= x <= 22 and 13 <= y <= 15))


def _bus_time(value):
    return value[11:16] if isinstance(value, str) and len(value) >= 16 else "--:--"


def _bus_minutes(planned, estimated):
    value = estimated or planned
    try:
        return max(0, int((_epoch(value) - _epoch(planned)) / 60000))
    except Exception:
        return None


def bus_due_label(item, now_epoch=None):
    """Rolling due-in countdown from the synced board clock, or feed fallback."""
    if item.get("cancelled"):
        return "CXL"
    if now_epoch is not None:
        try:
            remaining_ms = _epoch(item.get("estimated") or item.get("planned")) - int(now_epoch) * 1000
            if remaining_ms <= 60000:
                return "Due" if remaining_ms >= -60000 else "--"
            return "{}m".format(min(999, (remaining_ms + 59999) // 60000))
        except (ValueError, TypeError, OverflowError):
            pass
    return str(item.get("due_text") or "--")


def split_sl7_due_text(due):
    """Fit the explicit 'Due in' countdown inside a 128px SL7 column."""
    if due == "CXL":
        return "CXL"
    return "Due in {}".format("0m" if due == "Due" else str(due or "--")[:5])


def split_sl7_due_parts(due):
    """Separate the yellow countdown label from its white wait value."""
    if due == "CXL":
        return "CXL", ""
    return "Due in", "0m" if due == "Due" else str(due or "--")[:5]


# Each column is 128 physical pixels. Allow six pixels per character.
NEW_MALDEN_FIRST_BUS_COLOR = 0x00AAFF
NEW_MALDEN_ROW_FIELDS = ((1, 4), (26, 4), (51, 8), (102, 4))


def _new_malden_destination(value):
    text = str(value or "")
    aliases = {"West Croydon": "Croydon", "New Malden": "New Mldn",
               "Putney Bridge": "Putney", "Heathrow Central Bus Station": "Heathrow"}
    return aliases.get(text, text)[:8]


def _new_malden_row_fields(row):
    route, dest, due, ordinal = row
    first = ordinal == "1st"
    return [(offset, value[:width], NEW_MALDEN_FIRST_BUS_COLOR if first else color)
            for (offset, width), value, color in zip(
                NEW_MALDEN_ROW_FIELDS, (ordinal, route, dest, due),
                (0xFFAA00, 0xFFAA00, 0xFFFFFF, 0xFFFFFF))]


def new_malden_bus_columns(screen, now_epoch=None):
    """Live-only J/L columns, ranked after expired predictions are removed."""
    columns = []
    for key, x in (("j", 0), ("l", 128)):
        side = (screen.get("directions") or {}).get(key) or {}
        status = side.get("status", "unavailable")
        stale = bool(side.get("stale"))
        rows = []
        if now_epoch is not None and status != "disabled":
            try:
                observed = _epoch(side.get("observed_at"))
                if now_epoch * 1000 - observed > int(screen.get("stale_after_seconds", 180)) * 1000:
                    status, stale = "unavailable", True
            except (TypeError, ValueError, OverflowError):
                status, stale = "unavailable", True
        if status not in ("disabled", "unavailable"):
            for item in side.get("departures") or []:
                if item.get("time_basis") != "live_prediction" or not item.get("estimated"):
                    continue
                if now_epoch is not None:
                    try:
                        if _epoch(item["estimated"]) < now_epoch * 1000:
                            continue
                    except (TypeError, ValueError, OverflowError):
                        continue
                due = bus_due_label(item, now_epoch)
                if due != "--":
                    rows.append((str(item.get("route") or "?")[:4],
                                 _new_malden_destination(item.get("destination")), due,
                                 ordinal_label(len(rows) + 1)))
            if not rows:
                status = "empty"
        columns.append((x, "New Malden " + key.upper(), status, stale, rows))
    return columns


def new_malden_upcoming_positions(count, phase, pause=2):
    """Use the train's exact scroll state; return (absolute rank index, top y)."""
    upcoming = max(0, count - 1)
    start, progress, reset = departure_scroll_state(phase, upcoming, pause, visible_rows=2)
    if reset is None:
        return []
    if reset > 0:
        positions = [(index + 1, 32 - int(reset * 16) + index * 8)
                     for index in range(min(2, upcoming))]
    else:
        positions = [(index + 1, 16 + (index - start) * 8 - int(progress * 8))
                     for index in range(start, min(upcoming, start + 3))]
    return [(index, y) for index, y in positions if y < 32 and y + 7 > 16]


def new_malden_bus_rows(screen, now_epoch=None, phase=0):
    """Visible rows, including partially entering/leaving rows during a slide."""
    pause = screen.get("upcoming_bus_pause_seconds", 2)
    return [(x, title, status, stale, rows[:1] + [
        rows[index] for index, _ in new_malden_upcoming_positions(len(rows), phase, pause)
    ]) for x, title, status, stale, rows in new_malden_bus_columns(screen, now_epoch)]


def _new_malden_motion_counts(screen):
    return [max(0, len(side.get("departures") or ()) - 3)
            for side in (screen.get("directions") or {}).values()
            if side.get("status") not in ("disabled", "unavailable")]


def _new_malden_rows_moving(screen, phase):
    pause = screen.get("upcoming_bus_pause_seconds", 2)
    for max_start in _new_malden_motion_counts(screen):
        if max_start:
            _, progress, reset = departure_scroll_state(phase, max_start + 2, pause, visible_rows=2)
            if progress > 0 or reset is None or reset > 0:
                return True
    return False


def split_sl7_rows(screen, now_epoch=None):
    """Common compact layout contract for MatrixPortal and software tests."""
    data = screen.get("directions") or {}
    columns = []
    for stop, title, x in (("new-malden", "SL7 to Heathrow", 0),
                           ("heathrow", "SL7 to New Malden", 128)):
        direction = data.get(stop) or {}
        rows = []
        for item in direction.get("departures") or []:
            due = bus_due_label(item, now_epoch)
            # A fresh API snapshot can become old while the board is between
            # polls. Never leave a departure on screen once it is over a
            # minute past due; continue to the next upcoming row instead.
            if due == "--":
                continue
            rows.append((due, item.get("local_time") or "--:--",
                         bool(item.get("cancelled")),
                         bool(item.get("estimated") and item.get("estimated") != item.get("planned"))))
            if len(rows) >= 3:
                break
        columns.append((x, title, direction.get("status") or "unavailable",
                        bool(direction.get("stale")), rows))
    return columns


STEAM_TRAIN_WIDTH = 52
STEAM_TRAIN_HEIGHT = 26
def _vehicle_wobble(elapsed, x):
    """Bounce the vehicle by one pixel while it is sliding into view."""
    return -1 if x > 0 and int(elapsed * 5) % 2 else 0


STEAM_TRAIN_VERTICAL_OFFSET = 1
STEAM_TRAIN_TEXT_GAP = 8
BUS_PALETTE = (
    DOUBLE_DECKER_BUS_PALETTE_8 if MATRIX_BIT_DEPTH == 1
    else DOUBLE_DECKER_BUS_PALETTE_64
)
BUS_VERTICAL_OFFSET = 1
BUS_TEXT_GAP = 8
SL7_TIME_COLUMN_X = 2
SL7_DUE_COLUMN_X = 42
CLOCK_X = 231
HEADER_SLOT_X = 224
STALE_X = 190
QUEUE_FIRST_Y = 11
QUEUE_ROW_HEIGHT = 8
# The font label coordinate is a baseline. Start the three agenda rows lower
# so the final row uses the bottom of the 32px panel instead of leaving a
# visible unused band below it.
AGENDA_FIRST_Y = 11
AGENDA_ROW_HEIGHT = 8
WEATHER_FORECAST_ICON_SIZE = 14
TODAY_HEADER_ICON_SIZE = 22
TODAY_DATE_SCALE = 2
TODAY_DATE_CHAR_ADVANCE = 11
TODAY_DATE_COLOR_CYCLE_SECONDS = 5.0
TODAY_DATE_ANIMATION_FPS = 8
TODAY_DATE_BLEND_WIDTH = 24
TODAY_DATE_COLORS = (0x00D7FF, 0xD957FF, 0xFF9F43, 0x4BE0A2, 0x536DFF)
TODAY_DATE_DITHER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
TODAY_TIME_SCALE = 2
SUN_WEATHER_TIME_SCALE = 2
SUN_WEATHER_ICON_Y = 5
SUN_WEATHER_ANIMATION_SECONDS = 4.0
SUN_WEATHER_COLOR_SECONDS = 4.0
SUN_WEATHER_TOTAL_ANIMATION_SECONDS = SUN_WEATHER_ANIMATION_SECONDS * 2
# Begin the solar transition fully inside the 32px panel. Starting entirely
# offscreen made the values render alone for the first phase of the screen.
SUN_WEATHER_RISE_START_Y = 10
SUN_WEATHER_SET_START_Y = 0
# MatrixDisplay labels use font baselines, while the fixture renderer uses
# top-left pixel coordinates. Keep fullscreen weather headers clear of the
# panel edge and align the forecast rows below them.
WEATHER_HEADING_BASELINE_Y = 9
WEATHER_HEADING_PIXEL_Y = 2
WEEKLY_WEATHER_ICON_Y = 10
WEEKLY_WEATHER_TEMPERATURE_Y = 25
TODAY_WEATHER_ICON_Y = 11
TODAY_WEATHER_TEMPERATURE_Y = 27
TODAY_HEADER_ICON_X = 0
TODAY_HEADER_ICON_Y = 5
TODAY_DATE_Y = 10
TODAY_TIME_Y = 2
TODAY_TEMPERATURE_Y = 18
WEATHER_FULLSCREEN_KINDS = ("weather_weekly", "weather_today", "weather_sun")
NOVELTY_HEADING_Y = 3
NOVELTY_FIRST_LINE_Y = 12
# font5x7.pcf advances 5 pixels per character; use all four 64px panels.
NOVELTY_LINE_CHARS = DISPLAY_WIDTH // 5


def _novelty_lines(screen):
    """Wrap cached content without scrolling or clipping long words."""
    kind = screen.get("kind")
    message = str(screen.get("joke") if kind == "dad_joke" else screen.get("fact") if kind == "random_fact" else screen.get("insult") or "")
    # Put the punchline after a question on its own line for dad jokes.
    if kind == "dad_joke":
        message = message.replace("? ", "?\n")
    lines = []
    for paragraph in message.splitlines() or [message]:
        current = ""
        for word in paragraph.split():
            # Split unusually long uninterrupted words rather than silently clipping.
            while len(word) > NOVELTY_LINE_CHARS:
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:NOVELTY_LINE_CHARS])
                word = word[NOVELTY_LINE_CHARS:]
            if not word:
                continue
            candidate = (current + " " + word).strip()
            if len(candidate) > NOVELTY_LINE_CHARS and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return lines


def _novelty_page(screen, phase):
    """Advance longer facts across static pages during their reading slot."""
    lines = _novelty_lines(screen)
    if not lines:
        return []
    pages = (len(lines) + 2) // 3
    duration = max(1.0, float(screen.get("duration_seconds") or 15))
    page = min(pages - 1, int(max(0.0, float(phase)) * pages / duration))
    return lines[page * 3:page * 3 + 3]

def _quote_lines(screen):
    """Keep attribution only when quote and author fit on one three-line page."""
    quote = _novelty_lines({"kind": "dad_joke", "joke": screen.get("quote") or ""})
    author = _novelty_lines({"kind": "dad_joke", "joke": "- " + str(screen.get("author") or "")})
    return quote + author if len(quote) + len(author) <= 3 else quote


def _quote_page(screen, phase):
    lines = _quote_lines(screen)
    if not lines:
        return []
    pages = (len(lines) + 2) // 3
    duration = max(1.0, float(screen.get("duration_seconds") or 30))
    page = min(pages - 1, int(max(0.0, float(phase)) * pages / duration))
    return lines[page * 3:page * 3 + 3]


WEEKLY_WEATHER_TEXT_SCALE = 1
WEEKLY_WEATHER_GLYPH_WIDTH = 3
WEEKLY_WEATHER_GLYPHS = {
    "0": (7, 5, 5, 5, 7), "1": (2, 6, 2, 2, 7),
    "2": (7, 1, 7, 4, 7), "3": (7, 1, 7, 1, 7),
    "4": (5, 5, 7, 1, 1), "5": (7, 4, 7, 1, 7),
    "6": (7, 4, 7, 5, 7), "7": (7, 1, 2, 2, 2),
    "8": (7, 5, 7, 5, 7), "9": (7, 5, 7, 1, 7),
    "S": (7, 4, 7, 1, 7), "U": (5, 5, 5, 5, 7),
    "N": (5, 7, 7, 7, 5), "R": (6, 5, 6, 5, 5),
    "I": (7, 2, 2, 2, 7), "E": (7, 4, 6, 4, 7),
    "T": (7, 2, 2, 2, 2), ":": (0, 4, 0, 4, 0),
    "/": (1, 1, 2, 4, 4), "~": (0, 2, 5, 0, 0),
    "C": (3, 4, 4, 4, 3), "-": (0, 0, 7, 0, 0),
}
WEATHER_FONT_WIDTH = 5
WEATHER_GAP = 1
HEADER_GAP = 4
HEADER_SLOT_WIDTH = DISPLAY_WIDTH - HEADER_SLOT_X
CALLING_SCROLL_SPEED = 20.0
CALLING_SCROLL_GAP = 28
MIN_CALLING_SCROLL_SPEED = 10.0
MAX_CALLING_SCROLL_SPEED = 80.0
MIN_CALLING_SCROLL_GAP = 8
MAX_CALLING_SCROLL_GAP = 80
BIN_LORRY_SECONDS = 4.0
BIN_LORRY_SPEED = 64.0
BIN_LORRY_WIDTH = 84
BIN_LORRY_HEIGHT = 28
BIN_LORRY_Y = 6
RAIL_ORDINAL_X = 0
RAIL_TIME_X = 24
RAIL_DESTINATION_X = 63
RAIL_DESTINATION_TRACKING = 1
RAIL_PLATFORM_X = 154
RAIL_PLATFORM_WIDTH = 3 * WEATHER_FONT_WIDTH

WEATHER_SPRITE_ALIASES = {
    "clear_day": "sunny",
    "partly_cloudy_day": "partly_cloudy",
    "cloudy": "overcast",
    "storm": "thunderstorm",
}
WEATHER_SPRITE_PALETTE = (
    WEATHER_SPRITE_PALETTE_8 if MATRIX_BIT_DEPTH == 1
    else WEATHER_SPRITE_PALETTE_64
)
WEATHER_SPRITE_CHAR_INDEX = {".": 0, "Y": 1, "O": 2, "W": 3, "C": 4, "B": 5, "D": 6, "R": 7, "M": 8}


def _weather_sprite_rows(icon_name):
    name = WEATHER_SPRITE_ALIASES.get(icon_name, icon_name)
    name = name if name in WEATHER_SPRITES_14 else "cloudy"
    return WEATHER_SPRITES_14[name]


def _celestial_sprite_rows(icon_name):
    return WEATHER_CELESTIAL_21["moon" if icon_name == "clear_night" else "sun"]


def _weather_sprite_color(symbol, stale=False):
    if symbol == ".":
        return 0x000000
    return 0x0000FF if stale else WEATHER_SPRITE_PALETTE[symbol]


def _clip(value, width):
    return str(value or "")[:max(0, int(width or 0))]


def _queue_parts(ride):
    state = "{}m".format(ride.get("wait_minutes", 0)) if ride.get("open") else "CLOSED"
    return str(ride.get("name") or "Unknown"), state


def _queue_row(ride):
    name, state = _queue_parts(ride)
    name = _clip(name, 24)
    name = name + (" " * max(0, 24 - len(name)))
    state = (" " * max(0, 8 - len(state))) + state
    return (name + state)[-32:]


def _weather_text(weather):
    if not isinstance(weather, dict):
        return None
    value = weather.get("temperature_c")
    if value is None:
        return "--C"
    try:
        return "{}C".format(int(round(float(value))))
    except (TypeError, ValueError):
        return "--C"


def _weather_icon(weather):
    if not isinstance(weather, dict):
        return None, None
    return str(weather.get("icon") or "unknown"), None


def _rail_weather_key(weather):
    """Return only weather fields that affect visible rail pixels."""
    if not isinstance(weather, dict):
        return None
    icon_name, _ = _weather_icon(weather)
    return (_weather_text(weather), icon_name, bool(weather.get("stale")))


def _periodic_boundary_delta(within, boundary, cycle):
    """Return the positive delta to one edge in a repeating cycle."""
    delta = (float(boundary) % cycle) - within
    if delta <= 1e-6:
        delta += cycle
    return delta


def _next_departure_rows_boundary(elapsed, max_start, pause_seconds):
    """Find the next lower-row motion edge without allocating edge lists."""
    step = pause_seconds + DEPARTURE_SLIDE_SECONDS
    normal = (max_start + 1) * step
    reset_start = normal + DEPARTURE_RESET_GAP_SECONDS
    cycle = reset_start + DEPARTURE_RESET_SLIDE_SECONDS
    within = max(0.0, float(elapsed or 0)) % cycle
    nearest = cycle - within
    delta = _periodic_boundary_delta(within, normal, cycle)
    if delta < nearest:
        nearest = delta
    delta = _periodic_boundary_delta(within, reset_start, cycle)
    if delta < nearest:
        nearest = delta
    for index in range(max_start + 1):
        edge = index * step + pause_seconds
        delta = _periodic_boundary_delta(within, edge, cycle)
        if delta < nearest:
            nearest = delta
        delta = _periodic_boundary_delta(
            within, edge + DEPARTURE_SLIDE_SECONDS, cycle
        )
        if delta < nearest:
            nearest = delta
    return nearest


def _next_calling_marquee_boundary(elapsed, travel, cycle):
    """Find the next marquee edge without allocating a boundary collection."""
    within = max(0.0, float(elapsed or 0)) % cycle
    nearest = cycle - within
    delta = _periodic_boundary_delta(within, travel, cycle)
    if delta < nearest:
        nearest = delta
    return nearest


def _header_content_right(screen):
    return max(0, (STALE_X if screen.get("stale") else HEADER_SLOT_X) - HEADER_GAP)


def _right_aligned_x(text, right_edge):
    return max(0, int(right_edge) - len(str(text or "")) * WEATHER_FONT_WIDTH)


def _left_text(text, right_edge):
    return _clip(text, max(0, int(right_edge) // WEATHER_FONT_WIDTH))


def _fit_text_pixels(text, width):
    return _clip(text, max(0, int(width) // WEATHER_FONT_WIDTH))


# A 128x32 half-panel fits two event-title lines below its header.
SCOUTS_INTRO_SLIDE_SECONDS = 4.8
SCOUTS_INTRO_HOLD_SECONDS = 2.4
SCOUTS_INTRO_DURATION_SECONDS = SCOUTS_INTRO_SLIDE_SECONDS + SCOUTS_INTRO_HOLD_SECONDS
SCOUTS_FLEUR_X_OFFSET = -5  # Align the logo's first visible pixel with the left edge.
# Advance one subtle hue step every 200ms: a 9.6s seamless colour cycle.
SCOUTS_FLEUR_GRADIENT_STEP_SECONDS = 0.20
SCOUTS_FLEUR_GRADIENT_BANDS = 10
SCOUTS_FLEUR_GRADIENT_SPACING = 4
# Quantised directly from the user's purple Scouts fleur-de-lis outline.
# X is a foreground LED; '.' is transparent (white source background removed).
# Compact horizontal gradient bands are assigned when the scene is built.
SCOUTS_FLEUR_ROWS = (
    "...................XX...................",
    "..................XXXX..................",
    ".................XXXXXX.................",
    "................XX....XX................",
    "...............XX......XX...............",
    "...............XX......XX...............",
    "...............X........X...............",
    "..............XX........XX..............",
    ".......XXXXX...XX......XX...XXXXX.......",
    "......XXXXXXX..XX......XX..XXXXXXX......",
    ".....XXX....XX.XX......XX.XX....XXX.....",
    ".....XX......XX.XX....XX.XX......XX.....",
    ".....XX......XX.XX....XX.XX......XX.....",
    ".....X........XX.XX..XX.XX........X.....",
    "..............XX.XX..XX.XX..............",
    "........................................",
    "...........XXXXXXXXXXXXXXXXXX...........",
    "...........XXXXXXXXXXXXXXXXXX...........",
    "........................................",
    ".................XX..XX.................",
    ".................XX..XX.................",
    "................XX....XX................",
    "................XX....XX................",
    "................XXX..XXX................",
    ".................XXXXXX.................",
    "...................XX...................",
)
# Static 48-step colour wheel for predictable low-GC CircuitPython updates.
SCOUTS_FLEUR_GRADIENT_WHEEL = (
    0x9719FA, 0xB319FA, 0xCF19FA, 0xEB19FA, 0xFA19EC, 0xFA19D0, 0xFA19B4, 0xFA1998,
    0xFA197C, 0xFA1960, 0xFA1944, 0xFA1928, 0xFA2619, 0xFA4319, 0xFA5F19, 0xFA7B19,
    0xFA9719, 0xFAB319, 0xFACF19, 0xFAEB19, 0xECFA19, 0xD0FA19, 0xB4FA19, 0x98FA19,
    0x7CFA19, 0x60FA19, 0x44FA19, 0x28FA19, 0x19FA26, 0x19FA43, 0x19FA5F, 0x19FA7B,
    0x19FA97, 0x19FAB3, 0x19FACF, 0x19FAEB, 0x19ECFA, 0x19D0FA, 0x19B4FA, 0x1998FA,
    0x197CFA, 0x1960FA, 0x1944FA, 0x1928FA, 0x2619FA, 0x4319FA, 0x5F19FA, 0x7B19FA,
)
SCOUTS_FLEUR_PALETTE = (0x000000,) + tuple(
    SCOUTS_FLEUR_GRADIENT_WHEEL[(index * SCOUTS_FLEUR_GRADIENT_SPACING) %
                                len(SCOUTS_FLEUR_GRADIENT_WHEEL)]
    for index in range(SCOUTS_FLEUR_GRADIENT_BANDS)
)
SCOUTS_COLUMN_TITLE_CHARS = 21


def scouts_event_when(event):
    """Render only the display-safe ICS date and time."""
    if not isinstance(event, dict):
        return ""
    date = str(event.get("date_text") or "")[:5]
    time = "ALL DAY" if event.get("all_day") else str(event.get("time_text") or "")[:5]
    return (date + " " + time).strip()


def scouts_event_title_lines(title, width=SCOUTS_COLUMN_TITLE_CHARS):
    """Word-wrap event text across two bounded LED-font lines."""
    text = " ".join(str(title or "").upper().split())
    if not text:
        return ("", "")
    if len(text) <= width:
        return (text, "")
    cutoff = text.rfind(" ", 0, width + 1)
    if cutoff < width // 2:
        cutoff = width
    first = text[:cutoff].rstrip()
    second = text[cutoff:].strip()
    if len(second) > width:
        second = second[:max(0, width - 3)].rstrip() + "..."
    return (first, second)


def _weather_column_bounds(index, display_width=DISPLAY_WIDTH):
    """Return integer seven-column bounds without accumulating rounding error."""
    left = (int(index) * int(display_width)) // 7
    right = ((int(index) + 1) * int(display_width)) // 7
    return left, right


def _weekly_temperature_text(value):
    try:
        rounded = int(round(float(value)))
    except (TypeError, ValueError):
        return "--C"
    return "{}C".format(rounded)


def _weekly_weather_layout(days, display_width=DISPLAY_WIDTH):
    """Build renderer-neutral positions for up to seven forecast days."""
    if not isinstance(days, (list, tuple)):
        return []
    layout = []
    for index, raw_day in enumerate(days[:7]):
        day = raw_day if isinstance(raw_day, dict) else {}
        left, right = _weather_column_bounds(index, display_width)
        width = right - left
        weekday = _fit_text_pixels(str(day.get("weekday") or "").upper()[:3], width)
        maximum = _weekly_temperature_text(day.get("temperature_max_c"))
        icon_width = WEATHER_FORECAST_ICON_SIZE
        maximum_width = len(maximum) * (WEEKLY_WEATHER_GLYPH_WIDTH + 1) * WEEKLY_WEATHER_TEXT_SCALE
        icon_name, _ = _weather_icon(day)

        def centered_x(text, pixel_width):
            return left + max(0, (width - pixel_width) // 2)

        layout.append({
            "index": index,
            "left": left,
            "right": right,
            "weekday": weekday,
            "weekday_x": centered_x(weekday, len(weekday) * WEATHER_FONT_WIDTH),
            "icon_name": icon_name,
            "sprite_rows": _weather_sprite_rows(icon_name),
            "icon_x": centered_x("", icon_width),
            "max_text": maximum,
            "max_x": left + max(0, (width - maximum_width) // 2),
            "icon_width": icon_width,
        })
    return layout


def _sun_weather_progress(phase):
    """Return the bounded entry-animation progress for the solar icons."""
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    return min(1.0, elapsed / SUN_WEATHER_ANIMATION_SECONDS)


def _sun_weather_animation_active(phase):
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    return elapsed < SUN_WEATHER_TOTAL_ANIMATION_SECONDS


def _sun_weather_local_phase(icon_name, phase):
    """Return the phase for one solar event in the sequential animation."""
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    if icon_name == "clear_night":
        elapsed -= SUN_WEATHER_ANIMATION_SECONDS
    return min(SUN_WEATHER_ANIMATION_SECONDS, max(0.0, elapsed))


def _bin_collection_footer_x(screen, phase, clock_date=""):
    """Slide the lorry in, then keep the lorry and clipped footer parked."""
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    if elapsed < BIN_LORRY_SECONDS:
        return _bin_lorry_x(elapsed)
    return 0


def _bin_collection_motion_state(screen, phase):
    """Report only the lorry entrance as animation; the completed footer parks."""
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    if elapsed < BIN_LORRY_SECONDS:
        return True, max(0.05, BIN_LORRY_SECONDS - elapsed)
    return False, None


def _bin_collection_lorry_kind(screen):
    """Choose the matching recycling lorry for the next collection."""
    items = screen.get("collections") or []
    ids = " ".join(str(item.get("id") or "").lower() for item in items)
    labels = " ".join(str(item.get("label") or "").lower() for item in items)
    return "paper" if "paper" in ids or "paper" in labels else "plastic_glass"


def _date_ordinal(value):
    """Convert a strict YYYY-MM-DD date to a Gregorian day number."""
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        return None
    if not (value[:4].isdigit() and value[5:7].isdigit() and value[8:10].isdigit()):
        return None
    try:
        year, month, day = int(value[:4]), int(value[5:7]), int(value[8:10])
    except ValueError:
        return None
    if year < 1 or not 1 <= month <= 12:
        return None
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    month_lengths = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    if not 1 <= day <= month_lengths[month - 1]:
        return None
    previous_year = year - 1
    days = previous_year * 365 + previous_year // 4 - previous_year // 100 + previous_year // 400
    days += sum(month_lengths[:month - 1]) + day - 1
    return days


def _bin_collection_due_label(collection_date, today):
    due_day = _date_ordinal(collection_date)
    today_day = _date_ordinal(today)
    if due_day is None or today_day is None:
        return "DUE DATE UNKNOWN"
    days_until = due_day - today_day
    if days_until < 0:
        return "OVERDUE"
    if days_until == 0:
        return "DUE TODAY"
    if days_until == 1:
        return "DUE IN 1 DAY"
    return "DUE IN {} DAYS".format(days_until)


def _bin_lorry_x(phase):
    """Slide a compact refuse lorry across the board from right to left."""
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    return int(round(DISPLAY_WIDTH - elapsed * BIN_LORRY_SPEED))


def _format_sun_time(value):
    """Keep the time separator visible and normalize compact HHMM values."""
    text = str(value or "--:--")
    if len(text) == 4 and text.isdigit():
        return text[:2] + ":" + text[2:]
    return text


def _sun_weather_icon_y(icon_name, phase):
    """Slide sunrise upward and sunset downward to their shared resting row."""
    progress = _sun_weather_progress(_sun_weather_local_phase(icon_name, phase))
    # Smoothstep eases the icons into their final row instead of moving at a
    # constant speed and stopping abruptly. The clamped endpoint remains on
    # the panel for the rest of this screen's duration.
    progress = progress * progress * (3.0 - 2.0 * progress)
    if icon_name == "clear_day":
        start_y = SUN_WEATHER_RISE_START_Y
    elif icon_name == "clear_night":
        start_y = SUN_WEATHER_SET_START_Y
    else:
        return SUN_WEATHER_ICON_Y
    rest_y = SUN_WEATHER_ICON_Y
    return int(round(start_y + (rest_y - start_y) * progress))


def _sun_weather_color_progress(phase):
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    progress = min(1.0, elapsed / SUN_WEATHER_COLOR_SECONDS)
    return progress * progress * (3.0 - 2.0 * progress)


def _sun_weather_rise_label_color(index, phase, stale=False):
    if stale:
        return 0x777777
    progress = _sun_weather_color_progress(_sun_weather_local_phase("clear_day", phase))
    yellow_letters = min(7, int(progress * 8))
    return 0xFFFF00 if index < yellow_letters else 0x0000FF


def _sun_weather_set_label_color(index, phase, stale=False):
    progress = _sun_weather_color_progress(_sun_weather_local_phase("clear_night", phase))
    # Reveal one additional sunset letter at a time from yellow to blue.
    blue_letters = min(6, int(progress * 7))
    if index < blue_letters:
        return 0x777777 if stale else 0x0000FF
    return 0x777777 if stale else 0xFFAA00


def _today_weather_layout(blocks, display_width=DISPLAY_WIDTH):
    """Build six rolling four-hour Weather columns beginning with Now."""
    if not isinstance(blocks, (list, tuple)):
        return []
    layout = []
    for index, raw_block in enumerate(blocks[:6]):
        block = raw_block if isinstance(raw_block, dict) else {}
        left = (index * int(display_width)) // 6
        right = ((index + 1) * int(display_width)) // 6
        width = right - left
        label = str(block.get("label") or "")[:5]
        temperature = _weekly_temperature_text(block.get("temperature_c"))
        icon_name, _ = _weather_icon(block)
        icon_width = WEATHER_FORECAST_ICON_SIZE
        temp_width = len(temperature) * (WEEKLY_WEATHER_GLYPH_WIDTH + 1)
        layout.append({
            "left": left,
            "right": right,
            "label": label,
            "label_x": left + max(0, (width - len(label) * WEATHER_FONT_WIDTH) // 2),
            "icon_name": icon_name,
            "sprite_rows": _weather_sprite_rows(icon_name),
            "icon_x": left + max(0, (width - icon_width) // 2),
            "icon_width": icon_width,
            "temp_text": temperature,
            "temp_x": left + max(0, (width - temp_width) // 2),
        })
    return layout


def _calling_segments(text, x, gap):
    """Return clipped station-label segments that cannot overwrite the prefix."""
    text = str(text or "")
    stations = text[len(CALLING_LABEL):] if text.startswith(CALLING_LABEL) else text
    station_width = len(stations) * WEATHER_FONT_WIDTH
    prefix_width = len(CALLING_LABEL) * WEATHER_FONT_WIDTH
    segments = []
    for candidate_x in (int(x), int(x) + station_width + int(gap)):
        if candidate_x >= DISPLAY_WIDTH or candidate_x + station_width <= prefix_width:
            continue
        drop = max(0, (prefix_width - candidate_x + WEATHER_FONT_WIDTH - 1) // WEATHER_FONT_WIDTH)
        visible_x = candidate_x + drop * WEATHER_FONT_WIDTH
        visible = stations[drop:]
        visible = visible[:max(0, (DISPLAY_WIDTH - visible_x) // WEATHER_FONT_WIDTH)]
        if visible:
            segments.append((visible_x, visible))
    return segments


def _bounded_number(value, default, minimum, maximum):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = float(default)
    return min(float(maximum), max(float(minimum), number))


def _station_scroll_settings(screen):
    if CALLING_SCROLL_SPEED_OVERRIDE is not None:
        try:
            # The board-local experiment intentionally sits outside the
            # admin-configured minimum, so do not clamp it back to 10 px/s.
            speed = max(1.0, float(CALLING_SCROLL_SPEED_OVERRIDE))
        except (TypeError, ValueError):
            speed = CALLING_SCROLL_SPEED
    else:
        speed = _bounded_number(
            screen.get("station_scroll_speed"),
            CALLING_SCROLL_SPEED,
            MIN_CALLING_SCROLL_SPEED,
            MAX_CALLING_SCROLL_SPEED,
        )
    gap = int(round(_bounded_number(
        screen.get("station_list_spacing"),
        CALLING_SCROLL_GAP,
        MIN_CALLING_SCROLL_GAP,
        MAX_CALLING_SCROLL_GAP,
    )))
    return speed, gap


def _cached_calling_x(phase, station_width, speed, calling_seconds):
    """Calculate the production calling position with integer timing math."""
    try:
        speed_int = int(speed)
        phase_ms = int(max(0.0, float(phase or 0)) * 1000.0)
        calling_ms = int(max(0.1, float(calling_seconds)) * 1000.0)
    except (TypeError, ValueError):
        return None
    if speed_int <= 0 or speed_int != speed or calling_ms <= 0:
        return None
    prefix_width = len(CALLING_LABEL) * WEATHER_FONT_WIDTH
    travel_ms = ((DISPLAY_WIDTH - prefix_width + int(station_width)) * 1000 + speed_int - 1) // speed_int
    within_ms = (phase_ms % calling_ms) % (travel_ms + int(CALLING_MARQUEE_PAUSE_SECONDS * 1000))
    if within_ms >= travel_ms:
        return prefix_width - int(station_width)
    return DISPLAY_WIDTH - (within_ms * speed_int) // 1000


def _header_item_state(phase, weather):
    """Keep the clock in the header; weather is shown on forecast screens."""
    return "clock", 0


def _header_slide_active(phase, weather):
    """The clock/weather slot switches at rest and has no moving interval."""
    return False


def _header_next_boundary_seconds(phase, weather):
    return 60.0


def _rail_columns(service, ordinal=1):
    return (
        ordinal_label(ordinal),
        _clip(service.get("time", "--:--"), 5),
        str(service.get("destination") or "Unknown"),
        ("P" + str(service.get("platform", "-")))[:3],
        service_status_text(service),
    )


def _rgb_tuple(color):
    return ((color >> 16) & 0xFF, (color >> 8) & 0xFF, color & 0xFF)


def _agenda_state(screen, phase):
    events = screen.get("events") or []
    visible = max(1, int(screen.get("viewport_size") or AGENDA_VISIBLE_ROWS))
    page_seconds = screen.get("page_seconds") or 5
    start, progress = agenda_scroll_state(phase, len(events), page_seconds, visible)
    return events, visible, start, progress


def _calendar_due_layout(screen, clock_date, clock_time):
    """Keep the legacy header countdown for non-Todoist calendar feeds."""
    if screen.get("kind") != "calendar_agenda" or screen.get("source") in ("todoist", "cubs_ics"):
        return "", 0
    events = screen.get("events") or []
    if not events:
        return "", 0
    text = calendar_due_text(events[0], clock_date, clock_time)
    if not text:
        return "", 0
    right_edge = (STALE_X if screen.get("stale") else HEADER_SLOT_X) - HEADER_GAP
    return text, max(0, right_edge - len(text) * WEATHER_FONT_WIDTH)



def _lesson_layout(screen):
    """Return compact London-local rows and small activity pictograms."""
    from screen_client import _is_london_bst, _shift_date
    layout = []
    sessions = screen.get("sessions") or []
    for index, session in enumerate(sessions):
        base = 0 if len(sessions) == 2 and index == 0 else (128 if len(sessions) == 2 else 52)
        stamp = session["starts_at"]
        year, month, day = int(stamp[:4]), int(stamp[5:7]), int(stamp[8:10])
        hour, minute = int(stamp[11:13]), int(stamp[14:16])
        suffix = stamp[-6:]
        offset = 0 if stamp.endswith("Z") else (int(suffix[1:3]) * 60 + int(suffix[4:6])) * (1 if suffix[0] == "+" else -1)
        days, utc_minutes = divmod(hour * 60 + minute - offset, 1440)
        utc_date = _shift_date(year, month, day, days)
        bst = _is_london_bst(utc_date[0], utc_date[1], utc_date[2], utc_minutes // 60)
        days, local_minutes = divmod(utc_minutes + (60 if bst else 0), 1440)
        local_date = _shift_date(utc_date[0], utc_date[1], utc_date[2], days)
        local = (local_date[0], local_date[1], local_date[2], local_minutes // 60, local_minutes % 60)
        date = "{:04d}-{:02d}-{:02d}".format(local[0], local[1], local[2])
        day = _today_date_label(date).split()[0][:3]
        color = 0x39C5FF if session["id"] == "swimming" else 0xFFB449
        label = "SWIMMING" if session["id"] == "swimming" else "TRAMPOLINE"
        layout.append((session["id"], base, label, "{} {:02d}/{:02d} {:02d}:{:02d}".format(day, local[2], local[1], local[3], local[4]), color))
    return layout


def _lesson_icon_pixels(kind):
    # 13x13, recognizable at native matrix resolution.
    rows = ("....###......", "....###......", ".....#.......", "..#######....", ".#...#...##..", "......###....", ".............", "#..#..#..#..#", ".##.##.##.##.") if kind == "swimming" else (
        ".....###.....", ".....###.....", "......#......", "..#########..", ".....#.#.....", "....#...#....", ".............", ".###########.", "...#.....#...")
    return [(x, y) for y, row in enumerate(rows) for x, pixel in enumerate(row) if pixel == "#"]

def _today_lines(screen, clock_time, clock_date):
    weather = screen.get("weather") or {}
    temperature = weather.get("temperature_c")
    temperature = "--C" if temperature is None else "{}C".format(int(round(temperature)))
    return ["{}   {}".format(clock_time, temperature), _today_date_label(clock_date)]


def _today_date_label(clock_date):
    """Format an ISO date as a UK weekday and day/month/year label."""
    value = str(clock_date or "")
    try:
        year, month, day = [int(part) for part in value[:10].split("-")]
        # Gregorian weekday calculation; 0 is Sunday.
        offsets = (0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4)
        adjusted_year = year - (1 if month < 3 else 0)
        weekday = (adjusted_year + adjusted_year // 4 - adjusted_year // 100
                   + adjusted_year // 400 + offsets[month - 1] + day) % 7
        names = ("SUNDAY", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY")
        return "{} {:02d}/{:02d}/{:04d}".format(names[weekday], day, month, year)
    except (ValueError, IndexError, TypeError):
        return value[:42]


def _today_compact_date_label(clock_date):
    """Return a compact UK date with the full weekday name."""
    full_label = _today_date_label(clock_date)
    parts = full_label.split()
    if len(parts) != 2 or "/" not in parts[1]:
        return full_label[:10]
    try:
        day, month, _year = parts[1].split("/")
        month_name = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
                      "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")[int(month) - 1]
        return "{} {} {}".format(parts[0], day, month_name)
    except (ValueError, IndexError):
        return full_label[:10]


def _today_date_position(date_label, clock_time):
    date_width = _today_date_width(len(date_label))
    left = TODAY_HEADER_ICON_X + TODAY_HEADER_ICON_SIZE + 1
    right = max(0, DISPLAY_WIDTH - len(clock_time) * 6 * TODAY_TIME_SCALE + 10)
    return left + max(0, (right - left - date_width) // 2)


def _today_date_width(character_count):
    return max(1, (character_count - 1) * TODAY_DATE_CHAR_ADVANCE + 6 * TODAY_DATE_SCALE)


def _today_date_sweep_position(phase, width):
    """A constant-speed front; consecutive sweeps overlap at the date edges."""
    try:
        elapsed = max(0.0, float(phase or 0))
    except (TypeError, ValueError):
        elapsed = 0.0
    return elapsed * width / TODAY_DATE_COLOR_CYCLE_SECONDS


def _today_date_column_state(position, width, x):
    distance = position - x
    if distance < 0:
        return 0  # Initial white, before the first front arrives.
    cycle = int(distance // width)
    blend = min(TODAY_DATE_BLEND_WIDTH, int(distance - cycle * width))
    return 1 + cycle * (TODAY_DATE_BLEND_WIDTH + 1) + blend


def _today_date_blend_color(state):
    if state == 0:
        return 0xFFFFFF
    cycle, blend = divmod(state - 1, TODAY_DATE_BLEND_WIDTH + 1)
    old = 0xFFFFFF if cycle == 0 else TODAY_DATE_COLORS[(cycle - 1) % len(TODAY_DATE_COLORS)]
    new = TODAY_DATE_COLORS[cycle % len(TODAY_DATE_COLORS)]
    color = 0
    for shift in (16, 8, 0):
        first, last = (old >> shift) & 255, (new >> shift) & 255
        channel = (first * (TODAY_DATE_BLEND_WIDTH - blend) + last * blend) // TODAY_DATE_BLEND_WIDTH
        color |= channel << shift
    return color


def _today_date_pixel_color(color, x, y):
    """Fixed ordered dithering, expressed in the panel's one-bit RGB gamut."""
    threshold = (TODAY_DATE_DITHER[(y & 3) * 4 + (x & 3)] * 2 + 1) * 255
    return ((0xFF0000 if ((color >> 16) & 255) * 32 > threshold else 0)
            | (0x00FF00 if ((color >> 8) & 255) * 32 > threshold else 0)
            | (0x0000FF if (color & 255) * 32 > threshold else 0))


HP_PRINTER_COLORS = (0x000000, 0x00AAFF, 0xFFFFFF, 0x777777, 0x66CCFF, 0x00FF00)


# 10x10 pixel-art silhouettes, doubled to 20x20 on the physical board.
ENERGY_FUEL_ICONS = (
    (4, 0xFFFF00, (24, 56, 112, 224, 510, 60, 120, 112, 224, 128)),
    (132, 0x00AAFF, (16, 48, 56, 120, 250, 508, 478, 975, 903, 510)),
)
_ENERGY_ICON_ASSETS = None
_BLACK_MASK_ASSETS = {}
_BLACK_MASK_ASSET_LIMIT = 16
_TIMER_SPRITE_ASSETS = {}
_TIMER_SPRITE_ASSET_LIMIT = 32
_WEATHER_ICON_ASSETS = {}
_WEATHER_ICON_ASSET_LIMIT = 48
_CHRISTMAS_SLEIGH_ASSET = None


def _christmas_sleigh_asset(displayio):
    """Return the shared immutable indexed sleigh bitmap and palette."""
    global _CHRISTMAS_SLEIGH_ASSET
    if _CHRISTMAS_SLEIGH_ASSET is None:
        bitmap = displayio.Bitmap(
            CHRISTMAS_SLEIGH_WIDTH, CHRISTMAS_SLEIGH_HEIGHT,
            len(CHRISTMAS_SLEIGH_PALETTE_INDEX),
        )
        palette = displayio.Palette(len(CHRISTMAS_SLEIGH_PALETTE_INDEX))
        palette[0] = 0x000000
        palette.make_transparent(0)
        for key, index in CHRISTMAS_SLEIGH_PALETTE_INDEX.items():
            if key != ".":
                red, green, blue = CHRISTMAS_SLEIGH_PALETTE[key]
                palette[index] = (red << 16) | (green << 8) | blue
        draw_christmas_sleigh_indexed(
            bitmap, 0, 0, CHRISTMAS_SLEIGH_WIDTH, CHRISTMAS_SLEIGH_HEIGHT
        )
        _CHRISTMAS_SLEIGH_ASSET = (bitmap, palette)
    return _CHRISTMAS_SLEIGH_ASSET


def _weather_icon_asset(displayio, rows, stale=False, size=None, stale_gray=False):
    """Return bounded shared indexed art for immutable weather icon variants."""
    rows = tuple(rows)
    source_height = len(rows)
    source_width = len(rows[0]) if rows else 1
    width = source_width if size is None else int(size)
    height = source_height if size is None else int(size)
    stale = bool(stale)
    stale_gray = bool(stale_gray)
    key = (rows, stale, width, height, stale_gray)
    asset = _WEATHER_ICON_ASSETS.get(key)
    if asset is not None:
        return asset
    bitmap = displayio.Bitmap(width, height, 9)
    palette = displayio.Palette(9)
    palette[0] = 0x000000
    palette.make_transparent(0)
    for symbol, color_index in WEATHER_SPRITE_CHAR_INDEX.items():
        if symbol != ".":
            palette[color_index] = (
                0x777777 if stale and stale_gray
                else _weather_sprite_color(symbol, stale)
            )
    for y in range(height):
        source_row = rows[y * source_height // height]
        for x in range(width):
            bitmap[x, y] = WEATHER_SPRITE_CHAR_INDEX[
                source_row[x * source_width // width]
            ]
    asset = (bitmap, palette)
    if len(_WEATHER_ICON_ASSETS) < _WEATHER_ICON_ASSET_LIMIT:
        _WEATHER_ICON_ASSETS[key] = asset
    return asset


def _timer_sprite_asset(displayio, rows, colors, symbols, scale):
    """Return a bounded shared immutable bitmap/palette pair for timer art."""
    def freeze(value):
        if isinstance(value, dict):
            return tuple(sorted((freeze(key), freeze(item)) for key, item in value.items()))
        if isinstance(value, (tuple, list)):
            return tuple(freeze(item) for item in value)
        return value

    rows = tuple(rows)
    colors = tuple(colors)
    symbols = dict(symbols)
    scale = int(scale)
    key = (rows, freeze(colors), freeze(symbols), scale)
    asset = _TIMER_SPRITE_ASSETS.get(key)
    if asset is not None:
        return asset

    width = max(len(row) for row in rows) * scale
    bitmap = displayio.Bitmap(width, len(rows) * scale, len(colors))
    palette = displayio.Palette(len(colors))
    for index, color in enumerate(colors):
        palette[index] = color
    palette.make_transparent(0)
    for dy, row in enumerate(rows):
        for dx, char in enumerate(row):
            code = symbols[char]
            if code:
                for yy in range(scale):
                    for xx in range(scale):
                        bitmap[dx * scale + xx, dy * scale + yy] = code
    asset = (bitmap, palette)
    if len(_TIMER_SPRITE_ASSETS) < _TIMER_SPRITE_ASSET_LIMIT:
        _TIMER_SPRITE_ASSETS[key] = asset
    return asset


def _black_mask_asset(displayio, width, height):
    """Return a shared opaque black bitmap and palette for a known geometry."""
    key = (int(width), int(height))
    asset = _BLACK_MASK_ASSETS.get(key)
    if asset is not None:
        return asset
    bitmap = displayio.Bitmap(key[0], key[1], 2)
    palette = displayio.Palette(2)
    palette[0] = 0x000000
    palette[1] = 0x000000
    asset = (bitmap, palette)
    if len(_BLACK_MASK_ASSETS) < _BLACK_MASK_ASSET_LIMIT:
        _BLACK_MASK_ASSETS[key] = asset
    return asset


def _energy_icon_pixels_local(icon_index):
    """Yield one immutable 20x20 doubled icon using its original palette index."""
    _, _, rows = ENERGY_FUEL_ICONS[icon_index]
    for row, bits in enumerate(rows):
        for column in range(10):
            if bits & (1 << (9 - column)):
                for dy in range(2):
                    for dx in range(2):
                        yield column * 2 + dx, row * 2 + dy


def _energy_icon_assets(displayio):
    """Return shared, tightly-cropped indexed art for both fixed energy icons."""
    global _ENERGY_ICON_ASSETS
    if _ENERGY_ICON_ASSETS is None:
        assets = []
        for icon_index, (x, color, _) in enumerate(ENERGY_FUEL_ICONS):
            bitmap = displayio.Bitmap(20, 20, 2)
            for pixel_x, pixel_y in _energy_icon_pixels_local(icon_index):
                bitmap[pixel_x, pixel_y] = 1
            palette = displayio.Palette(2)
            palette[0] = 0
            palette.make_transparent(0)
            palette[1] = color
            assets.append((bitmap, palette, x))
        _ENERGY_ICON_ASSETS = tuple(assets)
    return _ENERGY_ICON_ASSETS


def _electricity_icon_pixels():
    """Yield physical pixels for the fixed yellow bolt and blue flame."""
    for x, color, rows in ENERGY_FUEL_ICONS:
        for row, bits in enumerate(rows):
            for column in range(10):
                if bits & (1 << (9 - column)):
                    for dy in range(2):
                        for dx in range(2):
                            yield x + column * 2 + dx, 9 + row * 2 + dy, color


def _electricity_layout(screen, now_epoch=None, view=None):
    """Two cycling usage-cost views on the 256x32 matrix."""
    if view not in ("today", "week"):
        cycle_seconds = max(4, int(screen.get("duration_seconds", 60)) // 2)
        view = "today" if now_epoch is None or int(now_epoch // cycle_seconds) % 2 == 0 else "week"
    period = "today" if view == "today" else "week"
    heading = ("TODAY" if period == "today" else "THIS WEEK") + (
        " COST" if screen.get("costs_include_standing_charge") is True else " USAGE"
    )
    layout = [(heading, 0xFFFFFF, 2, 0, 1)]
    if period == "today":
        power_status = electricity_metric_status(screen, "power_w", now_epoch)
        power = screen.get("power_w")
        power_text = "NOW N/A" if power_status == "unavailable" else "NOW {:.2f}kW".format(power / 1000)
        if power_status != "unavailable" and "power_cost_gbp_per_hour" in screen:
            hourly_cost = screen["power_cost_gbp_per_hour"]
            power_text += " £?/h" if hourly_cost is None else " £{:.2f}/h".format(hourly_cost)
        layout.append((power_text, 0x00FFFF if power_status == "ok" else 0xFFAA00,
                       256 - len(power_text) * 6 - 2, 0, 1))
    budgets = screen.get("_energy_budgets")
    if not isinstance(budgets, dict):
        budgets = {}
    budget_period = "daily" if period == "today" else "weekly"
    for field, budget_field, x in (
        (period + "_electricity_cost_gbp", budget_period + "_electricity_budget_gbp", 28),
        (period + "_gas_cost_gbp", budget_period + "_gas_budget_gbp", 156),
    ):
        status = electricity_metric_status(screen, field, now_epoch)
        value = screen.get(field)
        budget = budgets.get(budget_field)
        if status == "unavailable":
            number = "?"
        else:
            number = "£{:.2f}".format(value)
            if len(number) > 15:
                number = "?"
                status = "unavailable"
        cents = int(value * 100 + 0.5) if status != "unavailable" else None
        budget_cents = int(budget * 100 + 0.5) if isinstance(budget, (int, float)) else None
        if status != "ok" or budget_cents is None or cents == budget_cents:
            ink = 0xFFAA00
        else:
            ink = 0x00FF00 if cents < budget_cents else 0xFF2020
        # Icons identify the fuels; only exceptional status text remains.
        detail = {"partial": "PART", "unavailable": "N/A"}.get(status, "")
        layout.append((detail, ink, x, 9, 1))
        scale = 2 if len(number) <= 8 else 1
        y = (17 if detail else 13) if scale == 2 else (21 if detail else 17)
        layout.append((number, ink, x, y, scale))
    return layout


def _hp_printer_layout(screen):
    """Shared physical-pixel layout; no network or allowance calculations."""
    remaining = screen.get("total_remaining")
    threshold = screen.get("low_threshold")
    reason = screen.get("reason")
    color = (0xFF2814 if remaining == 0 or reason == "exhausted" else
             0xFFAA00 if remaining is None or screen.get("stale") or
             threshold is not None and remaining <= threshold else 0x32DC5A)
    days = screen.get("days_to_cycle")
    delta = screen.get("delta_pages")
    daily = reason == "daily" or screen.get("kind") == "hp_printer"
    detail = (("RENEW TODAY" if days == 0 else "RENEW IN {}D".format(days))
              if type(days) is int and days >= 0 else "RENEW ?") if daily else (
        "+{} PRINTED".format(delta) if reason == "printed" and type(delta) is int else
        {"low_balance": "LOW ALLOWANCE", "exhausted": "PAGES EXHAUSTED",
         "overprint": "OVERPRINT", "renewed": "ALLOWANCE RENEWED",
         "correction": "BALANCE CORRECTED", "rollover_adjusted": "ROLLOVER ADJUSTED",
         "allowance_adjusted": "ALLOWANCE ADJUSTED"}.get(reason, "ALLOWANCE UPDATED"))
    if len(detail) > 20:
        detail = "PAGES PRINTED" if reason == "printed" else "ALLOWANCE UPDATED"
    title = "HP INSTANT INK" + (" STALE" if screen.get("stale") else "")
    layout = [(title, 0x00AAFF, 28, 0, 1),
              (detail, color if reason in ("low_balance", "exhausted", "overprint") else 0xFFFFFF,
               255 - len(detail) * 6, 0, 1)]
    for name, value, ink, x in (
        ("MONTHLY", screen.get("monthly_remaining"), 0x40A0FF, 28),
        ("ROLLOVER", screen.get("rollover_remaining"), 0xE040D0, 106),
        ("TOTAL LEFT", remaining, color, 185),
    ):
        number = "?" if value is None else str(value)
        if len(number) > 11:
            number = "?"
        layout.append((name, ink, x, 10, 1))
        layout.append((number, ink, x, 18 if len(number) <= 5 else 21,
                       2 if len(number) <= 5 else 1))
    return layout


def _hp_printer_pixels(pixel, paper_height):
    """Draw a small printer with a progressively emerging sheet."""
    def rect(x, y, width, height, index):
        for dy in range(y, y + height):
            for dx in range(x, x + width):
                pixel(dx, dy, index)
    rect(6, 3, 13, 9, 2)
    rect(8, 5, 9, 1, 3)
    rect(8, 7, 9, 1, 3)
    rect(2, 10, 21, 13, 1)
    rect(4, 12, 17, 2, 4)
    rect(17, 15, 3, 2, 5)
    rect(5, 19, 15, 3, 0)
    if paper_height:
        height = paper_height + 3
        rect(7, 20, 11, height, 2)
        for y in range(23, 20 + height, 2):
            rect(9, y, 7 if y < 27 else 5, 1, 3)


TIMER_MULTI_COLORS_2BIT = (
    0x000000, 0xFFFFFF, 0xFFAA00, 0x0000AA,
    0xFF5555, 0x00AAFF, 0xAA00AA, 0x00AA00,
    0x000055, 0x55AAFF, 0x555555, 0xAAAAAA,
    0xFF55AA, 0x55FFAA, 0xAAFFFF, 0xFF0000,
)
TIMER_MULTI_COLOR_INDEX = {
    0x000000: 0, 0xFFFFFF: 1, 0xFFAA00: 2, 0x0000AA: 3,
    0xFF5555: 4, 0x00AAFF: 5, 0xAA00AA: 6, 0x00AA00: 7,
    0x000055: 8, 0x55AAFF: 9, 0x555555: 10, 0xAAAAAA: 11,
    0xFF55AA: 12, 0x55FFAA: 13, 0xAAFFFF: 14, 0xFF0000: 15,
}


def _multi_timer_put(bitmap, x, y, index):
    if 0 <= x < DISPLAY_WIDTH and 0 <= y < 32:
        bitmap[x, y] = index


def _multi_timer_clear(bitmap, x, y, width, height):
    for yy in range(max(0, y), min(32, y + height)):
        for xx in range(max(0, x), min(DISPLAY_WIDTH, x + width)):
            bitmap[xx, yy] = 0


def _multi_timer_caption(bitmap, text, x, y, max_chars, color=1):
    caption = timer_caption(text, max_chars)
    for ci, char in enumerate(caption):
        for yy, row in enumerate(CAPTION_GLYPHS[char]):
            for xx, bit in enumerate(row):
                if bit == "1":
                    _multi_timer_put(bitmap, x + ci * 4 + xx, y + yy, color)


def _multi_timer_clock(bitmap, text, x, y, color=1):
    for ci, char in enumerate(text):
        for yy, row in enumerate(CLOCK_FONT[char]):
            for xx, bit in enumerate(row):
                if bit == "1":
                    _multi_timer_put(bitmap, x + ci * 4 + xx, y + yy, color)


class MatrixDisplay:
    def __init__(self, brightness_percent=100, steam_train_test=False):
        import displayio
        import framebufferio
        import rgbmatrix
        from adafruit_bitmap_font import bitmap_font
        from adafruit_display_text import label

        displayio.release_displays()
        matrix = rgbmatrix.RGBMatrix(
            width=DISPLAY_WIDTH,
            height=32,
            # Four chained 64x32 panels need refresh headroom. Two bits per
            # channel retain the board's text/status colours while matching
            # the MatrixPortal helper's flicker-resistant default.
            bit_depth=MATRIX_BIT_DEPTH,
            doublebuffer=True,
            addr_pins=board.MTX_ADDRESS[:4],
            **board.MTX_COMMON,
        )
        # Keep scene construction identical while issue #70 varies only the
        # framebuffer presentation strategy.
        if MATRIX_PRESENTATION_MODE not in ("target_fps", "immediate", "auto_refresh"):
            raise ValueError(
                "MATRIX_PRESENTATION_MODE must be target_fps, immediate, or auto_refresh"
            )
        self.presentation_mode = MATRIX_PRESENTATION_MODE
        self._rail_auto_refresh_override = False
        self.telemetry_enabled = MATRIX_TELEMETRY_ENABLED
        self.display = framebufferio.FramebufferDisplay(
            matrix,
            auto_refresh=self.presentation_mode == "auto_refresh",
        )
        self.steam_train_test = bool(steam_train_test)
        self.display.root_group = displayio.Group()
        self._last_present_refresh = None
        self._refresh_misses = 0
        self._rail_first_refresh_pending = False
        self._rail_build_started_ms = None
        self._diagnostic_group = None
        self._diagnostic_palette = None
        self._diagnostic_counter_label = None

        self._brightness = BrightnessState(brightness_percent)
        self._brightness_bitmap = displayio.Bitmap(DISPLAY_WIDTH, 32, 2)
        self._brightness_palette = displayio.Palette(2)
        self._brightness_palette[0] = 0x000000
        self._brightness_palette.make_transparent(0)
        self._brightness_palette[1] = 0x000000
        self._brightness_overlay = displayio.TileGrid(
            self._brightness_bitmap,
            pixel_shader=self._brightness_palette,
        )
        self._brightness_overlay_parent = None
        self._render_brightness_overlay()
        if MATRIX_SCENE_DIAGNOSTICS_ENABLED:
            self._scene_lifecycle_last_report = ticks_ms()
            self._scene_lifecycle_owner_ids = ()
            self._scene_lifecycle_evictions = 0
            self._scene_lifecycle_builds = 0
        self._static_kind = None

        self.label_type = label.Label
        self.font = bitmap_font.load_font("/font5x7.pcf")

        # Low-overhead aggregate metrics for the physical-board comparison.
        now = ticks_ms()
        self._stats_started = now
        self._stats_last_report = now
        self._stats_heap_start = self._heap_free()
        self._stats_changes = 0
        self._stats_refresh_attempts = 0
        self._stats_refresh_successes = 0
        self._stats_refresh_failures = 0
        self._stats_last_success = None
        self._stats_interval_min = None
        self._stats_interval_max = None
        self._stats_interval_total = 0.0
        self._stats_interval_count = 0
        self._stats_animation_ticks = 0
        self._stats_todoist_ticks = 0
        self._stats_todoist_changed = 0
        self._stats_rail_ticks = 0
        self._stats_rail_changed = 0
        self._stats_update_total = 0.0
        self._stats_update_max = 0.0
        self._stats_refresh_total = 0.0
        self._stats_refresh_max = 0.0
        self._stats_rail_update_heap_gain_max = 0
        self._stats_rail_slow_updates = 0
        self._stats_rail_gc_events = 0
        self._stats_rail_refresh_heap_gain_max = 0
        self._last_rail_update_seconds = 0.0
        self._last_rail_refresh_seconds = 0.0
        self._last_rail_heap_gain = None
        self._stats_fetch_on_animation_capable_screen = 0
        self._stats_cadence_switches = 0
        self._stats_animation_classes = {
            name: {
                "ticks": 0,
                "changed": 0,
                "update_total": 0.0,
                "update_max": 0.0,
                "refresh_total": 0.0,
                "refresh_max": 0.0,
            }
            for name in (
                "todoist_marquee",
                "todoist_page_slide",
                "header_slide",
                "departures_calling",
                "steam_train",
                "weather_sun_slide",
                "today_date",
                "football_goal",
                "football_entry",
                "football_team_color",
            )
        }
        print(
            "MATRIX PRESENTATION preset={} animation_profile={} rail_rows_scroll={} mode={} target_fps={} marquee_px_s={} calling_px_s={} auto_refresh={}".format(
                MATRIX_EXPERIMENT_PRESET,
                MATRIX_ANIMATION_PROFILE,
                MATRIX_RAIL_ROWS_SCROLL,
                self.presentation_mode,
                MATRIX_REFRESH_FPS,
                TODOIST_MARQUEE_SPEED,
                CALLING_SCROLL_SPEED_OVERRIDE,
                self.display.auto_refresh,
            )
        )

        # Todoist is the only Matrix page that continuously animates while the
        # rest of the board is in static mode. Keep its display tree alive and
        # mutate group coordinates instead of rebuilding labels, bitmaps and
        # masks for every frame.
        self._todoist_group = None
        self._todoist_rows = []
        self._todoist_events = None
        self._todoist_clock_date = None
        self._todoist_title = None
        self._todoist_stale = None
        self._todoist_viewport_size = None
        self._todoist_page_step = 1
        self._todoist_page_seconds = None
        self._todoist_page_starts = ()
        self._todoist_page_durations = ()
        self._todoist_weather_icon = None
        self._todoist_weather_temp = None
        self._todoist_weather_stale = None
        self._todoist_clock_group = None
        self._todoist_clock_label = None
        self._todoist_weather_group = None
        self._novelty_key = None
        self._novelty_group = None
        self._novelty_clock_group = None
        self._novelty_clock_label = None
        self._novelty_weather_group = None
        self._today_scene = None
        self._football_group = None
        self._football_labels = []
        self._football_pregame_tiles = []
        self._football_pregame_palettes = []
        self._football_key = None
        self._football_info_group = None
        self._football_ball_grid = None
        self._football_slots = None
        self._football_rotation_bitmaps = None
        self._football_current = None
        self._football_outgoing = None
        self._football_screen_id = None
        self._football_previous_phase = None
        self._football_previous_animation_speed = None

        # Weather pages are static while visible. Keep their displayio trees
        # alive instead of allocating new icon bitmaps and palettes on every
        # scheduler tick; repeated scene construction can starve the heap and
        # leave text visible while tile art fails to refresh reliably.
        self._weather_groups = {}
        self._weather_keys = {}
        self._weather_scenes = {}
        self._electricity_group = None
        self._electricity_slots = ()
        self._electricity_key = None

        # Departures use the same persistent-scene approach as Todoist.  Only
        # the calling-at labels move between frames; rebuilding the complete
        # four-panel scene is deliberately avoided.
        self._rail_scenes = {}
        self._rail_group = None
        self._rail_services = None
        self._rail_title = None
        self._rail_stale = None
        self._rail_weather = None
        self._rail_presentation = None
        self._rail_calling_seconds_cached = None
        self._rail_summary_seconds_cached = None
        self._rail_station_speed_cached = None
        self._rail_station_spacing_cached = None
        self._rail_rows_scroll_cached = None
        self._rail_pause_seconds_cached = None
        self._rail_static_rows_bitmap_cached = None
        self._rail_prebuilt_pending = False
        self._rail_last_discard_reason = None
        self._rail_static_row_bitmap_count = 0
        self._rail_retained_heap_cost = None
        self._rail_calling_labels = []
        self._rail_departure_rows = []
        self._rail_summary_header_group = None
        self._rail_top_service_group = None
        self._rail_calling_group = None
        self._rail_departure_active_start = None
        self._rail_departure_active_count = 0
        self._rail_scroll_speed = CALLING_SCROLL_SPEED
        self._rail_scroll_gap = CALLING_SCROLL_GAP
        self._rail_calling_seconds = RAIL_CALLING_SECONDS
        self._rail_summary_seconds = RAIL_SUMMARY_SECONDS
        self._rail_phase = None
        self._rail_clock_group = None
        self._rail_clock_label = None
        self._rail_weather_group = None

        # The departures intro is a full-screen persistent scene. The train,
        # wheels and trailing text are constructed once; animation only moves
        # the containing group horizontally.
        self._steam_train_group = None
        self._steam_train_motion_group = None
        self._steam_train_words = None
        self._steam_train_speed = None
        self._bus_intro_group = None
        self._bus_intro_motion_group = None
        self._bus_intro_words = None
        self._bus_intro_speed = None
        self._christmas_intro_group = None
        self._christmas_intro_motion = None
        self._scouts_intro_group = None
        self._scouts_intro_motion = None
        self._scouts_intro_text = None
        self._scouts_intro_palette = None
        self._scouts_intro_gradient_step = None
        self._scouts_events_group = None
        self._scouts_events_key = None
        self._christmas_group = None
        self._christmas_snow_grid = None
        self._christmas_snow_bitmap = None
        self._christmas_countdown = None
        self._christmas_days = None
        self._christmas_flakes = None
        self._christmas_snow_visible = False

        # The solar-times screen only animates its two icon TileGrids. Keep
        # the scene alive during the short entry transition so the physical
        # board does not rebuild the complete display tree every frame.
        self._sun_group = None
        self._sun_key = None
        self._sun_icon_grids = ()
        self._sun_label_grids = ()

        # MQTT collection labels can scroll for the full screen duration.
        # Keep their labels and header scene persistent across frames.
        self._bin_group = None
        self._bin_key = None
        self._bin_lorry_kind = None
        self._bin_weather = None
        self._bin_header_kind = None
        self._bin_label = None
        self._bin_title = None
        self._bin_date_group = None
        self._bin_date = None
        self._bin_footer_group = None
        self._bin_stale = None
        self._bin_clock_label = None
        self._bin_header_group = None
        self._bin_content_group = None
        self._bin_lorry_group = None
        self._bin_lorry_grid = None
        self._bin_lorry_label = None
        self._today_date_palette = None
        self._today_date_column_states = []

    @property
    def brightness_percent(self):
        return self._brightness.percent

    def _render_brightness_overlay(self):
        percent = self._brightness.percent
        if percent >= 100:
            self._brightness_bitmap.fill(0)
            return
        for y in range(32):
            for x in range(DISPLAY_WIDTH):
                self._brightness_bitmap[x, y] = 1 if pixel_is_blocked(x, y, percent) else 0

    def _attach_brightness_overlay(self, group, bring_to_front=False):
        parent = self._brightness_overlay_parent
        if parent is group:
            if bring_to_front:
                try:
                    group.remove(self._brightness_overlay)
                except ValueError:
                    pass
                group.append(self._brightness_overlay)
            return

        if parent is not None:
            try:
                parent.remove(self._brightness_overlay)
            except ValueError:
                pass
        group.append(self._brightness_overlay)
        self._brightness_overlay_parent = group

    def adjust_brightness(self, direction):
        """Adjust apparent brightness without changing HUB75 scan timing."""
        percent, changed = self._brightness.adjust(direction)
        if not changed:
            return percent
        self._render_brightness_overlay()
        if self._brightness_overlay_parent is not None:
            self._refresh()
        print("BRIGHTNESS {}%".format(percent))
        return percent

    def set_brightness_percent(self, percent):
        """Apply the persisted display brightness received from the screen API."""
        next_percent, changed = self._brightness.set(percent)
        if not changed:
            return next_percent
        self._render_brightness_overlay()
        if self._brightness_overlay_parent is not None:
            self._refresh()
        print("BRIGHTNESS {}% (admin)".format(next_percent))
        return next_percent

    def _label(self, group, text, color, x, y):
        item = self.label_type(self.font, text=str(text), color=color, x=int(x), y=int(y))
        group.append(item)
        return item

    def _temperature_label(self, group, text, color, x, y, scale=None, capacity_chars=None):
        import displayio

        scale = WEEKLY_WEATHER_TEXT_SCALE if scale is None else int(scale)
        # Forecast values can change width while the TileGrid remains attached.
        # CircuitPython requires a replacement bitmap to keep the same dimensions.
        capacity = len(str(text)) if capacity_chars is None else int(capacity_chars)
        bitmap = displayio.Bitmap(max(1, capacity) * (WEEKLY_WEATHER_GLYPH_WIDTH + 1) * scale,
                                  5 * scale, 2)
        palette = displayio.Palette(2)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = color
        for index, char in enumerate(str(text)):
            rows = WEEKLY_WEATHER_GLYPHS.get(char, (0, 0, 0, 0, 0))
            for row_index, row_bits in enumerate(rows):
                for column in range(WEEKLY_WEATHER_GLYPH_WIDTH):
                    if row_bits & (1 << (WEEKLY_WEATHER_GLYPH_WIDTH - column - 1)):
                        for dx in range(scale):
                            for dy in range(scale):
                                bitmap[index * (WEEKLY_WEATHER_GLYPH_WIDTH + 1) * scale + column * scale + dx,
                                       row_index * scale + dy] = 1
        tile = displayio.TileGrid(bitmap, pixel_shader=palette, x=int(x), y=int(y))
        if group is not None:
            group.append(tile)
        return tile

    def _update_temperature_tile(self, tile, text, color, x, y, scale=None):
        """Redraw one tiny forecast temperature without replacing its TileGrid."""
        import displayio

        text = str(text)
        scale = WEEKLY_WEATHER_TEXT_SCALE if scale is None else int(scale)
        bitmap = tile.bitmap
        bitmap.fill(0)
        palette = tile.pixel_shader
        palette[1] = color
        for index, char in enumerate(text):
            rows = WEEKLY_WEATHER_GLYPHS.get(char, (0, 0, 0, 0, 0))
            for row_index, row_bits in enumerate(rows):
                for column in range(WEEKLY_WEATHER_GLYPH_WIDTH):
                    if row_bits & (1 << (WEEKLY_WEATHER_GLYPH_WIDTH - column - 1)):
                        for dx in range(scale):
                            for dy in range(scale):
                                bitmap[index * (WEEKLY_WEATHER_GLYPH_WIDTH + 1) * scale + column * scale + dx,
                                       row_index * scale + dy] = 1
        tile.x = int(x)
        tile.y = int(y)

    def _scaled_label(self, group, text, color, x, y, scale=3, min_width=0):
        """Draw font glyphs into a scaled bitmap for the compact train intro."""
        import displayio

        if not hasattr(self.font, "get_glyph"):
            return self._label(group, text, color, x, y + 9)
        text = str(text)
        if hasattr(self.font, "load_glyphs"):
            self.font.load_glyphs(set(ord(character) for character in text))
        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]
        y_offset = ascent // 2
        glyphs = []
        cursor_x = min_x = min_y = 0
        max_x = max_y = 0
        for character in text:
            glyph = self.font.get_glyph(ord(character))
            if glyph is None:
                continue
            glyph_x = cursor_x + glyph.dx
            glyph_y = -glyph.height - glyph.dy + y_offset
            glyphs.append((glyph, glyph_x, glyph_y))
            min_x = min(min_x, glyph_x)
            max_x = max(max_x, glyph_x + glyph.width)
            min_y = min(min_y, glyph_y)
            max_y = max(max_y, glyph_y + glyph.height)
            cursor_x += glyph.shift_x
        width = max(1, max(max_x, cursor_x) - min_x)
        height = max(1, max_y - min_y)
        bitmap = displayio.Bitmap(max(width * scale, int(min_width)), height * scale, 2)
        palette = displayio.Palette(2)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = color
        for glyph, glyph_x, glyph_y in glyphs:
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if glyph.bitmap[gx, gy]:
                        for dy in range(scale):
                            for dx in range(scale):
                                bitmap[(glyph_x - min_x + gx) * scale + dx,
                                       (glyph_y - min_y + gy) * scale + dy] = 1
        tile = displayio.TileGrid(bitmap, pixel_shader=palette,
                                  x=int(x), y=int(y))
        group.append(tile)
        return tile

    def _today_date_bitmap(self, group, text, x):
        """Cache the existing glyph geometry with one palette index per column/row phase."""
        import displayio

        self.font.load_glyphs(set(ord(character) for character in text))
        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]
        glyphs = []
        height = 1
        for index, character in enumerate(text):
            glyph = self.font.get_glyph(ord(character))
            if glyph is None:
                continue
            # Match _scaled_label's per-character normalization exactly.
            gx = glyph.dx - min(0, glyph.dx)
            gy = -glyph.height - glyph.dy + ascent // 2
            gy -= min(0, gy)
            glyphs.append((glyph, index * TODAY_DATE_CHAR_ADVANCE + gx * TODAY_DATE_SCALE,
                           gy * TODAY_DATE_SCALE))
            height = max(height, (gy + glyph.height) * TODAY_DATE_SCALE)
        width = _today_date_width(len(text))
        palette = displayio.Palette(1 + width * 4)
        palette.make_transparent(0)
        bitmap = displayio.Bitmap(width, height, len(palette))
        for glyph, start_x, start_y in glyphs:
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if not glyph.bitmap[gx, gy]:
                        continue
                    for dy in range(TODAY_DATE_SCALE):
                        for dx in range(TODAY_DATE_SCALE):
                            px = start_x + gx * TODAY_DATE_SCALE + dx
                            py = start_y + gy * TODAY_DATE_SCALE + dy
                            bitmap[px, py] = 1 + px * 4 + (py & 3)
        tile = displayio.TileGrid(bitmap, pixel_shader=palette, x=x, y=TODAY_DATE_Y)
        group.append(tile)
        self._today_date_palette = palette
        self._today_date_column_states = [-1] * width
        return tile

    def _update_scaled_label(self, tile, text, color, x, y, scale=1):
        """Update a scaled PCF label in its fixed-capacity bitmap."""
        text = str(text)
        if not hasattr(self.font, "get_glyph"):
            tile.text = text
            tile.color = color
            tile.x = int(x)
            tile.y = int(y + 9)
            return
        if hasattr(self.font, "load_glyphs"):
            self.font.load_glyphs(set(ord(character) for character in text))
        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]
        y_offset = ascent // 2
        glyphs = []
        cursor_x = min_x = min_y = 0
        max_x = max_y = 0
        for character in text:
            glyph = self.font.get_glyph(ord(character))
            if glyph is None:
                continue
            glyph_x = cursor_x + glyph.dx
            glyph_y = -glyph.height - glyph.dy + y_offset
            glyphs.append((glyph, glyph_x, glyph_y))
            min_x = min(min_x, glyph_x)
            max_x = max(max_x, glyph_x + glyph.width)
            min_y = min(min_y, glyph_y)
            max_y = max(max_y, glyph_y + glyph.height)
            cursor_x += glyph.shift_x
        width = max(1, max(max_x, cursor_x) - min_x) * scale
        height = max(1, max_y - min_y) * scale
        bitmap = tile.bitmap
        bitmap.fill(0)
        palette = tile.pixel_shader
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = color
        for glyph, glyph_x, glyph_y in glyphs:
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if glyph.bitmap[gx, gy]:
                        for dy in range(scale):
                            for dx in range(scale):
                                bitmap[(glyph_x - min_x + gx) * scale + dx,
                                       (glyph_y - min_y + gy) * scale + dy] = 1
        tile.x = int(x)
        tile.y = int(y)

    def _update_today_date_colors(self, phase):
        """Mutate only columns whose quantized blend changed; never redraw glyphs."""
        states = self._today_date_column_states
        width = len(states)
        position = _today_date_sweep_position(phase, width)
        changed = False
        palette = self._today_date_palette
        for x in range(width):
            state = _today_date_column_state(position, width, x)
            if state == states[x]:
                continue
            states[x] = state
            color = _today_date_blend_color(state)
            for row in range(4):
                index = 1 + x * 4 + row
                value = _today_date_pixel_color(color, x, row)
                if palette[index] != value:
                    palette[index] = value
                    changed = True
        return changed

    def _chunked_label_group(self, text, color, y, chunk_chars=24):
        """Build fixed text chunks so scrolling moves groups without reflowing labels."""
        import displayio

        group = displayio.Group()
        text = str(text or "")
        if not text:
            self._label(group, "", color, 0, y)
            return group
        for start in range(0, len(text), chunk_chars):
            self._label(
                group,
                text[start:start + chunk_chars],
                color,
                start * WEATHER_FONT_WIDTH,
                y,
            )
        return group

    def _calling_label_group(self, service, y, prepared_segments=None):
        import displayio

        group = displayio.Group()
        if prepared_segments:
            segments = [
                (
                    segment.get("text", ""),
                    0xFFFFFF if segment.get("role") == "station" else 0xFFAA00,
                )
                for segment in prepared_segments
                if isinstance(segment, dict)
            ]
        else:
            segments = calling_color_segments(service)
        if not segments:
            return group

        # Lightweight host fixtures use a label-only fake font. The real
        # MatrixPortal bitmap font exposes glyph metrics and takes the compact
        # single-bitmap path below.
        if not hasattr(self.font, "get_glyph"):
            cursor = 0
            for text, color in segments:
                self._label(group, text, color, cursor, y)
                cursor += len(text) * WEATHER_FONT_WIDTH
            return group

        characters = set()
        for text, _ in segments:
            for character in text:
                characters.add(ord(character))
        if hasattr(self.font, "load_glyphs"):
            self.font.load_glyphs(characters)

        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]
        y_offset = ascent // 2
        glyphs = []
        glyph_cache = {}
        cursor_x = 0
        min_x = 0
        max_x = 0
        min_y = 0
        max_y = 0
        for text, color in segments:
            color_index = 1 if color == 0xFFFFFF else 2
            for character in text:
                codepoint = ord(character)
                if codepoint not in glyph_cache:
                    glyph_cache[codepoint] = self.font.get_glyph(codepoint)
                glyph = glyph_cache[codepoint]
                if glyph is None:
                    continue
                glyph_x = cursor_x + glyph.dx
                glyph_y = -glyph.height - glyph.dy + y_offset
                glyphs.append((glyph, glyph_x, glyph_y, color_index))
                min_x = min(min_x, glyph_x)
                max_x = max(max_x, glyph_x + glyph.width)
                min_y = min(min_y, glyph_y)
                max_y = max(max_y, glyph_y + glyph.height)
                cursor_x += glyph.shift_x

        width = max(1, max(max_x, cursor_x) - min_x)
        height = max(1, max_y - min_y)
        bitmap = displayio.Bitmap(width, height, 3)
        palette = displayio.Palette(3)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = 0xFFFFFF
        palette[2] = 0xFFAA00
        for glyph, glyph_x, glyph_y, color_index in glyphs:
            for glyph_y_offset in range(glyph.height):
                for glyph_x_offset in range(glyph.width):
                    if glyph.bitmap[glyph_x_offset, glyph_y_offset]:
                        bitmap[
                            glyph_x + glyph_x_offset - min_x,
                            glyph_y + glyph_y_offset - min_y,
                        ] = color_index

        group.append(
            displayio.TileGrid(
                bitmap,
                pixel_shader=palette,
                x=min_x,
                y=y + min_y,
            )
        )
        return group

    def _mask(self, group, x, y, width, height=8):
        import displayio

        width = max(1, int(width))
        height = max(1, int(height))
        bitmap, palette = _black_mask_asset(displayio, width, height)
        group.append(displayio.TileGrid(bitmap, pixel_shader=palette, x=int(x), y=int(y)))

    def _header_mask(self, group):
        self._mask(group, 0, 0, DISPLAY_WIDTH, 8)

    def _heap_free(self):
        try:
            import gc
            return gc.mem_free() if hasattr(gc, "mem_free") else None
        except (ImportError, AttributeError):
            return None

    def _record_success_interval(self, now):
        if self._stats_last_success is not None:
            interval = max(0.0, elapsed_seconds(self._stats_last_success, now))
            if self._stats_interval_min is None or interval < self._stats_interval_min:
                self._stats_interval_min = interval
            if self._stats_interval_max is None or interval > self._stats_interval_max:
                self._stats_interval_max = interval
            self._stats_interval_total += interval
            self._stats_interval_count += 1
        self._stats_last_success = now

    def _maybe_report_stats(self):
        if not self.telemetry_enabled:
            return
        now = ticks_ms()
        if elapsed_seconds(self._stats_last_report, now) < MATRIX_STATS_INTERVAL_SECONDS:
            return
        elapsed = max(0.001, elapsed_seconds(self._stats_started, now))
        if self.presentation_mode == "auto_refresh":
            presented_fps = "n/a"
        else:
            presented_fps = "{:.2f}".format(self._stats_refresh_successes / elapsed)
        interval_avg = (
            self._stats_interval_total / self._stats_interval_count
            if self._stats_interval_count
            else None
        )
        print(
            "MATRIX STATS mode={} target_fps={} elapsed={:.1f} changes={} "
            "refresh_attempts={} refresh_successes={} refresh_failures={} "
            "presented_fps={} interval_min={} interval_max={} interval_avg={} "
            "heap_start={} heap_end={} animation_ticks={} todoist_ticks={} "
            "todoist_changed={} rail_ticks={} rail_changed={} "
            "update_avg={} update_max={} refresh_avg={} refresh_max={} "
            "fetch_on_animation_capable_screen={} cadence_switches={} "
            "todoist_marquee_ticks={} todoist_marquee_changed={} "
                "todoist_page_slide_ticks={} todoist_page_slide_changed={} "
                "todoist_marquee_update_max={} todoist_marquee_refresh_max={} "
                "todoist_page_update_max={} todoist_page_refresh_max={} "
                "header_slide_ticks={} header_slide_changed={} "
                "header_slide_update_max={} header_slide_refresh_max={} "
                "departures_calling_ticks={} departures_calling_changed={} "
                "departures_calling_update_max={} departures_calling_refresh_max={} "
                "steam_train_ticks={} steam_train_changed={} "
                "steam_train_update_max={} steam_train_refresh_max={} "
                "departures_update_heap_gain={} departures_refresh_heap_gain={} "
                "rail_slow_updates={} rail_gc_events={} "
                "today_date_ticks={} today_date_changed={} "
                "today_date_update_max={} today_date_refresh_max={}".format(
                self.presentation_mode,
                MATRIX_REFRESH_FPS,
                elapsed,
                self._stats_changes,
                self._stats_refresh_attempts,
                self._stats_refresh_successes,
                self._stats_refresh_failures,
                presented_fps,
                "{:.4f}".format(self._stats_interval_min)
                if self._stats_interval_min is not None
                else "n/a",
                "{:.4f}".format(self._stats_interval_max)
                if self._stats_interval_max is not None
                else "n/a",
                "{:.4f}".format(interval_avg) if interval_avg is not None else "n/a",
                self._stats_heap_start,
                self._heap_free(),
                self._stats_animation_ticks,
                self._stats_todoist_ticks,
                self._stats_todoist_changed,
                self._stats_rail_ticks,
                self._stats_rail_changed,
                "{:.4f}".format(self._stats_update_total / self._stats_animation_ticks)
                if self._stats_animation_ticks else "n/a",
                "{:.4f}".format(self._stats_update_max),
                "{:.4f}".format(self._stats_refresh_total / self._stats_refresh_successes)
                if self._stats_refresh_successes else "n/a",
                "{:.4f}".format(self._stats_refresh_max),
                self._stats_fetch_on_animation_capable_screen,
                self._stats_cadence_switches,
                self._stats_animation_classes["todoist_marquee"]["ticks"],
                self._stats_animation_classes["todoist_marquee"]["changed"],
                self._stats_animation_classes["todoist_page_slide"]["ticks"],
                self._stats_animation_classes["todoist_page_slide"]["changed"],
                "{:.4f}".format(self._stats_animation_classes["todoist_marquee"]["update_max"]),
                "{:.4f}".format(self._stats_animation_classes["todoist_marquee"]["refresh_max"]),
                "{:.4f}".format(self._stats_animation_classes["todoist_page_slide"]["update_max"]),
                "{:.4f}".format(self._stats_animation_classes["todoist_page_slide"]["refresh_max"]),
                self._stats_animation_classes["header_slide"]["ticks"],
                self._stats_animation_classes["header_slide"]["changed"],
                "{:.4f}".format(self._stats_animation_classes["header_slide"]["update_max"]),
                "{:.4f}".format(self._stats_animation_classes["header_slide"]["refresh_max"]),
                self._stats_animation_classes["departures_calling"]["ticks"],
                self._stats_animation_classes["departures_calling"]["changed"],
                "{:.4f}".format(self._stats_animation_classes["departures_calling"]["update_max"]),
                "{:.4f}".format(self._stats_animation_classes["departures_calling"]["refresh_max"]),
                self._stats_animation_classes["steam_train"]["ticks"],
                self._stats_animation_classes["steam_train"]["changed"],
                "{:.4f}".format(self._stats_animation_classes["steam_train"]["update_max"]),
                "{:.4f}".format(self._stats_animation_classes["steam_train"]["refresh_max"]),
                self._stats_rail_update_heap_gain_max,
                self._stats_rail_refresh_heap_gain_max,
                self._stats_rail_slow_updates,
                self._stats_rail_gc_events,
                self._stats_animation_classes["today_date"]["ticks"],
                self._stats_animation_classes["today_date"]["changed"],
                "{:.4f}".format(self._stats_animation_classes["today_date"]["update_max"]),
                "{:.4f}".format(self._stats_animation_classes["today_date"]["refresh_max"]),
            )
        )
        self._stats_last_report = now

    def note_fetch_on_animation_capable_screen(self):
        """Record a fetch on a screen that supports animation, not overlap."""
        self._stats_fetch_on_animation_capable_screen += 1

    def note_fetch_overlap(self):
        """Preserve compatibility with the previous internal adapter method."""
        self.note_fetch_on_animation_capable_screen()

    def note_cadence_switch(self):
        self._stats_cadence_switches += 1

    def _animation_class(self, screen, phase):
        """Return the active animation class without changing its cadence."""
        if not isinstance(screen, dict):
            return None
        kind = screen.get("kind")
        if kind == "alexa_timer":
            state = screen.get("state")
            if state == "preheating" and screen.get("preheat_active", False):
                return "oven_heat"
            return "timer_car" if state in ("running", "complete") else None
        if kind == "football_event":
            return "football_goal"
        if kind == "football_score":
            x, _ = football_presentation_position(
                football_entry_phase(phase, screen.get("status")),
                animate=screen.get("status") not in ("IN", "POST"),
                animation_speed=screen.get("animation_speed")
            )
            if x > FOOTBALL_RENDER_END_X:
                return "football_entry"
            if screen.get("goal_flash_active") and screen.get("status") == "IN":
                return "football_goal"
            if screen.get("status") in ("IN", "POST"):
                return "football_team_color"
        if kind == "bus_departures_combined" and screen.get("bus_layout") == "new_malden_j_l":
            return "departures_calling" if _new_malden_rows_moving(screen, phase) else None
        if kind == "flash":
            return "queue_rows"
        if kind == "hp_printer_flash":
            return "queue_rows"
        if kind == "today":
            return "today_date"
        if kind == "calendar_agenda" and screen.get("source") in ("todoist", "cubs_ics"):
            if self._todoist_rows and self._todoist_page_slide_active(phase):
                return "todoist_page_slide"
            if _header_slide_active(phase, screen.get("weather")):
                return "header_slide"
            if self._todoist_rows and self._todoist_titles_moving(phase):
                return "todoist_marquee"
            return None
        if kind == "steam_train_intro":
            return "steam_train"
        if kind == "bus_intro":
            return "steam_train"
        if kind == "christmas_tracker":
            return "christmas_tracker"
        if kind == "christmas_tracker_intro":
            return "steam_train"
        if kind == "scouts_intro":
            return "steam_train"
        if kind == "rail_combined":
            calling_seconds = screen.get("calling_seconds", RAIL_CALLING_SECONDS)
            summary_seconds = screen.get("summary_seconds", RAIL_SUMMARY_SECONDS)
            if _header_slide_active(phase, screen.get("weather")):
                return "header_slide"
            if self._departures_rows_moving(screen, phase, calling_seconds, summary_seconds):
                return "departures_calling"
            if self._departures_calling_moving(screen, phase, calling_seconds, summary_seconds):
                return "departures_calling"
        if kind == "theme_park_queues":
            parks = screen.get("parks") or (screen,)
            if screen.get("splash_enabled") or len(parks) > 1:
                return "queue_rows"
            for park in parks:
                if len(park.get("rides") or ()) > QUEUE_VISIBLE_ROWS:
                    return "queue_rows"
        if kind == "weather_sun" and _sun_weather_animation_active(phase):
            return "weather_sun_slide"
        if kind == "bin_collection":
            moving, _ = _bin_collection_motion_state(screen, phase)
            if moving:
                return "todoist_marquee"
            if _header_slide_active(phase, screen.get("weather")):
                return "header_slide"
        return None

    def animation_cadence(self, screen, phase):
        """Return the desired update cadence for the active partial scene."""
        if screen.get("kind") == "alexa_timer":
            state = screen.get("state")
            return MATRIX_REFRESH_FPS if (
                state in ("running", "complete")
                or screen.get("timer_alternating", False)
                or (state == "preheating" and screen.get("preheat_active", False))
            ) else 0
        if screen.get("kind") == "today":
            return min(TODAY_DATE_ANIMATION_FPS, MATRIX_REFRESH_FPS)
        if screen.get("kind") == "christmas_tracker":
            return MATRIX_ANIMATION_PROFILES[MATRIX_ANIMATION_PROFILE]["christmas_tracker"]
        if screen.get("kind") in ("dad_joke", "random_fact", "insult_of_hour", "quotes"):
            return 0
        if (
            isinstance(screen, dict)
            and screen.get("kind") == "steam_train_intro"
            and getattr(self, "steam_train_test", False)
        ):
            return STEAM_TRAIN_TEST_FPS
        if (
            isinstance(screen, dict)
            and screen.get("kind") == "bin_collection"
            and self._animation_class(screen, phase) is None
        ):
            return 0
        if (
            isinstance(screen, dict)
            and screen.get("kind") == "rail_combined"
            and self._animation_class(screen, phase) is None
        ):
            return 0
        animation_class = self._animation_class(screen, phase)
        if screen.get("bus_layout") == "new_malden_j_l" and animation_class is None:
            return 0
        if animation_class == "football_team_color":
            return min(TODAY_DATE_ANIMATION_FPS, MATRIX_REFRESH_FPS)
        if MATRIX_ANIMATION_PROFILE == "baseline":
            return MATRIX_REFRESH_FPS
        if animation_class is None:
            return 0
        return MATRIX_ANIMATION_PROFILES[MATRIX_ANIMATION_PROFILE][animation_class]

    def animation_active(self, screen, phase):
        """Return whether the screen has pixels moving at this phase."""
        return self._animation_class(screen, phase) is not None

    def animation_sleep_seconds(self, screen, phase):
        """Return a conservative sleep until the next known animation boundary."""
        if not isinstance(screen, dict):
            return None
        kind = screen.get("kind")
        if kind == "alexa_timer":
            return (1.0 / max(1, MATRIX_REFRESH_FPS)
                    if (screen.get("state") in ("running", "complete")
                        or (screen.get("state") == "preheating"
                            and screen.get("preheat_active", False))) else 1.0)
        if screen.get("bus_layout") == "new_malden_j_l":
            pause = screen.get("upcoming_bus_pause_seconds", 2)
            nearest = 1.0  # Keep the clock and countdown current between slides.
            for max_start in _new_malden_motion_counts(screen):
                if max_start:
                    nearest = min(nearest, _next_departure_rows_boundary(phase, max_start, pause))
            # Wake just after an exact hold boundary, not a second into the slide.
            return min(0.05, nearest) if _new_malden_rows_moving(screen, phase + 0.01) else max(0.05, nearest)
        if kind == "today":
            return 1.0  # Update the clock without animating or rebuilding unchanged text.
        if kind == "football_score" and screen.get("status") == "PRE":
            return 1.0  # Wake for the next real-second countdown tick after arrival.
        if kind == "football_score" and screen.get("status") in ("IN", "POST"):
            return 1.0 / TODAY_DATE_ANIMATION_FPS
        if kind in ("dad_joke", "random_fact", "insult_of_hour", "quotes"):
            lines = _quote_lines(screen) if kind == "quotes" else _novelty_lines(screen)
            pages = max(1, (len(lines) + 2) // 3)
            duration = max(1.0, float(screen.get("duration_seconds") or 15))
            page_seconds = duration / pages
            return max(0.05, page_seconds - (max(0.0, phase) % page_seconds))
        if kind == "bin_collection":
            moving, gap_remaining = _bin_collection_motion_state(screen, phase)
            if not moving and gap_remaining is not None:
                return gap_remaining
            if gap_remaining is None:
                return max(0.05, _header_next_boundary_seconds(phase, screen.get("weather")))
        if kind == "calendar_agenda" and screen.get("source") in ("todoist", "cubs_ics"):
            if self._todoist_rows:
                try:
                    phase = max(0.0, float(phase or 0))
                except (TypeError, ValueError):
                    phase = 0.0
                if self._todoist_page_slide_active(phase):
                    return 0.0
                visible = self._todoist_viewport_size
                longest_scroll = 0.0
                for row in self._todoist_rows[:visible]:
                    longest_scroll = max(
                        longest_scroll,
                        self._todoist_title_scroll_seconds(row[2], row[3]),
                    )
                transition_at = self._todoist_page_transition_at(0)
                boundaries = []
                if phase < longest_scroll:
                    boundaries.append(longest_scroll - phase)
                if phase < transition_at:
                    boundaries.append(transition_at - phase)
                boundaries.append(_header_next_boundary_seconds(phase, screen.get("weather")))
                return max(0.05, min(boundaries))
        if kind == "rail_combined":
            calling_seconds = screen.get("calling_seconds", RAIL_CALLING_SECONDS)
            summary_seconds = screen.get("summary_seconds", RAIL_SUMMARY_SECONDS)
            nearest = _header_next_boundary_seconds(phase, screen.get("weather"))
            try:
                value = max(0.0, float(phase or 0))
            except (TypeError, ValueError):
                value = 0.0
            cycle = summary_seconds + calling_seconds
            within = value % cycle
            if rail_phase(phase, summary_seconds, calling_seconds) == "summary":
                delta = summary_seconds - within
                if delta < nearest:
                    nearest = delta
            else:
                delta = cycle - within
                if delta < nearest:
                    nearest = delta
                calling_elapsed = rail_marquee_elapsed(phase, summary_seconds, calling_seconds)
                services = screen.get("services") or ()
                upcoming_count = max(0, len(services) - 1)
                pause = max(0.0, float(screen.get("upcoming_train_pause_seconds", 2) or 0))
                max_start = max(0, upcoming_count - 2)
                if max_start and MATRIX_RAIL_ROWS_SCROLL:
                    delta = _next_departure_rows_boundary(
                        calling_elapsed, max_start, pause
                    )
                    if delta < nearest:
                        nearest = delta
                if services:
                    speed, _ = _station_scroll_settings(screen)
                    prepared = screen.get("rail_presentation") or {}
                    travel = prepared.get("calling_travel_seconds", screen.get("_calling_travel_seconds"))
                    if travel is None:
                        travel = rail_calling_timing(
                            services, speed, font_width=WEATHER_FONT_WIDTH
                        )[0]
                    marquee_cycle = travel + CALLING_MARQUEE_PAUSE_SECONDS
                    delta = _next_calling_marquee_boundary(
                        calling_elapsed, travel, marquee_cycle
                    )
                    if delta < nearest:
                        nearest = delta
            return max(0.05, nearest)
        return _header_next_boundary_seconds(phase, screen.get("weather"))

    def _departures_calling_moving(self, screen, phase, calling_seconds=RAIL_CALLING_SECONDS,
                                   summary_seconds=RAIL_SUMMARY_SECONDS):
        if rail_phase(phase, summary_seconds, calling_seconds) != "calling":
            return False
        services = screen.get("services") or ()
        scroll_speed, _ = _station_scroll_settings(screen)
        for service_index in (0,):
            if service_index >= len(services):
                continue
            prepared = screen.get("rail_presentation") or {}
            travel_seconds = prepared.get("calling_travel_seconds", screen.get("_calling_travel_seconds"))
            if travel_seconds is None:
                travel_seconds = rail_calling_timing(
                    (services[service_index],),
                    scroll_speed,
                    font_width=WEATHER_FONT_WIDTH,
                )[0]
            cycle_seconds = travel_seconds + CALLING_MARQUEE_PAUSE_SECONDS
            within_cycle = rail_marquee_elapsed(phase, summary_seconds, calling_seconds) % cycle_seconds
            if within_cycle < travel_seconds:
                return True
        return False

    def _departures_rows_moving(self, screen, phase, calling_seconds=RAIL_CALLING_SECONDS,
                                summary_seconds=RAIL_SUMMARY_SECONDS):
        if not MATRIX_RAIL_ROWS_SCROLL:
            return False
        if rail_phase(phase, summary_seconds, calling_seconds) != "calling":
            return False
        services = screen.get("services") or ()
        start, progress, reset_progress = departure_scroll_state(
            rail_marquee_elapsed(phase, summary_seconds, calling_seconds),
            max(0, len(services) - 1),
            screen.get("upcoming_train_pause_seconds", 2),
            visible_rows=2,
        )
        return progress > 0 or (reset_progress is not None and reset_progress > 0)

    def _record_animation_update(self, scene, changed, duration, animation_class=None):
        if not self.telemetry_enabled:
            return
        self._stats_animation_ticks += 1
        self._stats_update_total += duration
        self._stats_update_max = max(self._stats_update_max, duration)
        if scene == "todoist":
            self._stats_todoist_ticks += 1
            if changed:
                self._stats_todoist_changed += 1
        elif scene == "rail":
            self._stats_rail_ticks += 1
            if changed:
                self._stats_rail_changed += 1
        if animation_class in self._stats_animation_classes:
            counters = self._stats_animation_classes[animation_class]
            counters["ticks"] += 1
            counters["update_total"] += duration
            counters["update_max"] = max(counters["update_max"], duration)
            if changed:
                counters["changed"] += 1

    def _refresh(self, animation_class=None):
        """Present one changed scene according to the issue #70 test mode."""
        if not self.telemetry_enabled:
            if self.presentation_mode == "auto_refresh" or self.display.auto_refresh:
                if animation_class == "departures_calling":
                    self._last_rail_refresh_seconds = 0.0
                    if self._rail_first_refresh_pending:
                        print("RAIL FIRST REFRESH AUTO heap_free={}".format(self._heap_free()))
                        self._rail_first_refresh_pending = False
                return True
            target = None if self.presentation_mode == "immediate" else MATRIX_REFRESH_FPS
            if animation_class == "departures_calling":
                probe_first_refresh = self._rail_first_refresh_pending
                if probe_first_refresh:
                    print(
                        "RAIL FIRST REFRESH START mode={} scene_ready_to_present_ms={} heap_free={}".format(
                            self.presentation_mode,
                            ticks_ms() - self._rail_build_started_ms
                            if self._rail_build_started_ms is not None else None,
                            self._heap_free()
                        )
                    )
                refresh_started = ticks_ms()
                refreshed = self.display.refresh(target_frames_per_second=target)
                refresh_duration = elapsed_seconds(refresh_started)
                self._last_rail_refresh_seconds = refresh_duration
                if probe_first_refresh:
                    print(
                        "RAIL FIRST REFRESH OK duration={:.3f}s refreshed={} heap_free={}".format(
                            refresh_duration, refreshed, self._heap_free()
                        )
                    )
                    self._rail_first_refresh_pending = False
                if refresh_duration > 0.2:
                    print(
                        "RAIL REFRESH SLOW duration={:.3f}s refreshed={}".format(
                            refresh_duration,
                            refreshed,
                        )
                    )
                return refreshed
            return self.display.refresh(target_frames_per_second=target)

        self._stats_changes += 1

        # With auto-refresh enabled, mutating displayio objects is sufficient.
        # Calling refresh() here would make this mode no longer a clean test.
        if self.presentation_mode == "auto_refresh" or self.display.auto_refresh:
            self._maybe_report_stats()
            return True

        self._stats_refresh_attempts += 1
        target = None if self.presentation_mode == "immediate" else MATRIX_REFRESH_FPS
        heap_before = (
            self._heap_free() if animation_class == "departures_calling" else None
        )
        probe_first_refresh = (
            animation_class == "departures_calling"
            and self._rail_first_refresh_pending
        )
        if probe_first_refresh:
            print(
                "RAIL FIRST REFRESH START mode={} scene_ready_to_present_ms={} heap_free={}".format(
                    self.presentation_mode,
                    ticks_ms() - self._rail_build_started_ms
                    if self._rail_build_started_ms is not None else None,
                    heap_before
                )
            )
        refresh_started = ticks_ms()
        refreshed = self.display.refresh(target_frames_per_second=target)
        now = ticks_ms()
        refresh_duration = elapsed_seconds(refresh_started, now)
        if animation_class == "departures_calling":
            self._last_rail_refresh_seconds = refresh_duration
            if probe_first_refresh:
                print(
                    "RAIL FIRST REFRESH OK duration={:.3f}s scene_ready_to_present_ms={} refreshed={} heap_free={}".format(
                        refresh_duration,
                        ticks_ms() - self._rail_build_started_ms
                        if self._rail_build_started_ms is not None else None,
                        refreshed, self._heap_free()
                    )
                )
                self._rail_first_refresh_pending = False
        if heap_before is not None:
            heap_after = self._heap_free()
            if heap_after is not None:
                self._stats_rail_refresh_heap_gain_max = max(
                    self._stats_rail_refresh_heap_gain_max,
                    heap_after - heap_before,
                )
        if animation_class in self._stats_animation_classes:
            counters = self._stats_animation_classes[animation_class]
            counters["refresh_total"] += refresh_duration
            counters["refresh_max"] = max(counters["refresh_max"], refresh_duration)
        if refreshed:
            self._stats_refresh_successes += 1
            self._stats_refresh_total += refresh_duration
            self._stats_refresh_max = max(self._stats_refresh_max, refresh_duration)
            self._record_success_interval(now)
        else:
            self._stats_refresh_failures += 1
            self._refresh_misses += 1
            if self._refresh_misses % 20 == 0:
                print("DISPLAY REFRESH DEADLINE MISSED count={}".format(self._refresh_misses))
        self._maybe_report_stats()
        return refreshed

    def _present(self, group):
        """Publish one fully-built frame to the matrix."""
        self._attach_brightness_overlay(group, bring_to_front=True)
        self.display.root_group = group
        # Pace frame publication through framebufferio. This waits for the
        # display refresh scheduler rather than swapping a frame mid-cycle.
        self._last_present_refresh = self._refresh()

    def _new_football_scene(self):
        """Allocate one persistent scene; two scenes support an in-place push."""
        import displayio

        group = displayio.Group()
        # All eight indexed poses are precomputed once and shared across both
        # scenes. Switching TileGrid.bitmap avoids 256 pixel writes and the
        # resulting temporary integer objects during every moving frame.
        palette = displayio.Palette(len(FOOTBALL_BALL_PALETTE_INDEX))
        palette[0] = 0
        palette.make_transparent(0)
        ball_palette = (FOOTBALL_BALL_PALETTE_2BIT if MATRIX_BIT_DEPTH == 2
                        else FOOTBALL_BALL_PALETTE)
        for name, index in FOOTBALL_BALL_PALETTE_INDEX.items():
            if name != ".":
                red, green, blue = ball_palette[name]
                palette[index] = (red << 16) | (green << 8) | blue
        ball_grid = displayio.TileGrid(
            self._football_rotation_bitmaps[0],
            pixel_shader=palette, x=FOOTBALL_RENDER_END_X, y=10,
        )
        group.append(ball_grid)
        text_group = displayio.Group(x=FOOTBALL_TEXT_X, y=0)
        labels = [
            self._label(text_group, "", 0xFFFFFF, 0, index * 8)
            for index in range(4)
        ]
        fixture_bitmap = displayio.Bitmap(DISPLAY_WIDTH - FOOTBALL_TEXT_X, 27, 3)
        fixture_palette = displayio.Palette(3)
        fixture_palette[0] = 0x000000
        fixture_palette.make_transparent(0)
        fixture_palette[1] = 0xFFFFFF
        fixture_palette[2] = 0xFFFFFF
        fixture_grid = displayio.TileGrid(
            fixture_bitmap, pixel_shader=fixture_palette
        )
        text_group.append(fixture_grid)
        fixture_accent_bitmap = displayio.Bitmap(DISPLAY_WIDTH - FOOTBALL_TEXT_X, 2, 3)
        fixture_accent_grid = displayio.TileGrid(
            fixture_accent_bitmap, pixel_shader=fixture_palette, y=-2
        )
        text_group.append(fixture_accent_grid)
        live_names_width = FOOTBALL_LIVE_RIGHT_X - FOOTBALL_TEXT_X
        live_names_bitmap = displayio.Bitmap(live_names_width, 27, 1 + live_names_width * 4)
        live_names_palette = displayio.Palette(1 + live_names_width * 4)
        live_names_palette.make_transparent(0)
        live_names_grid = displayio.TileGrid(live_names_bitmap, pixel_shader=live_names_palette)
        text_group.append(live_names_grid)
        live_accent_bitmap = displayio.Bitmap(live_names_width, 2, 1 + live_names_width * 4)
        live_accent_grid = displayio.TileGrid(
            live_accent_bitmap, pixel_shader=live_names_palette, y=4
        )
        text_group.append(live_accent_grid)
        group.append(text_group)
        due_group = displayio.Group()
        heading_text = "KICK-OFF"
        heading_x = DISPLAY_WIDTH - len(heading_text) * 6
        heading = self._label(due_group, heading_text, 0xFFAA00, heading_x, 18)
        countdown = self._label(due_group, "", 0xFFFFFF, 256, 25)
        group.append(due_group)
        live_group = displayio.Group(x=FOOTBALL_LIVE_RIGHT_X, y=0)
        live_group.hidden = True
        clock_label = self._label(live_group, "", 0xFFAA00, 0, 5)
        score_bitmap = displayio.Bitmap(DISPLAY_WIDTH - FOOTBALL_LIVE_RIGHT_X, 16, 2)
        score_palette = displayio.Palette(2)
        score_palette[0] = 0x000000
        score_palette.make_transparent(0)
        score_palette[1] = 0xFFFFFF
        score_grid = displayio.TileGrid(score_bitmap, pixel_shader=score_palette, x=0, y=15)
        live_group.append(score_grid)
        group.append(live_group)
        return {
            "group": group, "ball_grid": ball_grid, "frame": 0,
            "labels": labels,
            "fixture_bitmap": fixture_bitmap,
            "fixture_palette": fixture_palette,
            "fixture_grid": fixture_grid,
            "fixture_accent_bitmap": fixture_accent_bitmap,
            "fixture_accent_grid": fixture_accent_grid,
            "live_names_bitmap": live_names_bitmap,
            "live_names_palette": live_names_palette,
            "live_names_grid": live_names_grid,
            "live_accent_bitmap": live_accent_bitmap,
            "live_accent_grid": live_accent_grid,
            "live_color_states": [-1] * live_names_width,
            "text_group": text_group,
            "due_group": due_group, "heading": heading,
            "countdown": countdown, "countdown_text": None,
            "live_group": live_group, "clock_label": clock_label,
            "score_bitmap": score_bitmap, "score_palette": score_palette,
            "score_text": None,
            "key": None, "content_signature": None,
        }

    def _set_football_content(self, scene, screen, rows, colors, phase=0):
        """Update cached PRE, live, or terminal football content."""
        status = screen.get("status")
        goal_active = screen.get("goal_flash_active") and status == "IN"
        team_color = FOOTBALL_TEAM_COLORS.get(screen.get("team_key"))
        if status in ("IN", "POST"):
            key = (
                status, screen.get("team_key"), screen.get("team_name"),
                screen.get("opponent_long_name"), screen.get("opponent"),
                screen.get("team_homeaway"), screen.get("homeaway"),
                screen.get("home_team"), screen.get("away_team"), team_color,
            )
        else:
            key = (status, tuple(rows), tuple(colors), team_color)
        if scene["key"] == key:
            if status in ("IN", "POST"):
                return self._update_football_live_values(scene, screen, colors, goal_active)
            return False
        labels = scene["labels"]
        fixture_bitmap = scene["fixture_bitmap"]
        fixture_bitmap.fill(0)
        scene["fixture_accent_bitmap"].fill(0)
        fixture_color = (FOOTBALL_FIXTURE_TEXT_COLOR[0] << 16
                         | FOOTBALL_FIXTURE_TEXT_COLOR[1] << 8
                         | FOOTBALL_FIXTURE_TEXT_COLOR[2])
        if status == "PRE":
            scene["text_group"].y = 7
            scene["fixture_grid"].hidden = False
            scene["fixture_accent_grid"].hidden = False
            scene["live_names_grid"].hidden = True
            scene["live_accent_grid"].hidden = True
            scene["live_group"].hidden = True
            # Enlarge the full fixture vertically while retaining its compact
            # six-pixel character advance. The date sits lower on row two.
            fixture_chars = (DISPLAY_WIDTH - FOOTBALL_TEXT_X) // 6
            titles = (_clip(str(rows[0]), fixture_chars), _clip(str(rows[1]), 22), "", "")
            for index, label in enumerate(labels):
                label.y = 17 if index == 1 else 0
                label.text = "" if index == 0 else titles[index]
                label.color = colors[index]
            span = football_team_name_span(screen, rows[0]) if rows else None
            team_start, team_name, fixture_team_color = span if span else (-1, "", None)
            fixture_team_color = fixture_team_color or team_color
            scene["fixture_palette"][1] = fixture_color & 0xFFFFFF
            scene["fixture_palette"][2] = (
                ((fixture_team_color[0] << 16) | (fixture_team_color[1] << 8) | fixture_team_color[2])
                if fixture_team_color else fixture_color
            )
            fixture = _clip(str(rows[0]), fixture_chars) if rows else ""
            load_glyphs = getattr(self.font, "load_glyphs", None)
            if load_glyphs is not None:
                load_glyphs(fixture)
            for char_index, character in enumerate(fixture):
                accented_capital = character == "É"
                glyph = self.font.get_glyph(ord("E" if accented_capital else character))
                if glyph is None:
                    continue
                color_index = (
                    2 if fixture_team_color and team_start <= char_index < team_start + len(team_name)
                    and character != " " else 1
                )
                for glyph_y in range(glyph.height):
                    scaled_top = glyph_y * 11 // glyph.height
                    scaled_bottom = (glyph_y + 1) * 11 // glyph.height
                    for glyph_x in range(min(glyph.width, 5)):
                        if glyph.bitmap[glyph_x, glyph_y] <= 0:
                            continue
                        target_x = char_index * 6 + glyph_x
                        for target_y in range(scaled_top, max(scaled_top + 1, scaled_bottom)):
                            if 0 <= target_y < 27:
                                fixture_bitmap[target_x, target_y] = color_index
                if accented_capital:
                    accent = scene["fixture_accent_bitmap"]
                    accent[char_index * 6 + 2, 0] = color_index
                    accent[char_index * 6 + 1, 1] = color_index
            labels[0].color = fixture_color
            scene["live_group"].hidden = True
        elif status in ("IN", "POST"):
            scene["text_group"].y = 4
            for label in labels:
                label.text = ""
            scene["live_names_bitmap"].fill(0)
            scene["live_accent_bitmap"].fill(0)
            tracked = str(screen.get("team_name") or screen.get("team_key") or "FOOTBALL").upper().replace("é", "É")
            opponent = str(screen.get("opponent_long_name") or screen.get("opponent") or "OPPONENT").upper().replace("é", "É")
            side = str(screen.get("team_homeaway") or screen.get("homeaway") or "home").lower()
            home = str(screen.get("home_team") or (opponent if side in ("away", "a") else tracked)).upper().replace("é", "É")
            away = str(screen.get("away_team") or (tracked if side in ("away", "a") else opponent)).upper().replace("é", "É")
            # Keep the two opponents together on one horizontal line. A compact
            # "V" separator leaves room for both full names beside the score.
            live_fixture = "{} V {}".format(home, away)
            load_glyphs = getattr(self.font, "load_glyphs", None)
            if load_glyphs is not None:
                load_glyphs(live_fixture)
            live_width = scene["live_names_bitmap"].width
            char_advance = min(6, max(4, live_width // max(1, len(live_fixture))))
            live_fixture = _clip(live_fixture, live_width // char_advance)
            for char_index, character in enumerate(live_fixture):
                accented_capital = character == "É"
                glyph = self.font.get_glyph(ord("E" if accented_capital else character))
                if glyph is None:
                    continue
                for glyph_y in range(glyph.height):
                    scaled_top = glyph_y * 11 // glyph.height
                    scaled_bottom = (glyph_y + 1) * 11 // glyph.height
                    for glyph_x in range(min(glyph.width, 5)):
                        if glyph.bitmap[glyph_x, glyph_y] <= 0:
                            continue
                        target_x = char_index * char_advance + glyph_x * char_advance // 5
                        for target_y in range(
                                8 + scaled_top,
                                8 + max(scaled_top + 1, scaled_bottom)):
                            if target_x < live_width and target_y < 27:
                                scene["live_names_bitmap"][target_x, target_y] = (
                                    1 + target_x * 4 + (target_y & 3)
                                )
                if accented_capital:
                    accent_x = char_index * char_advance
                    for target_x, accent_y in ((accent_x + 2, 0), (accent_x + 1, 1)):
                        if target_x < live_width:
                            scene["live_accent_bitmap"][target_x, accent_y] = (
                                1 + target_x * 4 + ((accent_y + 6) & 3)
                            )
            scene["fixture_grid"].hidden = True
            scene["fixture_accent_grid"].hidden = True
            scene["live_names_grid"].hidden = False
            scene["live_accent_grid"].hidden = False
            live_group = scene["live_group"]
            live_group.hidden = False
            clock = ("FULL TIME" if status == "POST" else
                     _clip(str(screen.get("clock") or "LIVE").upper(), 12))
            scene["clock_label"].text = clock
            scene["clock_label"].x = max(
                0, DISPLAY_WIDTH - FOOTBALL_LIVE_RIGHT_X - len(clock) * 6
            )
            scene["clock_label"].y = 7 if status == "POST" else 5
            home_score, away_score = screen.get("home_score"), screen.get("away_score")
            score = "{}-{}".format(home_score, away_score) if (
                home_score is not None and away_score is not None
            ) else "--"
            scene["score_palette"][1] = colors[3] if goal_active else 0xFFFFFF
            if scene["score_text"] != score:
                score_bitmap = scene["score_bitmap"]
                score_bitmap.fill(0)
                if load_glyphs is not None:
                    load_glyphs(score)
                score_width = len(score) * 12 - 2
                start_x = max(0, score_bitmap.width - score_width)
                for char_index, character in enumerate(score):
                    glyph = self.font.get_glyph(ord(character))
                    if glyph is None:
                        continue
                    for glyph_y in range(glyph.height):
                        for glyph_x in range(min(glyph.width, 5)):
                            if glyph.bitmap[glyph_x, glyph_y] <= 0:
                                continue
                            target_x = start_x + char_index * 12 + glyph_x * 2
                            target_y = 1 + glyph_y * 2
                            for dy in range(2):
                                for dx in range(2):
                                    if target_x + dx < score_bitmap.width and target_y + dy < score_bitmap.height:
                                        score_bitmap[target_x + dx, target_y + dy] = 1
                scene["score_text"] = score
        else:
            scene["live_group"].hidden = True
            scene["fixture_grid"].hidden = False
            scene["fixture_accent_grid"].hidden = False
            scene["live_names_grid"].hidden = True
            scene["live_accent_grid"].hidden = True
            scene["text_group"].y = 2
            for index, label in enumerate(labels):
                label.y = 8 * index
                label.text = _clip(str(rows[index]), 38) if index < len(rows) else ""
                label.color = colors[index]
            span = football_team_name_span(screen, rows[0]) if rows else None
            labels[0].color = (
                (team_color[0] << 16) | (team_color[1] << 8) | team_color[2]
                if team_color else 0xFFFFFF
            )
            fixture_span = football_team_name_span(screen, rows[1]) if len(rows) > 1 else None
            if fixture_span:
                labels[1].color = fixture_color
        scene["due_group"].hidden = status != "PRE"
        scene["key"] = key
        return True

    def _update_football_live_values(self, scene, screen, colors, goal_active):
        """Update clock, score, and goal colour without touching name pixels."""
        changed = False
        status = screen.get("status")
        clock = ("FULL TIME" if status == "POST" else
                 _clip(str(screen.get("clock") or "LIVE").upper(), 12))
        clock_label = scene["clock_label"]
        clock_x = max(0, DISPLAY_WIDTH - FOOTBALL_LIVE_RIGHT_X - len(clock) * 6)
        clock_y = 7 if status == "POST" else 5
        if (clock_label.text, clock_label.x, clock_label.y) != (clock, clock_x, clock_y):
            clock_label.text = clock
            clock_label.x = clock_x
            clock_label.y = clock_y
            changed = True
        home_score, away_score = screen.get("home_score"), screen.get("away_score")
        score = "{}-{}".format(home_score, away_score) if (
            home_score is not None and away_score is not None
        ) else "--"
        next_color = colors[3] if goal_active else 0xFFFFFF
        if scene["score_palette"][1] != next_color:
            scene["score_palette"][1] = next_color
            changed = True
        if scene["score_text"] != score:
            score_bitmap = scene["score_bitmap"]
            score_bitmap.fill(0)
            load_glyphs = getattr(self.font, "load_glyphs", None)
            if load_glyphs is not None:
                load_glyphs(score)
            score_width = len(score) * 12 - 2
            start_x = max(0, score_bitmap.width - score_width)
            for char_index, character in enumerate(score):
                glyph = self.font.get_glyph(ord(character))
                if glyph is None:
                    continue
                for glyph_y in range(glyph.height):
                    for glyph_x in range(min(glyph.width, 5)):
                        if glyph.bitmap[glyph_x, glyph_y] <= 0:
                            continue
                        target_x = start_x + char_index * 12 + glyph_x * 2
                        target_y = 1 + glyph_y * 2
                        for dy in range(2):
                            for dx in range(2):
                                if (target_x + dx < score_bitmap.width
                                        and target_y + dy < score_bitmap.height):
                                    score_bitmap[target_x + dx, target_y + dy] = 1
            scene["score_text"] = score
            changed = True
        return changed

    def _update_football_live_colors(self, scene, phase):
        states = scene["live_color_states"]
        width = len(states)
        position = _today_date_sweep_position(phase, width)
        palette = scene["live_names_palette"]
        changed = False
        for x in range(width):
            state = _today_date_column_state(position, width, x)
            if state == states[x]:
                continue
            states[x] = state
            color = _today_date_blend_color(state)
            for row in range(4):
                index = 1 + x * 4 + row
                value = _today_date_pixel_color(color, x, row)
                if palette[index] != value:
                    palette[index] = value
                    changed = True
        return changed

    def _show_football_event(self, screen, phase):
        import displayio
        changed = False
        if getattr(self, "_football_event_key", None) != screen["id"]:
            if getattr(self, "_football_event_group", None) is None:
                self._football_event_group = displayio.Group()
                self._football_event_bitmap = displayio.Bitmap(256, 32, 4)
                self._football_event_palette = displayio.Palette(4)
                self._football_event_palette[0] = 0
                self._football_event_palette[2] = 0xFFFFFF
                self._football_event_palette[3] = 0x555555
                self._football_event_grid = displayio.TileGrid(
                    self._football_event_bitmap, pixel_shader=self._football_event_palette)
                self._football_event_group.append(self._football_event_grid)
            bitmap = self._football_event_bitmap
            bitmap.fill(0)
            def put(x, y, index):
                bitmap[x, y] = index
            draw_overlay(put, screen)
            self._football_event_key = screen["id"]
            changed = True
        # Translate the one cached bitmap in its own root scene; no live
        # scoreboard or per-word layers can show through during the celebration.
        x, y = celebration_position(screen, phase)
        grid = self._football_event_grid
        if grid.x != x or grid.y != y:
            grid.x, grid.y = x, y
            changed = True
        rgb = overlay_color(screen, phase)
        value = (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]
        if self._football_event_palette[1] != value:
            self._football_event_palette[1] = value
            changed = True
        if self.display.root_group is not self._football_event_group:
            self._present(self._football_event_group)
        elif changed:
            self._refresh(animation_class="football_goal")

    def _show_football(self, screen, phase, now_epoch):
        """Roll the ball and fixture together; push the prior match to the left.

        Two reusable displayio scenes are allocated once. Each entry reuses a
        scene and changes only group coordinates and the 16x16 bitmap pixels.
        """
        update_started = ticks_ms()
        phase = football_entry_phase(phase, screen.get("status"))
        if self._football_group is None:
            import displayio

            self._football_group = displayio.Group()
            self._football_rotation_bitmaps = []
            for pose in range(8):
                bitmap = displayio.Bitmap(
                    FOOTBALL_BALL_WIDTH, FOOTBALL_BALL_HEIGHT,
                    len(FOOTBALL_BALL_PALETTE_INDEX),
                )
                draw_football_rolling_indexed(bitmap, pose)
                self._football_rotation_bitmaps.append(bitmap)
            self._football_slots = (self._new_football_scene(), self._new_football_scene())
            for item in self._football_slots:
                item["group"].hidden = True
                self._football_group.append(item["group"])

        screen_id = screen.get("id")
        previous = self._football_current
        root_visible = self.display.root_group is self._football_group
        phase_reset = (
            self._football_previous_phase is not None
            and phase + 0.25 < self._football_previous_phase
        )
        entering = (
            previous is None or screen_id != self._football_screen_id
            or not root_visible or phase_reset
        )
        animation_speed = screen.get("animation_speed")
        if screen.get("status") in ("IN", "POST"):
            offset, settled = 0, True
        else:
            offset, settled = football_slide_offset(phase, animation_speed)
        changed = False

        if entering:
            use_first = previous is None or previous is self._football_slots[1]
            scene = self._football_slots[0 if use_first else 1]
            # Only a directly consecutive football screen pushes the previous
            # one. A flash/other screen uses a fresh independent entry.
            pushing = (
                screen.get("status") not in ("IN", "POST") and previous is not None and root_visible
                and screen_id != self._football_screen_id
                and self._football_previous_phase is not None
                and football_presentation_position(
                    self._football_previous_phase,
                    animation_speed=self._football_previous_animation_speed,
                )[1]
            )
            self._football_outgoing = previous if pushing else None
            if self._football_outgoing is not None:
                # Clear a PRE kickoff label before the outgoing match starts
                # moving, then slide the match scene by itself.
                self._football_outgoing["due_group"].hidden = True
            for item in self._football_slots:
                item["group"].hidden = item is not scene and item is not self._football_outgoing
            scene["key"] = None
            scene["content_signature"] = None
            scene["countdown_text"] = None
            scene["score_text"] = None
            scene["frame"] = -1
            scene["due_group"].hidden = True
            self._football_current = scene
            self._football_screen_id = screen_id
            changed = True
        scene = self._football_current
        self._football_previous_phase = phase
        self._football_previous_animation_speed = animation_speed
        # The tracked team name itself carries its club/country colour cycle.

        goal_active = screen.get("goal_flash_active") and screen.get("status") == "IN"
        # Fixture/team text has a longer lifetime than the live clock, score,
        # and GOAL colour. Split those keys so ordinary match updates never
        # rerasterize unchanged name glyphs.
        if screen.get("status") in ("IN", "POST"):
            content_signature = (
                "live_names", screen.get("status"), screen.get("team_key"),
                screen.get("team_name"), screen.get("opponent_long_name"),
                screen.get("opponent"), screen.get("team_homeaway"),
                screen.get("homeaway"), screen.get("home_team"),
                screen.get("away_team"),
            )
        else:
            content_signature = (
                "fixture", screen.get("status"), screen.get("team_key"),
                screen.get("team_name"), screen.get("display_fixture"),
                screen.get("opponent_long_name"), screen.get("opponent"),
                screen.get("team_homeaway"), screen.get("homeaway"),
                screen.get("kickoff"), screen.get("competition"),
                bool(screen.get("stale")),
            )
        if scene["content_signature"] != content_signature:
            rows = list(football_screen_lines(screen, now_epoch))
            if goal_active:
                team = screen.get("home_team") if screen.get("goal_side") == "home" else screen.get("away_team")
                rows[3] = "GOAL {}".format(str(team or "SCORED").upper())
            colors = [0xFFAA00, 0xFFFFFF, 0xFFFFFF, 0xFF5555 if screen.get("stale") else 0xAAAAAA]
            if goal_active:
                colors[3] = 0xFFFFFF if int(phase * 4) % 2 == 0 else 0xFF3300
            changed = self._set_football_content(scene, screen, rows, colors, phase) or changed
            scene["content_signature"] = content_signature
        elif screen.get("status") in ("IN", "POST"):
            colors = [0xFFAA00, 0xFFFFFF, 0xFFFFFF,
                      0xFF5555 if screen.get("stale") else 0xAAAAAA]
            if goal_active:
                colors[3] = 0xFFFFFF if int(phase * 4) % 2 == 0 else 0xFF3300
            changed = self._set_football_content(scene, screen, (), colors, phase) or changed
        if screen.get("status") in ("IN", "POST"):
            changed = self._update_football_live_colors(scene, phase) or changed

        # The fixture and date are *already populated* while their whole scene
        # translates from x=254 to zero; only the Due In text waits to appear.
        if scene["group"].x != offset:
            scene["group"].x = offset
            changed = True
        frame = (0 if screen.get("status") in ("IN", "POST")
                 else football_roll_frame(phase, animation_speed))
        if scene["frame"] != frame:
            scene["ball_grid"].bitmap = self._football_rotation_bitmaps[frame]
            scene["frame"] = frame
            changed = True

        outgoing = self._football_outgoing
        if outgoing is not None:
            old_x = offset - (FOOTBALL_START_X - FOOTBALL_RENDER_END_X)
            if outgoing["group"].x != old_x:
                outgoing["group"].x = old_x
                changed = True
            if settled:
                outgoing["group"].hidden = True
                self._football_outgoing = None
                changed = True

        due_visible = screen.get("status") == "PRE" and settled
        if scene["due_group"].hidden == due_visible:
            scene["due_group"].hidden = not due_visible
            changed = True
        if due_visible:
            # Absolute UTC epoch arithmetic; update the glyphs only when the
            # displayed value changes. The football scene never restarts.
            countdown = football_due_in(screen.get("kickoff"), now_epoch)
            if scene["countdown_text"] != countdown:
                label = scene["countdown"]
                label.text = countdown
                label.x = football_countdown_x(countdown)
                scene["countdown_text"] = countdown
                changed = True

        animation_class = self._animation_class(screen, phase)
        self._record_animation_update(
            "football", changed, elapsed_seconds(update_started), animation_class,
        )
        if not root_visible:
            self._present(self._football_group)
        elif changed:
            self._refresh(animation_class=animation_class)

    def show_loading(self, title="UPCOMING", message="Loading...", clock_time="--:--"):
        """Show a cheap transition card before building a heavy screen."""
        import displayio

        group = displayio.Group()
        title = _clip(title, 30)
        message = _clip(message, 30)
        message_x = max(0, (DISPLAY_WIDTH - len(message) * WEATHER_FONT_WIDTH) // 2)
        self._label(group, title, 0xFFAA00, 0, 3)
        self._label(group, message, 0xFFFFFF, message_x, 18)
        self._label(group, clock_time, 0xFFAA00, CLOCK_X, 3)
        self._present(group)

    def show_diagnostic(self, color, counter=None, color_index=None):
        """Show a solid diagnostic colour and optional numbered frame."""
        import displayio

        if self._diagnostic_group is None:
            background = displayio.Bitmap(DISPLAY_WIDTH, 32, 1)
            self._diagnostic_palette = displayio.Palette(1)
            self._diagnostic_palette[0] = int(color)
            group = displayio.Group()
            group.append(displayio.TileGrid(
                background, pixel_shader=self._diagnostic_palette
            ))
            if MATRIX_DIAGNOSTIC_COLOR_COUNTER:
                counter_backing = displayio.Bitmap(76, 20, 1)
                counter_palette = displayio.Palette(1)
                counter_palette[0] = 0x000000
                group.append(displayio.TileGrid(
                    counter_backing, pixel_shader=counter_palette, x=90, y=6
                ))
                self._diagnostic_counter_label = self.label_type(
                    self.font, text="000000", color=0xFFFFFF,
                    x=92, y=23, scale=2,
                )
                group.append(self._diagnostic_counter_label)
            self._diagnostic_group = group
        self._diagnostic_palette[0] = int(color)
        if self._diagnostic_counter_label is not None and counter is not None:
            self._diagnostic_counter_label.text = "{:06d}".format(int(counter) % 1000000)
        if self.display.root_group is not self._diagnostic_group:
            self._present(self._diagnostic_group)
        else:
            self._refresh()
        if counter is not None:
            import diagnostic_counter
            diagnostic_counter.set_frame(
                counter,
                color_index if color_index is not None else 0,
                color,
            )
        else:
            print("DIAGNOSTIC 0x{:06X}".format(int(color)))

    def _rail_service(self, group, service, color, x_offset, y, right_edge, ordinal=1):
        ordinal_text, time_text, destination, platform, status = _rail_columns(service, ordinal)
        status_x = (
            max(0, CLOCK_X - HEADER_GAP - 10 - len(status) * WEATHER_FONT_WIDTH)
            if status else int(right_edge)
        )
        platform_x = RAIL_PLATFORM_X
        destination_width = max(0, platform_x - HEADER_GAP - RAIL_DESTINATION_X)
        if MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT and self._rail_service_bitmap(
            group,
            (
                (ordinal_text, RAIL_ORDINAL_X + x_offset),
                (time_text, RAIL_TIME_X + x_offset),
                (_fit_text_pixels(destination, destination_width), RAIL_DESTINATION_X + x_offset),
                (platform, platform_x + x_offset),
                (status, status_x + x_offset),
            ),
            color,
            y,
            compact_field_x=RAIL_DESTINATION_X + x_offset,
        ):
            self._rail_static_row_bitmap_count = getattr(
                self, "_rail_static_row_bitmap_count", 0
            ) + 1
            return
        self._label(group, ordinal_text, color, RAIL_ORDINAL_X + x_offset, y)
        self._label(group, time_text, color, RAIL_TIME_X + x_offset, y)
        self._rail_destination_label(
            group, _fit_text_pixels(destination, destination_width), color,
            RAIL_DESTINATION_X + x_offset, y,
        )
        self._label(group, platform, color, platform_x + x_offset, y)
        if status:
            self._label(group, status, color, status_x + x_offset, y)

    def _rail_destination_label(self, group, text, color, x, baseline_y):
        """Draw the destination with one pixel less between glyphs."""
        if not hasattr(self.font, "get_glyph"):
            self._label(group, text, color, x, baseline_y)
            return
        import displayio

        text = str(text or "")
        if hasattr(self.font, "load_glyphs"):
            self.font.load_glyphs(set(ord(character) for character in text))
        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]
        y_offset = ascent // 2
        glyphs = []
        cursor_x = min_x = min_y = 0
        max_x = max_y = 0
        for character in text:
            glyph = self.font.get_glyph(ord(character))
            if glyph is None:
                continue
            glyph_x = cursor_x + glyph.dx
            glyph_y = -glyph.height - glyph.dy + y_offset
            glyphs.append((glyph, glyph_x, glyph_y))
            min_x = min(min_x, glyph_x)
            max_x = max(max_x, glyph_x + glyph.width)
            min_y = min(min_y, glyph_y)
            max_y = max(max_y, glyph_y + glyph.height)
            cursor_x += max(1, glyph.shift_x - RAIL_DESTINATION_TRACKING)
        if not glyphs:
            return
        bitmap = displayio.Bitmap(max(1, max_x - min_x), max(1, max_y - min_y), 2)
        palette = displayio.Palette(2)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = color
        for glyph, glyph_x, glyph_y in glyphs:
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if glyph.bitmap[gx, gy]:
                        bitmap[glyph_x - min_x + gx, glyph_y - min_y + gy] = 1
        group.append(displayio.TileGrid(
            bitmap,
            pixel_shader=palette,
            x=int(x) + min_x,
            y=int(baseline_y) + min_y,
        ))

    def _rail_service_bitmap(self, group, fields, color, baseline_y,
                             compact_field_x=None):
        """Render one static service row into a single compact glyph bitmap."""
        if not hasattr(self.font, "get_glyph"):
            return False
        import displayio

        characters = set()
        for text, _ in fields:
            characters.update(ord(character) for character in str(text or ""))
        if hasattr(self.font, "load_glyphs"):
            self.font.load_glyphs(characters)

        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]
        y_offset = ascent // 2
        glyphs = []
        min_x = min_y = 0
        max_x = max_y = 0
        for text, field_x in fields:
            cursor_x = 0
            for character in str(text or ""):
                glyph = self.font.get_glyph(ord(character))
                if glyph is None:
                    continue
                glyph_x = int(field_x) + cursor_x + glyph.dx
                glyph_y = -glyph.height - glyph.dy + y_offset
                glyphs.append((glyph, glyph_x, glyph_y))
                min_x = min(min_x, glyph_x)
                max_x = max(max_x, glyph_x + glyph.width)
                min_y = min(min_y, glyph_y)
                max_y = max(max_y, glyph_y + glyph.height)
                tracking = (RAIL_DESTINATION_TRACKING
                            if int(field_x) == int(compact_field_x)
                            else 0)
                cursor_x += max(1, glyph.shift_x - tracking)

        width = max(1, max_x - min_x)
        height = max(1, max_y - min_y)
        bitmap = displayio.Bitmap(width, height, 1)
        palette = displayio.Palette(2)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = color
        for glyph, glyph_x, glyph_y in glyphs:
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if glyph.bitmap[gx, gy]:
                        bitmap[glyph_x - min_x + gx, glyph_y - min_y + gy] = 1
        group.append(displayio.TileGrid(
            bitmap,
            pixel_shader=palette,
            x=min_x,
            y=int(baseline_y) + min_y,
        ))
        return True

    def _rail(self, group, screen, phase):
        import displayio

        services = screen.get("services") or []
        rail_right_edge = _header_content_right(screen)
        calling_seconds = screen.get("calling_seconds", RAIL_CALLING_SECONDS)
        summary_seconds = screen.get("summary_seconds", RAIL_SUMMARY_SECONDS)
        state = rail_phase(phase, summary_seconds, calling_seconds)
        rows = rail_rows(services, phase, calling_seconds, summary_seconds)
        self._rail_calling_labels = []
        self._rail_departure_rows = []
        calling_group = None
        calling_label_state = None
        fixed_group = displayio.Group() if state == "calling" else group
        for row_index, (row_kind, service) in enumerate(rows):
            y = RAIL_ROW_Y[row_index]
            if row_kind == "header":
                self._label(group, "DEPARTURES", 0xFFAA00, 0, y)
            elif row_kind == "service" and service is not None:
                if state == "calling" and row_index >= 2:
                    continue
                if state == "calling":
                    ordinal = 1 if row_index == 0 else row_index
                else:
                    first_service_row = 0 if rows and rows[0][0] == "service" else 1
                    ordinal = row_index - first_service_row + 1
                color = 0xFF3300 if service.get("cancelled") else 0xFFFFFF
                self._rail_service(fixed_group, service, color, 0, y, rail_right_edge, ordinal)
            elif row_kind == "calling":
                calling_group = displayio.Group()
                presentation = screen.get("rail_presentation") or {}
                calling = presentation.get("calling_text") or calling_text(service)
                stations = calling[len(CALLING_LABEL):] if calling.startswith(CALLING_LABEL) else calling
                first = self._calling_label_group(
                    service, y, presentation.get("calling_segments")
                )
                calling_group.append(first)
                self._mask(calling_group, 0, y - 3, len(CALLING_LABEL) * WEATHER_FONT_WIDTH, 8)
                prefix = self._label(calling_group, CALLING_LABEL, 0xFFAA00, 0, y)
                calling_label_state = {
                    "prefix": prefix,
                    "first": first,
                    "text": calling,
                    "station_width": presentation.get(
                        "calling_station_width_px", len(stations) * WEATHER_FONT_WIDTH
                    ),
                }
        if state == "calling":
            # The top service and its calling row remain fixed. Cycle all
            # later services through the two lower physical rows.
            for index, service in enumerate(services[1:]):
                row_group = displayio.Group()
                color = 0xFF3300 if service.get("cancelled") else 0xFFFFFF
                self._rail_service(row_group, service, color, 0, 0, rail_right_edge, index + 2)
                row_group.y = RAIL_ROW_Y[-1] + 8
                group.append(row_group)
                self._rail_departure_rows.append(row_group)
            # Label coordinates are baselines: glyphs start three pixels
            # above them. Hide moving rows above the lower viewport, then
            # draw both fixed rows on top so outgoing glyphs cannot overlap.
            self._mask(
                group,
                0,
                0,
                DISPLAY_WIDTH,
                RAIL_ROW_Y[2] - 3,
            )
            if calling_group is not None:
                fixed_group.append(calling_group)
                self._rail_calling_labels.append(calling_label_state)
            group.append(fixed_group)
        self._rail_phase = state

    def _rail_cache_mismatch_reason(self, screen):
        """Return the first content or renderer setting that invalidates rail."""
        if self._rail_group is None:
            return "no_cached_scene"
        if self._rail_services != screen.get("services"):
            return "departures_changed"
        if self._rail_title != screen.get("title"):
            return "title_changed"
        if self._rail_stale != bool(screen.get("stale")):
            return "stale_state_changed"
        if _rail_weather_key(self._rail_weather) != _rail_weather_key(screen.get("weather")):
            return "weather_render_data_changed"
        if self._rail_presentation != screen.get("rail_presentation"):
            return "calling_presentation_changed"
        if self._rail_calling_seconds_cached != screen.get(
            "calling_seconds", RAIL_CALLING_SECONDS
        ):
            return "calling_duration_changed"
        if self._rail_summary_seconds_cached != screen.get(
            "summary_seconds", RAIL_SUMMARY_SECONDS
        ):
            return "summary_duration_changed"
        if self._rail_station_speed_cached != screen.get("station_scroll_speed"):
            return "station_scroll_speed_changed"
        if self._rail_station_spacing_cached != screen.get("station_list_spacing"):
            return "station_spacing_changed"
        if self._rail_rows_scroll_cached != MATRIX_RAIL_ROWS_SCROLL:
            return "row_scroll_setting_changed"
        if self._rail_static_rows_bitmap_cached != MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT:
            return "row_renderer_setting_changed"
        if self._rail_pause_seconds_cached != screen.get(
            "upcoming_train_pause_seconds", 2
        ):
            return "upcoming_train_pause_changed"
        return None

    def _rail_cache_matches(self, screen):
        return self._rail_cache_mismatch_reason(screen) is None

    def _refresh_rail_snapshot_refs(self, screen):
        """Drop older equal HTTP snapshots while reusing the matching scene."""
        services = screen.get("services")
        weather = screen.get("weather")
        presentation = screen.get("rail_presentation")
        replaced = (
            services is not getattr(self, "_rail_services", None)
            or weather is not getattr(self, "_rail_weather", None)
            or presentation is not getattr(self, "_rail_presentation", None)
        )
        self._rail_services = services
        self._rail_title = screen.get("title")
        self._rail_stale = bool(screen.get("stale"))
        self._rail_weather = weather
        self._rail_presentation = presentation
        return replaced

    def rail_scene_ready(self, screen):
        """Report whether the persistent rail scene already matches this payload."""
        return self._rail_cache_matches(screen)

    def rail_scene_invalidation_reason(self, screen):
        """Return a low-cost reason when this payload needs a cold rail scene."""
        return self._rail_cache_mismatch_reason(screen)

    def rail_scene_prebuilt(self, screen):
        """Report whether a valid hidden scene is waiting for its paired handoff."""
        return getattr(self, "_rail_prebuilt_pending", False) and self._rail_cache_matches(screen)

    def _build_rail_scene(self, screen, clock_time, phase):
        """Build one shared departures scene for both presentation phases."""
        import displayio

        build_started = ticks_ms()
        heap_before_build = self._heap_free()
        self._rail_static_row_bitmap_count = 0
        self._rail_calling_labels = []
        self._rail_departure_rows = []
        self._rail_top_service_group = None
        print(
            "RAIL BUILD START services={} static_row_renderer={} heap_free={}".format(
                len(screen.get("services") or ()),
                "bitmap" if MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT else "labels",
                self._heap_free(),
            )
        )
        calling_seconds = screen.get("calling_seconds", RAIL_CALLING_SECONDS)
        summary_seconds = screen.get("summary_seconds", RAIL_SUMMARY_SECONDS)
        self._rail_scroll_speed, self._rail_scroll_gap = _station_scroll_settings(screen)
        self._rail_calling_seconds = calling_seconds
        self._rail_summary_seconds = summary_seconds
        services = screen.get("services") or ()
        right_edge = _header_content_right(screen)
        root = displayio.Group()
        scroll_group = displayio.Group()
        service_rows = []
        for index, service in enumerate(services):
            row_group = displayio.Group()
            if service is not None:
                color = 0xFF3300 if service.get("cancelled") else 0xFFFFFF
                self._rail_service(
                    row_group, service, color, 0, 0, right_edge, index + 1
                )
            if index == 0:
                self._rail_top_service_group = row_group
            else:
                scroll_group.append(row_group)
                self._rail_departure_rows.append(row_group)
            service_rows.append(row_group)

        root.append(scroll_group)

        # In the calling phase this masks scrolling rows while they pass
        # behind the fixed top service and the calling-at line. It is moved
        # offscreen during the summary phase.
        mask_group = displayio.Group()
        self._mask(mask_group, 0, 0, DISPLAY_WIDTH, RAIL_ROW_Y[2] - 3)
        root.append(mask_group)

        if self._rail_top_service_group is not None:
            root.append(self._rail_top_service_group)
        summary_header_group = displayio.Group()
        self._label(summary_header_group, "DEPARTURES", 0xFFAA00, 0, 0)
        root.append(summary_header_group)

        calling_group = displayio.Group()
        calling_labels = []
        if services:
            service = services[0]
            presentation = screen.get("rail_presentation") or {}
            calling = presentation.get("calling_text") or calling_text(service)
            stations = calling[len(CALLING_LABEL):] if calling.startswith(CALLING_LABEL) else calling
            first = self._calling_label_group(
                service, RAIL_ROW_Y[1], presentation.get("calling_segments")
            )
            calling_group.append(first)
            self._mask(
                calling_group, 0, RAIL_ROW_Y[1] - 3,
                len(CALLING_LABEL) * WEATHER_FONT_WIDTH, 8,
            )
            prefix = self._label(
                calling_group, CALLING_LABEL, 0xFFAA00, 0, RAIL_ROW_Y[1]
            )
            calling_labels.append({
                "prefix": prefix,
                "first": first,
                "text": calling,
                "station_width": presentation.get(
                    "calling_station_width_px", len(stations) * WEATHER_FONT_WIDTH
                ),
            })
        root.append(calling_group)

        # The four physical rows are reused across both phases. Only their
        # positions and the three small overlay groups change at handoff.
        clock_group = displayio.Group()
        clock_label = self._label(clock_group, "", 0xFFAA00, CLOCK_X, 3)
        weather_group = displayio.Group()
        if isinstance(screen.get("weather"), dict):
            self._header_weather(weather_group, screen.get("weather"), 0)
        root.append(clock_group)
        root.append(weather_group)

        scene = {
            "group": root,
            "calling_labels": calling_labels,
            "departure_rows": self._rail_departure_rows,
            "service_rows": service_rows,
            "mask_group": mask_group,
            "summary_header_group": summary_header_group,
            "top_service_group": self._rail_top_service_group,
            "calling_group": calling_group,
            "clock_group": clock_group,
            "clock_label": clock_label,
            "weather_group": weather_group,
        }
        # Both keys refer to the same scene object, rather than two complete
        # displayio trees with duplicate row bitmaps and labels.
        self._rail_scenes = {"summary": scene, "calling": scene}
        self._rail_calling_labels = calling_labels
        self._rail_summary_header_group = summary_header_group
        self._rail_calling_group = calling_group
        self._rail_services = screen.get("services")
        self._rail_title = screen.get("title")
        self._rail_stale = bool(screen.get("stale"))
        self._rail_weather = screen.get("weather")
        self._rail_presentation = screen.get("rail_presentation")
        self._rail_calling_seconds_cached = calling_seconds
        self._rail_summary_seconds_cached = summary_seconds
        self._rail_station_speed_cached = screen.get("station_scroll_speed")
        self._rail_station_spacing_cached = screen.get("station_list_spacing")
        self._rail_rows_scroll_cached = MATRIX_RAIL_ROWS_SCROLL
        self._rail_static_rows_bitmap_cached = MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT
        self._rail_pause_seconds_cached = screen.get("upcoming_train_pause_seconds", 2)
        self._rail_last_discard_reason = None
        heap_after_build = self._heap_free()
        self._rail_build_started_ms = build_started
        self._select_rail_scene(phase, calling_seconds, summary_seconds)
        self._rail_first_refresh_pending = True
        print(
            "RAIL BUILD OK scenes={} static_row_bitmaps={} duration={:.3f}s heap_free_before={} heap_free_after={} heap_drop={}".format(
                1, self._rail_static_row_bitmap_count,
                elapsed_seconds(build_started), heap_before_build,
                heap_after_build,
                (heap_before_build - heap_after_build)
                if heap_before_build is not None and heap_after_build is not None
                else None,
            )
        )

    def _collect_rail_build_garbage(self, heap_before_build, build_started):
        """Collect after a cold scene build and restore the animated-loop GC state."""
        import gc

        heap_before_gc = self._heap_free()
        gc_started = ticks_ms()
        gc.enable()
        try:
            gc.collect()
        finally:
            gc.disable()
        heap_after_gc = self._heap_free()
        gc_reclaimed = (
            heap_after_gc - heap_before_gc
            if heap_before_gc is not None and heap_after_gc is not None
            else None
        )
        retained_heap_drop = (
            heap_before_build - heap_after_gc
            if heap_before_build is not None and heap_after_gc is not None
            else None
        )
        print(
            "RAIL POST BUILD GC duration={:.3f}s heap_free_before={} heap_free_after={} reclaimed_bytes={} retained_heap_drop={} build_to_gc_ms={}".format(
                elapsed_seconds(gc_started), heap_before_gc, heap_after_gc,
                gc_reclaimed, retained_heap_drop, ticks_ms() - build_started,
            )
        )

    def prepare_rail_scene(
        self,
        screen,
        clock_time="--:--",
        minimum_free_bytes=MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES,
        maximum_scene_bytes=MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES,
    ):
        """Build a guarded rail scene without presenting or refreshing it."""
        if (not isinstance(screen, dict) or screen.get("kind") != "rail_combined"
                or screen.get("stale") or not screen.get("services")):
            print("RAIL PREBUILD SKIP reason=missing_or_stale_payload")
            self.discard_prepared_rail_scene(reason="missing_or_stale_payload", collect=True)
            return False
        if self._rail_cache_matches(screen):
            self._rail_prebuilt_pending = True
            print("RAIL PREBUILD REUSE screen_id={} services={}".format(
                screen.get("id"), len(screen.get("services") or ())
            ))
            return True

        if self._rail_group is not None:
            if self.display.root_group is self._rail_group:
                print("RAIL PREBUILD SKIP reason=visible_rail_scene")
                return False
            self.discard_prepared_rail_scene(reason="payload_or_settings_changed", collect=True)

        heap_before = self._heap_free()
        required_free = max(0, int(minimum_free_bytes)) + max(0, int(maximum_scene_bytes))
        if heap_before is None or heap_before < required_free:
            print(
                "RAIL PREBUILD SKIP reason=memory_guard heap_free={} required_free={}".format(
                    heap_before, required_free
                )
            )
            return False

        root_before = self.display.root_group
        started = ticks_ms()
        try:
            self._build_rail_scene(screen, clock_time, 0)
        except MemoryError:
            print("RAIL PREBUILD SKIP reason=memory_error heap_free={}".format(self._heap_free()))
            collect = getattr(__import__("gc"), "collect", None)
            if collect is not None:
                collect()
            return False

        # Static maintenance runs with automatic GC enabled. Collect transient
        # construction garbage while the completed scene is safely cached.
        import gc

        heap_before_gc = self._heap_free()
        gc_started = ticks_ms()
        gc.collect()
        gc_duration = elapsed_seconds(gc_started)
        heap_after = self._heap_free()
        gc_reclaimed = (
            heap_after - heap_before_gc
            if heap_before_gc is not None and heap_after is not None
            else None
        )
        self._rail_retained_heap_cost = (
            heap_before - heap_after
            if heap_before is not None and heap_after is not None
            else None
        )
        if self.display.root_group is not root_before:
            self.display.root_group = root_before
            print("RAIL PREBUILD ERROR reason=hidden_root_changed restored=true")
            self.discard_prepared_rail_scene(reason="hidden_root_changed", collect=True)
            return False
        if heap_after is not None and heap_after < max(0, int(minimum_free_bytes)):
            self.discard_prepared_rail_scene(reason="post_build_reserve", collect=True)
            print(
                "RAIL PREBUILD SKIP reason=post_build_reserve heap_free={} minimum_free={}".format(
                    self._heap_free(), minimum_free_bytes
                )
            )
            return False
        print(
            "RAIL PREBUILD OK screen_id={} duration={:.3f}s gc_duration={:.3f}s gc_reclaimed={} heap_free_before={} heap_free_after={} retained_heap_drop={}".format(
                screen.get("id"), elapsed_seconds(started), gc_duration,
                gc_reclaimed, heap_before, heap_after,
                self._rail_retained_heap_cost,
            )
        )
        self._rail_prebuilt_pending = True
        return True

    def discard_prepared_rail_scene(self, reason="obsolete", collect=False):
        """Release a hidden prepared scene, preserving a currently visible rail root."""
        if self._rail_group is not None and self.display.root_group is self._rail_group:
            return False
        self._rail_last_discard_reason = reason
        had_scene = self._rail_group is not None
        heap_before = self._heap_free() if had_scene else None
        self._rail_scenes = {}
        self._rail_group = None
        self._rail_services = None
        self._rail_title = None
        self._rail_stale = None
        self._rail_weather = None
        self._rail_presentation = None
        self._rail_calling_seconds_cached = None
        self._rail_summary_seconds_cached = None
        self._rail_station_speed_cached = None
        self._rail_station_spacing_cached = None
        self._rail_rows_scroll_cached = None
        self._rail_static_rows_bitmap_cached = None
        self._rail_prebuilt_pending = False
        self._rail_pause_seconds_cached = None
        self._rail_calling_labels = []
        self._rail_departure_rows = []
        self._rail_summary_header_group = None
        self._rail_top_service_group = None
        self._rail_calling_group = None
        self._rail_phase = None
        self._rail_clock_group = None
        self._rail_clock_label = None
        self._rail_weather_group = None
        if had_scene and collect:
            import gc

            gc.collect()
        heap_after = self._heap_free() if had_scene else None
        if had_scene:
            print(
                "RAIL SCENE DISCARD reason={} heap_free_before={} heap_free_after={} reclaimed_bytes={}".format(
                    reason,
                    heap_before,
                    heap_after,
                    heap_after - heap_before
                    if heap_before is not None and heap_after is not None
                    else None,
                )
            )
        return True

    def _select_rail_scene(self, phase, calling_seconds=RAIL_CALLING_SECONDS,
                           summary_seconds=RAIL_SUMMARY_SECONDS):
        """Switch the shared departures scene between summary and calling."""
        state = rail_phase(phase, summary_seconds, calling_seconds)
        scene = self._rail_scenes[state]
        self._rail_group = scene["group"]
        self._rail_calling_labels = scene["calling_labels"]
        self._rail_departure_rows = scene["departure_rows"]
        hidden_y = RAIL_ROW_Y[-1] + 8
        row_step = RAIL_ROW_Y[3] - RAIL_ROW_Y[2]
        if self._rail_top_service_group is not None:
            self._rail_top_service_group.y = (
                RAIL_ROW_Y[0]
                if state == "calling" or len(self._rail_services or ()) >= 4
                else RAIL_ROW_Y[1]
            )
        if self._rail_summary_header_group is not None:
            self._rail_summary_header_group.y = (
                RAIL_ROW_Y[0]
                if state == "summary" and len(self._rail_services or ()) < 4
                else -DISPLAY_WIDTH
            )
        if self._rail_calling_group is not None:
            self._rail_calling_group.y = 0 if state == "calling" else -DISPLAY_WIDTH
        mask_group = scene["mask_group"]
        mask_group.y = 0 if state == "calling" else -DISPLAY_WIDTH
        summary_offset = 0 if len(self._rail_services or ()) >= 4 else 1
        for index, row_group in enumerate(self._rail_departure_rows):
            if state == "summary":
                visible_rows = 3 if summary_offset == 0 else 2
                if index < visible_rows:
                    row_group.y = RAIL_ROW_Y[index + 1 + summary_offset]
                else:
                    row_group.y = hidden_y + index * row_step
            else:
                row_group.y = hidden_y + index * row_step
        self._rail_departure_active_start = None
        self._rail_departure_active_count = 0
        self._rail_clock_group = scene["clock_group"]
        self._rail_clock_label = scene["clock_label"]
        self._rail_weather_group = scene["weather_group"]
        self._rail_phase = state

    def _update_rail_scene(self, screen, clock_time, phase):
        """Update only the calling-at marquee and rotating header item."""
        changed = False
        scroll_speed = self._rail_scroll_speed
        scroll_gap = self._rail_scroll_gap
        calling_seconds = self._rail_calling_seconds
        summary_seconds = self._rail_summary_seconds
        if self._rail_phase == "calling":
            for labels in self._rail_calling_labels:
                calling_x = None
                if summary_seconds == 0:
                    calling_x = _cached_calling_x(
                        phase, labels["station_width"], scroll_speed, calling_seconds
                    )
                if calling_x is None:
                    calling_x = calling_marquee_x(
                        labels["text"],
                        rail_marquee_elapsed(phase, summary_seconds, calling_seconds),
                        display_width=DISPLAY_WIDTH,
                        font_width=WEATHER_FONT_WIDTH,
                        speed=scroll_speed,
                        gap=scroll_gap,
                        stop_at_end=True,
                        station_width=labels["station_width"],
                    )
                first_x = int(calling_x)
                if labels["first"].x != first_x:
                    labels["first"].x = first_x
                    changed = True

        services = screen.get("services") or ()
        hidden_y = RAIL_ROW_Y[-1] + 8
        row_step = RAIL_ROW_Y[3] - RAIL_ROW_Y[2]
        if self._rail_phase == "calling" and MATRIX_RAIL_ROWS_SCROLL:
            start, progress, reset_progress = departure_scroll_state(
                rail_marquee_elapsed(phase, summary_seconds, calling_seconds),
                max(0, len(services) - 1),
                screen.get("upcoming_train_pause_seconds", 2),
                visible_rows=2,
            )
            if reset_progress is None:
                active_start = None
                active_count = 0
            elif reset_progress > 0:
                active_start = 0
                active_count = 2
            else:
                active_start = start
                active_count = 3

            previous_start = self._rail_departure_active_start
            previous_count = self._rail_departure_active_count
            if previous_start is not None:
                previous_end = previous_start + previous_count
                for index in range(previous_start, previous_end):
                    if (active_start is None
                            or index < active_start
                            or index >= active_start + active_count):
                        if index < len(self._rail_departure_rows):
                            row_group = self._rail_departure_rows[index]
                            row_y = hidden_y + index * row_step
                            if row_group.y != row_y:
                                row_group.y = row_y
                                changed = True

            if active_start is not None:
                active_end = active_start + active_count
                for index in range(active_start, active_end):
                    if index >= len(self._rail_departure_rows):
                        break
                    if reset_progress is not None and reset_progress > 0:
                        row_y = RAIL_ROW_Y[2] + 2 * row_step - int(
                            reset_progress * 2 * row_step
                        ) + index * row_step
                    else:
                        row_y = RAIL_ROW_Y[2] + (index - start) * row_step - int(
                            progress * row_step
                        )
                    row_group = self._rail_departure_rows[index]
                    if row_group.y != row_y:
                        row_group.y = row_y
                        changed = True
            self._rail_departure_active_start = active_start
            self._rail_departure_active_count = active_count
        elif self._rail_phase == "calling":
            for index in range(min(2, len(self._rail_departure_rows))):
                row_group = self._rail_departure_rows[index]
                row_y = RAIL_ROW_Y[2] + index * row_step
                if row_group.y != row_y:
                    row_group.y = row_y
                    changed = True

        if self._rail_clock_label.text != clock_time:
            self._rail_clock_label.text = clock_time
            changed = True
        item, offset = _header_item_state(phase, screen.get("weather"))
        clock_x = offset if item == "clock" else DISPLAY_WIDTH
        weather_x = offset if item == "weather" else DISPLAY_WIDTH
        if self._rail_clock_group.x != clock_x:
            self._rail_clock_group.x = clock_x
            changed = True
        if self._rail_weather_group.x != weather_x:
            self._rail_weather_group.x = weather_x
            changed = True
        return changed

    def rail_gc_safe_to_collect(self, screen, phase):
        """Return whether all animated rail content is stationary."""
        if not isinstance(screen, dict) or screen.get("kind") != "rail_combined":
            return False
        summary_seconds = self._rail_summary_seconds
        calling_seconds = self._rail_calling_seconds
        if summary_seconds != 0 or not self._rail_calling_labels:
            return False
        try:
            phase_ms = int(max(0.0, float(phase or 0)) * 1000.0)
            calling_ms = int(max(0.1, float(calling_seconds)) * 1000.0)
            speed_int = int(self._rail_scroll_speed)
        except (TypeError, ValueError):
            return False
        if speed_int <= 0 or speed_int != self._rail_scroll_speed or calling_ms <= 0:
            return False
        prefix_width = len(CALLING_LABEL) * WEATHER_FONT_WIDTH
        pause_ms = int(CALLING_MARQUEE_PAUSE_SECONDS * 1000)
        for labels in self._rail_calling_labels:
            travel_ms = (
                (DISPLAY_WIDTH - prefix_width + int(labels["station_width"])) * 1000
                + speed_int - 1
            ) // speed_int
            within_ms = (phase_ms % calling_ms) % (travel_ms + pause_ms)
            if within_ms < travel_ms:
                return False
        if MATRIX_RAIL_ROWS_SCROLL:
            services = screen.get("services") or ()
            _, progress, reset_progress = departure_scroll_state(
                rail_marquee_elapsed(phase, summary_seconds, calling_seconds),
                max(0, len(services) - 1),
                screen.get("upcoming_train_pause_seconds", 2),
                visible_rows=2,
            )
            # A blank reset gap and the deliberate row pauses are stationary.
            if progress > 0 or (reset_progress is not None and reset_progress > 0):
                return False
        # The current header alternates clock/weather at rest; it has no slide.
        # Keep this explicit so future header animation changes gate rail GC.
        if _header_slide_active(phase, screen.get("weather")):
            return False
        return True

    def _show_rail(self, screen, clock_time, phase):
        """Render departures with a persistent scene and live calling marquee."""
        calling_seconds = screen.get("calling_seconds", RAIL_CALLING_SECONDS)
        summary_seconds = screen.get("summary_seconds", RAIL_SUMMARY_SECONDS)
        state = rail_phase(phase, summary_seconds, calling_seconds)
        prebuilt_for_handoff = self.rail_scene_prebuilt(screen)
        scene_built = False
        cache_mismatch_reason = self._rail_cache_mismatch_reason(screen)
        if cache_mismatch_reason is not None:
            # A mismatched prepared payload is an on-demand fallback, never a
            # prepared handoff for a later unchanged cycle.
            self._rail_prebuilt_pending = False
            if cache_mismatch_reason == "no_cached_scene":
                cache_mismatch_reason = getattr(
                    self, "_rail_last_discard_reason", None
                ) or cache_mismatch_reason
            print(
                "RAIL CACHE INVALIDATE reason={} cached_scene={}".format(
                    cache_mismatch_reason,
                    getattr(self, "_rail_group", None) is not None,
                )
            )
            heap_before_build = self._heap_free()
            build_started = ticks_ms()
            try:
                self._build_rail_scene(screen, clock_time, phase)
            except Exception:
                # code.py may have enabled automatic GC for this cold build.
                # If construction fails before the post-build collector runs,
                # restore the animated-window state before propagating it.
                if MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT:
                    import gc

                    gc.disable()
                raise
            scene_built = True
            if MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT:
                self._collect_rail_build_garbage(heap_before_build, build_started)
            phase_changed = False
        else:
            if self._refresh_rail_snapshot_refs(screen):
                print(
                    "RAIL CACHE REUSE reason=equal_snapshot_replacement content_changed=false"
                )
            if self._rail_phase != state:
                self._select_rail_scene(phase, calling_seconds, summary_seconds)
                phase_changed = True
            else:
                phase_changed = False
        if self._rail_first_refresh_pending and not scene_built:
            # A prepared scene can sit hidden throughout the static slot.
            # Measure transition-to-present latency separately from its build.
            self._rail_build_started_ms = ticks_ms()
        update_heap_before = self._heap_free()
        update_started = ticks_ms()
        changed = self._update_rail_scene(screen, clock_time, phase) or phase_changed
        update_duration = elapsed_seconds(update_started)
        heap_gain = None
        self._last_rail_update_seconds = update_duration
        self._last_rail_heap_gain = None
        if self.telemetry_enabled and update_duration > 0.1:
            self._stats_rail_slow_updates += 1
        if update_duration > 0.1 and update_heap_before is not None:
            update_heap_after = self._heap_free()
            if update_heap_after is not None:
                heap_gain = update_heap_after - update_heap_before
                self._last_rail_heap_gain = heap_gain
                self._stats_rail_update_heap_gain_max = max(
                    self._stats_rail_update_heap_gain_max, heap_gain
                )
                if self.telemetry_enabled and heap_gain > 4096:
                    self._stats_rail_gc_events += 1
        if update_duration > 0.2:
            print(
                "RAIL UPDATE SLOW duration={:.3f}s heap_gain={}".format(
                    update_duration,
                    heap_gain,
                )
            )
        self._attach_brightness_overlay(self._rail_group)
        if self.display.root_group is not self._rail_group:
            self.display.root_group = self._rail_group
            changed = True
        if prebuilt_for_handoff:
            self._rail_prebuilt_pending = False
        animation_class = self._animation_class(screen, phase)
        self._record_animation_update(
            "rail",
            changed,
            update_duration,
            animation_class,
        )
        if changed:
            self._refresh(animation_class)

    def _queues(self, group, screen, phase):
        rides = screen.get("rides") or []
        if not rides:
            self._label(group, "Queue data unavailable", 0xFFFFFF, 0, QUEUE_FIRST_Y)
        else:
            start, progress = queue_scroll_state(phase, len(rides))
            row_count = QUEUE_VISIBLE_ROWS + (1 if progress > 0 else 0)
            y_offset = int(progress * QUEUE_ROW_HEIGHT)
            for slot in range(row_count):
                ride_index = start + slot
                if ride_index >= len(rides):
                    break
                ride = rides[ride_index]
                name, state = _queue_parts(ride)
                state_x = _right_aligned_x(state, DISPLAY_WIDTH)
                y = QUEUE_FIRST_Y + slot * QUEUE_ROW_HEIGHT - y_offset
                color = 0xFFFFFF if ride.get("open") else 0xFF3300
                self._label(group, _left_text(name, max(0, state_x - HEADER_GAP)), color, 0, y)
                self._label(group, state, color, state_x, y)
        self._header_mask(group)
        self._label(group, _clip(screen.get("title") or "THORPE PARK", 30), 0xFFAA00, 0, 3)

    def _bus_departures(self, group, screen, phase=0):
        """Compact two-row-per-stop timetable for the 256x32 board."""
        departures = screen.get("departures") or []
        title = _clip(screen.get("title") or "SL7", 26)
        self._label(group, title, 0xFFAA00, 0, 3)
        if screen.get("status") == "unavailable":
            self._label(group, "SL7 unavailable", 0xFF3300, 0, 18)
            return
        if not departures:
            self._label(group, "No SL7 services", 0xFFFFFF, 0, 18)
            return
        # Three 8px rows fit at y=8/16/24; y=29 clipped the third
        # row on the 32px matrix. Reserve the right columns for times/ETAs.
        for index, item in enumerate(departures[:3]):
            y = (8, 16, 24)[index]
            delay = _bus_minutes(item.get("planned"), item.get("estimated"))
            status = "CANCEL" if item.get("cancelled") else str(item.get("due_text") or "")
            if not status and delay:
                status = "+{}m".format(delay)
            color = 0xFF3300 if item.get("cancelled") else (0xFFAA00 if delay else 0xFFFFFF)
            destination = _fit_text_pixels(item.get("destination") or "--", 170)
            time_text = item.get("local_time") or _bus_time(item.get("estimated") or item.get("planned"))
            self._label(group, destination, color, 0, y)
            self._label(group, time_text, color, 178, y)
            if status:
                self._label(group, status[:6], color, max(218, _right_aligned_x(status[:6], DISPLAY_WIDTH)), y)

    def _new_malden_fixed(self, group, columns, clock_time):
        for x, title, status, stale, rows in columns:
            self._label(group, title, 0xFF3300 if stale else 0xFFAA00, x + 1, 3)
            if stale:
                self._label(group, "!", 0xFF3300, x + 78, 3)
            if x == 128:
                self._label(group, clock_time[:5], 0xFFAA00, x + 96, 3)
            if not rows:
                self._label(group, "OFF" if status == "disabled" else "Unavailable" if status == "unavailable" else "No live buses",
                            0xFF3300 if stale else 0xFFFFFF, x + 1, 11)
            else:
                for offset, value, color in _new_malden_row_fields(rows[0]):
                    self._label(group, value, color, x + offset, 11)

    def _show_new_malden_bus(self, screen, now_epoch, phase, clock_time):
        """Keep a fixed J/L scene and update only changed labels and positions."""
        import displayio

        columns = new_malden_bus_columns(screen, now_epoch)
        key = tuple(x for x, _title, _status, _stale, _rows in columns)
        scene = getattr(self, "_new_malden_bus_scene", None)
        built = scene is None or scene[0] != key
        if built:
            root = displayio.Group()
            states = []
            for x, _title, _status, _stale, _rows in columns:
                slots = []
                # The slide can show two settled rows and one entering/leaving
                # row. Keep those slots for both stops, independent of feed size.
                for _ in range(3):
                    row_group = displayio.Group()
                    row_group.y = 40
                    labels = [self._label(row_group, "", color, x + offset, 3)
                              for (offset, _width), color in zip(
                                  NEW_MALDEN_ROW_FIELDS,
                                  (0xFFAA00, 0xFFAA00, 0xFFFFFF, 0xFFFFFF))]
                    root.append(row_group)
                    slots.append([row_group, labels, None])
                states.append({"slots": slots})
            self._mask(root, 0, 0, DISPLAY_WIDTH, 16)
            for (x, title, _status, stale, _rows), state in zip(columns, states):
                state["title"] = self._label(
                    root, title, 0xFF3300 if stale else 0xFFAA00, x + 1, 3
                )
                state["stale"] = self._label(root, "!", 0xFF3300, DISPLAY_WIDTH, 3)
                state["stale"].x = x + 78 if stale else DISPLAY_WIDTH
                state["status"] = self._label(root, "", 0xFFFFFF, x + 1, 11)
                state["first_row"] = [
                    self._label(root, "", color, x + offset, 11)
                    for (offset, _width), color in zip(
                        NEW_MALDEN_ROW_FIELDS,
                        (0xFFAA00, 0xFFAA00, 0xFFFFFF, 0xFFFFFF),
                    )
                ]
                if x == 128:
                    state["clock"] = self._label(
                        root, clock_time[:5], 0xFFAA00, x + 96, 3
                    )
            scene = (key, root, states)
            self._new_malden_bus_scene = scene
        _, root, states = scene
        changed = built
        pause = screen.get("upcoming_bus_pause_seconds", 2)
        for column, state in zip(columns, states):
            x, _title, status, stale, rows = column
            title_label = state["title"]
            if title_label.text != _title:
                title_label.text = _title
                changed = True
            title_color = 0xFF3300 if stale else 0xFFAA00
            if title_label.color != title_color:
                title_label.color = title_color
                changed = True
            stale_label = state["stale"]
            stale_x = x + 78 if stale else DISPLAY_WIDTH
            if stale_label.x != stale_x:
                stale_label.x = stale_x
                changed = True
            clock_label = state.get("clock")
            if clock_label is not None and clock_label.text != clock_time[:5]:
                clock_label.text = clock_time[:5]
                changed = True

            status_label = state["status"]
            empty_message = (
                "" if rows else
                "OFF" if status == "disabled" else
                "Unavailable" if status == "unavailable" else
                "No live buses"
            )
            status_color = 0xFF3300 if stale else 0xFFFFFF
            if status_label.text != empty_message:
                status_label.text = empty_message
                changed = True
            if status_label.color != status_color:
                status_label.color = status_color
                changed = True

            first_fields = state["first_row"]
            first_row = _new_malden_row_fields(rows[0]) if rows else ()
            for label, (_offset, value, color) in zip(first_fields, first_row):
                if label.text != value:
                    label.text = value
                    changed = True
                if label.color != color:
                    label.color = color
                    changed = True
            if not first_row:
                for label in first_fields:
                    if label.text:
                        label.text = ""
                        changed = True

            positions = new_malden_upcoming_positions(len(rows), phase, pause)
            for slot_index, slot in enumerate(state["slots"]):
                row_group, labels, last_row = slot
                y = 40
                if slot_index < len(positions):
                    index, y = positions[slot_index]
                    row = rows[index]
                    if last_row != row:
                        for label, (_offset, value, color) in zip(
                            labels, _new_malden_row_fields(row)
                        ):
                            label.text = value
                            label.color = color
                        slot[2] = row
                        changed = True
                if row_group.y != y:
                    row_group.y = y
                    changed = True
        if self.display.root_group is not root:
            self._present(root)
        elif changed:
            self._refresh("bus_departures_combined")

    def _bus_departures_split(self, group, screen, now_epoch=None, phase=0, clock_time="--:--"):
        """Legacy split timetable and single-frame bus rendering for tests."""
        if screen.get("bus_layout") == "new_malden_j_l":
            columns = new_malden_bus_columns(screen, now_epoch)
            clipped = False
            for x, title, status, stale, rows in columns:
                for index, y in new_malden_upcoming_positions(len(rows), phase, screen.get("upcoming_bus_pause_seconds", 2)):
                    clipped = clipped or y < 16
                    for offset, value, color in _new_malden_row_fields(rows[index]):
                        self._label(group, value, color, x + offset, y + 3)
            if clipped:
                self._mask(group, 0, 0, DISPLAY_WIDTH, 16)
            self._new_malden_fixed(group, columns, clock_time)
            return
        for x, title, status, stale, rows in split_sl7_rows(screen, now_epoch):
            self._label(group, title, 0xFF3300 if stale else 0xFFAA00, x + 1, 3)
            if stale and rows:
                self._label(group, "!", 0xFF3300, x + 119, 3)
            if not rows:
                text = ("OFF" if status == "disabled" else
                        "Unavailable" if status == "unavailable" else
                        "STALE" if stale else "No services")
                self._label(group, text, 0xFF3300 if stale or status == "unavailable"
                            else 0xFFFFFF, x + 2, 11)
                continue
            for index, (due, time_text, cancelled, _delayed) in enumerate(rows):
                y = 11 + index * 8
                time_color = 0xFF3300 if cancelled else 0xFFFFFF
                prefix, value = split_sl7_due_parts(due)
                due_color = 0xFF3300 if cancelled or prefix == "CXL" else 0xFFAA00
                self._label(group, time_text[:5], time_color, x + SL7_TIME_COLUMN_X, y)
                self._label(group, prefix, due_color, x + SL7_DUE_COLUMN_X, y)
                if value:
                    value_x = x + SL7_DUE_COLUMN_X + len("Due in ") * (WEATHER_FONT_WIDTH + WEATHER_GAP)
                    self._label(group, value, 0xFFFFFF, value_x, y)

    def _calendar(self, group, screen, phase, clock_date=""):
        events, visible, start, progress = _agenda_state(screen, phase)
        if not events:
            self._label(group, "No upcoming events", 0xFFFFFF, 0, AGENDA_FIRST_Y)
        else:
            row_count = min(len(events) - start, visible * 2 if progress > 0 else visible)
            y_offset = int(progress * visible * AGENDA_ROW_HEIGHT)
            for slot in range(max(0, row_count)):
                event_index = start + slot
                if event_index >= len(events):
                    break
                event = events[event_index]
                when, title = calendar_row_parts(event)
                y = AGENDA_FIRST_Y + slot * AGENDA_ROW_HEIGHT - y_offset
                due = todoist_due_label(event, clock_date) if screen.get("source") in ("todoist", "cubs_ics") else ""
                if due:
                    due_x = _right_aligned_x(due, DISPLAY_WIDTH)
                    title_width = max(0, due_x - HEADER_GAP - AGENDA_TITLE_X)
                    title_chars = max(1, title_width // 5)
                    title_x = AGENDA_TITLE_X + agenda_marquee_x(
                        title,
                        phase,
                        visible_chars=title_chars,
                        font_width=5,
                        speed=TODOIST_MARQUEE_SPEED,
                        pause_seconds=TODOIST_MARQUEE_PAUSE_SECONDS,
                    )
                    self._label(group, title, 0xFFFFFF, title_x, y)
                    # Clip the moving title before the fixed due/event label
                    # is painted, so long text cannot overlap it.
                    self._mask(
                        group,
                        due_x - HEADER_GAP,
                        y - 3,
                        DISPLAY_WIDTH - due_x + HEADER_GAP,
                        AGENDA_ROW_HEIGHT,
                    )
                else:
                    self._label(group, title, 0xFFFFFF, agenda_title_marquee_x(title, phase), y)
                self._mask(group, 0, y - 3, AGENDA_TITLE_X, AGENDA_ROW_HEIGHT)
                self._label(group, when, 0xFFFFFF, 0, y)
                if due:
                    self._label(group, due, 0xFFFFFF, due_x, y)
        self._header_mask(group)
        self._label(group, _clip(screen.get("title") or "UPCOMING", 30), 0xFFAA00, 0, 3)

    def _flash(self, group, screen, phase=0):
        """Build a reminder marquee or a compact, paged assistant message."""
        import displayio
        if screen.get("title") == "ASSISTANT":
            self._label(group, "ASSISTANT", 0xFFAA00, 0, 2)
            _, lines = assistant_message_page(screen.get("label"), phase)
            for index, line in enumerate(lines):
                self._label(group, line, 0xFFFFFF, 0, ASSISTANT_MESSAGE_TEXT_Y + index * 8)
            return group

        motion = displayio.Group(x=reminder_scroll_x(screen, phase))
        bitmap = displayio.Bitmap(REMINDER_CLOCK_SIZE, REMINDER_CLOCK_SIZE, 2)
        palette = displayio.Palette(2)
        palette.make_transparent(0)
        palette[1] = 0xFFAA00
        for x in range(REMINDER_CLOCK_SIZE):
            for y in range(REMINDER_CLOCK_SIZE):
                if reminder_clock_pixel(x, y):
                    bitmap[x, y] = 1
        motion.append(displayio.TileGrid(bitmap, pixel_shader=palette, x=0, y=1))
        label = str(screen.get("label") or "")
        self._scaled_label(motion, label,
                           0xFFFFFF, REMINDER_TEXT_X, 5, scale=REMINDER_TEXT_SCALE)
        group.append(motion)
        return motion

    def _show_flash(self, screen, phase):
        import displayio
        assistant = screen.get("title") == "ASSISTANT"
        page_index = assistant_message_page(screen.get("label"), phase)[0] if assistant else None
        key = (
            screen.get("id"),
            screen.get("title"),
            screen.get("label"),
            screen.get("duration_seconds"),
            page_index,
        )
        changed = False
        if getattr(self, "_flash_key", None) != key:
            self._flash_group = displayio.Group()
            self._flash_motion = self._flash(self._flash_group, screen, phase)
            self._flash_key = key
            changed = True
        if not assistant:
            x = reminder_scroll_x(screen, phase)
            if self._flash_motion.x != x:
                self._flash_motion.x = x
                changed = True
        self._attach_brightness_overlay(self._flash_group)
        if self.display.root_group is not self._flash_group:
            self.display.root_group = self._flash_group
            changed = True
        if changed:
            self._refresh(self._animation_class(screen, phase))

    def _timer_sprite(self, rows, colors, symbols, x=0, y=0, scale=1):
        """Bind a TileGrid to bounded shared immutable timer sprite art."""
        import displayio
        bitmap, palette = _timer_sprite_asset(displayio, rows, colors, symbols, scale)
        return displayio.TileGrid(bitmap, pixel_shader=palette, x=x, y=y)

    def _timer_clock_bitmap_fill(self, text):
        """Reuse a single 3x7 bitmap throughout the countdown."""
        bitmap = self._timer_clock_bitmap
        bitmap.fill(0)
        scale = self._timer_clock_scale
        for position, char in enumerate(text):
            glyph = CLOCK_FONT[char]
            for dy, row in enumerate(glyph):
                for dx, pixel in enumerate(row):
                    if pixel == "1":
                        for sy in range(scale):
                            for sx in range(scale):
                                bitmap[position * 4 * scale + dx * scale + sx,
                                       dy * scale + sy] = 1

    def _show_oven_timer(self, screen, phase):
        import displayio
        remaining = screen.get("remaining_seconds")
        text = format_minute_countdown(remaining) if remaining is not None else ""
        clock_x, clock_y, scale, width = clock_layout(text) if text else (256, 0, 1, 0)
        kitchen = screen.get("theme") == "kitchen"
        preheat = (not kitchen and screen.get("preheat_active", False))
        temp_text = (oven_preheat_label_text(
            screen.get("preheat_current"), screen.get("preheat_target"),
            screen.get("preheat_stale", False)) if preheat else None)
        temp_scale = oven_preheat_label_scale(temp_text, clock_x) if preheat else 0
        key = ("kitchen" if kitchen else "oven", scale, width, preheat, temp_scale)
        changed = False
        if getattr(self, "_timer_scene_key", None) != key:
            group = displayio.Group()
            colors = OVEN_COLORS_2BIT if MATRIX_BIT_DEPTH == 2 else OVEN_COLORS
            group.append(self._timer_sprite(KITCHEN_TIMER_ROWS if kitchen else OVEN_ROWS,
                                           colors, OVEN_SYMBOLS, x=5, y=4, scale=2))
            if kitchen:
                self._label(group, "Kitchen Timer", colors[2], 42, 11)
            else:
                if preheat:
                    preheat_current = screen.get("preheat_current")
                    preheat_target = screen.get("preheat_target")
                    preheat_stale = screen.get("preheat_stale", False)
                    self._oven_preheat_current = preheat_current
                    self._oven_preheat_target = preheat_target
                    self._oven_preheat_stale = preheat_stale
                    self._oven_preheat_text = temp_text
                    label_x = oven_preheat_label_position(temp_text, clock_x, temp_scale)
                    label_y = oven_preheat_label_y(temp_scale)
                    self._oven_preheat_label = self._temperature_label(
                        group, temp_text, colors[2], label_x, label_y, temp_scale)
                else:
                    label_x, label_y = oven_label_position(clock_x)
                    group.append(self._timer_sprite(
                        OVEN_LABEL_ROWS, colors, OVEN_SYMBOLS,
                        x=label_x, y=label_y, scale=OVEN_LABEL_SCALE))
            waves = []
            if not kitchen:
                heat = self._timer_sprite(OVEN_HEAT_ROWS, colors, OVEN_SYMBOLS, scale=2)
                waves.append(heat)
                group.append(heat)
                for _ in range(2):
                    tile = displayio.TileGrid(heat.bitmap, pixel_shader=heat.pixel_shader)
                    group.append(tile)
                    waves.append(tile)
            palette = displayio.Palette(2)
            palette[0], palette[1] = 0, 0xFFFFFF
            palette.make_transparent(0)
            self._timer_clock_bitmap = None
            self._timer_clock_scale = scale
            if text:
                self._timer_clock_bitmap = displayio.Bitmap(width, 7 * scale, 2)
                group.append(displayio.TileGrid(self._timer_clock_bitmap,
                    pixel_shader=palette, x=clock_x, y=clock_y))
            self._timer_group = group
            self._timer_scene_key = key
            self._timer_clock_text = None
            self._oven_waves = waves
            # Drop references to previous timer sprites when switching scenes.
            self._timer_actor_frames = []
            self._timer_markers = []
            self._timer_accents = []
            self._timer_pending_label = None
            changed = True
        if text and text != self._timer_clock_text:
            self._timer_clock_bitmap_fill(text)
            self._timer_clock_text = text
            changed = True
        if preheat:
            preheat_current = screen.get("preheat_current")
            preheat_target = screen.get("preheat_target")
            preheat_stale = screen.get("preheat_stale", False)
            if (preheat_current != self._oven_preheat_current or
                    preheat_target != self._oven_preheat_target or
                    preheat_stale != self._oven_preheat_stale):
                temp_text = oven_preheat_label_text(
                    preheat_current, preheat_target, preheat_stale)
                self._oven_preheat_current = preheat_current
                self._oven_preheat_target = preheat_target
                self._oven_preheat_stale = preheat_stale
                if self._oven_preheat_text != temp_text:
                    label_x = oven_preheat_label_position(
                        temp_text, clock_x, temp_scale)
                    label_y = oven_preheat_label_y(temp_scale)
                    new_label = self._temperature_label(
                        None, temp_text,
                        OVEN_COLORS_2BIT[2] if MATRIX_BIT_DEPTH == 2 else OVEN_COLORS[2],
                        label_x, label_y, temp_scale)
                    for index in range(len(self._timer_group)):
                        if self._timer_group[index] is self._oven_preheat_label:
                            self._timer_group.pop(index)
                            self._timer_group.insert(index, new_label)
                            break
                    self._oven_preheat_label = new_label
                    self._oven_preheat_text = temp_text
                    changed = True
            self._oven_preheat_label.x = oven_preheat_label_position(
                self._oven_preheat_text, clock_x, temp_scale)
            self._oven_preheat_label.y = oven_preheat_label_y(temp_scale)
        for tile, pos in zip(self._oven_waves, oven_heat_positions(phase)):
            if (tile.x, tile.y) != pos:
                tile.x, tile.y = pos
                changed = True
        if self.display.root_group is not self._timer_group:
            self._present(self._timer_group)
        elif changed:
            self._refresh("oven_heat")

    def _show_alexa_timer(self, screen, phase):
        """Only complete timers allocate animated scenery; no per-frame bitmaps."""
        timer_views = screen.get("timers") or ()
        if screen.get("state") != "complete" and len(timer_views) > 1:
            self._show_alexa_multi_timer(screen, phase)
            return
        # Release the bounded multi-pane scene when the renderer returns to
        # the established full-width single-timer scene.
        if (not screen.get("timer_focus")
                and getattr(self, "_multi_timer_group", None) is not None):
            self._multi_timer_group = None
            self._multi_timer_bitmap = None
            self._multi_timer_key = None
            self._multi_timer_cache = None
        if (screen.get("theme") == "kitchen" or
                (screen.get("theme") == "cooking" and
                 screen.get("device", "oven") == "oven")):
            self._show_oven_timer(screen, phase)
            return
        import displayio
        state = screen.get("state")
        complete = state == "complete"
        running = state == "running"
        theme = screen.get("theme")
        if theme not in SEMANTIC_THEMES and theme not in TIMER_THEMES:
            # "generic" retains the existing four-artwork selection, while
            # old publishers lacking a theme remain fully compatible.
            theme = theme_for_timer(screen.get("timer_id"), screen.get("label"))
        semantic = theme in SEMANTIC_THEMES
        pending = (screen.get("theme_status") == "pending" and not complete)
        text = format_countdown(screen.get("remaining_seconds", 0))
        clock_x, clock_y, scale, clock_width = clock_layout(text)
        caption_limit = max(1, min(24, (clock_x - 4) // 4))
        caption = timer_caption(screen.get("label"), caption_limit)
        progress = screen.get("progress") or 0
        elapsed = max(0.0, float(screen.get("completion_elapsed_seconds", 0) or 0))
        # Hour count changes can alter the text width without changing scale.
        # Rebuild the bitmap and reposition the whole scene on those boundaries.
        key = (screen.get("id"), screen.get("timer_id"), state, theme, pending, caption, scale, clock_width,
               bool(screen.get("upstream_stale")))
        changed = False
        if getattr(self, "_timer_scene_key", None) != key:
            group = displayio.Group()
            accent_tiles = []
            if complete:
                # Static 194x32 background, built once when timer reaches zero.
                bitmap = displayio.Bitmap(SCENE_WIDTH, 32, 8)
                colors = (
                    SEMANTIC_BACKGROUND_COLORS_2BIT[theme] if semantic and MATRIX_BIT_DEPTH == 2
                    else SEMANTIC_BACKGROUND_COLORS[theme] if semantic
                    else BACKGROUND_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                    else BACKGROUND_COLORS[theme]
                )
                palette = displayio.Palette(8)
                for i, color in enumerate(colors):
                    palette[i] = color
                for y in range(32):
                    for x in range(SCENE_WIDTH):
                        bitmap[x, y] = (semantic_background_index(theme, x, y) if semantic
                                        else background_index(theme, x, y))
                group.append(displayio.TileGrid(bitmap, pixel_shader=palette))
                # Moving only two small sprites keeps refresh/GC bounded.
                rows = (SEMANTIC_ACCENT_ROWS[theme] if semantic
                        else ACCENT_ROWS[theme])
                symbols = {".": 0, "S": 1, "R": 2, "W": 1}
                accent = (
                    SEMANTIC_ACCENT_COLORS_2BIT[theme] if semantic and MATRIX_BIT_DEPTH == 2
                    else SEMANTIC_ACCENT_COLORS[theme] if semantic
                    else ACCENT_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                    else ACCENT_COLORS[theme]
                )
                colors = (0, accent, 0xFF5555 if MATRIX_BIT_DEPTH == 2 else 0xF46464)
                prototype = self._timer_sprite(rows, colors, symbols)
                for i in range(2):
                    pos = (semantic_accent_positions(theme, elapsed) if semantic
                           else accent_positions(theme, elapsed))[i]
                    if i == 0:
                        tile = prototype
                    else:
                        tile = displayio.TileGrid(prototype.bitmap,
                                                   pixel_shader=prototype.pixel_shader)
                    tile.x, tile.y = pos
                    group.append(tile)
                    accent_tiles.append(tile)
            if semantic and not pending:
                # Fixed destination next to the countdown in every live frame:
                # bedtime -> BED, leaving -> DOOR, timeout -> TABLET.
                bx, by = destination_position(theme, clock_x)
                destination_colors = (DESTINATION_COLORS_2BIT[theme]
                                      if MATRIX_BIT_DEPTH == 2 else
                                      DESTINATION_COLORS[theme])
                group.append(self._timer_sprite(
                    DESTINATION_ROWS[theme], destination_colors,
                    DESTINATION_SYMBOLS[theme], x=bx, y=by, scale=2))
            pending_label = None
            caption_bitmap = displayio.Bitmap(max(1, len(caption)) * 4, 5, 2)
            caption_palette = displayio.Palette(2)
            caption_palette[0] = 0
            caption_palette.make_transparent(0)
            caption_palette[1] = 0xFFFFFF
            for ci, char in enumerate(caption):
                for cy, row in enumerate(CAPTION_GLYPHS[char]):
                    for cx, pixel in enumerate(row):
                        if pixel == "1":
                            caption_bitmap[ci * 4 + cx, cy] = 1
            group.append(displayio.TileGrid(caption_bitmap,
                                            pixel_shader=caption_palette, x=1, y=0))
            if pending:
                pending_label = self._label(
                    group, "Timer Started:", 0x00FFFF, 5, 17)
            if screen.get("upstream_stale"):
                self._label(group, "STALE", 0x888888, 0, 1)
            palette = displayio.Palette(2)
            palette[0], palette[1] = 0, (0x00FF00 if semantic and complete else
                                         0xB2FFBD if complete else 0xFFFFFF)
            palette.make_transparent(0)
            clock_bitmap = displayio.Bitmap(clock_width, 7 * scale, 2)
            clock_grid = displayio.TileGrid(clock_bitmap, pixel_shader=palette,
                                             x=clock_x, y=clock_y)
            group.append(clock_grid)
            self._timer_clock_bitmap = clock_bitmap
            self._timer_clock_scale = scale
            self._timer_clock_text = text
            self._timer_clock_grid = clock_grid
            self._timer_clock_bitmap_fill(text)
            marker_tiles = []
            if not complete and not pending:
                if theme == "caterpillar":
                    marker = self._timer_sprite(
                        TIMER_APPLE_ROWS,
                        TIMER_APPLE_COLORS_2BIT if MATRIX_BIT_DEPTH == 2 else TIMER_APPLE_COLORS,
                        TIMER_APPLE_PALETTE,
                        scale=TIMER_APPLE_SCALE)
                else:
                    rows = ("..Y..", ".YYY.", "YYYYY", ".YYY.", "..Y..") if theme == "stars" else ("YYYYYYY", "YYYYYYY")
                    marker = self._timer_sprite(rows, (0, 0xFFFF00 if semantic else 0xFFE36A),
                                                {".": 0, "Y": 1})
                for i in range(TIMER_APPLE_COUNT):
                    if i == 0:
                        tile = marker
                    else:
                        tile = displayio.TileGrid(marker.bitmap,
                                                   pixel_shader=marker.pixel_shader)
                    group.append(tile)
                    marker_tiles.append(tile)
            actor_frames = []
            if not pending:
                actor_rows = (CHARACTER_ROWS[theme] if semantic else
                              TIMER_CATERPILLAR_ROWS if theme == "caterpillar"
                              else SPRITE_ROWS[theme])
                actor_colors = (
                    CHARACTER_COLORS_2BIT[theme] if semantic and MATRIX_BIT_DEPTH == 2
                    else CHARACTER_COLORS[theme] if semantic
                    else TIMER_CATERPILLAR_COLORS_2BIT if theme == "caterpillar" and MATRIX_BIT_DEPTH == 2
                    else TIMER_CATERPILLAR_COLORS if theme == "caterpillar"
                    else SPRITE_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                    else SPRITE_COLORS[theme]
                )
                actor_symbols = (CHARACTER_SYMBOLS[theme] if semantic else
                                 TIMER_CATERPILLAR_PALETTE if theme == "caterpillar"
                                 else SPRITE_SYMBOLS[theme])
                for turns in range(4 if complete and not semantic and
                                   theme != "caterpillar" else 1):
                    tile = self._timer_sprite(
                        rotate_sprite(actor_rows, turns), actor_colors, actor_symbols,
                        x=-100, y=0, scale=TIMER_ACTOR_SCALE)
                    group.append(tile)
                    actor_frames.append(tile)
            self._timer_scene_key = key
            self._timer_group = group
            self._oven_waves = None
            self._timer_actor_frames = actor_frames
            self._timer_markers = marker_tiles
            self._timer_accents = accent_tiles
            self._timer_markers_eaten = None
            self._timer_pose = None
            self._timer_pending_label = pending_label
            self._timer_pending_color = None
            # Do not present yet: markers and the active actor still need
            # their first positions. The final check publishes once ready.
            changed = True
        if text != self._timer_clock_text:
            # Scale changes rebuild the scene; within one scale reuse bitmap.
            self._timer_clock_bitmap_fill(text)
            self._timer_clock_text = text
            changed = True
        if pending:
            # Discrete palette steps keep the pending label readable without
            # allocating a full-screen animation bitmap.
            color = PENDING_COLOURS[int(max(0.0, float(phase)) * 3) % len(PENDING_COLOURS)]
            if color != self._timer_pending_color:
                self._timer_pending_label.color = color
                self._timer_pending_color = color
                changed = True
            frame_index, x, y = 0, 0, 0
        elif not complete:
            eaten = timer_apples_eaten(progress)
            if eaten != self._timer_markers_eaten:
                for i, tile in enumerate(self._timer_markers):
                    x = (-20 if i < eaten else
                         semantic_marker_x(theme, clock_x, i) if semantic else
                         timer_apple_center(clock_x, i) -
                         (4 * TIMER_APPLE_SCALE if theme == "caterpillar" else 3))
                    y = 12 if theme == "caterpillar" else (21 if theme == "stars" else 28)
                    if tile.x != x or tile.y != y:
                        tile.x, tile.y = x, y
                        changed = True
                self._timer_markers_eaten = eaten
            if semantic:
                frame_index = 0
                x, y = semantic_character_position(theme, clock_x, progress)
            else:
                head_x = caterpillar_position(clock_x, progress)
                bob = (int(max(0.0, float(phase)) * 3) % 2
                       if theme == "caterpillar" and running else 0)
                frame_index = 0
                x, y = actor_position(theme, clock_x, head_x, bob=bob)
        else:
            frame_index, xshift, yshift = finish_pose(theme, elapsed)
            if semantic:
                frame_index = 0
                x, y = semantic_character_position(
                    theme, clock_x, 1.0, completed=True, vertical_offset=yshift)
            else:
                x, y = actor_position(
                    theme, clock_x, 0, complete=True, turns=frame_index,
                    vertical_offset=yshift)
                x += xshift
            positions = (semantic_accent_positions(theme, elapsed) if semantic
                         else accent_positions(theme, elapsed))
            for tile, pos in zip(self._timer_accents, positions):
                if (tile.x, tile.y) != pos:
                    tile.x, tile.y = pos
                    changed = True
        pose = (frame_index, x, y)
        if pose != self._timer_pose:
            for i, tile in enumerate(self._timer_actor_frames):
                tx = x if i == frame_index else -100
                if tile.x != tx or (i == frame_index and tile.y != y):
                    tile.x = tx
                    if i == frame_index:
                        tile.y = y
                    changed = True
            self._timer_pose = pose
        if self.display.root_group is not self._timer_group:
            self._present(self._timer_group)
        elif changed:
            self._refresh("timer_car")

    def _show_alexa_multi_timer(self, screen, phase):
        """Render two panes or a three-row page using one retained indexed bitmap."""
        import displayio
        timers = screen.get("timers") or ()
        if len(timers) > 3:
            page_count = (len(timers) + 2) // 3
            page = int(screen.get("timer_page") if screen.get("timer_page") is not None
                       else timer_page_index(len(timers), phase)) % page_count
            visible = timers[page * 3:page * 3 + 3]
        else:
            visible = timers
        pane_count = 2 if len(timers) == 2 else 3
        count = pane_count
        # Bitmap lifetime follows only the bounded layout shape. Timer identity,
        # theme handoff and page turns update the existing pane slots in place.
        key = pane_count
        changed = False
        if getattr(self, "_multi_timer_key", None) != key:
            bitmap = displayio.Bitmap(DISPLAY_WIDTH, 32, 16)
            palette = displayio.Palette(16)
            for index, color in enumerate(TIMER_MULTI_COLORS_2BIT):
                palette[index] = color
            group = displayio.Group()
            group.append(displayio.TileGrid(bitmap, pixel_shader=palette))
            self._multi_timer_bitmap = bitmap
            self._multi_timer_group = group
            self._multi_timer_key = key
            self._multi_timer_cache = [None] * count
            changed = True
        bitmap = self._multi_timer_bitmap

        for index in range(pane_count):
            if index >= len(visible):
                if self._multi_timer_cache[index] is not None:
                    if pane_count == 2:
                        _multi_timer_clear(bitmap, index * 128, 0, 127, 32)
                    else:
                        _multi_timer_clear(bitmap, 0, index * 11, 256, 11)
                    self._multi_timer_cache[index] = None
                    changed = True
                continue
            timer = visible[index]
            caption = timer.get("display_label") or timer.get("label") or "Timer"
            prefix = ""
            if timer.get("state") == "paused":
                prefix = "PAUSED "
            if timer.get("stale"):
                prefix = "~" + prefix
            pending = timer.get("theme_status") == "pending"
            if pending:
                prefix = "WAIT " + prefix
            caption = prefix + caption
            clock = format_countdown(timer.get("remaining_seconds", 0))
            progress = max(0.0, min(1.0, float(timer.get("progress") or 0)))
            theme = timer.get("theme")
            if theme not in SEMANTIC_THEMES:
                theme = theme_for_timer(timer.get("timer_id"), timer.get("label"))
            cache = self._multi_timer_cache[index]
            if pane_count == 2:
                x0, y0, width = index * 128, 0, 128
                caption_x, caption_y, caption_limit = x0 + 3, 0, 30
                sprite_x = x0 + 4 + int(progress * 44)
                sprite_y = 8
                clock_x, clock_y = x0 + 88, 23
                bar_x, bar_y, bar_width = x0 + 5, 30, 76
                if index == 1:
                    for yy in range(32):
                        _multi_timer_put(bitmap, 127, yy, 10)
            else:
                y0 = index * 11
                x0, width = 0, 256
                caption_x, caption_y, caption_limit = 10, y0 + 1, 50
                sprite_x, sprite_y = 1, y0 + 2
                clock_x, clock_y = 220, y0 + 2
                bar_x, bar_y, bar_width = 10, y0 + 9, 210
            caption_key = (caption, caption_x, caption_y, bool(timer.get("stale")))
            if cache is None or cache[0] != caption_key:
                _multi_timer_clear(bitmap, caption_x, caption_y, caption_limit * 4, 6)
                _multi_timer_caption(bitmap, caption, caption_x, caption_y, caption_limit,
                                     4 if timer.get("stale") else 1)
                changed = True
            if cache is None or cache[1] != clock:
                _multi_timer_clear(bitmap, clock_x, clock_y, 36, 7)
                _multi_timer_clock(bitmap, clock, clock_x, clock_y,
                                   7 if timer.get("state") == "complete" else 1)
                changed = True
            progress_pixels = int(progress * bar_width)
            if cache is None or cache[2] != progress_pixels:
                _multi_timer_clear(bitmap, bar_x, bar_y, bar_width, 1)
                for px in range(progress_pixels):
                    _multi_timer_put(bitmap, bar_x + px, bar_y, 2)
                changed = True
            sprite_key = (theme, pending, sprite_x, sprite_y)
            if cache is None or cache[3] != sprite_key:
                # Clear only the actor's reserved box; destinations and clocks
                # use separate regions and remain untouched.
                if pane_count == 2:
                    _multi_timer_clear(bitmap, x0 + 3, 7, 64, 20)
                    _multi_timer_clear(bitmap, x0 + 68, 7, 14, 18)
                else:
                    _multi_timer_clear(bitmap, 0, y0 + 1, 9, 8)
                if not pending:
                    if theme in SEMANTIC_THEMES:
                        rows = CHARACTER_ROWS[theme]
                        symbols = CHARACTER_SYMBOLS[theme]
                        palette = (CHARACTER_COLORS_2BIT[theme]
                                   if MATRIX_BIT_DEPTH == 2 else CHARACTER_COLORS[theme])
                    elif theme in SPRITE_ROWS:
                        rows = SPRITE_ROWS[theme]
                        symbols = SPRITE_SYMBOLS[theme]
                        palette = (SPRITE_COLORS_2BIT[theme]
                                   if MATRIX_BIT_DEPTH == 2 else SPRITE_COLORS[theme])
                    else:
                        # The legacy caterpillar is intentionally wider than a
                        # compact pane; use the shared indexed star sprite.
                        rows = SPRITE_ROWS["stars"]
                        symbols = SPRITE_SYMBOLS["stars"]
                        palette = (SPRITE_COLORS_2BIT["stars"]
                                   if MATRIX_BIT_DEPTH == 2 else SPRITE_COLORS["stars"])
                    source_height, source_width = len(rows), len(rows[0])
                    if pane_count == 2:
                        draw_width, draw_height = source_width, source_height
                    else:
                        draw_width, draw_height = 7, 7
                    for sy in range(draw_height):
                        source_y = (sy * source_height) // draw_height
                        for sx in range(draw_width):
                            source_x = (sx * source_width) // draw_width
                            symbol = rows[source_y][source_x]
                            palette_index = symbols[symbol]
                            if palette_index:
                                _multi_timer_put(
                                    bitmap, sprite_x + sx, sprite_y + sy,
                                    TIMER_MULTI_COLOR_INDEX.get(palette[palette_index], 1))
                    if pane_count == 2 and theme in DESTINATION_ROWS:
                        drows = DESTINATION_ROWS[theme]
                        dcolors = (DESTINATION_COLORS_2BIT[theme]
                                   if MATRIX_BIT_DEPTH == 2 else DESTINATION_COLORS[theme])
                        for sy, row in enumerate(drows):
                            for sx, symbol in enumerate(row):
                                palette_index = DESTINATION_SYMBOLS[theme][symbol]
                                if palette_index:
                                    _multi_timer_put(
                                        bitmap, x0 + 69 + sx, 8 + sy,
                                        TIMER_MULTI_COLOR_INDEX.get(dcolors[palette_index], 1))
                changed = True
            self._multi_timer_cache[index] = (
                caption_key, clock, progress_pixels, sprite_key)
        if self.display.root_group is not self._multi_timer_group:
            self._present(self._multi_timer_group)
        elif changed:
            self._refresh("timer_car")

    def _todoist_cache_matches(self, screen, clock_date):
        weather = screen.get("weather")
        weather_icon = weather.get("icon") if isinstance(weather, dict) else None
        weather_temp = weather.get("temperature_c") if isinstance(weather, dict) else None
        weather_stale = bool(weather.get("stale")) if isinstance(weather, dict) else False
        return (
            self._todoist_group is not None
            and self._todoist_events == screen.get("events")
            and self._todoist_clock_date == clock_date
            and self._todoist_title == screen.get("title")
            and self._todoist_stale == bool(screen.get("stale"))
            and self._todoist_viewport_size == max(1, int(screen.get("viewport_size") or AGENDA_VISIBLE_ROWS))
            and self._todoist_page_step == max(1, int(screen.get("page_step") or 1))
            and self._todoist_page_seconds == (screen.get("page_seconds") or 5)
            and self._todoist_weather_icon == weather_icon
            and self._todoist_weather_temp == weather_temp
            and self._todoist_weather_stale == weather_stale
        )

    def _todoist_title_bitmap(self, group, text):
        """Rasterise a title with the PCF glyph advances used by Label.

        Long titles used to retain one Label per 24-character chunk. A compact
        one-bit bitmap keeps the same glyph positions while reducing each row
        to one small bitmap and one tile. The Label path remains available for
        lightweight test fonts and runtimes without glyph access.
        """
        if not hasattr(self.font, "get_glyph"):
            for chunk_start in range(0, max(1, len(text)), 24):
                self._label(
                    group, text[chunk_start:chunk_start + 24], 0xFFFFFF,
                    chunk_start * WEATHER_FONT_WIDTH, 0,
                )
            return None

        import displayio

        text = str(text or "")
        if hasattr(self.font, "load_glyphs"):
            self.font.load_glyphs(set(ord(character) for character in text))
        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]

        glyphs = []
        min_x = min_y = 0
        max_x = max_y = 0
        chunk_cursor = 0
        for index, character in enumerate(text):
            # Labels are deliberately split every 24 characters. Preserve the
            # exact origin of each chunk, including the prior fixed 6px step.
            chunk_start = (index // 24) * 24
            if index % 24 == 0:
                chunk_cursor = 0
            chunk_x = chunk_start * WEATHER_FONT_WIDTH
            glyph = self.font.get_glyph(ord(character))
            if glyph is None:
                continue
            glyph_x = chunk_x + chunk_cursor + glyph.dx
            glyph_y = -glyph.height - glyph.dy + ascent // 2
            glyphs.append((glyph, glyph_x, glyph_y))
            min_x = min(min_x, glyph_x)
            max_x = max(max_x, glyph_x + glyph.width)
            min_y = min(min_y, glyph_y)
            max_y = max(max_y, glyph_y + glyph.height)
            chunk_cursor += glyph.shift_x

        if not glyphs:
            return None
        bitmap = displayio.Bitmap(max(1, max_x - min_x), max(1, max_y - min_y), 2)
        palette = displayio.Palette(2)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = 0xFFFFFF
        for glyph, glyph_x, glyph_y in glyphs:
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if glyph.bitmap[gx, gy]:
                        bitmap[glyph_x - min_x + gx, glyph_y - min_y + gy] = 1
        tile = displayio.TileGrid(bitmap, pixel_shader=palette, x=min_x, y=min_y)
        group.append(tile)
        return tile

    def _todoist_row_fields_bitmap(self, group, when, due, due_x):
        """Keep the stationary date and due fields in one compact bitmap."""
        if not hasattr(self.font, "get_glyph"):
            self._label(group, when, 0xFFFFFF, 0, 0)
            if due:
                self._label(
                    group, due, 0xFF3300 if due == "OVERDUE" else 0xFFFFFF,
                    due_x, 0,
                )
            return False

        import displayio

        fields = ((when, 0, 1), (due, due_x, 2 if due == "OVERDUE" else 1))
        characters = set(ord(character) for text, _, _ in fields for character in text)
        if hasattr(self.font, "load_glyphs"):
            self.font.load_glyphs(characters)
        ascent = getattr(self.font, "ascent", None)
        if ascent is None:
            ascent = self.font.get_bounding_box()[1]

        glyphs = []
        min_x = min_y = 0
        max_x = max_y = 0
        for text, field_x, color_index in fields:
            cursor_x = 0
            for character in text:
                glyph = self.font.get_glyph(ord(character))
                if glyph is None:
                    continue
                glyph_x = field_x + cursor_x + glyph.dx
                glyph_y = -glyph.height - glyph.dy + ascent // 2
                glyphs.append((glyph, glyph_x, glyph_y, color_index))
                min_x = min(min_x, glyph_x)
                max_x = max(max_x, glyph_x + glyph.width)
                min_y = min(min_y, glyph_y)
                max_y = max(max_y, glyph_y + glyph.height)
                cursor_x += glyph.shift_x

        if not glyphs:
            return False
        bitmap = displayio.Bitmap(max(1, max_x - min_x), max(1, max_y - min_y), 3)
        palette = displayio.Palette(3)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = 0xFFFFFF
        palette[2] = 0xFF3300
        for glyph, glyph_x, glyph_y, color_index in glyphs:
            for gy in range(glyph.height):
                for gx in range(glyph.width):
                    if glyph.bitmap[gx, gy]:
                        bitmap[glyph_x - min_x + gx, glyph_y - min_y + gy] = color_index
        group.append(displayio.TileGrid(bitmap, pixel_shader=palette, x=min_x, y=min_y))
        return True

    def tasks_ready(self, screen, clock_date=""):
        return self._todoist_cache_matches(screen, clock_date)

    def prepare_tasks(self, screen, clock_time="--:--", clock_date=""):
        if not self.tasks_ready(screen, clock_date):
            fields = ['_todoist_group','_todoist_rows','_todoist_events','_todoist_clock_date','_todoist_title','_todoist_stale','_todoist_viewport_size','_todoist_page_step','_todoist_page_seconds','_todoist_page_starts','_todoist_page_durations','_todoist_weather_icon','_todoist_weather_temp','_todoist_weather_stale','_todoist_clock_group','_todoist_clock_label','_todoist_weather_group']
            previous = [(name, getattr(self, name, None)) for name in fields]
            try:
                self._build_todoist_scene(screen, clock_time, clock_date)
            except Exception:
                for name, value in previous:
                    setattr(self, name, value)
                raise

    def _build_todoist_scene(self, screen, clock_time, clock_date):
        """Build the Todoist scene once; animation mutates only child positions."""
        import displayio

        root = displayio.Group()
        events = screen.get("events") or ()
        rows = []

        if not events:
            self._label(root, "No upcoming events", 0xFFFFFF, 0, AGENDA_FIRST_Y)
        else:
            for event in events:
                row_group = displayio.Group()
                title_group = displayio.Group()
                when, title = calendar_row_parts(event)
                due = todoist_due_label(event, clock_date)
                due_x = _right_aligned_x(due, DISPLAY_WIDTH) if due else DISPLAY_WIDTH
                title_width = max(0, due_x - HEADER_GAP - AGENDA_TITLE_X) if due else DISPLAY_WIDTH - AGENDA_TITLE_X
                visible_chars = max(1, title_width // WEATHER_FONT_WIDTH)

                self._todoist_title_bitmap(title_group, title)
                row_group.append(title_group)

                # Masks are fixed children of the row. Only title_group.x and
                # row_group.y change while scrolling, so no per-frame Bitmap,
                # Palette, Label or Group allocation is needed.
                if due:
                    self._mask(
                        row_group,
                        due_x - HEADER_GAP,
                        -3,
                        DISPLAY_WIDTH - due_x + HEADER_GAP,
                        AGENDA_ROW_HEIGHT,
                    )
                self._mask(row_group, 0, -3, AGENDA_TITLE_X, AGENDA_ROW_HEIGHT)
                self._todoist_row_fields_bitmap(row_group, when, due, due_x)

                row_group.y = 64
                root.append(row_group)
                rows.append((row_group, title_group, title, visible_chars))

        self._header_mask(root)
        self._label(root, _clip(screen.get("title") or "UPCOMING", 30), 0xFFAA00, 0, 3)
        if screen.get("stale"):
            self._label(root, "STALE", 0xFF3300, STALE_X, 3)

        self._mask(root, HEADER_SLOT_X, 0, HEADER_SLOT_WIDTH, 8)
        clock_group = displayio.Group()
        clock_label = self._label(clock_group, clock_time, 0xFFAA00, CLOCK_X, 3)
        root.append(clock_group)

        weather_group = displayio.Group()
        if isinstance(screen.get("weather"), dict):
            self._header_weather(weather_group, screen.get("weather"), 0)
        root.append(weather_group)

        weather = screen.get("weather")
        self._todoist_group = root
        self._todoist_rows = rows
        self._todoist_events = screen.get("events")
        self._todoist_clock_date = clock_date
        self._todoist_title = screen.get("title")
        self._todoist_stale = bool(screen.get("stale"))
        self._todoist_viewport_size = max(1, int(screen.get("viewport_size") or AGENDA_VISIBLE_ROWS))
        self._todoist_page_step = max(1, int(screen.get("page_step") or 1))
        self._todoist_page_seconds = screen.get("page_seconds") or 5
        last_start = max(0, len(rows) - self._todoist_viewport_size)
        page_starts = list(range(0, last_start + 1, self._todoist_page_step))
        if page_starts[-1] != last_start:
            page_starts.append(last_start)
        page_durations = []
        for start in page_starts:
            longest_scroll = 0.0
            stop = min(len(rows), start + self._todoist_viewport_size)
            for row_index in range(start, stop):
                row = rows[row_index]
                longest_scroll = max(
                    longest_scroll,
                    self._todoist_title_scroll_seconds(row[2], row[3]),
                )
            page_durations.append(
                longest_scroll
                + (TODOIST_MARQUEE_PAUSE_SECONDS if longest_scroll else 0.0)
                + max(0.0, float(self._todoist_page_seconds or 0))
            )
        self._todoist_page_starts = tuple(page_starts)
        self._todoist_page_durations = tuple(page_durations)
        self._todoist_weather_icon = weather.get("icon") if isinstance(weather, dict) else None
        self._todoist_weather_temp = weather.get("temperature_c") if isinstance(weather, dict) else None
        self._todoist_weather_stale = bool(weather.get("stale")) if isinstance(weather, dict) else False
        self._todoist_clock_group = clock_group
        self._todoist_clock_label = clock_label
        self._todoist_weather_group = weather_group

    def _todoist_title_scroll_seconds(self, title, visible_chars):
        """Return the one-way scroll time needed to reveal a Todoist title."""
        visible_chars = max(1, int(visible_chars or 1))
        overflow = max(0, (len(str(title or "")) - visible_chars) * WEATHER_FONT_WIDTH)
        return overflow / max(1.0, float(TODOIST_MARQUEE_SPEED))

    def _todoist_page_transition_at(self, start):
        """Return the dwell time for the Todoist window at ``start``."""
        for index in range(len(self._todoist_page_starts)):
            if self._todoist_page_starts[index] == start:
                return self._todoist_page_durations[index]

        try:
            minimum_page_seconds = max(0.0, float(self._todoist_page_seconds or 0))
        except (TypeError, ValueError):
            minimum_page_seconds = 0.0
        longest_scroll = 0.0
        stop = min(len(self._todoist_rows), max(0, start) + self._todoist_viewport_size)
        for row_index in range(max(0, start), stop):
            row = self._todoist_rows[row_index]
            longest_scroll = max(
                longest_scroll,
                self._todoist_title_scroll_seconds(row[2], row[3]),
            )
        return (
            longest_scroll
            + (TODOIST_MARQUEE_PAUSE_SECONDS if longest_scroll else 0.0)
            + minimum_page_seconds
        )

    def _todoist_page_slide_active(self, phase):
        if len(self._todoist_rows) <= self._todoist_viewport_size:
            return False
        try:
            remaining = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            return False
        starts = self._todoist_page_starts
        for index in range(max(0, len(starts) - 1)):
            start = starts[index]
            remaining -= self._todoist_page_transition_at(start)
            if remaining < AGENDA_SLIDE_SECONDS:
                return remaining > 0.0
            remaining -= AGENDA_SLIDE_SECONDS
        return False

    def _todoist_titles_moving(self, phase):
        try:
            phase = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            phase = 0.0
        visible = self._todoist_viewport_size
        if not visible:
            return False
        remaining = phase
        starts = self._todoist_page_starts
        for index in range(len(starts)):
            start = starts[index]
            duration = self._todoist_page_transition_at(start)
            if remaining <= duration or index == len(starts) - 1:
                stop = min(len(self._todoist_rows), start + visible)
                for row_index in range(start, stop):
                    row = self._todoist_rows[row_index]
                    if remaining < self._todoist_title_scroll_seconds(row[2], row[3]):
                        return True
                return False
            remaining -= duration
            if remaining < AGENDA_SLIDE_SECONDS:
                return False
            remaining -= AGENDA_SLIDE_SECONDS
        return False

    def _todoist_title_x(self, title, phase, visible_chars):
        """Scroll once to the final title position instead of looping."""
        visible_chars = max(1, int(visible_chars or 1))
        overflow = max(0, (len(str(title or "")) - visible_chars) * WEATHER_FONT_WIDTH)
        if overflow <= 0:
            return AGENDA_TITLE_X
        try:
            phase = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            phase = 0.0
        offset = min(
            overflow,
            int(phase * max(1.0, float(TODOIST_MARQUEE_SPEED)) + 1e-9),
        )
        return AGENDA_TITLE_X - offset

    def _update_todoist_scene(self, screen, clock_time, phase):
        """Move cached Todoist groups using page-local animation phases."""
        changed = False
        visible = self._todoist_viewport_size
        event_count = len(self._todoist_rows)
        try:
            phase = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            phase = 0.0

        start = 0
        progress = 0.0
        page_phase = phase
        sliding_from = None

        if event_count > visible:
            remaining = phase
            starts = self._todoist_page_starts
            for index in range(len(starts)):
                candidate = starts[index]
                window_duration = self._todoist_page_transition_at(candidate)
                if remaining <= window_duration or index == len(starts) - 1:
                    start = candidate
                    page_phase = remaining
                    break
                remaining -= window_duration
                if remaining <= AGENDA_SLIDE_SECONDS + 1e-9:
                    if remaining >= AGENDA_SLIDE_SECONDS - 1e-9:
                        remaining = AGENDA_SLIDE_SECONDS
                    else:
                        start = candidate
                        progress = max(0.0, remaining / AGENDA_SLIDE_SECONDS)
                        page_phase = None
                        sliding_from = candidate
                        break
                remaining -= AGENDA_SLIDE_SECONDS

        y_offset = int(progress * self._todoist_page_step * AGENDA_ROW_HEIGHT + 1e-9)

        for index in range(event_count):
            row = self._todoist_rows[index]
            row_group, title_group, title, visible_chars = row
            if progress > 0 and start <= index < start + visible + self._todoist_page_step:
                y = AGENDA_FIRST_Y + (index - start) * AGENDA_ROW_HEIGHT - y_offset
            elif progress <= 0 and start <= index < start + visible:
                y = AGENDA_FIRST_Y + (index - start) * AGENDA_ROW_HEIGHT
            else:
                y = 64
            if row_group.y != y:
                row_group.y = y
                changed = True

            if progress > 0:
                if sliding_from is not None and index < sliding_from + visible:
                    title_phase = self._todoist_title_scroll_seconds(title, visible_chars)
                else:
                    title_phase = 0.0
            elif start <= index < start + visible:
                title_phase = page_phase
            else:
                title_phase = 0.0

            title_x = self._todoist_title_x(title, title_phase, visible_chars)
            if title_group.x != title_x:
                title_group.x = title_x
                changed = True

        if self._todoist_clock_label.text != clock_time:
            self._todoist_clock_label.text = clock_time
            changed = True

        item, offset = _header_item_state(phase, screen.get("weather"))
        clock_x = offset if item == "clock" else DISPLAY_WIDTH
        weather_x = offset if item == "weather" else DISPLAY_WIDTH
        if self._todoist_clock_group.x != clock_x:
            self._todoist_clock_group.x = clock_x
            changed = True
        if self._todoist_weather_group.x != weather_x:
            self._todoist_weather_group.x = weather_x
            changed = True
        return changed

    def _show_todoist(self, screen, clock_time, clock_date, phase):
        """Render Todoist with a persistent scene graph and coordinate-only animation."""
        if not self._todoist_cache_matches(screen, clock_date):
            self._build_todoist_scene(screen, clock_time, clock_date)

        update_started = ticks_ms()
        changed = self._update_todoist_scene(screen, clock_time, phase)
        self._attach_brightness_overlay(self._todoist_group)
        if self.display.root_group is not self._todoist_group:
            self.display.root_group = self._todoist_group
            changed = True
        animation_class = self._animation_class(screen, phase)
        self._record_animation_update(
            "todoist",
            changed,
            elapsed_seconds(update_started),
            animation_class,
        )
        if changed:
            self._refresh(animation_class)

    def _steam_train_cache_matches(self, screen):
        try:
            speed = max(8.0, min(80.0, float(screen.get("animation_speed") or 24)))
        except (TypeError, ValueError):
            speed = 24.0
        return (
            self._steam_train_group is not None
            and self._steam_train_words == str(screen.get("words") or "")
            and self._steam_train_speed == speed
        )

    def _build_steam_train_scene(self, screen):
        import displayio

        root = displayio.Group()
        motion = displayio.Group(x=0, y=STEAM_TRAIN_VERTICAL_OFFSET)
        bitmap = displayio.Bitmap(STEAM_TRAIN_WIDTH, STEAM_TRAIN_HEIGHT, 5)
        palette = displayio.Palette(5)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = 0xFFFFFF
        palette[2] = 0xFFAA00
        palette[3] = 0xAAAAAA
        palette[4] = 0xFF3300

        def fill_rect(x, y, width, height, color):
            for py in range(max(0, y), min(STEAM_TRAIN_HEIGHT, y + height)):
                for px in range(max(0, x), min(STEAM_TRAIN_WIDTH, x + width)):
                    bitmap[px, py] = color

        fill_rect(4, 9, 29, 9, 1)
        fill_rect(30, 4, 16, 14, 1)
        fill_rect(8, 2, 7, 7, 3)
        fill_rect(6, 1, 11, 2, 3)
        fill_rect(28, 2, 20, 3, 2)
        fill_rect(0, 14, 6, 3, 2)
        fill_rect(16, 6, 16, 3, 1)
        # Cab window stays transparent/black.
        fill_rect(34, 6, 7, 6, 0)

        wheel_points = (
            (-2, -3), (-1, -3), (0, -3), (1, -3), (2, -3),
            (-3, -2), (3, -2), (-3, -1), (3, -1),
            (-3, 0), (0, 0), (3, 0),
            (-3, 1), (3, 1), (-3, 2), (3, 2),
            (-2, 3), (-1, 3), (0, 3), (1, 3), (2, 3),
        )
        for center_x in (11, 34, 43):
            for dx, dy in wheel_points:
                px = center_x + dx
                py = 20 + dy
                if 0 <= px < STEAM_TRAIN_WIDTH and 0 <= py < STEAM_TRAIN_HEIGHT:
                    bitmap[px, py] = 4

        motion.append(displayio.TileGrid(bitmap, pixel_shader=palette, x=0, y=3))
        words = str(screen.get("words") or "")
        if words:
            self._scaled_label(
                motion,
                words,
                0xFFAA00,
                STEAM_TRAIN_WIDTH + STEAM_TRAIN_TEXT_GAP,
                5,
            )
        root.append(motion)

        try:
            speed = max(8.0, min(80.0, float(screen.get("animation_speed") or 24)))
        except (TypeError, ValueError):
            speed = 24.0
        self._steam_train_group = root
        self._steam_train_motion_group = motion
        self._steam_train_words = words
        self._steam_train_speed = speed

    def _update_steam_train_scene(self, phase):
        if self._steam_train_motion_group is None:
            return False
        try:
            elapsed = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            elapsed = 0.0
        next_x = max(0, DISPLAY_WIDTH - int(elapsed * self._steam_train_speed))
        sprite = self._steam_train_motion_group[0]
        next_y = 3 + _vehicle_wobble(elapsed, next_x)
        changed = self._steam_train_motion_group.x != next_x or sprite.y != next_y
        self._steam_train_motion_group.x = next_x
        sprite.y = next_y
        return changed

    def _show_steam_train(self, screen, phase):
        if not self._steam_train_cache_matches(screen):
            self._build_steam_train_scene(screen)
        update_started = ticks_ms()
        changed = self._update_steam_train_scene(phase)
        self._attach_brightness_overlay(self._steam_train_group)
        if self.display.root_group is not self._steam_train_group:
            self.display.root_group = self._steam_train_group
            changed = True
        animation_class = self._animation_class(screen, phase)
        self._record_animation_update(
            "steam_train",
            changed,
            elapsed_seconds(update_started),
            animation_class,
        )
        if changed:
            self._refresh(animation_class)

    def prepare_intro(self, screen, clock_date=""):
        """Build transition scenes before their first visible animation frame."""
        if not isinstance(screen, dict):
            return False
        kind = screen.get("kind")
        if kind == "steam_train_intro":
            if self._steam_train_cache_matches(screen):
                return False
            self._build_steam_train_scene(screen)
            return True
        if kind == "bus_intro":
            if self._bus_intro_cache_matches(screen):
                return False
            self._build_bus_intro_scene(screen)
            return True
        if kind == "christmas_tracker":
            if self._christmas_group is not None:
                return False
            self._build_christmas_scene(screen, clock_date)
            return True
        if kind == "christmas_tracker_intro":
            if self._christmas_intro_group is not None:
                return False
            self._build_christmas_intro_scene()
            return True
        if kind == "scouts_intro":
            intro_text = str(screen.get("intro_text") or "Be prepared...")
            if self._scouts_intro_group is not None and self._scouts_intro_text == intro_text:
                return False
            self._build_scouts_intro_scene(screen)
            return True
        return False

    def _retained_scene_groups(self):
        """Return unique groups currently retained by known scene owners."""
        owners = []
        for name in (
            "_diagnostic_group", "_static_group", "_flash_group", "_todoist_group", "_novelty_group",
            "_football_group", "_football_event_group", "_rail_group",
            "_steam_train_group", "_bus_intro_group", "_christmas_group",
            "_christmas_intro_group", "_scouts_intro_group", "_scouts_events_group",
            "_sun_group", "_bin_group", "_timer_group", "_multi_timer_group",
            "_hp_printer_group",
            "_electricity_group",
        ):
            owner = getattr(self, name, None)
            if owner is not None:
                owners.append(owner)
        owners.extend(getattr(self, "_weather_groups", {}).values())
        for forecast in getattr(self, "_weather_scenes", {}).values():
            if isinstance(forecast, (tuple, list)) and forecast:
                owners.append(forecast[0])
        for attr, index in (("_today_scene", 1), ("_queue_scene", 0)):
            scene = getattr(self, attr, None)
            if isinstance(scene, (tuple, list)) and len(scene) > index:
                owners.append(scene[index])
        for scene in getattr(self, "_rail_scenes", {}).values():
            if isinstance(scene, dict) and scene.get("group") is not None:
                owners.append(scene["group"])
        for scene in getattr(self, "_football_slots", ()) or ():
            if isinstance(scene, dict) and scene.get("group") is not None:
                owners.append(scene["group"])
        scene = getattr(self, "_new_malden_bus_scene", None)
        if isinstance(scene, (tuple, list)) and len(scene) > 1 and scene[1] is not None:
            owners.append(scene[1])
        unique = []
        seen = set()
        for owner in owners:
            token = id(owner)
            if token not in seen:
                seen.add(token)
                unique.append(owner)
        return unique

    def retained_display_memory(self):
        """Count retained display objects and unique row-aligned bitmap bytes.

        This is a payload and object-count inventory, not an object-overhead
        estimate. CircuitPython's heap measurement remains the authority for
        total retained bytes.
        """
        bitmap_ids = set()
        palette_ids = set()
        tilegrid_ids = set()
        group_ids = set()
        label_ids = set()
        bitmap_payload_bytes = 0
        visited = set()

        def visit(value):
            nonlocal bitmap_payload_bytes
            if value is None:
                return
            token = id(value)
            if token in visited:
                return
            visited.add(token)
            class_name = type(value).__name__
            if (hasattr(value, "width") and hasattr(value, "height")
                    and hasattr(value, "bits_per_value")):
                if token not in bitmap_ids:
                    bitmap_ids.add(token)
                    width = int(value.width)
                    height = int(value.height)
                    bits = int(value.bits_per_value)
                    row_bytes = ((width * bits + 31) // 32) * 4
                    bitmap_payload_bytes += row_bytes * height
                return
            if class_name == "Palette" or hasattr(value, "make_transparent"):
                palette_ids.add(token)
                return
            if hasattr(value, "bitmap") and hasattr(value, "pixel_shader"):
                tilegrid_ids.add(token)
                visit(getattr(value, "bitmap", None))
                visit(getattr(value, "pixel_shader", None))
                return
            label_type = getattr(self, "label_type", ())
            is_label = class_name == "Label" or isinstance(value, label_type)
            if is_label:
                label_ids.add(token)
            if class_name == "Group":
                group_ids.add(token)
            if class_name == "Group" or is_label:
                try:
                    for child in value:
                        visit(child)
                except TypeError:
                    pass

        for group in self._retained_scene_groups():
            visit(group)
        visit(getattr(getattr(self, "display", None), "root_group", None))
        visit(getattr(self, "_brightness_overlay", None))

        # Include bounded immutable assets while they are retained in module
        # caches, even when no current scene has a TileGrid for them.
        for name in (
            "_ENERGY_ICON_ASSETS", "_BLACK_MASK_ASSETS", "_TIMER_SPRITE_ASSETS",
            "_WEATHER_ICON_ASSETS", "_CHRISTMAS_SLEIGH_ASSET",
        ):
            assets = globals().get(name)
            if isinstance(assets, dict):
                for asset in assets.values():
                    if isinstance(asset, (tuple, list)):
                        for item in asset:
                            visit(item)
            elif isinstance(assets, (tuple, list)):
                for asset in assets:
                    if isinstance(asset, (tuple, list)):
                        for item in asset:
                            visit(item)

        object_count = (
            len(group_ids) + len(label_ids) + len(tilegrid_ids)
            + len(bitmap_ids) + len(palette_ids)
        )
        return {
            "display_objects": object_count,
            "groups": len(group_ids),
            "labels": len(label_ids),
            "tilegrids": len(tilegrid_ids),
            "bitmaps": len(bitmap_ids),
            "palettes": len(palette_ids),
            "bitmap_payload_bytes": bitmap_payload_bytes,
        }

    def evict_inactive_scenes(self, active_screens, pinned_kinds=()):
        """Drop inactive scene owners at a scheduler maintenance boundary.

        ``active_screens`` must contain screens that pass schedule eligibility.
        Paired transition kinds are retained together so a rotation rebuild or
        resume cannot lose an adjacent intro. The currently displayed root is
        always pinned even if its source disappeared during the refresh.
        """
        active_screens = tuple(
            screen for screen in (active_screens or ()) if isinstance(screen, dict)
        )

        if MATRIX_SCENE_DIAGNOSTICS_ENABLED:
            previous_owners = set(getattr(self, "_scene_lifecycle_owner_ids", ()))
            current_owners = set(id(owner) for owner in self._retained_scene_groups())
            self._scene_lifecycle_builds = getattr(
                self, "_scene_lifecycle_builds", 0
            ) + len(current_owners - previous_owners)
        keep = set(pinned_kinds or ())
        keep.update(screen.get("kind") for screen in active_screens)
        keep.discard(None)
        paired = (
            ("steam_train_intro", "rail_combined"),
            ("bus_intro", "bus_departures"),
            ("bus_intro", "bus_departures_combined"),
            ("christmas_tracker_intro", "christmas_tracker"),
            ("scouts_intro", "scouts_next_events"),
        )
        for first, second in paired:
            if first in keep or second in keep:
                keep.add(first)
                keep.add(second)

        root = getattr(getattr(self, "display", None), "root_group", None)
        evicted = []

        def attribute_name(name):
            if name.endswith("[]") or name.endswith("{}") or name.endswith("()"):
                return name[:-2]
            if name.endswith("=False"):
                return name[:-6]
            return name

        def release(names):
            group_names = []
            for name in names:
                attribute = attribute_name(name)
                if attribute.endswith("_group"):
                    group_names.append(attribute)
            group = None
            for name in group_names:
                candidate = getattr(self, name, None)
                if candidate is root:
                    group = candidate
                    break
            if root is not None and group is root:
                return False
            was_allocated = any(getattr(self, name, None) is not None for name in group_names)
            for name in names:
                attribute = attribute_name(name)
                if name.endswith("[]"):
                    setattr(self, attribute, [])
                elif name.endswith("{}"):
                    setattr(self, attribute, {})
                elif name.endswith("()"):
                    setattr(self, attribute, ())
                elif name.endswith("=False"):
                    setattr(self, attribute, False)
                else:
                    setattr(self, attribute, None)
            return was_allocated

        if release(("_diagnostic_group", "_diagnostic_palette", "_diagnostic_counter_label")):
            evicted.append("diagnostic")

        if not any(
            screen.get("kind") == "calendar_agenda"
            and screen.get("source") in ("todoist", "cubs_ics")
            for screen in active_screens
        ):
            if release(("_todoist_group", "_todoist_rows[]", "_todoist_events",
                        "_todoist_clock_date", "_todoist_title", "_todoist_stale",
                        "_todoist_viewport_size", "_todoist_page_step", "_todoist_page_seconds",
                        "_todoist_page_starts", "_todoist_page_durations", "_todoist_weather_icon",
                        "_todoist_weather_temp", "_todoist_weather_stale", "_todoist_clock_group",
                        "_todoist_clock_label", "_todoist_weather_group")):
                evicted.append("todoist")

        if getattr(self, "_static_kind", None) not in keep and release((
            "_static_group", "_static_key", "_static_kind",
        )):
            evicted.append("static")

        for kind in tuple(getattr(self, "_weather_groups", {})):
            group = self._weather_groups.get(kind)
            if kind not in keep and group is not root:
                self._weather_groups.pop(kind, None)
                getattr(self, "_weather_keys", {}).pop(kind, None)
                evicted.append("weather:" + str(kind))

        # Phase-one persistent forecast scenes replace the old weather groups.
        weather_scenes = getattr(self, "_weather_scenes", {})
        for kind in tuple(weather_scenes):
            scene = weather_scenes.get(kind)
            scene_root = scene[0] if isinstance(scene, (tuple, list)) and scene else None
            if kind not in keep and scene_root is not root:
                weather_scenes.pop(kind, None)
                getattr(self, "_weather_keys", {}).pop(kind, None)
                evicted.append("forecast:" + str(kind))

        if "electricity" not in keep and release((
            "_electricity_group", "_electricity_slots()",
            "_electricity_key", "_electricity_label_scales[]",
        )):
            evicted.append("electricity")

        queue_scene = getattr(self, "_queue_scene", None)
        if ("theme_park_queues" not in keep and queue_scene is not None
                and (not isinstance(queue_scene, (tuple, list)) or queue_scene[0] is not root)):
            self._queue_scene = None
            evicted.append("theme_park_queues")

        if "rail_combined" not in keep and self.discard_prepared_rail_scene(
            reason="inactive_screen"
        ):
            evicted.append("rail_combined")

        if "steam_train_intro" not in keep and release((
            "_steam_train_group", "_steam_train_motion_group", "_steam_train_words",
            "_steam_train_speed",
        )):
            evicted.append("steam_train_intro")
        if "bus_intro" not in keep and release((
            "_bus_intro_group", "_bus_intro_motion_group", "_bus_intro_words",
            "_bus_intro_speed",
        )):
            evicted.append("bus_intro")

        new_malden_active = any(
            screen.get("kind") == "bus_departures_combined"
            and screen.get("bus_layout") == "new_malden_j_l"
            for screen in active_screens
        )
        new_malden_scene = getattr(self, "_new_malden_bus_scene", None)
        new_malden_group = (
            new_malden_scene[1]
            if isinstance(new_malden_scene, (tuple, list)) and len(new_malden_scene) > 1
            else None
        )
        if (
            new_malden_scene is not None
            and not new_malden_active
            and (new_malden_group is None or new_malden_group is not root)
        ):
            self._new_malden_bus_scene = None
            evicted.append("new_malden_bus")

        if not keep.intersection(("christmas_tracker", "christmas_tracker_intro")):
            if release(("_christmas_group", "_christmas_snow_grid", "_christmas_snow_bitmap",
                        "_christmas_countdown", "_christmas_days", "_christmas_flakes",
                        "_christmas_snow_visible=False")):
                evicted.append("christmas")
            if release(("_christmas_intro_group", "_christmas_intro_motion")):
                evicted.append("christmas_intro")

        if not keep.intersection(("scouts_intro", "scouts_next_events")):
            if release(("_scouts_intro_group", "_scouts_intro_motion", "_scouts_intro_text",
                        "_scouts_intro_palette", "_scouts_intro_gradient_step")):
                evicted.append("scouts_intro")
            if release(("_scouts_events_group", "_scouts_events_key")):
                evicted.append("scouts_next_events")

        if "football_score" not in keep:
            if release(("_football_group", "_football_labels[]", "_football_pregame_tiles[]",
                        "_football_pregame_palettes[]", "_football_key", "_football_info_group",
                        "_football_ball_grid", "_football_slots", "_football_rotation_bitmaps",
                        "_football_current", "_football_outgoing", "_football_screen_id",
                        "_football_previous_phase", "_football_previous_animation_speed")):
                evicted.append("football_score")
        if "football_event" not in keep and release((
            "_football_event_group", "_football_event_grid", "_football_event_bitmap",
            "_football_event_palette", "_football_event_key",
        )):
            evicted.append("football_event")

        if "flash" not in keep and release((
            "_flash_group", "_flash_motion", "_flash_key",
        )):
            evicted.append("flash")

        if "alexa_timer" not in keep and release((
            "_timer_group", "_timer_scene_key", "_timer_clock_bitmap", "_timer_clock_grid",
            "_timer_clock_text", "_timer_clock_scale", "_timer_actor_frames[]", "_timer_markers[]",
            "_timer_accents[]", "_timer_markers_eaten", "_timer_pose", "_timer_pending_label",
            "_timer_pending_color", "_oven_waves", "_oven_preheat_current",
            "_oven_preheat_target", "_oven_preheat_stale", "_oven_preheat_text",
            "_oven_preheat_label", "_multi_timer_group", "_multi_timer_bitmap",
            "_multi_timer_key", "_multi_timer_cache[]",
        )):
            evicted.append("alexa_timer")

        if not keep.intersection(("hp_printer", "hp_printer_flash")) and release((
            "_hp_printer_group", "_hp_printer_content", "_hp_printer_bitmap",
            "_hp_printer_palette", "_hp_printer_icon", "_hp_printer_labels()",
            "_hp_printer_key", "_hp_printer_paper_height",
            "_hp_printer_label_scales[]",
        )):
            evicted.append("hp_printer")

        if "weather_sun" not in keep and release((
            "_sun_group", "_sun_key", "_sun_icon_grids()", "_sun_label_grids()",
        )):
            evicted.append("weather_sun")
        if "lesson_sessions" not in keep and release(("_lesson_group", "_lesson_key")):
            evicted.append("lesson_sessions")

        if "bin_collection" not in keep and release((
            "_bin_group", "_bin_key", "_bin_weather", "_bin_header_kind", "_bin_label",
            "_bin_title", "_bin_date_group", "_bin_date", "_bin_footer_group", "_bin_stale",
            "_bin_clock_label", "_bin_header_group", "_bin_content_group", "_bin_lorry_group",
            "_bin_lorry_grid", "_bin_lorry_label", "_bin_lorry_kind",
        )):
            evicted.append("bin_collection")

        novelty_kinds = ("dad_joke", "random_fact", "insult_of_hour", "quotes", "today")
        if not keep.intersection(novelty_kinds) and release((
            "_novelty_group", "_novelty_key", "_novelty_clock_group", "_novelty_clock_label",
            "_novelty_weather_group",
        )):
            evicted.append("novelty")
        today_scene = getattr(self, "_today_scene", None)
        visible_today_root = (
            (getattr(self, "_static_kind", None) == "today"
             and getattr(self, "_static_group", None) is root)
            or (isinstance(today_scene, (tuple, list)) and len(today_scene) > 1
                and today_scene[1] is root)
        )
        if "today" not in keep and not visible_today_root:
            self._today_scene = None
            self._today_date_palette = None
            self._today_date_column_states = []
        if MATRIX_SCENE_DIAGNOSTICS_ENABLED:
            retained_owners = set(id(owner) for owner in self._retained_scene_groups())
            if evicted:
                self._scene_lifecycle_evictions = (
                    getattr(self, "_scene_lifecycle_evictions", 0) + len(evicted)
                )
            now = ticks_ms()
            last_report = getattr(self, "_scene_lifecycle_last_report", now)
            if evicted or elapsed_seconds(last_report, now) >= 60:
                reason = "inactive_scheduled_scene" if evicted else "periodic"
                print(
                    "SCENE LIFECYCLE retained={} builds={} evictions={} reason={}".format(
                        len(retained_owners), self._scene_lifecycle_builds,
                        self._scene_lifecycle_evictions, reason,
                    )
                )
                self._scene_lifecycle_builds = 0
                self._scene_lifecycle_last_report = now
            self._scene_lifecycle_owner_ids = tuple(retained_owners)
        return tuple(evicted)


    def _build_scouts_intro_scene(self, screen):
        """Cache the colourful Scouts fleur-de-lis and tagline once per text change."""
        import displayio

        root = displayio.Group()
        motion = displayio.Group(x=DISPLAY_WIDTH, y=2)
        bitmap = displayio.Bitmap(40, 26, len(SCOUTS_FLEUR_PALETTE))
        palette = displayio.Palette(len(SCOUTS_FLEUR_PALETTE))
        for index, rgb in enumerate(SCOUTS_FLEUR_PALETTE):
            palette[index] = rgb
        palette.make_transparent(0)
        for y, row in enumerate(SCOUTS_FLEUR_ROWS):
            for x, symbol in enumerate(row):
                if symbol == "X":
                    bitmap[x, y] = 1 + x // 4
        motion.append(displayio.TileGrid(bitmap, pixel_shader=palette,
                                         x=SCOUTS_FLEUR_X_OFFSET))
        intro_text = str(screen.get("intro_text") or "Be prepared...")
        # Retain the established right-to-left motion and configurable tagline.
        self._label(motion, intro_text[:30], 0xF5CC58, 48, 12)
        if len(intro_text) > 30:
            self._label(motion, intro_text[30:], 0xF5CC58, 48, 22)
        root.append(motion)
        self._scouts_intro_group = root
        self._scouts_intro_motion = motion
        self._scouts_intro_palette = palette
        self._scouts_intro_gradient_step = None
        self._scouts_intro_text = intro_text

    def _show_scouts_intro(self, screen, phase):
        intro_text = str(screen.get("intro_text") or "Be prepared...")
        if self._scouts_intro_group is None or self._scouts_intro_text != intro_text:
            self._build_scouts_intro_scene(screen)
        update_started = ticks_ms()
        elapsed = max(0.0, float(phase or 0))
        x = max(0, DISPLAY_WIDTH - int(elapsed * (DISPLAY_WIDTH / SCOUTS_INTRO_SLIDE_SECONDS)))
        changed = self._scouts_intro_motion.x != x
        self._scouts_intro_motion.x = x
        # Update only ten existing palette entries; no new bitmap, scene,
        # strings or frame buffers allocated during the gradient animation.
        step = int(elapsed / SCOUTS_FLEUR_GRADIENT_STEP_SECONDS) % len(SCOUTS_FLEUR_GRADIENT_WHEEL)
        if step != self._scouts_intro_gradient_step:
            for band in range(SCOUTS_FLEUR_GRADIENT_BANDS):
                color_index = (step + band * SCOUTS_FLEUR_GRADIENT_SPACING) % len(SCOUTS_FLEUR_GRADIENT_WHEEL)
                self._scouts_intro_palette[band + 1] = SCOUTS_FLEUR_GRADIENT_WHEEL[color_index]
            self._scouts_intro_gradient_step = step
            changed = True
        self._attach_brightness_overlay(self._scouts_intro_group)
        if self.display.root_group is not self._scouts_intro_group:
            self.display.root_group = self._scouts_intro_group
            changed = True
        self._record_animation_update(
            "scouts_intro", changed, elapsed_seconds(update_started), "steam_train"
        )
        if changed:
            self._refresh("steam_train")

    def _show_scouts_events(self, screen):
        """Retain a compact split scene; independently display Beavers and Cubs."""
        import displayio

        beavers = screen.get("beavers")
        if not isinstance(beavers, dict):
            beavers = None
        cubs = screen.get("cubs")
        if not isinstance(cubs, dict):
            cubs = None
        key = (
            screen.get("beavers_status"), screen.get("cubs_status"),
            tuple((event.get("start"), event.get("title")) if event else (None, None)
                  for event in (beavers, cubs)),
            bool(screen.get("stale")),
        )
        if key != self._scouts_events_key:
            root = displayio.Group()
            divider = displayio.Bitmap(1, 32, 2)
            divider_palette = displayio.Palette(2)
            divider_palette[0] = 0x000000
            divider_palette.make_transparent(0)
            divider_palette[1] = 0x2E6E49
            for y in range(32):
                divider[0, y] = 1
            root.append(displayio.TileGrid(divider, pixel_shader=divider_palette, x=127, y=0))
            for x, heading, event, status in (
                (3, "BEAVERS", beavers, screen.get("beavers_status")),
                (132, "CUBS", cubs, screen.get("cubs_status")),
            ):
                self._label(root, heading, 0xF5CC58, x, 5)
                if event is not None:
                    when = scouts_event_when(event)
                    if when:
                        # Heading and date/time share the top row.
                        self._label(root, when, 0xFFFFFF,
                                    x + max(len(heading) * WEATHER_FONT_WIDTH + 4,
                                            119 - len(when) * WEATHER_FONT_WIDTH), 5)
                    first, second = scouts_event_title_lines(event.get("title"))
                    self._label(root, first, 0xFFFFFF, x, 16)
                    if second:
                        self._label(root, second, 0xFFFFFF, x, 25)
                elif status == "unavailable":
                    self._label(root, "CALENDAR", 0xFFFFFF, x, 16)
                    self._label(root, "UNAVAILABLE", 0xFFFFFF, x, 25)
                else:
                    self._label(root, "NO UPCOMING", 0xFFFFFF, x, 16)
                    self._label(root, "EVENTS", 0xFFFFFF, x, 25)
            if screen.get("stale"):
                # The header is full with dates; show a compact indicator.
                self._label(root, "!", 0xFF3300, 127, 5)
            self._scouts_events_key = key
            self._scouts_events_group = root
        if self.display.root_group is not self._scouts_events_group:
            self._present(self._scouts_events_group)

    def _build_christmas_intro_scene(self):
        import displayio

        root = displayio.Group()
        motion = displayio.Group(x=SLEIGH_START_X, y=4)
        bitmap, palette = _christmas_sleigh_asset(displayio)
        motion.append(displayio.TileGrid(bitmap, pixel_shader=palette))
        self._scaled_label(motion, "HO HO HO...", 0xFFAA00, 88, 6)
        root.append(motion)
        self._christmas_intro_group = root
        self._christmas_intro_motion = motion

    def _show_christmas_intro(self, phase):
        if self._christmas_intro_group is None:
            self._build_christmas_intro_scene()
        update_started = ticks_ms()
        elapsed = max(0.0, float(phase or 0))
        x = max(0, DISPLAY_WIDTH - int(elapsed * (DISPLAY_WIDTH / SLEIGH_SLIDE_SECONDS)))
        changed = self._christmas_intro_motion.x != x
        self._christmas_intro_motion.x = x
        self._attach_brightness_overlay(self._christmas_intro_group)
        if self.display.root_group is not self._christmas_intro_group:
            self.display.root_group = self._christmas_intro_group
            changed = True
        self._record_animation_update(
            "christmas_intro", changed, elapsed_seconds(update_started), "steam_train"
        )
        if changed:
            self._refresh("steam_train")

    def _build_christmas_scene(self, screen, clock_date):
        import displayio

        days = days_until_christmas(clock_date)
        root = displayio.Group()
        snow_bitmap = displayio.Bitmap(DISPLAY_WIDTH, 32, 2)
        snow_palette = displayio.Palette(2)
        snow_palette[0] = 0x000000
        snow_palette.make_transparent(0)
        snow_palette[1] = 0xFFFFFF
        snow_grid = displayio.TileGrid(snow_bitmap, pixel_shader=snow_palette)
        snow_grid.hidden = False
        root.append(snow_grid)

        sleigh_bitmap, sleigh_palette = _christmas_sleigh_asset(displayio)
        root.append(displayio.TileGrid(sleigh_bitmap, pixel_shader=sleigh_palette, x=0, y=4))

        count_text = "--" if days is None else str(days)
        # Three-digit counts need the smaller scale to leave room for the label.
        count_scale = 2 if len(count_text) > 2 else 3
        countdown = self._scaled_label(
            root, "{} DAYS".format(count_text), 0xFFFFFF, 85, 7, scale=count_scale,
        )
        self._scaled_label(root, "UNTIL", 0xFFFFFF, 211, 11, scale=1)
        self._scaled_label(root, "CHRISTMAS", 0xFFFFFF, 211, 21, scale=1)
        self._christmas_group = root
        self._christmas_snow_bitmap = snow_bitmap
        self._christmas_snow_grid = snow_grid
        self._christmas_countdown = countdown
        self._christmas_days = days
        self._christmas_flakes = [
            [SNOW_FLAKE_X[index], SNOW_FLAKE_START_Y[index], -1,
             SNOW_FLAKE_SPEED[index]]
            for index in range(len(SNOW_FLAKE_X))
        ]
        self._christmas_snow_visible = True

    def _update_christmas_scene(self, phase, clock_date):
        if self._christmas_group is None:
            return False
        days = days_until_christmas(clock_date)
        changed = False
        if days != self._christmas_days:
            text = "{} DAYS".format("--" if days is None else days)
            try:
                self._christmas_countdown.text = text
            except AttributeError:
                # The physical renderer's scaled label is a TileGrid bitmap,
                # not a text Label. Replace that layer when the daily count
                # changes; assigning .text stops the main loop on CircuitPython.
                group = self._christmas_group
                old_countdown = self._christmas_countdown
                countdown_index = None
                for index in range(len(group)):
                    if group[index] is old_countdown:
                        countdown_index = index
                        break
                if countdown_index is None:
                    raise RuntimeError("Christmas countdown layer is missing")
                countdown = self._scaled_label(
                    group, text, 0xFFFFFF, 85, 7,
                    scale=2 if len("--" if days is None else str(days)) > 2 else 3,
                )
                group.remove(countdown)
                group.remove(old_countdown)
                group.insert(countdown_index, countdown)
                self._christmas_countdown = countdown
            self._christmas_days = days
            changed = True
        visible = True
        if self._christmas_snow_visible != visible:
            self._christmas_snow_grid.hidden = not visible
            self._christmas_snow_visible = visible
            changed = True
        if visible:
            phase_value = max(0.0, float(phase or 0))
            for flake in self._christmas_flakes:
                y = (flake[1] + int(phase_value * flake[3])) % 32
                if y != flake[2]:
                    if flake[2] >= 0:
                        self._christmas_snow_bitmap[flake[0], flake[2]] = 0
                    self._christmas_snow_bitmap[flake[0], y] = 1
                    flake[2] = y
                    changed = True
        return changed

    def _show_christmas_tracker(self, phase, clock_date):
        if self._christmas_group is None:
            self._build_christmas_scene({}, clock_date)
        update_started = ticks_ms()
        changed = self._update_christmas_scene(phase, clock_date)
        self._attach_brightness_overlay(self._christmas_group)
        if self.display.root_group is not self._christmas_group:
            self.display.root_group = self._christmas_group
            changed = True
        self._record_animation_update(
            "christmas_tracker", changed, elapsed_seconds(update_started),
            "christmas_tracker",
        )
        if changed:
            self._refresh("christmas_tracker")

    def _bus_intro_cache_matches(self, screen):
        try:
            speed = max(8.0, min(80.0, float(screen.get("animation_speed") or 24)))
        except (TypeError, ValueError):
            speed = 24.0
        return (
            self._bus_intro_group is not None
            and self._bus_intro_words == str(screen.get("words") or "")
            and self._bus_intro_speed == speed
        )

    def _build_bus_intro_scene(self, screen):
        import displayio

        root = displayio.Group()
        motion = displayio.Group(x=0, y=BUS_VERTICAL_OFFSET)
        bitmap = displayio.Bitmap(BUS_WIDTH, BUS_HEIGHT, len(DOUBLE_DECKER_BUS_PALETTE_INDEX))
        palette = displayio.Palette(len(DOUBLE_DECKER_BUS_PALETTE_INDEX))
        palette[0] = 0x000000
        palette.make_transparent(0)
        for symbol, index in DOUBLE_DECKER_BUS_PALETTE_INDEX.items():
            if symbol != ".":
                red, green, blue = BUS_PALETTE[symbol]
                palette[index] = (red << 16) | (green << 8) | blue
        draw_double_decker_bus_indexed(bitmap, 0, 0)
        motion.append(displayio.TileGrid(bitmap, pixel_shader=palette, x=0, y=0))
        words = str(screen.get("words") or "")
        if words:
            self._scaled_label(motion, words, 0xFFAA00, BUS_WIDTH + BUS_TEXT_GAP, 5)
        root.append(motion)
        try:
            speed = max(8.0, min(80.0, float(screen.get("animation_speed") or 24)))
        except (TypeError, ValueError):
            speed = 24.0
        self._bus_intro_group = root
        self._bus_intro_motion_group = motion
        self._bus_intro_words = words
        self._bus_intro_speed = speed

    def _update_bus_intro_scene(self, phase):
        if self._bus_intro_motion_group is None:
            return False
        try:
            elapsed = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            elapsed = 0.0
        next_x = max(0, DISPLAY_WIDTH - int(elapsed * self._bus_intro_speed))
        sprite = self._bus_intro_motion_group[0]
        next_y = 0 + _vehicle_wobble(elapsed, next_x)
        changed = self._bus_intro_motion_group.x != next_x or sprite.y != next_y
        self._bus_intro_motion_group.x = next_x
        sprite.y = next_y
        return changed

    def _show_bus_intro(self, screen, phase):
        if not self._bus_intro_cache_matches(screen):
            self._build_bus_intro_scene(screen)
        update_started = ticks_ms()
        changed = self._update_bus_intro_scene(phase)
        self._attach_brightness_overlay(self._bus_intro_group)
        if self.display.root_group is not self._bus_intro_group:
            self.display.root_group = self._bus_intro_group
            changed = True
        animation_class = self._animation_class(screen, phase)
        self._record_animation_update("bus_intro", changed, elapsed_seconds(update_started), animation_class)
        if changed:
            self._refresh(animation_class)

    def _weekly_weather(self, group, screen):
        import displayio

        layout = _weekly_weather_layout(screen.get("days") or [])
        if not layout:
            text = "Weather unavailable"
            x = max(0, (DISPLAY_WIDTH - len(text) * WEATHER_FONT_WIDTH) // 2)
            self._label(group, text, 0xAAAAAA, x, 18)
            return

        stale = bool(screen.get("stale"))
        text_color = 0xAAAAAA if stale else 0xFFFFFF
        weekday_color = 0x777777 if stale else 0xFFAA00
        for item in layout:
            self._label(group, item["weekday"], weekday_color, item["weekday_x"], WEATHER_HEADING_BASELINE_Y)
            bitmap, palette = _weather_icon_asset(displayio, item["sprite_rows"], stale)
            group.append(displayio.TileGrid(
                bitmap,
                pixel_shader=palette,
                x=item["icon_x"],
                y=WEEKLY_WEATHER_ICON_Y,
            ))
            self._temperature_label(
                group, item["max_text"], text_color, item["max_x"], WEEKLY_WEATHER_TEMPERATURE_Y
            )

    def _today_weather(self, group, screen):
        import displayio

        layout = _today_weather_layout(screen.get("blocks") or [])
        if not layout:
            text = "Weather unavailable"
            x = max(0, (DISPLAY_WIDTH - len(text) * WEATHER_FONT_WIDTH) // 2)
            self._label(group, text, 0xAAAAAA, x, 18)
            return
        stale = bool(screen.get("stale"))
        text_color = 0xAAAAAA if stale else 0xFFFFFF
        label_color = 0x777777 if stale else 0xFFAA00
        for item in layout:
            self._label(group, item["label"], label_color, item["label_x"], WEATHER_HEADING_BASELINE_Y)
            bitmap, palette = _weather_icon_asset(displayio, item["sprite_rows"], stale)
            group.append(displayio.TileGrid(
                bitmap, pixel_shader=palette, x=item["icon_x"], y=TODAY_WEATHER_ICON_Y
            ))
            self._temperature_label(
                group, item["temp_text"], text_color, item["temp_x"], TODAY_WEATHER_TEMPERATURE_Y
            )

    def _show_weather_forecast(self, kind, screen):
        """Keep forecast groups, icon bitmaps and temperature tiles stable."""
        import displayio

        weekly = kind == "weather_weekly"
        layout = (
            _weekly_weather_layout(screen.get("days") or []) if weekly else
            _today_weather_layout(screen.get("blocks") or [])
        )
        stale = bool(screen.get("stale"))
        slot_count = 7 if weekly else 6
        scene = self._weather_scenes.get(kind)
        built = scene is None
        if built:
            root = displayio.Group()
            slots = []
            for _ in range(slot_count):
                slot_group = displayio.Group()
                heading = self._label(slot_group, "", 0xFFAA00, 0, 0)
                bitmap = displayio.Bitmap(14, 14, 9)
                palette = displayio.Palette(9)
                palette[0] = 0x000000
                palette.make_transparent(0)
                for symbol, color_index in WEATHER_SPRITE_CHAR_INDEX.items():
                    if symbol != ".":
                        palette[color_index] = _weather_sprite_color(symbol, stale)
                icon = displayio.TileGrid(bitmap, pixel_shader=palette)
                slot_group.append(icon)
                temperature = self._temperature_label(
                    slot_group, "--C", 0xAAAAAA if stale else 0xFFFFFF, 0, 0,
                    capacity_chars=16,
                )
                slot_group.y = 64
                root.append(slot_group)
                slots.append({
                    "group": slot_group,
                    "heading": heading,
                    "icon": icon,
                    "palette": palette,
                    "temperature": temperature,
                    "icon_name": None,
                    "stale": stale,
                })
            unavailable = self._label(root, "Weather unavailable", 0xAAAAAA, 0, 18)
            self._weather_scenes[kind] = (root, slots, unavailable)
            scene = self._weather_scenes[kind]

        root, slots, unavailable = scene
        changed = built
        if unavailable.x != (DISPLAY_WIDTH if layout else max(0, (DISPLAY_WIDTH - len("Weather unavailable") * WEATHER_FONT_WIDTH) // 2)):
            unavailable.x = (DISPLAY_WIDTH if layout else
                             max(0, (DISPLAY_WIDTH - len("Weather unavailable") * WEATHER_FONT_WIDTH) // 2))
            changed = True
        if unavailable.color != 0xAAAAAA:
            unavailable.color = 0xAAAAAA
            changed = True

        heading_color = 0x777777 if stale else 0xFFAA00
        text_color = 0xAAAAAA if stale else 0xFFFFFF
        for index, slot in enumerate(slots):
            if index >= len(layout):
                if slot["group"].y != 64:
                    slot["group"].y = 64
                    changed = True
                continue
            item = layout[index]
            heading_text = item["weekday"] if weekly else item["label"]
            heading_x = item["weekday_x"] if weekly else item["label_x"]
            icon_y = WEEKLY_WEATHER_ICON_Y if weekly else TODAY_WEATHER_ICON_Y
            temperature_text = item["max_text"] if weekly else item["temp_text"]
            temperature_x = item["max_x"] if weekly else item["temp_x"]
            temperature_y = WEEKLY_WEATHER_TEMPERATURE_Y if weekly else TODAY_WEATHER_TEMPERATURE_Y
            heading = slot["heading"]
            if heading.text != heading_text:
                heading.text = heading_text
                changed = True
            if heading.x != heading_x or heading.y != WEATHER_HEADING_BASELINE_Y:
                heading.x = heading_x
                heading.y = WEATHER_HEADING_BASELINE_Y
                changed = True
            if heading.color != heading_color:
                heading.color = heading_color
                changed = True
            icon = slot["icon"]
            icon_x = item["icon_x"]
            if icon.x != icon_x or icon.y != icon_y:
                icon.x = icon_x
                icon.y = icon_y
                changed = True
            if slot["icon_name"] != item["icon_name"]:
                bitmap = icon.bitmap
                rows = item["sprite_rows"]
                for y, row in enumerate(rows):
                    for x, pixel in enumerate(row):
                        bitmap[x, y] = WEATHER_SPRITE_CHAR_INDEX[pixel]
                slot["icon_name"] = item["icon_name"]
                changed = True
            palette = slot["palette"]
            if slot["stale"] != stale:
                for symbol, color_index in WEATHER_SPRITE_CHAR_INDEX.items():
                    if symbol != ".":
                        palette[color_index] = _weather_sprite_color(symbol, stale)
                slot["stale"] = stale
                changed = True
            temperature = slot["temperature"]
            if (temperature.x != temperature_x or temperature.y != temperature_y
                    or temperature.pixel_shader[1] != text_color
                    or slot.get("temperature_text") != temperature_text):
                self._update_temperature_tile(
                    temperature, temperature_text, text_color,
                    temperature_x, temperature_y,
                )
                slot["temperature_text"] = temperature_text
                changed = True
            if slot["group"].y != 0:
                slot["group"].y = 0
                changed = True

        self._weather_keys[kind] = (len(layout), stale)
        self._attach_brightness_overlay(root)
        if self.display.root_group is not root:
            self._present(root)
        elif changed:
            self._refresh()

    def _sun_weather(self, group, screen, phase):
        import displayio

        stale = bool(screen.get("stale"))
        text_color = 0xAAAAAA if stale else 0xFFFFFF
        label_color = 0x777777 if stale else 0xFFAA00
        values = (
            ("SUNRISE", _format_sun_time(screen.get("sunrise_time")), "clear_day", 0, DISPLAY_WIDTH // 2),
            ("SUNSET", _format_sun_time(screen.get("sunset_time")), "clear_night", DISPLAY_WIDTH // 2, DISPLAY_WIDTH),
        )
        icon_grids = []
        label_grids = []
        for label, value, icon_name, left, right in values:
            width = right - left
            if icon_name == "clear_day":
                for index, character in enumerate(label):
                    label_grid, label_palette = self._sun_text_label(
                        group, character, _sun_weather_rise_label_color(index, phase, stale),
                        left + 27 + index * 8, 11, SUN_WEATHER_TIME_SCALE,
                    )
                    label_grids.append(("rise", index, label_grid, label_palette))
            else:
                for index, character in enumerate(label):
                    label_grid, label_palette = self._sun_text_label(
                        group, character, _sun_weather_set_label_color(index, phase, stale),
                        left + 27 + index * 8, 11, SUN_WEATHER_TIME_SCALE,
                    )
                    label_grids.append(("set", index, label_grid, label_palette))
            rows = _celestial_sprite_rows(icon_name)
            bitmap, palette = _weather_icon_asset(
                displayio, rows, stale, stale_gray=True
            )
            icon_grid = displayio.TileGrid(
                bitmap,
                pixel_shader=palette,
                x=left + 1,
                y=_sun_weather_icon_y(icon_name, phase),
            )
            group.append(icon_grid)
            icon_grids.append((icon_name, icon_grid))
            self._sun_text_label(group, value, text_color, left + 88, 11, SUN_WEATHER_TIME_SCALE)
        return tuple(icon_grids), tuple(label_grids)

    def _sun_text_label(self, group, text, color, x, y, scale):
        import displayio

        text = str(text)
        bitmap = displayio.Bitmap(len(text) * 4 * scale, 5 * scale, 2)
        palette = displayio.Palette(2)
        palette[0] = 0x000000
        palette.make_transparent(0)
        palette[1] = color
        for index, char in enumerate(text):
            rows = WEEKLY_WEATHER_GLYPHS.get(char, (0, 0, 0, 0, 0))
            for row_index, row_bits in enumerate(rows):
                for column in range(WEEKLY_WEATHER_GLYPH_WIDTH):
                    if row_bits & (1 << (WEEKLY_WEATHER_GLYPH_WIDTH - column - 1)):
                        for dx in range(scale):
                            for dy in range(scale):
                                bitmap[index * 4 * scale + column * scale + dx,
                                       row_index * scale + dy] = 1
        grid = displayio.TileGrid(bitmap, pixel_shader=palette, x=x, y=y)
        group.append(grid)
        return grid, palette

    def _show_sun_weather(self, screen, phase):
        import displayio

        key = (
            screen.get("sunrise_time") or "--:--",
            screen.get("sunset_time") or "--:--",
            bool(screen.get("stale")),
        )
        if (
            self._sun_group is None
            or self._sun_key != key
            or self.display.root_group is not self._sun_group
        ):
            group = displayio.Group()
            self._sun_icon_grids, self._sun_label_grids = self._sun_weather(group, screen, phase)
            self._sun_group = group
            self._sun_key = key
            self._present(group)
            return

        changed = False
        stale = bool(screen.get("stale"))
        for icon_name, icon_grid in self._sun_icon_grids:
            next_y = _sun_weather_icon_y(icon_name, phase)
            if icon_grid.y != next_y:
                icon_grid.y = next_y
                changed = True
        for label_kind, index, label_grid, palette in self._sun_label_grids:
            next_color = (
                _sun_weather_rise_label_color(index, phase, stale)
                if label_kind == "rise"
                else _sun_weather_set_label_color(index, phase, stale)
            )
            if palette[1] != next_color:
                palette[1] = next_color
                changed = True
        if changed:
            self._refresh(animation_class="weather_sun_slide")

    def _bin_collection_cache_matches(self, screen, clock_date, header_kind):
        return (
            self._bin_group is not None
            and self._bin_header_kind == header_kind
            and getattr(self, "_bin_lorry_kind", None) == _bin_collection_lorry_kind(screen)
        )

    def _build_bin_lorry(self, kind):
        import displayio
        from recycling_lorries import INDEX, draw_indexed, palette_for

        bitmap = displayio.Bitmap(BIN_LORRY_WIDTH, BIN_LORRY_HEIGHT + BIN_LORRY_Y, len(INDEX))
        draw_indexed(bitmap, 0, BIN_LORRY_Y, kind=kind)
        palette = palette_for(
            kind, limited_palette=MATRIX_BIT_DEPTH == 1,
            two_bit_palette=MATRIX_BIT_DEPTH == 2,
        )
        palette.make_transparent(0)
        return displayio.TileGrid(bitmap, pixel_shader=palette, x=DISPLAY_WIDTH, y=0)

    def _build_bin_collection(self, screen, clock_time, clock_date, phase, header_kind):
        import displayio

        group = displayio.Group()
        content = displayio.Group()
        title = str(screen.get("title") or "NEXT COLLECTION")
        items = screen.get("collections") or []
        labels = " / ".join(str(item.get("label") or "") for item in items)
        self._bin_title = self._label(content, _clip(title, 40), 0xFFAA00, 0, 5)
        due_label = _bin_collection_due_label(screen.get("collection_date"), clock_date)
        due_width = len(due_label) * WEATHER_FONT_WIDTH
        type_width = max(
            0,
            DISPLAY_WIDTH - BIN_LORRY_WIDTH - due_width - HEADER_GAP * 2,
        )
        type_label = _fit_text_pixels(labels, type_width)
        type_label_width = len(type_label) * WEATHER_FONT_WIDTH
        self._bin_content_group = content
        self._bin_lorry_group = displayio.Group()
        self._bin_lorry_grid = self._build_bin_lorry(_bin_collection_lorry_kind(screen))
        self._bin_lorry_grid.x = 0
        self._bin_lorry_group.append(self._bin_lorry_grid)
        self._bin_lorry_label = self._label(
            self._bin_lorry_group,
            type_label,
            0xFFFFFF,
            BIN_LORRY_WIDTH + HEADER_GAP,
            16,
        )
        due_x = BIN_LORRY_WIDTH + HEADER_GAP * 2 + type_label_width
        self._bin_date = self._label(self._bin_lorry_group, due_label, 0xAAAAAA, due_x, 16)
        group.append(self._bin_lorry_group)
        # The new artwork fills most of the matrix height; keep the title
        # legible when the moving sprite passes behind it.
        group.append(content)
        self._bin_footer_group = self._bin_lorry_group
        self._bin_date_group = self._bin_lorry_group
        self._bin_label = self._bin_lorry_label
        self._bin_stale = self._label(
            group, "STALE", 0xFF3300,
            STALE_X if screen.get("stale") else DISPLAY_WIDTH, 3,
        )
        self._mask(group, HEADER_SLOT_X, 0, HEADER_SLOT_WIDTH, 8)
        if header_kind == "weather":
            self._bin_header_group = displayio.Group()
            self._header_weather(self._bin_header_group, screen.get("weather"), 0)
            group.append(self._bin_header_group)
            self._bin_clock_label = None
        else:
            self._bin_header_group = None
            self._bin_clock_label = self._label(group, clock_time, 0xFFAA00, CLOCK_X, 3)
        self._bin_group = group
        self._bin_header_kind = header_kind
        self._bin_lorry_kind = _bin_collection_lorry_kind(screen)
        self._bin_key = (
            title,
            labels,
            _bin_collection_due_label(screen.get("collection_date"), clock_date),
            bool(screen.get("stale")),
        )

    def _update_bin_collection_labels(self, screen, clock_date):
        items = screen.get("collections") or []
        title = str(screen.get("title") or "NEXT COLLECTION")
        labels = " / ".join(str(item.get("label") or "") for item in items)
        due_label = _bin_collection_due_label(screen.get("collection_date"), clock_date)
        due_width = len(due_label) * WEATHER_FONT_WIDTH
        type_width = max(
            0,
            DISPLAY_WIDTH - BIN_LORRY_WIDTH - due_width - HEADER_GAP * 2,
        )
        type_label = _fit_text_pixels(labels, type_width)
        type_label_width = len(type_label) * WEATHER_FONT_WIDTH
        due_x = BIN_LORRY_WIDTH + HEADER_GAP * 2 + type_label_width
        changed = False
        updates = (
            (self._bin_title, _clip(title, 40), 0, 5),
            (self._bin_lorry_label, type_label, BIN_LORRY_WIDTH + HEADER_GAP, 16),
            (self._bin_date, due_label, due_x, 16),
        )
        for label, text, x, y in updates:
            if label.text != text:
                label.text = text
                changed = True
            if label.x != x or label.y != y:
                label.x = x
                label.y = y
                changed = True
        stale_x = STALE_X if screen.get("stale") else DISPLAY_WIDTH
        if self._bin_stale.x != stale_x:
            self._bin_stale.x = stale_x
            changed = True
        self._bin_key = (title, labels, due_label, bool(screen.get("stale")))
        return changed

    def _show_bin_collection(self, screen, clock_time, clock_date, phase):
        update_started = ticks_ms()
        header_kind, header_offset = _header_item_state(phase, screen.get("weather"))
        if not self._bin_collection_cache_matches(screen, clock_date, header_kind):
            self._build_bin_collection(screen, clock_time, clock_date, phase, header_kind)
            changed = True
        else:
            changed = False
        changed = self._update_bin_collection_labels(screen, clock_date) or changed
        try:
            elapsed = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            elapsed = 0.0
        next_lorry_x = _bin_collection_footer_x(screen, elapsed, clock_date)
        if self._bin_lorry_group.x != next_lorry_x:
            self._bin_lorry_group.x = next_lorry_x
            changed = True
        if self._bin_clock_label is not None:
            if self._bin_clock_label.text != clock_time:
                self._bin_clock_label.text = clock_time
                changed = True
            next_x = CLOCK_X + header_offset
            if self._bin_clock_label.x != next_x:
                self._bin_clock_label.x = next_x
                changed = True
        elif self._bin_header_group is not None and self._bin_header_group.x != header_offset:
            self._bin_header_group.x = header_offset
            changed = True
        self._attach_brightness_overlay(self._bin_group)
        if self.display.root_group is not self._bin_group:
            self.display.root_group = self._bin_group
            changed = True
        if changed:
            animation_class = self._animation_class(screen, phase)
            self._refresh(animation_class=animation_class)
        else:
            animation_class = self._animation_class(screen, phase)
        self._record_animation_update(
            "bin_collection", changed, elapsed_seconds(update_started), animation_class
        )

    def _header_weather(self, group, weather, offset=0):
        # The header keeps a steady clock; forecast screens carry weather.
        return

    def _show_novelty(self, screen, heading, lines, clock_time, phase):
        """Keep joke/fact content static while the shared header stays live."""
        import displayio

        weather = screen.get("weather")
        # This screen's weather header is intentionally a no-op. Keep its
        # metadata out of the structural key so weather polling cannot rebuild
        # unchanged joke/fact content.
        key = (heading, tuple(lines))
        if getattr(self, "_novelty_key", None) != key:
            root = displayio.Group()
            self._label(root, heading, 0xFFAA00, 0, NOVELTY_HEADING_Y)
            for index, line in enumerate(lines):
                self._label(root, line, 0xFFFFFF, 0, NOVELTY_FIRST_LINE_Y + index * 8)
            self._mask(root, HEADER_SLOT_X, 0, HEADER_SLOT_WIDTH, 8)

            clock_group = displayio.Group()
            clock_label = self._label(clock_group, clock_time, 0xFFAA00, CLOCK_X, 3)
            root.append(clock_group)
            weather_group = displayio.Group()
            if isinstance(weather, dict):
                self._header_weather(weather_group, weather, 0)
            root.append(weather_group)

            self._novelty_key = key
            self._novelty_group = root
            self._novelty_clock_group = clock_group
            self._novelty_clock_label = clock_label
            self._novelty_weather_group = weather_group

        changed = False
        if self._novelty_clock_label.text != clock_time:
            self._novelty_clock_label.text = clock_time
            changed = True
        item, _offset = _header_item_state(phase, weather)
        clock_x = 0 if item == "clock" else DISPLAY_WIDTH
        weather_x = 0 if item == "weather" else DISPLAY_WIDTH
        if self._novelty_clock_group.x != clock_x:
            self._novelty_clock_group.x = clock_x
            changed = True
        if self._novelty_weather_group.x != weather_x:
            self._novelty_weather_group.x = weather_x
            changed = True

        if self.display.root_group is not self._novelty_group:
            self._present(self._novelty_group)
        elif changed:
            self._refresh()

    def show(self, screen, clock_time="--:--", clock_date="", phase=2, now_epoch=None):
        import displayio

        empty_state = screen.get("empty_state")
        kind = screen.get("kind")
        if kind != "bus_departures_combined" or screen.get("bus_layout") != "new_malden_j_l":
            self._new_malden_bus_scene = None
        if not empty_state and kind == "alexa_timer":
            self._show_alexa_timer(screen, phase)
            return
        presentation_mode = getattr(self, "presentation_mode", MATRIX_PRESENTATION_MODE)
        if presentation_mode != "auto_refresh":
            use_rail_auto_refresh = (
                MATRIX_RAIL_AUTO_REFRESH_EXPERIMENT
                and not empty_state
                and kind == "rail_combined"
            )
            if use_rail_auto_refresh != getattr(
                self, "_rail_auto_refresh_override", False
            ):
                self.display.auto_refresh = use_rail_auto_refresh
                self._rail_auto_refresh_override = use_rail_auto_refresh
                print(
                    "RAIL PRESENTATION auto_refresh={}".format(
                        use_rail_auto_refresh
                    )
                )
        if not empty_state and kind in ("dad_joke", "random_fact", "insult_of_hour", "quotes", "today"):
            if kind == "today":
                update_started = ticks_ms()
                date_label = _today_compact_date_label(clock_date)
                weather = screen.get("weather") or {}
                temperature = _weather_text(weather)
                icon_name = _weather_icon(weather)[0] or "unknown"
                stale = bool(weather.get("stale") or screen.get("stale"))
                scene = getattr(self, "_today_scene", None)
                built = scene is None or scene[0] != date_label
                if built:
                    import displayio
                    group = displayio.Group()
                    date_x = _today_date_position(date_label, clock_time)
                    date_grid = self._today_date_bitmap(group, date_label, date_x)
                    rows = _weather_sprite_rows(icon_name)
                    bitmap, palette = _weather_icon_asset(
                        displayio, rows, bool(weather.get("stale")),
                        size=TODAY_HEADER_ICON_SIZE,
                    )
                    icon_grid = displayio.TileGrid(
                        bitmap, pixel_shader=palette,
                        x=TODAY_HEADER_ICON_X, y=TODAY_HEADER_ICON_Y,
                    )
                    group.append(icon_grid)
                    time_x = max(0, DISPLAY_WIDTH - len(clock_time) * 6 * TODAY_TIME_SCALE + 10)
                    time_grid = self._scaled_label(
                        group, clock_time, 0xFFAA00, time_x,
                        TODAY_TIME_Y, scale=TODAY_TIME_SCALE,
                        min_width=5 * 6 * TODAY_TIME_SCALE,
                    )
                    temperature_x = max(0, DISPLAY_WIDTH - len(temperature) * 6 * TODAY_TIME_SCALE)
                    temperature_grid = self._scaled_label(
                        group, temperature, 0xFFFFFF,
                        temperature_x, TODAY_TEMPERATURE_Y,
                        scale=TODAY_TIME_SCALE,
                        min_width=8 * 6 * TODAY_TIME_SCALE,
                    )
                    stale_label = self._label(
                        group, "STALE", 0x888888, 0 if stale else DISPLAY_WIDTH, 0
                    )
                    scene = (
                        date_label, group, date_grid, icon_grid, palette,
                        time_grid, temperature_grid, stale_label,
                        icon_name, clock_time, temperature, stale,
                        bool(weather.get("stale")),
                    )
                    self._today_scene = scene
                (
                    _date, group, date_grid, icon_grid, palette,
                    time_grid, temperature_grid, stale_label,
                    previous_icon, previous_clock, previous_temperature, previous_stale,
                    previous_weather_stale,
                ) = scene
                changed = built
                date_x = _today_date_position(date_label, clock_time)
                if date_grid.x != date_x:
                    date_grid.x = date_x
                    changed = True
                time_x = max(0, DISPLAY_WIDTH - len(clock_time) * 6 * TODAY_TIME_SCALE + 10)
                if previous_clock != clock_time or time_grid.x != time_x:
                    self._update_scaled_label(
                        time_grid, clock_time, 0xFFAA00, time_x,
                        TODAY_TIME_Y, scale=TODAY_TIME_SCALE,
                    )
                    changed = True
                temperature_x = max(0, DISPLAY_WIDTH - len(temperature) * 6 * TODAY_TIME_SCALE)
                # The original Today renderer kept temperature text white for
                # stale and fresh weather; the STALE marker carries the state.
                temperature_color = 0xFFFFFF
                if (previous_temperature != temperature or previous_stale != stale
                        or temperature_grid.x != temperature_x):
                    self._update_scaled_label(
                        temperature_grid, temperature, temperature_color,
                        temperature_x, TODAY_TEMPERATURE_Y,
                        scale=TODAY_TIME_SCALE,
                    )
                    changed = True
                if stale_label.x != (0 if stale else DISPLAY_WIDTH):
                    stale_label.x = 0 if stale else DISPLAY_WIDTH
                    changed = True
                if previous_icon != icon_name:
                    rows = _weather_sprite_rows(icon_name)
                    bitmap = icon_grid.bitmap
                    for row_index in range(TODAY_HEADER_ICON_SIZE):
                        source_row = rows[row_index * len(rows) // TODAY_HEADER_ICON_SIZE]
                        for column in range(TODAY_HEADER_ICON_SIZE):
                            pixel = source_row[column * len(rows[0]) // TODAY_HEADER_ICON_SIZE]
                            bitmap[column, row_index] = WEATHER_SPRITE_CHAR_INDEX[pixel]
                    changed = True
                weather_stale = bool(weather.get("stale"))
                if previous_weather_stale != weather_stale:
                    for symbol, color_index in WEATHER_SPRITE_CHAR_INDEX.items():
                        if symbol != ".":
                            palette[color_index] = _weather_sprite_color(symbol, weather_stale)
                    changed = True
                scene = (
                    date_label, group, date_grid, icon_grid, palette,
                    time_grid, temperature_grid, stale_label,
                    icon_name, clock_time, temperature, stale, weather_stale,
                )
                self._today_scene = scene
                date_changed = self._update_today_date_colors(phase)
                self._record_animation_update(
                    "today", changed or date_changed,
                    elapsed_seconds(update_started), "today_date"
                )
                if self.display.root_group is not group:
                    self._present(group)
                elif date_changed:
                    self._refresh(animation_class="today_date")
                elif changed:
                    self._refresh(animation_class="today_date")
                return
            heading = ("QUOTES VIA ZENQUOTES.IO" if kind == "quotes" else
                       "DAD JOKE" if kind == "dad_joke" else "DID YOU KNOW?" if kind == "random_fact" else "INSULT OF THE HOUR")
            if kind == "quotes" and screen.get("stale"):
                heading += " STALE"
            lines = _quote_page(screen, phase) if kind == "quotes" else _novelty_page(screen, phase)
            if kind in ("dad_joke", "random_fact"):
                self._show_novelty(screen, heading, lines, clock_time, phase)
                return
            key = (heading, tuple(lines))
            if getattr(self, "_static_key", None) != key:
                group = displayio.Group()
                self._label(group, heading, 0xFFAA00, 0, NOVELTY_HEADING_Y)
                for index, line in enumerate(lines):
                    self._label(group, line, 0xFFFFFF, 0, NOVELTY_FIRST_LINE_Y + index * 8)
                self._static_group = group
                self._static_key = key
                self._static_kind = kind
            if self.display.root_group is not self._static_group:
                self._present(self._static_group)
            return
        if not empty_state and kind == "flash":
            self._show_flash(screen, phase)
            return

        if not empty_state and kind == "football_event":
            self._show_football_event(screen, phase)
            return

        if not empty_state and kind == "football_score":
            self._show_football(screen, phase, now_epoch)
            return

        if not empty_state and kind == "steam_train_intro":
            self._show_steam_train(screen, phase)
            return

        if not empty_state and kind == "christmas_tracker_intro":
            self._show_christmas_intro(phase)
            return

        if not empty_state and kind == "scouts_intro":
            self._show_scouts_intro(screen, phase)
            return

        if not empty_state and kind == "scouts_next_events":
            self._show_scouts_events(screen)
            return

        if not empty_state and kind == "bus_intro":
            self._show_bus_intro(screen, phase)
            return

        if not empty_state and kind == "lesson_sessions":
            import displayio
            # Parse timestamps and create glyphs only when the snapshot changes,
            # not on every frame of an otherwise static screen.
            key = tuple((item["id"], item["starts_at"]) for item in screen["sessions"])
            if getattr(self, "_lesson_key", None) != key:
                group = displayio.Group()
                for activity, x, label, date, color in _lesson_layout(screen):
                    bitmap = displayio.Bitmap(13, 9, 2)
                    palette = displayio.Palette(2)
                    palette[0] = 0
                    palette[1] = color
                    palette.make_transparent(0)
                    for px, py in _lesson_icon_pixels(activity):
                        bitmap[px, py] = 1
                    group.append(displayio.TileGrid(bitmap, pixel_shader=palette, x=x + 2, y=10))
                    self._label(group, label, color, x + 18, 7)
                    self._label(group, date, 0xFFFFFF, x + 18, 20)
                self._lesson_group = group
                self._lesson_key = key
            if self.display.root_group is not self._lesson_group:
                self._present(self._lesson_group)
            return

        if not empty_state and kind == "bin_collection":
            self._show_bin_collection(screen, clock_time, clock_date, phase)
            return

        if not empty_state and kind == "electricity":
            layout = tuple(_electricity_layout(screen, now_epoch))
            key = len(layout)
            if (getattr(self, "_electricity_group", None) is None
                    or getattr(self, "_electricity_key", None) != key):
                group = displayio.Group(y=1)
                for bitmap, palette, x in _energy_icon_assets(displayio):
                    group.append(displayio.TileGrid(
                        bitmap, pixel_shader=palette, x=x, y=9
                    ))
                labels = []
                label_scales = []
                for text, color, x, y, scale in layout:
                    label = self.label_type(self.font, text=text, color=color,
                                            x=x, y=y + 3 * scale, scale=scale)
                    group.append(label)
                    labels.append(label)
                    label_scales.append(scale)
                self._electricity_group = group
                self._electricity_slots = tuple(labels)
                self._electricity_label_scales = list(label_scales)
                self._electricity_key = key
                changed = True
            else:
                group = self._electricity_group
                changed = False
                labels = list(self._electricity_slots)
                for index, (text, color, x, y, scale) in enumerate(layout):
                    label = labels[index]
                    if self._electricity_label_scales[index] != scale:
                        label = self.label_type(
                            self.font, text=text, color=color,
                            x=x, y=y + 3 * scale, scale=scale,
                        )
                        group[index + 1] = label
                        labels[index] = label
                        self._electricity_label_scales[index] = scale
                        changed = True
                    elif label.text != text:
                        label.text = text
                        changed = True
                    if label.color != color:
                        label.color = color
                        changed = True
                    label_y = y + 3 * scale
                    if label.x != x or label.y != label_y:
                        label.x = x
                        label.y = label_y
                        changed = True
                self._electricity_slots = tuple(labels)
            if self.display.root_group is not group:
                self._present(group)
            elif changed:
                self._refresh()
            return

        if not empty_state and kind in ("hp_printer", "hp_printer_flash"):
            self._show_hp_printer(screen, phase)
            return

        if not empty_state and kind == "christmas_tracker":
            self._show_christmas_tracker(phase, clock_date)
            return

        if not empty_state and kind == "bus_departures_combined":
            if screen.get("bus_layout") == "new_malden_j_l":
                self._show_new_malden_bus(screen, now_epoch, phase, clock_time)
                return
            group = displayio.Group()
            self._bus_departures_split(group, screen, now_epoch, phase, clock_time)
            self._present(group)
            return

        if not empty_state and kind == "bus_departures":
            group = displayio.Group()
            self._bus_departures(group, screen, phase)
            self._label(group, clock_time, 0xFFAA00, CLOCK_X, 3)
            if screen.get("stale"):
                self._label(group, "STALE", 0xFF3300, STALE_X, 3)
            self._present(group)
            return

        if (
            not empty_state
            and kind == "calendar_agenda"
            and screen.get("source") in ("todoist", "cubs_ics")
        ):
            self._show_todoist(screen, clock_time, clock_date, phase)
            return

        if not empty_state and kind == "rail_combined":
            self._show_rail(screen, clock_time, phase)
            return

        if not empty_state and kind in WEATHER_FULLSCREEN_KINDS:
            if kind == "weather_sun":
                self._show_sun_weather(screen, phase)
                return
            self._show_weather_forecast(kind, screen)
            return

        if not empty_state and kind == "theme_park_queues":
            self._show_queues(screen, clock_time, phase)
            return

        group = displayio.Group()
        if empty_state:
            text = _clip(empty_state, 30)
            x = max(0, (DISPLAY_WIDTH - len(text) * WEATHER_FONT_WIDTH) // 2)
            self._label(group, text, 0xFFFFFF, x, 18)
            self._present(group)
            return
        if kind == "rail_combined":
            self._rail(group, screen, phase)
        elif kind == "bus_intro":
            self._show_bus_intro(screen, phase)
            return
        elif kind == "theme_park_queues":
            self._queues(group, screen, phase)
        elif kind == "bus_departures":
            self._bus_departures(group, screen, phase)
        elif kind == "calendar_agenda":
            self._calendar(group, screen, phase, clock_date)
        elif kind == "flash":
            self._flash(group, screen, phase)
        else:
            self._label(group, _clip(screen.get("title") or "Display unavailable", 30), 0xFFFFFF, 0, 3)
        due_text, due_x = _calendar_due_layout(screen, clock_date, clock_time)
        if due_text:
            self._label(group, due_text, 0xFFFFFF, due_x, 3)
        if screen.get("stale"):
            self._label(group, "STALE", 0xFF3300, STALE_X, 3)
        self._mask(group, HEADER_SLOT_X, 0, HEADER_SLOT_WIDTH, 8)
        item, offset = _header_item_state(phase, screen.get("weather"))
        if item == "weather":
            self._header_weather(group, screen.get("weather"), offset)
        else:
            self._label(group, clock_time, 0xFFAA00, CLOCK_X + offset, 3)
        self._present(group)


    def _show_hp_printer(self, screen, phase):
        """Render a cached, full-width HP allowance dashboard."""
        import displayio
        started = ticks_ms()
        notification = screen.get("kind") == "hp_printer_flash"
        layout = _hp_printer_layout(screen)
        # Layout cardinality is the structural boundary for the fixed group;
        # label contents and geometry can be reconciled in place.
        key = (screen.get("id") or "hp-printer", len(layout))
        if (getattr(self, "_hp_printer_group", None) is None
                or getattr(self, "_hp_printer_key", None) != key):
            # Keep the heading baseline clear of the top edge while retaining
            # the newer full-width HP dashboard layout.
            group = displayio.Group(y=2)
            bitmap = displayio.Bitmap(24, 30, len(HP_PRINTER_COLORS))
            palette = displayio.Palette(len(HP_PRINTER_COLORS))
            for index, color in enumerate(HP_PRINTER_COLORS):
                palette[index] = color
            palette.make_transparent(0)
            icon = displayio.TileGrid(bitmap, pixel_shader=palette)
            group.append(icon)
            content = displayio.Group()
            group.append(content)
            line_palette = displayio.Palette(2)
            line_palette[0] = 0
            line_palette[1] = 0x555555
            line_palette.make_transparent(0)
            for x, y, width, height in ((26, 8, 229, 1), (101, 10, 1, 20), (180, 10, 1, 20)):
                line = displayio.Bitmap(width, height, 2)
                line.fill(1)
                content.append(displayio.TileGrid(line, pixel_shader=line_palette, x=x, y=y))
            labels = []
            label_scales = []
            for text, color, x, y, scale in layout:
                item = self.label_type(self.font, text=text, color=color,
                                       x=x, y=y + 3 * scale, scale=scale)
                content.append(item)
                labels.append(item)
                label_scales.append(scale)
            self._hp_printer_group = group
            self._hp_printer_content = content
            self._hp_printer_bitmap = bitmap
            self._hp_printer_palette = palette
            self._hp_printer_icon = icon
            self._hp_printer_labels = tuple(labels)
            self._hp_printer_label_scales = list(label_scales)
            self._hp_printer_key = key
            self._hp_printer_paper_height = -1
            changed = True
        else:
            changed = False
            labels = list(self._hp_printer_labels)
            for index, (text, color, x, y, scale) in enumerate(layout):
                label = labels[index]
                if self._hp_printer_label_scales[index] != scale:
                    label = self.label_type(
                        self.font, text=text, color=color,
                        x=x, y=y + 3 * scale, scale=scale,
                    )
                    self._hp_printer_content[index + 3] = label
                    labels[index] = label
                    self._hp_printer_label_scales[index] = scale
                    changed = True
                elif label.text != text:
                    label.text = text
                    changed = True
                if label.color != color:
                    label.color = color
                    changed = True
                label_y = y + 3 * scale
                if label.x != x or label.y != label_y:
                    label.x = x
                    label.y = label_y
                    changed = True
            self._hp_printer_labels = tuple(labels)
        elapsed = max(0.0, float(phase or 0))
        x = max(0, DISPLAY_WIDTH - 24 - int(min(elapsed, 1.5) * 160)) if notification else 0
        if self._hp_printer_icon.x != x:
            self._hp_printer_icon.x = x
            changed = True
        paper_height = (3 + int(min(3.0, max(0.0, (elapsed - 1.2) * 12)))
                        if notification and elapsed >= 1.2 else 0 if notification else 6)
        if paper_height != self._hp_printer_paper_height:
            bitmap = self._hp_printer_bitmap
            bitmap.fill(0)
            def set_pixel(px, py, ink):
                bitmap[px, py] = ink
            _hp_printer_pixels(set_pixel, paper_height)
            self._hp_printer_paper_height = paper_height
            changed = True
        hidden = notification and elapsed < 1.6
        if getattr(self._hp_printer_content, "hidden", None) != hidden:
            self._hp_printer_content.hidden = hidden
            changed = True
        self._attach_brightness_overlay(self._hp_printer_group)
        if self.display.root_group is not self._hp_printer_group:
            self.display.root_group = self._hp_printer_group
            changed = True
        animation_class = self._animation_class(screen, phase)
        if changed:
            self._refresh(animation_class=animation_class)
        self._record_animation_update("hp_printer", changed, elapsed_seconds(started), animation_class)

    def _show_queues(self, screen, clock_time, phase):
        """Reuse park header and visible/incoming ride rows across updates."""
        import displayio

        update_started = ticks_ms()
        scene = getattr(self, "_queue_scene", None)
        built = scene is None
        if built:
            root = displayio.Group()
            slots = []
            for _ in range(QUEUE_VISIBLE_ROWS + 1):
                row_group = displayio.Group()
                row_group.y = 64
                name_label = self._label(row_group, "", 0xFFFFFF, 0, 0)
                state_label = self._label(row_group, "", 0xFFFFFF, 0, 0)
                root.append(row_group)
                slots.append([row_group, name_label, state_label, None])
            self._header_mask(root)
            # Keep header chrome above the mask, as in the original renderer.
            title = self._label(root, "", 0xFFAA00, 0, 3)
            status = self._label(root, "", 0xFFFFFF, 0, QUEUE_FIRST_Y)
            stale = self._label(
                root, "STALE", 0xFF3300,
                STALE_X if screen.get("stale") else DISPLAY_WIDTH, 3,
            )
            self._mask(root, HEADER_SLOT_X, 0, HEADER_SLOT_WIDTH, 8)
            clock = self._label(root, clock_time, 0xFFAA00, CLOCK_X, 3)
            self._queue_scene = (root, title, status, stale, clock, slots)
        root, title_label, status_label, stale_label, clock_label, slots = self._queue_scene
        changed = built

        next_title = _clip(screen.get("title") or "THORPE PARK", 30)
        if title_label.text != next_title:
            title_label.text = next_title
            changed = True

        rides = screen.get("rides") or ()
        next_status = "Queue data unavailable" if not rides else ""
        if status_label.text != next_status:
            status_label.text = next_status
            changed = True
        stale_x = STALE_X if screen.get("stale") else DISPLAY_WIDTH
        if stale_label.x != stale_x:
            stale_label.x = stale_x
            changed = True
        if clock_label.text != clock_time:
            clock_label.text = clock_time
            changed = True

        if rides:
            start, progress = queue_scroll_state(phase, len(rides))
            row_count = QUEUE_VISIBLE_ROWS + (1 if progress > 0 else 0)
            y_offset = int(progress * QUEUE_ROW_HEIGHT)
        else:
            start, row_count, y_offset = 0, 0, 0

        for slot_index, slot in enumerate(slots):
            row_group, name_label, state_label, last_values = slot
            y = 64
            values = None
            if slot_index < row_count and start + slot_index < len(rides):
                ride = rides[start + slot_index]
                name, state = _queue_parts(ride)
                state_x = _right_aligned_x(state, DISPLAY_WIDTH)
                color = 0xFFFFFF if ride.get("open") else 0xFF3300
                values = (_left_text(name, max(0, state_x - HEADER_GAP)), state, color)
                y = QUEUE_FIRST_Y + slot_index * QUEUE_ROW_HEIGHT - y_offset
            if values is not None and values != last_values:
                name_text, state_text, color = values
                if name_label.text != name_text:
                    name_label.text = name_text
                    changed = True
                if state_label.text != state_text:
                    state_label.text = state_text
                    changed = True
                state_x = _right_aligned_x(state_text, DISPLAY_WIDTH)
                if state_label.x != state_x:
                    state_label.x = state_x
                    changed = True
                if name_label.color != color:
                    name_label.color = color
                    changed = True
                if state_label.color != color:
                    state_label.color = color
                    changed = True
                slot[3] = values
            elif values is None and last_values is not None:
                if name_label.text:
                    name_label.text = ""
                    changed = True
                if state_label.text:
                    state_label.text = ""
                    changed = True
                slot[3] = None
            elif values is not None:
                # Right alignment is geometry, not just row content. Keep it
                # correct if a slot was rebound after a prior different state.
                state_x = _right_aligned_x(values[1], DISPLAY_WIDTH)
                if state_label.x != state_x:
                    state_label.x = state_x
                    changed = True
            if row_group.y != y:
                row_group.y = y
                changed = True

        self._attach_brightness_overlay(root)
        if self.display.root_group is not root:
            self.display.root_group = root
            changed = True
        if changed:
            animation_class = self._animation_class(screen, phase)
            self._refresh(animation_class=animation_class)
        else:
            animation_class = self._animation_class(screen, phase)
        self._record_animation_update(
            "theme_park_queues", changed, elapsed_seconds(update_started), animation_class
        )


class FixtureDisplay:
    """Wokwi's WS2812 matrix surrogate, with serial output as a fallback."""

    def __init__(self):
        try:
            import neopixel
            self.pixels = neopixel.NeoPixel(board.GP0, DISPLAY_WIDTH * 32, brightness=0.15, auto_write=False)
        except Exception:
            self.pixels = None

    def _pixel(self, x, y, color):
        if self.pixels is None or not (0 <= x < DISPLAY_WIDTH and 0 <= y < 32):
            return
        index = y * DISPLAY_WIDTH + (x if y % 2 == 0 else DISPLAY_WIDTH - 1 - x)
        self.pixels[index] = color

    def _text(self, value, x, y, color, scale=1, x_scale=None, y_scale=None,
              character_advance=None):
        glyphs = {
            " ": (0, 0, 0, 0, 0), "-": (0, 0, 1, 0, 0), ":": (0, 1, 0, 0, 1),
            "0": (1, 1, 1, 1, 1), "1": (0, 1, 1, 0, 0), "2": (1, 0, 1, 1, 1),
            "3": (1, 0, 1, 0, 1), "4": (1, 1, 1, 0, 0), "5": (1, 1, 0, 0, 1),
            "6": (1, 1, 0, 1, 1), "7": (1, 0, 0, 0, 0), "8": (1, 1, 1, 1, 1), "9": (1, 1, 1, 0, 1),
        }
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        pixel_color = color if callable(color) else None
        x_scale = scale if x_scale is None else x_scale
        y_scale = scale if y_scale is None else y_scale
        x = int(x)
        y = int(y)
        for char in str(value).upper():
            if char in alphabet:
                n = alphabet.index(char) + 1
                bits = tuple((n >> i) & 1 for i in range(5))
            else:
                bits = glyphs.get(char, (1, 0, 0, 0, 1))
            for column, bit in enumerate(bits):
                if bit:
                    for row in range(5):
                        for dx in range(x_scale):
                            for dy in range(y_scale):
                                px, py = x + column * x_scale + dx, y + row * y_scale + dy
                                self._pixel(px, py, pixel_color(px, py) if pixel_color else color)
            x += character_advance if character_advance is not None else WEATHER_FONT_WIDTH * x_scale

    def _text_scaled(self, value, x, y, color, scale=WEEKLY_WEATHER_TEXT_SCALE):
        for index, char in enumerate(str(value)):
            rows = WEEKLY_WEATHER_GLYPHS.get(char, (0, 0, 0, 0, 0))
            for row_index, row_bits in enumerate(rows):
                for column in range(WEEKLY_WEATHER_GLYPH_WIDTH):
                    if row_bits & (1 << (WEEKLY_WEATHER_GLYPH_WIDTH - column - 1)):
                        for dx in range(scale):
                            for dy in range(scale):
                                self._pixel(x + index * (WEEKLY_WEATHER_GLYPH_WIDTH + 1) * scale + column * scale + dx,
                                            y + row_index * scale + dy, color)

    def _clear_rect(self, start_x, start_y, end_x, end_y):
        if self.pixels is None:
            return
        for y in range(max(0, int(start_y)), min(32, int(end_y))):
            for x in range(max(0, int(start_x)), min(DISPLAY_WIDTH, int(end_x))):
                self._pixel(x, y, (0, 0, 0))

    def _clear_rows(self, start_y, end_y):
        self._clear_rect(0, start_y, DISPLAY_WIDTH, end_y)

    def _fill_rect(self, x, y, width, height, color):
        for py in range(max(0, int(y)), min(32, int(y + height))):
            for px in range(max(0, int(x)), min(DISPLAY_WIDTH, int(x + width))):
                self._pixel(px, py, color)

    def _steam_train(self, screen, phase):
        try:
            speed = max(8.0, min(80.0, float(screen.get("animation_speed") or 24)))
        except (TypeError, ValueError):
            speed = 24.0
        try:
            elapsed = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            elapsed = 0.0
        x = max(0, DISPLAY_WIDTH - int(elapsed * speed))
        offset = STEAM_TRAIN_VERTICAL_OFFSET + _vehicle_wobble(elapsed, x)

        def fill_rect(px, py, width, height, color):
            self._fill_rect(px, py + offset, width, height, color)

        fill_rect(x + 4, 12, 29, 9, (255, 255, 255))
        fill_rect(x + 30, 7, 16, 14, (255, 255, 255))
        fill_rect(x + 8, 5, 7, 7, (170, 170, 170))
        fill_rect(x + 6, 4, 11, 2, (170, 170, 170))
        fill_rect(x + 28, 5, 20, 3, (255, 170, 0))
        fill_rect(x, 17, 6, 3, (255, 170, 0))
        fill_rect(x + 16, 9, 16, 3, (255, 255, 255))
        fill_rect(x + 34, 9, 7, 6, (0, 0, 0))
        wheel_points = (
            (-2, -3), (-1, -3), (0, -3), (1, -3), (2, -3),
            (-3, -2), (3, -2), (-3, -1), (3, -1),
            (-3, 0), (0, 0), (3, 0),
            (-3, 1), (3, 1), (-3, 2), (3, 2),
            (-2, 3), (-1, 3), (0, 3), (1, 3), (2, 3),
        )
        for center_x in (11, 34, 43):
            for dx, dy in wheel_points:
                self._pixel(x + center_x + dx, 23 + dy + offset, (255, 51, 0))
        words = str(screen.get("words") or "")
        if words:
            self._text(words, x + STEAM_TRAIN_WIDTH + STEAM_TRAIN_TEXT_GAP,
                       12 + STEAM_TRAIN_VERTICAL_OFFSET, (255, 170, 0))

    def _bus_intro(self, screen, phase):
        try:
            speed = max(8.0, min(80.0, float(screen.get("animation_speed") or 24)))
        except (TypeError, ValueError):
            speed = 24.0
        try:
            elapsed = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            elapsed = 0.0
        x = max(0, DISPLAY_WIDTH - int(elapsed * speed))
        draw_double_decker_bus(
            self._pixel, x, BUS_VERTICAL_OFFSET + _vehicle_wobble(elapsed, x),
            limited_palette=MATRIX_BIT_DEPTH == 1,
            two_bit_palette=MATRIX_BIT_DEPTH == 2,
        )
        words = str(screen.get("words") or "")
        if words:
            self._text(
                words, x + BUS_WIDTH + BUS_TEXT_GAP, 12 + BUS_VERTICAL_OFFSET,
                (255, 170, 0),
            )

    def _bin_collection(self, screen, phase, clock_date=""):
        from recycling_lorries import draw

        items = screen.get("collections") or []
        labels = " / ".join(str(item.get("label") or "") for item in items)
        try:
            elapsed = max(0.0, float(phase or 0))
        except (TypeError, ValueError):
            elapsed = 0.0
        x = _bin_collection_footer_x(screen, elapsed, clock_date)
        draw(
            self._pixel,
            x,
            BIN_LORRY_Y,
            kind=_bin_collection_lorry_kind(screen),
            limited_palette=MATRIX_BIT_DEPTH == 1,
            two_bit_palette=MATRIX_BIT_DEPTH == 2,
        )
        self._text(_clip(str(screen.get("title") or "NEXT COLLECTION"), 40), 0, 5, (255, 170, 0))
        due_label = _bin_collection_due_label(screen.get("collection_date"), clock_date)
        due_width = len(due_label) * WEATHER_FONT_WIDTH
        type_width = max(
            0,
            DISPLAY_WIDTH - BIN_LORRY_WIDTH - due_width - HEADER_GAP * 2,
        )
        type_label = _fit_text_pixels(labels, type_width)
        type_label_width = len(type_label) * WEATHER_FONT_WIDTH
        due_x = x + BIN_LORRY_WIDTH + HEADER_GAP * 2 + type_label_width
        self._text(type_label, x + BIN_LORRY_WIDTH + HEADER_GAP, 16, (255, 255, 255))
        self._text(due_label, due_x, 16, (170, 170, 170))

    def _hp_printer(self, screen, phase=0, notification=False):
        """Mirror the dashboard layout on the Wokwi matrix."""
        elapsed = max(0.0, float(phase or 0))
        x = max(0, DISPLAY_WIDTH - 24 - int(min(elapsed, 1.5) * 160)) if notification else 0
        paper_height = (3 + int(min(3.0, max(0.0, (elapsed - 1.2) * 12)))
                        if notification and elapsed >= 1.2 else 0 if notification else 6)

        def rgb(color):
            return ((color >> 16) & 255, (color >> 8) & 255, color & 255)

        _hp_printer_pixels(lambda px, py, ink: self._pixel(x + px, py, rgb(HP_PRINTER_COLORS[ink])),
                           paper_height)
        if not notification or elapsed >= 1.6:
            for px in range(26, 255):
                self._pixel(px, 8, (85, 85, 85))
            for px in (101, 180):
                for py in range(10, 30):
                    self._pixel(px, py, (85, 85, 85))
            for text, color, px, py, scale in _hp_printer_layout(screen):
                self._text(text, px, py, rgb(color), scale=scale)

    def _christmas_tracker(self, screen, phase, clock_date):
        white = (255, 255, 255)
        snow_phase = max(0.0, float(phase or 0))
        for index in range(len(SNOW_FLAKE_X)):
            y = (SNOW_FLAKE_START_Y[index]
                 + int(snow_phase * SNOW_FLAKE_SPEED[index])) % 32
            self._pixel(SNOW_FLAKE_X[index], y, white)
        days = days_until_christmas(clock_date)
        count = "--" if days is None else str(days)
        draw_christmas_sleigh(self._pixel, 0, 4, DISPLAY_WIDTH, 32)
        self._text("{} DAYS".format(count), 85, 7, white,
                   scale=2 if len(count) > 2 else 3)
        self._text("UNTIL", 211, 11, white)
        self._text("CHRISTMAS", 211, 21, white)

    def _christmas_tracker_intro(self, screen, phase):
        elapsed = max(0.0, float(phase or 0))
        x = max(0, DISPLAY_WIDTH - int(elapsed * (DISPLAY_WIDTH / SLEIGH_SLIDE_SECONDS)))
        draw_christmas_sleigh(self._pixel, x, 4, DISPLAY_WIDTH, 32)
        self._text("HO HO HO...", x + 88, 5, (255, 170, 0))

    def _rail_service(self, service, color, x_offset, y, right_edge, ordinal=1):
        ordinal_text, time_text, destination, platform, status = _rail_columns(service, ordinal)
        status_x = (
            max(0, CLOCK_X - HEADER_GAP - 10 - len(status) * WEATHER_FONT_WIDTH)
            if status else int(right_edge)
        )
        platform_x = RAIL_PLATFORM_X
        destination_width = max(0, platform_x - HEADER_GAP - RAIL_DESTINATION_X)
        self._text(ordinal_text, RAIL_ORDINAL_X + x_offset, y, color)
        self._text(time_text, RAIL_TIME_X + x_offset, y, color)
        self._text(_fit_text_pixels(destination, destination_width), RAIL_DESTINATION_X + x_offset, y, color)
        self._text(platform, platform_x + x_offset, y, color)
        if status:
            self._text(status, status_x + x_offset, y, color)

    def _weekly_weather(self, screen):
        layout = _weekly_weather_layout(screen.get("days") or [])
        if not layout:
            text = "Weather unavailable"
            x = max(0, (DISPLAY_WIDTH - len(text) * WEATHER_FONT_WIDTH) // 2)
            self._text(text, x, 13, (170, 170, 170))
            return

        stale = bool(screen.get("stale"))
        text_color = (170, 170, 170) if stale else (255, 255, 255)
        weekday_color = (119, 119, 119) if stale else (255, 170, 0)
        for item in layout:
            self._text(item["weekday"], item["weekday_x"], WEATHER_HEADING_PIXEL_Y, weekday_color)
            for y, row in enumerate(item["sprite_rows"]):
                for x, pixel in enumerate(row):
                    if pixel != ".":
                        self._pixel(item["icon_x"] + x,
                                    WEEKLY_WEATHER_ICON_Y + y,
                                    _rgb_tuple(_weather_sprite_color(pixel, stale)))
            self._text_scaled(
                item["max_text"], item["max_x"], WEEKLY_WEATHER_TEMPERATURE_Y, text_color
            )

    def _today_weather(self, screen):
        layout = _today_weather_layout(screen.get("blocks") or [])
        if not layout:
            text = "Weather unavailable"
            x = max(0, (DISPLAY_WIDTH - len(text) * WEATHER_FONT_WIDTH) // 2)
            self._text(text, x, 13, (170, 170, 170))
            return
        stale = bool(screen.get("stale"))
        text_color = (170, 170, 170) if stale else (255, 255, 255)
        label_color = (119, 119, 119) if stale else (255, 170, 0)
        for item in layout:
            self._text(item["label"], item["label_x"], WEATHER_HEADING_PIXEL_Y, label_color)
            for y, row in enumerate(item["sprite_rows"]):
                for x, pixel in enumerate(row):
                    if pixel != ".":
                        self._pixel(item["icon_x"] + x,
                                    TODAY_WEATHER_ICON_Y + y,
                                    _rgb_tuple(_weather_sprite_color(pixel, stale)))
            self._text_scaled(
                item["temp_text"], item["temp_x"], TODAY_WEATHER_TEMPERATURE_Y, text_color
            )

    def _sun_weather(self, screen, phase):
        stale = bool(screen.get("stale"))
        text_color = (170, 170, 170) if stale else (255, 255, 255)
        label_color = (119, 119, 119) if stale else (255, 170, 0)
        values = (
            ("SUNRISE", _format_sun_time(screen.get("sunrise_time")), "clear_day", 0, DISPLAY_WIDTH // 2),
            ("SUNSET", _format_sun_time(screen.get("sunset_time")), "clear_night", DISPLAY_WIDTH // 2, DISPLAY_WIDTH),
        )
        for label, value, icon_name, left, right in values:
            width = right - left
            for index, character in enumerate(label):
                label_palette_color = (
                    _sun_weather_rise_label_color(index, phase, stale)
                    if icon_name == "clear_day"
                    else _sun_weather_set_label_color(index, phase, stale)
                )
                self._text_scaled(
                    character,
                    left + 27 + index * 8,
                    11,
                    _rgb_tuple(label_palette_color),
                    SUN_WEATHER_TIME_SCALE,
                )
            icon_rows = _celestial_sprite_rows(icon_name)
            icon_x = left + 1
            for y, row in enumerate(icon_rows):
                for x, pixel in enumerate(row):
                    if pixel != ".":
                        color = 0x777777 if stale else WEATHER_SPRITE_PALETTE[pixel]
                        self._pixel(
                            icon_x + x,
                            _sun_weather_icon_y(icon_name, phase) + y,
                            _rgb_tuple(color),
                        )
            self._text_scaled(value, left + 88, 11, text_color, SUN_WEATHER_TIME_SCALE)

    def _draw_alexa_multi_timer(self, screen, phase):
        timers = screen.get("timers") or ()
        if len(timers) > 3:
            page_count = (len(timers) + 2) // 3
            page = int(screen.get("timer_page") if screen.get("timer_page") is not None
                       else timer_page_index(len(timers), phase)) % page_count
            visible = timers[page * 3:page * 3 + 3]
        else:
            visible = timers
        pane_count = 2 if len(timers) == 2 else 3
        for index, timer in enumerate(visible):
            label = timer.get("display_label") or timer.get("label") or "Timer"
            if timer.get("state") == "paused":
                label = "PAUSED " + label
            if timer.get("stale"):
                label = "~" + label
            if timer.get("theme_status") == "pending":
                label = "WAIT " + label
            if pane_count == 2:
                x0, caption_x, caption_y = index * 128, index * 128 + 3, 0
                sprite_x = x0 + 4 + int((timer.get("progress") or 0) * 44)
                sprite_y, clock_x, clock_y = 8, x0 + 88, 23
                bar_x, bar_y, bar_width, max_chars = x0 + 5, 30, 76, 30
                if index == 1:
                    for yy in range(32):
                        self._pixel(127, yy, _rgb_tuple(0x555555))
            else:
                row_y = index * 11
                caption_x, caption_y = 10, row_y + 1
                sprite_x, sprite_y = 1, row_y + 2
                clock_x, clock_y = 220, row_y + 2
                bar_x, bar_y, bar_width, max_chars = 10, row_y + 9, 210, 50
            caption_color = (255, 85, 85) if timer.get("stale") else (255, 255, 255)
            for ci, char in enumerate(timer_caption(label, max_chars)):
                for yy, row in enumerate(CAPTION_GLYPHS[char]):
                    for xx, pixel in enumerate(row):
                        if pixel == "1":
                            self._pixel(caption_x + ci * 4 + xx,
                                        caption_y + yy, _rgb_tuple(caption_color))
            clock = format_countdown(timer.get("remaining_seconds", 0))
            for ci, char in enumerate(clock):
                for yy, row in enumerate(CLOCK_FONT[char]):
                    for xx, pixel in enumerate(row):
                        if pixel == "1":
                            self._pixel(clock_x + ci * 4 + xx, clock_y + yy,
                                        _rgb_tuple((255, 170, 0) if timer.get("state") == "complete"
                                                   else (255, 255, 255)))
            progress = max(0.0, min(1.0, float(timer.get("progress") or 0)))
            for px in range(int(progress * bar_width)):
                self._pixel(bar_x + px, bar_y, _rgb_tuple(0xFFAA00))
            if timer.get("theme_status") == "pending":
                continue
            theme = timer.get("theme")
            if theme not in SEMANTIC_THEMES:
                theme = theme_for_timer(timer.get("timer_id"), timer.get("label"))
            if theme in SEMANTIC_THEMES:
                rows, symbols = CHARACTER_ROWS[theme], CHARACTER_SYMBOLS[theme]
                colors = (CHARACTER_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                          else CHARACTER_COLORS[theme])
            elif theme in SPRITE_ROWS:
                rows, symbols = SPRITE_ROWS[theme], SPRITE_SYMBOLS[theme]
                colors = (SPRITE_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                          else SPRITE_COLORS[theme])
            else:
                rows, symbols = SPRITE_ROWS["stars"], SPRITE_SYMBOLS["stars"]
                colors = (SPRITE_COLORS_2BIT["stars"] if MATRIX_BIT_DEPTH == 2
                          else SPRITE_COLORS["stars"])
            draw_width = len(rows[0]) if pane_count == 2 else 7
            draw_height = len(rows) if pane_count == 2 else 7
            for sy in range(draw_height):
                source_y = sy if pane_count == 2 else sy * len(rows) // draw_height
                for sx in range(draw_width):
                    source_x = sx if pane_count == 2 else sx * len(rows[0]) // draw_width
                    palette_index = symbols[rows[source_y][source_x]]
                    if palette_index:
                        self._pixel(sprite_x + sx, sprite_y + sy,
                                    _rgb_tuple(colors[palette_index]))

    def _draw_screen(self, screen, phase, clock_date="", clock_time="--:--", now_epoch=None):
        kind = screen.get("kind")
        if kind == "alexa_timer":
            timer_views = screen.get("timers") or ()
            if screen.get("state") != "complete" and len(timer_views) > 1:
                self._draw_alexa_multi_timer(screen, phase)
                return
            if (screen.get("theme") == "kitchen" or
                    (screen.get("theme") == "cooking" and
                     screen.get("device", "oven") == "oven")):
                remaining = screen.get("remaining_seconds")
                text = format_minute_countdown(remaining) if remaining is not None else ""
                clock_x, clock_y, scale, _ = clock_layout(text) if text else (256, 0, 1, 0)
                colors = OVEN_COLORS_2BIT if MATRIX_BIT_DEPTH == 2 else OVEN_COLORS
                kitchen = screen.get("theme") == "kitchen"
                sprites = [(KITCHEN_TIMER_ROWS if kitchen else OVEN_ROWS, 5, 4, 2)]
                if kitchen:
                    self._text("Kitchen Timer", 42, 11, _rgb_tuple(colors[2]))
                elif screen.get("preheat_active", False):
                    temp_text = oven_preheat_label_text(
                        screen.get("preheat_current"), screen.get("preheat_target"),
                        screen.get("preheat_stale", False))
                    label_scale = oven_preheat_label_scale(temp_text, clock_x)
                    label_x = oven_preheat_label_position(
                        temp_text, clock_x, label_scale)
                    label_y = oven_preheat_label_y(label_scale)
                    self._text_scaled(temp_text, label_x, label_y,
                                      _rgb_tuple(colors[2]), scale=label_scale)
                else:
                    label_x, label_y = oven_label_position(clock_x)
                    sprites.append((OVEN_LABEL_ROWS, label_x, label_y, OVEN_LABEL_SCALE))
                    sprites.extend((OVEN_HEAT_ROWS, x, y, 2) for x, y in oven_heat_positions(phase))
                if not kitchen and screen.get("preheat_active", False):
                    sprites.extend((OVEN_HEAT_ROWS, x, y, 2) for x, y in oven_heat_positions(phase))
                for rows, x0, y0, sprite_scale in sprites:
                    for y, row in enumerate(rows):
                        for x, char in enumerate(row):
                            index = OVEN_SYMBOLS[char]
                            if index:
                                for dy in range(sprite_scale):
                                    for dx in range(sprite_scale):
                                        self._pixel(x0 + x * sprite_scale + dx,
                                                    y0 + y * sprite_scale + dy,
                                                    _rgb_tuple(colors[index]))
                for i, char in enumerate(text):
                    for y, row in enumerate(CLOCK_FONT[char]):
                        for x, pixel in enumerate(row):
                            if pixel == "1":
                                for dy in range(scale):
                                    for dx in range(scale):
                                        self._pixel(clock_x + (i * 4 + x) * scale + dx, clock_y + y * scale + dy, (255, 255, 255))
                return
            text = format_countdown(screen.get("remaining_seconds", 0))
            clock_x, clock_y, scale, _ = clock_layout(text)
            progress = screen.get("progress") or 0
            complete = screen.get("state") == "complete"
            theme = screen.get("theme")
            elapsed = max(0.0, float(screen.get("completion_elapsed_seconds", 0) or 0))
            pending = screen.get("theme_status") == "pending" and not complete
            semantic = theme in SEMANTIC_THEMES
            caption = timer_caption(screen.get("label"), max(1, min(24, (clock_x - 4) // 4)))
            for ci, char in enumerate(caption):
                for yy, row in enumerate(CAPTION_GLYPHS[char]):
                    for xx, pixel in enumerate(row):
                        if pixel == "1":
                            self._pixel(1 + ci * 4 + xx, yy, (255, 255, 255))
            if pending or semantic:
                if complete and semantic:
                    colors = (SEMANTIC_BACKGROUND_COLORS_2BIT[theme]
                              if MATRIX_BIT_DEPTH == 2 else SEMANTIC_BACKGROUND_COLORS[theme])
                    for yy in range(32):
                        for xx in range(SCENE_WIDTH):
                            self._pixel(xx, yy, _rgb_tuple(colors[
                                semantic_background_index(theme, xx, yy)]))
                if semantic and not pending:
                    bx, by = destination_position(theme, clock_x)
                    for yy, line in enumerate(DESTINATION_ROWS[theme]):
                        for xx, letter in enumerate(line):
                            index = DESTINATION_SYMBOLS[theme][letter]
                            if index:
                                for dy in range(2):
                                    for dx in range(2):
                                        self._pixel(bx + xx * 2 + dx, by + yy * 2 + dy,
                                        _rgb_tuple((DESTINATION_COLORS_2BIT[theme]
                                                    if MATRIX_BIT_DEPTH == 2 else
                                                    DESTINATION_COLORS[theme])[index]))
                for ci, digit in enumerate(text):
                    for yy, row in enumerate(CLOCK_FONT[digit]):
                        for xx, p in enumerate(row):
                            if p == "1":
                                for dy in range(scale):
                                    for dx in range(scale):
                                        self._pixel(clock_x + (ci * 4 + xx) * scale + dx,
                                            clock_y + yy * scale + dy,
                                            (0, 255, 0) if complete else (255, 255, 255))
                if screen.get("upstream_stale"):
                    self._text("STALE", 0, 1, (136, 136, 136))
                if pending:
                    color = PENDING_COLOURS[
                        int(max(0.0, float(phase)) * 3) % len(PENDING_COLOURS)]
                    self._text("Timer Started:", 5, 17, _rgb_tuple(color))
                    return
                if not complete:
                    eaten = timer_apples_eaten(progress)
                    for i in range(eaten, TIMER_APPLE_COUNT):
                        mx = semantic_marker_x(theme, clock_x, i)
                        for yy in range(2):
                            for xx in range(7):
                                self._pixel(mx + xx, 28 + yy, _rgb_tuple(0xFFFF00))
                else:
                    elapsed = max(0.0, float(screen.get("completion_elapsed_seconds", 0) or 0))
                    for ax, ay in semantic_accent_positions(theme, elapsed):
                        for yy, row in enumerate(SEMANTIC_ACCENT_ROWS[theme]):
                            for xx, char in enumerate(row):
                                if char == "S":
                                    self._pixel(ax + xx, ay + yy,
                                        _rgb_tuple(SEMANTIC_ACCENT_COLORS_2BIT[theme]
                                                   if MATRIX_BIT_DEPTH == 2 else
                                                   SEMANTIC_ACCENT_COLORS[theme]))
                dy = finish_pose(theme, elapsed)[2] if complete else 0
                px, py = semantic_character_position(theme, clock_x, progress,
                                                       completed=complete, vertical_offset=dy)
                for yy, row in enumerate(CHARACTER_ROWS[theme]):
                    for xx, char in enumerate(row):
                        index = CHARACTER_SYMBOLS[theme][char]
                        if index:
                            for sy in range(2):
                                for sx in range(2):
                                    self._pixel(px + xx * 2 + sx, py + yy * 2 + sy,
                                        _rgb_tuple((CHARACTER_COLORS_2BIT[theme]
                                                    if MATRIX_BIT_DEPTH == 2 else
                                                    CHARACTER_COLORS[theme])[index]))
                return
            if theme not in TIMER_THEMES:
                theme = theme_for_timer(screen.get("timer_id"), screen.get("label"))
            elapsed = max(0.0, float(screen.get("completion_elapsed_seconds", 0) or 0))
            if complete:
                colors = (BACKGROUND_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                          else BACKGROUND_COLORS[theme])
                for y in range(32):
                    for x in range(SCENE_WIDTH):
                        self._pixel(x, y, _rgb_tuple(colors[background_index(theme, x, y)]))
                for x0, y0 in accent_positions(theme, elapsed):
                    for dy, row in enumerate(ACCENT_ROWS[theme]):
                        for dx, pixel in enumerate(row):
                            if pixel != ".":
                                color = (0xFF5555 if pixel == "R" and MATRIX_BIT_DEPTH == 2
                                         else 0xF46464 if pixel == "R" else
                                         ACCENT_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                                         else ACCENT_COLORS[theme])
                                self._pixel(x0 + dx, y0 + dy, _rgb_tuple(color))
            if screen.get("upstream_stale"):
                self._text("STALE", 0, 1, (136, 136, 136))
            for index, char in enumerate(text):
                for dy, row in enumerate(CLOCK_FONT[char]):
                    for dx, digit in enumerate(row):
                        if digit == "1":
                            for yy in range(scale):
                                for xx in range(scale):
                                    self._pixel(clock_x + index * 4 * scale + dx * scale + xx,
                                                clock_y + dy * scale + yy,
                                                (178, 255, 189) if complete else (255, 255, 255))
            if not complete:
                eaten = timer_apples_eaten(progress)
                for i in range(eaten, TIMER_APPLE_COUNT):
                    if theme == "caterpillar":
                        rows, symbols, colors = (
                            TIMER_APPLE_ROWS, TIMER_APPLE_PALETTE,
                            TIMER_APPLE_COLORS_2BIT if MATRIX_BIT_DEPTH == 2
                            else TIMER_APPLE_COLORS,
                        )
                        mark_x, mark_y = timer_apple_center(clock_x, i) - 4 * TIMER_APPLE_SCALE, 12
                    else:
                        rows = (("..Y..", ".YYY.", "YYYYY", ".YYY.", "..Y..")
                                if theme == "stars" else ("YYYYYYY", "YYYYYYY"))
                        symbols, colors = {".": 0, "Y": 1}, (0, 0xFFE36A)
                        mark_x, mark_y = timer_apple_center(clock_x, i) - 3, (
                            21 if theme == "stars" else 28)
                    marker_scale = TIMER_APPLE_SCALE if theme == "caterpillar" else 1
                    for dy, row in enumerate(rows):
                        for dx, letter in enumerate(row):
                            index = symbols[letter]
                            if index:
                                for yy in range(marker_scale):
                                    for xx in range(marker_scale):
                                        self._pixel(
                                            mark_x + dx * marker_scale + xx,
                                            mark_y + dy * marker_scale + yy,
                                            _rgb_tuple(colors[index]))
                head = caterpillar_position(clock_x, progress)
                bob = (int(max(0.0, float(phase)) * 3) % 2
                       if theme == "caterpillar" and screen.get("state") == "running" else 0)
                pose = 0
                x, y = actor_position(theme, clock_x, head, bob=bob)
            else:
                pose, xshift, yshift = finish_pose(theme, elapsed)
                x, y = actor_position(theme, clock_x, 0, complete=True,
                                      turns=pose, vertical_offset=yshift)
                x += xshift
            rows = (TIMER_CATERPILLAR_ROWS if theme == "caterpillar"
                    else rotate_sprite(SPRITE_ROWS[theme], pose))
            colors = (TIMER_CATERPILLAR_COLORS_2BIT if theme == "caterpillar" and MATRIX_BIT_DEPTH == 2
                      else TIMER_CATERPILLAR_COLORS if theme == "caterpillar"
                      else SPRITE_COLORS_2BIT[theme] if MATRIX_BIT_DEPTH == 2
                      else SPRITE_COLORS[theme])
            symbols = (TIMER_CATERPILLAR_PALETTE if theme == "caterpillar"
                       else SPRITE_SYMBOLS[theme])
            for dy, row in enumerate(rows):
                for dx, char in enumerate(row):
                    index = symbols[char]
                    if index:
                        for yy in range(TIMER_ACTOR_SCALE):
                            for xx in range(TIMER_ACTOR_SCALE):
                                self._pixel(
                                    x + dx * TIMER_ACTOR_SCALE + xx,
                                    y + dy * TIMER_ACTOR_SCALE + yy,
                                    _rgb_tuple(colors[index]))
            return
        if kind in ("dad_joke", "random_fact", "insult_of_hour", "quotes", "today"):
            if kind == "today":
                weather = screen.get("weather") or {}
                date_label = _today_compact_date_label(clock_date)
                date_x = _today_date_position(date_label, clock_time)
                width = _today_date_width(len(date_label))
                position = _today_date_sweep_position(phase, width)
                colors = [_today_date_blend_color(_today_date_column_state(position, width, x))
                          for x in range(width)]
                def date_pixel_color(x, y):
                    return _rgb_tuple(_today_date_pixel_color(
                        colors[x - date_x], x - date_x, y - TODAY_DATE_Y
                    ))
                for index, character in enumerate(date_label):
                    self._text(
                        character, date_x + index * TODAY_DATE_CHAR_ADVANCE, TODAY_DATE_Y,
                        date_pixel_color,
                        scale=TODAY_DATE_SCALE,
                    )
                icon_name = _weather_icon(weather)[0] or "unknown"
                rows = _weather_sprite_rows(icon_name)
                for y in range(TODAY_HEADER_ICON_SIZE):
                    source_row = rows[y * len(rows) // TODAY_HEADER_ICON_SIZE]
                    for x in range(TODAY_HEADER_ICON_SIZE):
                        pixel = source_row[x * len(rows[0]) // TODAY_HEADER_ICON_SIZE]
                        if pixel != ".":
                            self._pixel(
                                TODAY_HEADER_ICON_X + x,
                                TODAY_HEADER_ICON_Y + y,
                                _rgb_tuple(_weather_sprite_color(
                                    pixel, bool(weather.get("stale"))
                                )),
                            )
                temperature = _weather_text(weather) or "--C"
                self._text(clock_time,
                           max(0, DISPLAY_WIDTH - len(clock_time) * 6 * TODAY_TIME_SCALE + 10),
                           TODAY_TIME_Y, (255, 170, 0), scale=TODAY_TIME_SCALE)
                self._text(temperature,
                           max(0, DISPLAY_WIDTH - len(temperature) * 6 * TODAY_TIME_SCALE),
                           TODAY_TEMPERATURE_Y, (255, 255, 255), scale=TODAY_TIME_SCALE)
                if weather.get("stale") or screen.get("stale"):
                    self._text("STALE", 0, 1, (136, 136, 136))
                return
            heading = ("QUOTES VIA ZENQUOTES.IO" if kind == "quotes" else
                       "DAD JOKE" if kind == "dad_joke" else "DID YOU KNOW?" if kind == "random_fact" else "INSULT OF THE HOUR")
            if kind == "quotes" and screen.get("stale"):
                heading += " STALE"
            self._text(heading, 0, NOVELTY_HEADING_Y, (255, 170, 0))
            lines = _quote_page(screen, phase) if kind == "quotes" else _novelty_page(screen, phase)
            for index, line in enumerate(lines):
                self._text(line, 0, NOVELTY_FIRST_LINE_Y + index * 8, (255, 255, 255))
        elif kind == "steam_train_intro":
            self._steam_train(screen, phase)
        elif kind == "christmas_tracker_intro":
            self._christmas_tracker_intro(screen, phase)
        elif kind == "scouts_intro":
            self._text(str(screen.get("intro_text") or "Be prepared..."), 0, 12, (245, 204, 88))
        elif kind == "scouts_next_events":
            for x, heading, field in ((0, "BEAVERS", "beavers"), (132, "CUBS", "cubs")):
                self._text(heading, x, 3, (245, 204, 88))
                event = screen.get(field)
                if isinstance(event, dict):
                    when = scouts_event_when(event)
                    if when:
                        header_x = x + max(len(heading) * WEATHER_FONT_WIDTH + 4,
                                           119 - len(when) * WEATHER_FONT_WIDTH)
                        self._text(when, header_x, 3, (255, 255, 255))
                    first, second = scouts_event_title_lines(event.get("title"))
                    self._text(first, x, 13, (255, 255, 255))
                    if second:
                        self._text(second, x, 23, (255, 255, 255))
                else:
                    self._text("NO UPCOMING" if screen.get(field + "_status") != "unavailable" else "UNAVAILABLE",
                               x, 13, (255, 255, 255))
        elif kind == "bus_intro":
            self._bus_intro(screen, phase)
        elif kind == "weather_weekly":
            self._weekly_weather(screen)
        elif kind == "weather_today":
            self._today_weather(screen)
        elif kind == "weather_sun":
            self._sun_weather(screen, phase)
        elif kind == "electricity":
            for x, y, color in _electricity_icon_pixels():
                self._pixel(x, y + 1, _rgb_tuple(color))
            for text, color, x, y, scale in _electricity_layout(screen, now_epoch):
                if text:
                    self._text(text, x, y + 1, _rgb_tuple(color), scale=scale)
        elif kind == "lesson_sessions":
            for activity, x, label, date, color in _lesson_layout(screen):
                for px, py in _lesson_icon_pixels(activity):
                    self._pixel(x + px + 2, py + 10, _rgb_tuple(color))
                self._text(label, x + 18, 4, _rgb_tuple(color))
                self._text(date, x + 18, 17, (255, 255, 255))
        elif kind == "bin_collection":
            self._bin_collection(screen, phase, clock_date)
        elif kind in ("hp_printer", "hp_printer_flash"):
            self._hp_printer(screen, phase, kind == "hp_printer_flash")
        elif kind == "football_event":
            colors = ((0,0,0), overlay_color(screen, phase), (255,255,255), (85,85,85))
            dx, dy = celebration_position(screen, phase)
            def event_pixel(x, y, index):
                x, y = x + dx, y + dy
                if 0 <= x < 256 and 0 <= y < 32:
                    self._pixel(x, y, colors[index])
            draw_overlay(event_pixel, screen)
        elif kind == "football_score":
            from football_ball import ROWS as BALL_ROWS
            ball_palette = (FOOTBALL_BALL_PALETTE_2BIT if MATRIX_BIT_DEPTH == 2
                            else FOOTBALL_BALL_PALETTE)

            ball_x, info_visible = football_presentation_position(
                football_entry_phase(phase, screen.get("status")),
                screen.get("status") not in ("IN", "POST") and screen.get("ball_animation", False),
                screen.get("animation_speed"),
            )
            for row, pixels in enumerate(BALL_ROWS):
                for column, pixel in enumerate(pixels):
                    if pixel == "W":
                        color = ball_palette["W"]
                    elif pixel == "D":
                        color = ball_palette["D"]
                    else:
                        continue
                    self._pixel(ball_x + column, 8 + row, color)
            if info_visible:
                max_chars = max(0, (DISPLAY_WIDTH - FOOTBALL_TEXT_X) // 6)
                rows = football_screen_lines(screen, now_epoch)
                if screen.get("goal_flash_active") and screen.get("status") == "IN":
                    team = screen.get("home_team") if screen.get("goal_side") == "home" else screen.get("away_team")
                    rows = rows[:3] + ("GOAL {}".format(str(team or "SCORED").upper()),)
                if screen.get("status") in ("IN", "POST"):
                    tracked = str(screen.get("team_name") or screen.get("team_key") or "FOOTBALL").upper().replace("é", "É")
                    opponent = str(screen.get("opponent_long_name") or screen.get("opponent") or "OPPONENT").upper().replace("é", "É")
                    side = str(screen.get("team_homeaway") or screen.get("homeaway") or "home").lower()
                    home = str(screen.get("home_team") or (opponent if side in ("away", "a") else tracked)).upper().replace("é", "É")
                    away = str(screen.get("away_team") or (tracked if side in ("away", "a") else opponent)).upper().replace("é", "É")
                    width = FOOTBALL_LIVE_RIGHT_X - FOOTBALL_TEXT_X
                    position = _today_date_sweep_position(phase, width)
                    live_fixture = "{} V {}".format(home, away)
                    char_advance = min(6, max(4, width // max(1, len(live_fixture))))
                    live_fixture = _clip(live_fixture, width // char_advance)
                    row_y = 10

                    def color(px, py, position=position, width=width, row_y=row_y):
                        column = max(0, min(width - 1, int(px) - FOOTBALL_TEXT_X))
                        state = _today_date_column_state(position, width, column)
                        value = _today_date_pixel_color(
                            _today_date_blend_color(state), column, (int(py) - row_y) & 3
                        )
                        return _rgb_tuple(value)

                    self._text(live_fixture, FOOTBALL_TEXT_X, row_y, color,
                               x_scale=1, y_scale=2, character_advance=char_advance)
                    clock = ("FULL TIME" if screen.get("status") == "POST" else
                             _clip(str(screen.get("clock") or "LIVE").upper(), 12))
                    post_offset = 2 if screen.get("status") == "POST" else 0
                    self._text(clock, max(FOOTBALL_LIVE_RIGHT_X,
                               DISPLAY_WIDTH - len(clock) * 6) + post_offset,
                               5 + post_offset, (255, 170, 0))
                    home_score, away_score = screen.get("home_score"), screen.get("away_score")
                    score = "{}-{}".format(home_score, away_score) if (
                        home_score is not None and away_score is not None
                    ) else "--"
                    score_color = (
                        (255, 51, 0) if screen.get("status") == "IN" and screen.get("goal_flash_active") and int(phase * 4) % 2
                        else (255, 255, 255)
                    )
                    self._text(score, max(FOOTBALL_LIVE_RIGHT_X,
                               DISPLAY_WIDTH - len(score) * 12), 17, score_color, scale=2)
                else:
                    for index, line in enumerate(rows):
                        line_text = _clip(str(line), max_chars)
                        base_color = (255, 255, 255)
                        if screen.get("status") == "PRE" and index < 2:
                            y = 5 + index * 13
                        else:
                            y = index * 8
                        if ((screen.get("status") == "PRE" and index == 0)
                                or (screen.get("status") != "PRE" and index == 1)):
                            base_color = FOOTBALL_FIXTURE_TEXT_COLOR
                        color = base_color
                        if index in (0, 1):
                            span = football_team_name_span(screen, line_text)
                            if span:
                                start, name, team_color = span
                                if team_color:
                                    positions = {
                                        char_index: team_color
                                        for char_index, character in enumerate(name, start=start)
                                        if character != " "
                                    }

                                    def color(px, _py, positions=positions, base=base_color):
                                        char_index = int(px) // 6 - FOOTBALL_TEXT_X // 6
                                        rgb = positions.get(char_index)
                                        return rgb if rgb is not None else base

                        self._text(line_text, FOOTBALL_TEXT_X, y, color)
        elif kind == "christmas_tracker":
            self._christmas_tracker(screen, phase, clock_date)
        elif kind == "rail_combined":
            services = screen.get("services") or []
            rail_right_edge = _header_content_right(screen)
            calling_seconds = screen.get("calling_seconds", RAIL_CALLING_SECONDS)
            summary_seconds = screen.get("summary_seconds", RAIL_SUMMARY_SECONDS)
            state = rail_phase(phase, summary_seconds, calling_seconds)
            rows = rail_rows(services, phase, calling_seconds, summary_seconds)
            calling_service = None
            for row_index, (row_kind, service) in enumerate(rows[:2] if state == "calling" else rows):
                y = RAIL_ROW_Y[row_index]
                if row_kind == "header":
                    self._text("DEPARTURES", 0, y, (255, 170, 0))
                elif row_kind == "service" and service is not None:
                    if state == "calling":
                        ordinal = 1 if row_index == 0 else row_index
                    else:
                        first_service_row = 0 if services and len(services) >= 4 else 1
                        ordinal = row_index - first_service_row + 1
                    color = (255, 20, 0) if service.get("cancelled") else (255, 255, 255)
                    self._rail_service(service, color, 0, y, rail_right_edge, ordinal)
                elif row_kind == "calling" and service is not None:
                    calling_service = service
            if state == "calling":
                upcoming = services[1:]
                start, progress, reset_progress = departure_scroll_state(
                    rail_marquee_elapsed(phase, summary_seconds, calling_seconds),
                    len(upcoming),
                    screen.get("upcoming_train_pause_seconds", 2),
                    visible_rows=2,
                )
                row_step = RAIL_ROW_Y[3] - RAIL_ROW_Y[2]
                if reset_progress is None:
                    visible = ()
                elif reset_progress > 0:
                    visible = ((i, RAIL_ROW_Y[2] + 2 * row_step - int(reset_progress * 2 * row_step) + i * row_step)
                               for i in range(min(2, len(upcoming)))
                               if RAIL_ROW_Y[2] + 2 * row_step - int(reset_progress * 2 * row_step) + i * row_step <= RAIL_ROW_Y[-1])
                else:
                    visible = ((i, RAIL_ROW_Y[2] + (i - start) * row_step - int(progress * row_step))
                               for i in range(start, min(len(upcoming), start + 3)))
                for service_index, y in visible:
                    service = upcoming[service_index]
                    color = (255, 20, 0) if service.get("cancelled") else (255, 255, 255)
                    self._rail_service(service, color, 0, y, rail_right_edge, service_index + 2)
                if calling_service is not None:
                    y = RAIL_ROW_Y[1]
                    self._clear_rect(0, y, DISPLAY_WIDTH, RAIL_ROW_Y[2])
                    text = calling_text(calling_service)
                    scroll_speed, scroll_gap = _station_scroll_settings(screen)
                    calling_x = calling_marquee_x(
                        text,
                        rail_marquee_elapsed(phase, summary_seconds, calling_seconds),
                        display_width=DISPLAY_WIDTH,
                        font_width=WEATHER_FONT_WIDTH,
                        speed=scroll_speed,
                        gap=scroll_gap,
                        stop_at_end=True,
                    )
                    self._text(CALLING_LABEL, 0, y, (255, 170, 0))
                    if calling_x is not None:
                        for segment_x, segment in _calling_segments(text, calling_x, scroll_gap):
                            self._text(segment, segment_x, y, (255, 170, 0))
        elif kind == "theme_park_queues":
            rides = screen.get("rides") or []
            if not rides:
                self._text("Queue data unavailable", 0, 8, (255, 255, 255))
            else:
                start, progress = queue_scroll_state(phase, len(rides))
                row_count = QUEUE_VISIBLE_ROWS + (1 if progress > 0 else 0)
                y_offset = int(progress * QUEUE_ROW_HEIGHT)
                for slot in range(row_count):
                    ride_index = start + slot
                    if ride_index >= len(rides):
                        break
                    ride = rides[ride_index]
                    name, state = _queue_parts(ride)
                    state_x = _right_aligned_x(state, DISPLAY_WIDTH)
                    y = 8 + slot * QUEUE_ROW_HEIGHT - y_offset
                    color = (255, 255, 255) if ride.get("open") else (255, 20, 0)
                    self._text(_left_text(name, max(0, state_x - HEADER_GAP)), 0, y, color)
                    self._text(state, state_x, y, color)
            self._clear_rows(0, 8)
            self._text(_clip(screen.get("title") or "THORPE PARK", 30), 0, 0, (255, 100, 0))
        elif kind == "bus_departures_combined" and screen.get("bus_layout") == "new_malden_j_l":
            columns = new_malden_bus_columns(screen, now_epoch)
            for x, title, status, stale, rows in columns:
                for index, y in new_malden_upcoming_positions(len(rows), phase, screen.get("upcoming_bus_pause_seconds", 2)):
                    for offset, value, color in _new_malden_row_fields(rows[index]):
                        self._text(value, x + offset, y, _rgb_tuple(color))
            if any(y < 16 for column in columns for _, y in new_malden_upcoming_positions(
                    len(column[4]), phase, screen.get("upcoming_bus_pause_seconds", 2))):
                self._clear_rows(0, 16)
            for x, title, status, stale, rows in columns:
                self._text(title, x + 1, 0, (255, 51, 0) if stale else (255, 170, 0))
                if stale:
                    self._text("!", x + 78, 0, (255, 51, 0))
                if x == 128:
                    self._text(clock_time[:5], x + 96, 0, (255, 170, 0))
                if not rows:
                    self._text("OFF" if status == "disabled" else "Unavailable" if status == "unavailable" else "No live buses",
                               x + 1, 8, (255, 51, 0) if stale else (255, 255, 255))
                else:
                    for offset, value, color in _new_malden_row_fields(rows[0]):
                        self._text(value, x + offset, 8, _rgb_tuple(color))
        elif kind == "bus_departures_combined":
            for x, title, status, stale, rows in split_sl7_rows(screen, now_epoch):
                self._text(title, x + 1, 0, (255, 51, 0) if stale else (255, 170, 0))
                if stale and rows:
                    self._text("!", x + 119, 0, (255, 51, 0))
                if not rows:
                    empty = ("OFF" if status == "disabled" else
                             "Unavailable" if status == "unavailable" else
                             "STALE" if stale else "No services")
                    self._text(empty, x + 2, 8, (255, 51, 0) if stale else (255, 255, 255))
                for index, (due, time_text, cancelled, _delayed) in enumerate(rows):
                    y = 8 + index * 8
                    time_color = (255, 51, 0) if cancelled else (255, 255, 255)
                    prefix, value = split_sl7_due_parts(due)
                    due_color = (255, 51, 0) if cancelled or prefix == "CXL" else (255, 170, 0)
                    self._text(time_text[:5], x + SL7_TIME_COLUMN_X, y, time_color)
                    self._text(prefix, x + SL7_DUE_COLUMN_X, y, due_color)
                    if value:
                        value_x = x + SL7_DUE_COLUMN_X + len("Due in ") * WEATHER_FONT_WIDTH
                        self._text(value, value_x, y, (255, 255, 255))
        elif kind == "bus_departures":
            title = _clip(screen.get("title") or "SL7", 26)
            self._text(title, 0, 0, (255, 170, 0))
            departures = screen.get("departures") or []
            if screen.get("status") == "unavailable":
                self._text("SL7 unavailable", 0, 16, (255, 20, 0))
            elif not departures:
                self._text("No SL7 services", 0, 16, (255, 255, 255))
            else:
                for index, item in enumerate(departures[:3]):
                    y = (8, 16, 24)[index]
                    color = (255, 20, 0) if item.get("cancelled") else (255, 255, 255)
                    destination = _fit_text_pixels(item.get("destination") or "--", 170)
                    self._text(destination, 0, y, color)
                    self._text(item.get("local_time") or _bus_time(item.get("estimated") or item.get("planned")), 178, y, color)
                    status = "CANCEL" if item.get("cancelled") else str(item.get("due_text") or "")
                    if status:
                        self._text(status[:6], max(218, _right_aligned_x(status[:6], DISPLAY_WIDTH)), y, color)
        elif kind == "calendar_agenda":
            events, visible, start, progress = _agenda_state(screen, phase)
            if not events:
                self._text("No upcoming events", 0, AGENDA_FIRST_Y, (255, 255, 255))
            else:
                row_count = min(len(events) - start, visible * 2 if progress > 0 else visible)
                y_offset = int(progress * visible * AGENDA_ROW_HEIGHT)
                for slot in range(max(0, row_count)):
                    event_index = start + slot
                    if event_index >= len(events):
                        break
                    when, title = calendar_row_parts(events[event_index])
                    y = AGENDA_FIRST_Y + slot * AGENDA_ROW_HEIGHT - y_offset
                    due = todoist_due_label(events[event_index], clock_date) if screen.get("source") in ("todoist", "cubs_ics") else ""
                    if due:
                        due_x = _right_aligned_x(due, DISPLAY_WIDTH)
                        title_width = max(0, due_x - HEADER_GAP - AGENDA_TITLE_X)
                        self._text(_fit_text_pixels(title, title_width), AGENDA_TITLE_X, y, (255, 255, 255))
                    else:
                        self._text(title, agenda_title_marquee_x(title, phase), y, (255, 255, 255))
                    self._clear_rect(0, y, AGENDA_TITLE_X, y + AGENDA_ROW_HEIGHT)
                    self._text(when, 0, y, (255, 255, 255))
                    if due:
                        progress = row_slide_phase(phase, slot)
                        due_offset = int((1.0 - progress) * DISPLAY_WIDTH)
                        due_color = (255, 51, 0) if due == "OVERDUE" else (255, 255, 255)
                        self._text(due, due_x + due_offset, y, due_color)
            self._clear_rows(0, 8)
            self._text(_clip(screen.get("title") or "UPCOMING", 30), 0, 0, (255, 100, 0))
        elif kind == "flash":
            self._clear_rows(0, 32)
            if screen.get("title") == "ASSISTANT":
                self._text("ASSISTANT", 0, 1, (255, 170, 0))
                _, lines = assistant_message_page(screen.get("label"), phase)
                for index, line in enumerate(lines):
                    self._text(line, 0, ASSISTANT_MESSAGE_TEXT_Y + index * 8, (255, 255, 255))
            else:
                x = reminder_scroll_x(screen, phase)
                self._text(str(screen.get("label") or ""),
                           x + REMINDER_TEXT_X, 5, (255, 255, 255), scale=REMINDER_TEXT_SCALE)
                for px in range(REMINDER_CLOCK_SIZE):
                    for py in range(REMINDER_CLOCK_SIZE):
                        if reminder_clock_pixel(px, py):
                            self._pixel(x + px, 1 + py, (255, 170, 0))
        else:
            self._text(_clip(screen.get("title") or "Display unavailable", 30), 0, 0, (255, 255, 255))

    def _header_weather(self, weather, offset=0):
        # The header keeps a steady clock; forecast screens carry weather.
        return

    def show(self, screen, clock_time="--:--", clock_date="", phase=2, now_epoch=None):
        empty_state = screen.get("empty_state")
        kind = screen.get("kind")
        if empty_state:
            if self.pixels is not None:
                self.pixels.fill((0, 0, 0))
                text = _clip(empty_state, 30)
                x = max(0, (DISPLAY_WIDTH - len(text) * WEATHER_FONT_WIDTH) // 2)
                self._text(text, x, 13, (255, 255, 255))
                self.pixels.show()
            print("\n{}".format(empty_state))
            return
        due_text, due_x = _calendar_due_layout(screen, clock_date, clock_time)
        if self.pixels is not None:
            self.pixels.fill((0, 0, 0))
            self._draw_screen(screen, phase, clock_date, clock_time, now_epoch)
            if kind not in WEATHER_FULLSCREEN_KINDS and kind not in ("steam_train_intro", "christmas_tracker_intro", "bus_intro", "bus_departures_combined", "flash", "today", "insult_of_hour", "quotes", "christmas_tracker", "football_score", "football_event", "alexa_timer"):
                if due_text:
                    self._text(due_text, due_x, 0, (255, 255, 255))
                if screen.get("stale"):
                    self._text("STALE", STALE_X, 0, (255, 20, 0))
                self._clear_rect(HEADER_SLOT_X, 0, DISPLAY_WIDTH, 8)
                item, offset = _header_item_state(phase, screen.get("weather"))
                if item == "weather":
                    self._header_weather(screen.get("weather"), offset)
                else:
                    self._text(clock_time, CLOCK_X + offset, 0, (255, 100, 0))
            self.pixels.show()

        print("\n[{}] {}".format(clock_time, screen.get("title") or screen.get("kind") or "screen"))
        if due_text:
            print(due_text)
        if kind == "steam_train_intro":
            print("STEAM TRAIN {}".format(screen.get("words") or ""))
        elif kind == "christmas_tracker_intro":
            print("CHRISTMAS INTRO HO HO HO...")
        elif kind == "scouts_intro":
            print("SCOUTS INTRO " + str(screen.get("intro_text") or ""))
        elif kind == "scouts_next_events":
            for group in ("beavers", "cubs"):
                print(group.upper() + ": " +
                      str((screen.get(group) or {}).get("title") or screen.get(group + "_status")))
        elif kind == "bus_intro":
            print("BUS {}".format(screen.get("words") or ""))
        elif kind == "electricity":
            print(" ".join(text for text, _, _, _, _ in _electricity_layout(screen, now_epoch)))
        elif kind in ("hp_printer", "hp_printer_flash"):
            print("TOTAL {} MONTH {} / {} ROLLOVER {} RENEW {}".format(
                screen.get("total_remaining", "unknown"), screen.get("monthly_remaining", "unknown"),
                screen.get("monthly_allowance", "unknown"), screen.get("rollover_remaining", "unknown"),
                screen.get("renewal_date", "unknown")))
        elif kind == "lesson_sessions":
            for _, _, label, date, _ in _lesson_layout(screen):
                print(label + " " + date)
        elif kind == "bin_collection":
            for item in screen.get("collections") or []:
                print(str(item.get("label") or ""))
            print(_bin_collection_due_label(screen.get("collection_date"), clock_date))
        elif kind == "football_score":
            from football_screens import football_screen_lines

            for line in football_screen_lines(screen, now_epoch):
                print(line)
        elif kind == "weather_weekly":
            days = screen.get("days") or []
            if not days:
                print("Weather unavailable")
            for day in days[:7]:
                print("{} {} {}".format(
                    str(day.get("weekday") or "---")[:3].upper(),
                    day.get("icon") or "unknown",
                    _weekly_temperature_text(day.get("temperature_max_c")),
                ))
        elif kind == "weather_today":
            for block in screen.get("blocks") or []:
                print("{} {} {}".format(
                    block.get("label") or "--",
                    block.get("icon") or "unknown",
                    _weekly_temperature_text(block.get("temperature_c")),
                ))
        elif kind == "weather_sun":
            print("SUNRISE {} SUNSET {}".format(
                screen.get("sunrise_time") or "--:--",
                screen.get("sunset_time") or "--:--",
            ))
        elif kind == "rail_combined":
            services = screen.get("services") or []
            if services:
                print(format_row(services[0]).rstrip())
                print(calling_text(services[0]))
                start, _, reset_progress = departure_scroll_state(
                    phase, len(services[1:]), screen.get("upcoming_train_pause_seconds")
                )
                if reset_progress is not None:
                    if reset_progress > 0:
                        start = 0
                    for index, service in enumerate(services[1 + start:3 + start], start=start + 2):
                        print("{} {}".format(ordinal_label(index), format_row(service).rstrip()))
        elif kind == "theme_park_queues":
            rides = screen.get("rides") or []
            start, _ = queue_scroll_state(phase, len(rides))
            for ride in rides[start:start + QUEUE_VISIBLE_ROWS]:
                print(_queue_row(ride).rstrip())
        elif kind == "calendar_agenda":
            events, visible, start, _ = _agenda_state(screen, phase)
            if not events:
                print("No upcoming events")
            for event in events[start:start + visible]:
                print(calendar_row_text(event).rstrip())
        elif kind == "flash":
            print(str(screen.get("label") or ""))
        weather = screen.get("weather")
        if kind not in WEATHER_FULLSCREEN_KINDS and isinstance(weather, dict):
            print("WEATHER {} {}".format(weather.get("icon") or "unknown", _weather_text(weather) or "--C"))
        if kind not in WEATHER_FULLSCREEN_KINDS and screen.get("stale"):
            print("STALE")

    def show_loading(self, title="UPCOMING", message="Loading...", clock_time="--:--"):
        if self.pixels is None:
            print("\n{} {} {}".format(title, message, clock_time))
            return
        self.pixels.fill((0, 0, 0))
        title = _clip(title, 30)
        message = _clip(message, 30)
        message_x = max(0, (DISPLAY_WIDTH - len(message) * WEATHER_FONT_WIDTH) // 2)
        self._text(title, 0, 0, (255, 170, 0))
        self._text(message, message_x, 18, (255, 255, 255))
        self._text(clock_time, CLOCK_X, 0, (255, 100, 0))
        self.pixels.show()

    def show_diagnostic(self, color, counter=None, color_index=None):
        """Keep fixture mode observable when the hardware path is unavailable."""
        if self.pixels is not None:
            self.pixels.fill(_rgb_tuple(int(color)))
            self.pixels.show()
        if counter is None:
            print("DIAGNOSTIC 0x{:06X}".format(int(color)))
        else:
            print(
                "DIAG FRAME count={} colour_index={} rgb={:06X}".format(
                    int(counter), int(color_index or 0), int(color)
                )
            )


def create(settings):
    if settings.DISPLAY_BACKEND == "matrix":
        return MatrixDisplay(
            getattr(settings, "MATRIX_BRIGHTNESS_PERCENT", 100),
            getattr(settings, "STEAM_TRAIN_TEST", False),
        )
    return FixtureDisplay()
