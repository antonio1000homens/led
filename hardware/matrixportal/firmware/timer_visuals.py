"""Small, deterministic 256x32 Alexa timer themes.

Only the completed state draws scenery. All functions are CircuitPython-safe:
no network, randomness, image files or full-frame animation buffers.
"""
from math import sin, pi

SCENE_WIDTH = 194
FINISH_MOTION_SECONDS = 1.5
# Double-size actors fill 22–30 of the 32 LED rows. Only the compact actors
# rotate; the caterpillar remains horizontal. Rasterize once per scene.
TIMER_ACTOR_SCALE = 2
TIMER_APPLE_SCALE = 2
TIMER_THEMES = ("caterpillar", "race", "rocket", "stars")
SEMANTIC_TIMER_THEMES = (
    "bedtime", "leaving", "timeout", "school", "hygiene", "meal",
    "study", "screen_time", "cooking",
)
WIRE_TIMER_THEMES = SEMANTIC_TIMER_THEMES + ("generic",)
# Labels can pin a timer to a named theme. Add exact normalized Alexa labels
# here when a household label should select a specific animation.
TIMER_LABEL_THEME_MAP = {
    "caterpillar": "caterpillar",
    "race": "race",
    "rocket": "rocket",
    "stars": "stars",
}
# A compact 3x7 font, scaled to fill 21 pixels vertically for MM:SS.
CLOCK_FONT = {
    "0": ("111", "101", "101", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "010", "010", "111"),
    "2": ("111", "001", "001", "111", "100", "100", "111"),
    "3": ("111", "001", "001", "111", "001", "001", "111"),
    "4": ("101", "101", "101", "111", "001", "001", "001"),
    "5": ("111", "100", "100", "111", "001", "001", "111"),
    "6": ("111", "100", "100", "111", "101", "101", "111"),
    "7": ("111", "001", "001", "010", "010", "010", "010"),
    "8": ("111", "101", "101", "111", "101", "101", "111"),
    "9": ("111", "101", "101", "111", "001", "001", "111"),
    ":": ("000", "010", "010", "000", "010", "010", "000"),
}


def theme_for_timer(timer_id, label=None):
    """Choose a label theme, defaulting unnamed timers to the racing car."""
    normalized_label = str(label or "").strip().lower()
    mapped_theme = TIMER_LABEL_THEME_MAP.get(normalized_label)
    if mapped_theme in TIMER_THEMES:
        return mapped_theme
    if not normalized_label:
        return "race"
    checksum = sum((index + 1) * ord(character)
                   for index, character in enumerate(normalized_label))
    return TIMER_THEMES[checksum % len(TIMER_THEMES)]


def resolve_timer_theme(timer_id, label=None, explicit_theme=None):
    """Resolve a validated wire theme while preserving legacy selection.

    Semantic values pin an artwork regardless of ID or label. ``generic``
    deliberately uses the deployed four-theme selector. Older publishers
    without metadata, and existing fixtures using exact legacy labels, keep
    the original deterministic behavior.
    """
    if explicit_theme in TIMER_THEMES:
        return explicit_theme
    if explicit_theme in SEMANTIC_TIMER_THEMES:
        return explicit_theme
    return theme_for_timer(timer_id, label)


def timer_caption_text(label, max_chars=23):
    """Return a bounded, uppercase ASCII caption safe for the tiny matrix font."""
    value = str(label or "").strip()
    if not value:
        value = "Timer"
    result = ""
    for character in value:
        code = ord(character)
        if 97 <= code <= 122:
            result += chr(code - 32)
        elif (65 <= code <= 90 or 48 <= code <= 57
              or character in " -_:/."):
            result += character
        elif character.isspace():
            result += " "
        else:
            result += "?"
        if len(result) >= max_chars:
            break
    return result[:max_chars].rstrip()


def clock_layout(text):
    """Clock always touches the far right, leaving ~194 px for the scene."""
    scale = 3 if len(text) <= 5 else 2
    width = len(text) * 4 * scale
    return max(0, 256 - width - 1), (5 if scale == 3 else 9), scale, width


def finish_pose(theme, seconds):
    """Return rotation quarter-turns, x offset, y offset (negative rises)."""
    t = min(1.0, max(0.0, float(seconds or 0) / FINISH_MOTION_SECONDS))
    if theme in SEMANTIC_TIMER_THEMES:
        # These actors reach the fixed bed/door/tablet; remain upright.
        lift = max(0, int(round(3 * sin(pi * t)))) if t < 1 else 0
        return 0, 0, -lift
    if theme == "caterpillar":
        if t < 0.5:
            lift = 4 * sin(pi * 2 * t)
        else:
            lift = 3 * sin(pi * 2 * (t - 0.5))
        return 0, 0, -int(round(lift))
    if theme == "race":
        if t >= 1:
            return 0, 0, 0
        return min(3, int(t * 4)), 0, -int(round(7 * sin(pi * t)))
    if theme == "rocket":
        # A single 90-degree turn, followed by a gentle vertical touchdown.
        turn = 0 if t < 0.25 else 3
        return turn, 0, int(round(7 * max(0.0, (t - 0.3) / 0.7)))
    if theme == "stars":
        return (min(3, int(t * 4)) if t < 1 else 0), 0, 0
    raise ValueError("unsupported timer theme")


def rotate_sprite(rows, turns):
    """Rotate compact ASCII sprite frames without allocating full screen buffers."""
    rows = tuple(rows)
    width = max(len(row) for row in rows)
    rows = tuple(row + "." * (width - len(row)) for row in rows)
    for _ in range(turns % 4):
        height = len(rows)
        width = len(rows[0])
        rotated = []
        for x in range(width):
            line = ""
            for y in range(height):
                line += rows[height - 1 - y][x]
            rotated.append(line)
        rows = tuple(rotated)
    return rows


# Slightly more compact source art: after 2x scaling even the 90° frames
# fit wholly inside 32 rows without reducing their size during a flip/landing.
CAR_ROWS = (
    "...............",
    ".....RRRRRR....",
    "...RRRRRRRR....",
    "..RRRBBRRRRR...",
    ".RRRRBBRRRRRR..",
    "RRRRRRRRRRRRRR.",
    "RRRRRRRRRRRRRRY",
    "RRRRRRRRRRRRRR.",
    "..DDDD...DDDD..",
    "..DDDD...DDDD..",
    "...DD.....DD...",
)
ROCKET_ROWS = (
    "...............",
    "...........RR..",
    "..........RRRR.",
    "...WWWWWWWRRRRR",
    ".WWWWWWWWWRRRRR",
    "WWWWWBBWWWRRRRR",
    "WWWWWBBWWWRRRRR",
    ".WWWWWWWWWRRRRR",
    "...WWWWWWWRRRRR",
    "..........RRRR.",
    "...........RR..",
)
STAR_ROWS = (
    "......Y......",
    "......Y......",
    "......Y......",
    "......Y......",
    "....YYYYY....",
    ".....YYY.....",
    "YYYYYYYYYYYYY",
    ".....YYY.....",
    "....YYYYY....",
    "......Y......",
    "......Y......",
    "......Y......",
    "......Y......",
)
SPRITE_ROWS = {"race": CAR_ROWS, "rocket": ROCKET_ROWS, "stars": STAR_ROWS}
SPRITE_COLORS = {
    "race": (0, 0xF14E4B, 0x65C5FF, 0x222838, 0xFFE36A),
    "rocket": (0, 0xE9F2FF, 0x59C4F4, 0xF46872),
    "stars": (0, 0xFFE36A),
}
SPRITE_COLORS_2BIT = {
    "race": (0, 0xFF5555, 0x55AAFF, 0x000055, 0xFFAA00),
    "rocket": (0, 0xFFFFFF, 0x00AAFF, 0xFF5555),
    "stars": (0, 0xFFAA00),
}
SPRITE_SYMBOLS = {
    "race": {".": 0, "R": 1, "B": 2, "D": 3, "Y": 4},
    "rocket": {".": 0, "W": 1, "B": 2, "R": 3},
    "stars": {".": 0, "Y": 1},
}

# The caterpillar is 28x14 source pixels (56x28 on the board); other
# actors are 15x11 or 13x13. Keep this table explicit for CircuitPython.
ACTOR_SOURCE_SIZES = {
    "caterpillar": (28, 14),
    "race": (15, 11),
    "rocket": (15, 11),
    "stars": (13, 13),
}


def actor_size(theme, turns=0):
    width, height = ACTOR_SOURCE_SIZES[theme]
    if turns % 2:
        width, height = height, width
    return width * TIMER_ACTOR_SCALE, height * TIMER_ACTOR_SCALE


def actor_position(theme, clock_left, head_x, complete=False,
                   turns=0, vertical_offset=0, bob=0):
    """Screen coordinates for each enlarged frame; never overlap the clock.

    The head follows the same progress path as before. Completion poses
    reserve an eight-pixel clock gap. Vertical motion is bounded so even
    rotating sprites remain fully visible on the 32-row matrix.
    """
    width, height = actor_size(theme, turns)
    if complete:
        x = int(clock_left) - width - 8
    elif theme == "caterpillar":
        x = int(head_x) - (width - 14)
    else:
        x = int(head_x) - width // 2
    # Bottom-align the character, with enough headroom for small jumps.
    bottom = 32 - height
    y = bottom + int(vertical_offset) - (int(bob) if not complete else 0)
    return min(x, int(clock_left) - width - 2), max(0, min(bottom, y))


# Palettes are deliberately small (8 colours maximum); background is created
# only when complete, and is never re-rasterized for subsequent animation ticks.
BACKGROUND_COLORS = {
    "caterpillar": (0x142B47, 0x235137, 0x327344, 0x76C65B,
                    0xFFCA63, 0xF184B9, 0x78A2C4, 0x416A49),
    "race": (0x222B46, 0x3E506C, 0x3A4355, 0x657487,
             0xE1CC81, 0xEE9A9A, 0x8BD3A2, 0x94A9C0),
    "rocket": (0x0D1636, 0x233451, 0x426EB0, 0x4CB8CE,
               0x68C793, 0x91BDE7, 0x566F8F, 0xA8D0E2),
    "stars": (0x21173F, 0x32204F, 0x50346A, 0xA66EC1,
              0xFAD56F, 0x72D4FF, 0xD9A1D9, 0x6C599A),
}

# Muted, intentional palettes tuned to the 4 x 4 x 4 output cube of the
# 2-bit-per-channel panel. BACKGROUND_COLORS remains the legacy set.
BACKGROUND_COLORS_2BIT = {
    "caterpillar": (0x000055, 0x005500, 0x00AA00, 0x55FF55,
                    0xFFAA00, 0xFF55AA, 0x55AAFF, 0x005500),
    "race": (0x000055, 0x555555, 0x555555, 0xAAAAAA,
             0xFFAA00, 0xFF5555, 0x55FFAA, 0x55AAFF),
    "rocket": (0x000055, 0x000055, 0x0055AA, 0x00AAFF,
               0x55AA55, 0x55AAFF, 0x555555, 0xAAFFFF),
    "stars": (0x550055, 0x550055, 0x5500AA, 0xAA55FF,
              0xFFAA00, 0x55AAFF, 0xFFAAFF, 0x5555AA),
}


def background_index(theme, x, y):
    """Index into the theme's 8-colour background palette."""
    if theme == "caterpillar":
        if y >= 28:
            return 2
        if y >= 21 + ((x // 29) % 4):
            if x % 27 == 5 and y <= 26:
                return 4 if (x // 27) % 2 else 5
            return 1 if y < 26 else 7
        if y >= 20 and x % 27 == 5:
            return 3
        return 0
    if theme == "race":
        if y >= 20:
            return 4 if y in (27, 28) and x % 20 < 9 else (3 if y < 25 else 2)
        if y >= 14:
            return 7
        if 4 <= y <= 12 and x % 6 in (1, 2):
            return (4, 5, 6)[(x // 6 + y // 3) % 3]
        return 1 if y >= 3 else 0
    if theme == "rocket":
        if x >= 160 and (x - 174) ** 2 + (y - 16) ** 2 < 133:
            return 4 if (x + y) % 6 < 2 else (3 if y < 18 else 2)
        if y >= 29 and x > 139:
            return 6
        return 5 if (x * 19 + y * 13) % 137 == 0 else 0
    if theme == "stars":
        if y >= 24:
            return 2 if x % 15 < 7 else 1
        if (x * 11 + y * 17) % 89 == 0:
            return 4 if x % 2 else 5
        return 0 if y < 17 else 1
    raise ValueError("unsupported timer theme")


ACCENT_ROWS = {
    "caterpillar": ("....SSSS....", ".SSSSSSSSSS.", "SSSSSSSSSSSS", "..SSSSSSSS.."),
    "race": ("RRRRWWWW", "RRRRWWWW", "WWWWRRRR", "WWWWRRRR"),
    "rocket": ("..S..", "..S..", "SSSSS", "..S..", "..S.."),
    "stars": ("..S..", "..S..", "SSSSS", "..S..", "..S.."),
}
ACCENT_COLORS = {
    "caterpillar": 0x8EB6D4,
    "race": 0xF6F5FF,
    "rocket": 0xD1ECFF,
    "stars": 0xF9C86E,
}
ACCENT_COLORS_2BIT = {
    "caterpillar": 0x55AAFF,
    "race": 0xFFFFFF,
    "rocket": 0xAAFFFF,
    "stars": 0xFFAA00,
}


def accent_positions(theme, seconds):
    """Slow background motion only during completed timer state."""
    tick = int(max(0, seconds) * 4)
    if theme == "caterpillar":
        return ((10 + tick // 2, 5), (100 + tick // 3, 10))
    if theme == "race":
        return ((28, 3 + tick % 3), (117, 4 + (tick + 1) % 3))
    if theme == "rocket":
        return ((25 + tick % 7, 7), (87, 16 + tick % 3))
    return ((27 + tick % 5, 6), (124 - tick % 5, 17))


# Oven icon and heat waves use compact indexed sprites, not full-frame buffers.
# 26x14 source pixels (52x28 on the panel); the open window at source
# columns 3..22, rows 6..11 is reserved for three moving heat sprites.
OVEN_ROWS = (
    ".WWWWWWWWWWWWWWWWWWWWWWWW.",
    "WGGGGWWGGGGWWGGGGWWGGGDRGG",
    "WGGGGDDGGGGDDGGGGDDGGGDYGG",
    "WDDDDDDDDDDDDDDDDDDDDDDDDG",
    "W....WWWWWWWWWWWWWWWW....G",
    "W.GGGGGGGGGGGGGGGGGGGGGG.G",
    "W.G....................D.G",
    "W.G....................D.G",
    "W.G....................D.G",
    "W.G....................D.G",
    "W.G....................D.G",
    "W.G....................D.G",
    "W.GGGRYYRRYYRRYYRRYYRGGG.G",
    ".GWWWGGGGGGGGGGGGGGGGWWWG.",
)
OVEN_HEAT_ROWS = (".Y.", "Y..", ".Y.", "..R")
OVEN_SYMBOLS = {".": 0, "W": 1, "Y": 2, "R": 3, "G": 4, "D": 5}
OVEN_COLORS = (0, 0xFFFFFF, 0xFFFF00, 0xFF0000, 0xAAAAAA, 0x555555)
OVEN_COLORS_2BIT = (0, 0xFFFFFF, 0xFFAA00, 0xFF5555, 0xAAAAAA, 0x555555)


def oven_heat_positions(phase):
    """Staggered one-pixel heat motion, entirely inside the oven glass."""
    tick = int(max(0, phase) * 6) % 8
    positions = []
    for index in range(3):
        step = (tick + index * 3) % 8
        lift = min(step, 8 - step)
        positions.append((17 + index * 10, 20 - lift))
    return tuple(positions)

# A bold 5x7 OVEN wordmark, shared by the hardware and software renderers.
# Three LED pixels per source pixel matches the usual countdown height.
OVEN_LABEL_SCALE = 3
OVEN_LABEL_ROWS = (
    ".YYY..Y...Y..YYYY.Y...Y",
    "Y...Y.Y...Y.Y.....YY..Y",
    "Y...Y.Y...Y.Y.....Y.Y.Y",
    "Y...Y.Y...Y.YYYY..Y..YY",
    "Y...Y.Y...Y.Y.....Y...Y",
    "Y...Y..Y.Y..Y.....Y...Y",
    ".YYY....Y....YYYY.Y...Y",
)


OVEN_PREHEAT_LABEL_CHAR_WIDTH = 4
OVEN_PREHEAT_LABEL_HEIGHT = 5
OVEN_PREHEAT_LEFT_EDGE = 5 + len(OVEN_ROWS[0]) * 2 + 3
OVEN_PREHEAT_CLOCK_GAP = 8


def oven_preheat_label_text(current, target, stale=False):
    """Format the temperature pair, marking values whose source is stale."""
    return ("~" if stale else "") + "{:.0f}/{:.0f}C".format(current, target)


def oven_preheat_label_scale(text, clock_left):
    """Use the largest legible 3x5 scale that fits before the countdown."""
    available = int(clock_left) - OVEN_PREHEAT_LEFT_EDGE - OVEN_PREHEAT_CLOCK_GAP
    for scale in (4, 3, 2, 1):
        if len(text) * OVEN_PREHEAT_LABEL_CHAR_WIDTH * scale <= available:
            return scale
    raise ValueError("oven preheat label does not fit beside the countdown")


def oven_preheat_label_position(text, clock_left, scale=1):
    """Centre a scaled temperature pair between the oven and clock."""
    width = len(text) * OVEN_PREHEAT_LABEL_CHAR_WIDTH * int(scale)
    right_edge = int(clock_left)
    right_limit = right_edge - width - OVEN_PREHEAT_CLOCK_GAP
    if right_limit < OVEN_PREHEAT_LEFT_EDGE:
        raise ValueError("oven preheat label does not fit beside the countdown")
    oven_right = 5 + len(OVEN_ROWS[0]) * 2
    centred = (oven_right + right_edge - width) // 2
    return max(OVEN_PREHEAT_LEFT_EDGE, min(right_limit, centred))


def oven_preheat_label_y(scale):
    """Vertically centre the temperature text in the 32-pixel display row."""
    return (32 - OVEN_PREHEAT_LABEL_HEIGHT * int(scale)) // 2


def oven_label_position(clock_left):
    """Centre the wordmark between the 52px oven and the countdown."""
    oven_right = 5 + len(OVEN_ROWS[0]) * 2
    width = len(OVEN_LABEL_ROWS[0]) * OVEN_LABEL_SCALE
    height = len(OVEN_LABEL_ROWS) * OVEN_LABEL_SCALE
    return (oven_right + (int(clock_left) - oven_right - width) // 2,
            (32 - height) // 2)


# Distinct standalone minute-minder: clock face, no heating elements.
KITCHEN_TIMER_ROWS = (
    "......WW......",
    ".....WWWW.....",
    "...WWWWWWWW...",
    "..WW......WW..",
    ".WW...Y....WW.",
    ".W....Y.....W.",
    ".W....YYYY..W.",
    ".W..........W.",
    ".WW........WW.",
    "..WW......WW..",
    "...WWWWWWWW...",
    ".....WWWW.....",
)
