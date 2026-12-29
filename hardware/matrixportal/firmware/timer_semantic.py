"""Compact indexed semantic timer sprites for the 256x32 HUB75 panel (1-bit RGB and 2-bit compatible).

The destinations remain pinned just left of the right-aligned clock; no
full-frame animation buffers, floating point gradients or runtime rotations.
"""
TIMER_THEME_IDS = (
    "bedtime", "leaving", "timeout", "generic", "school", "hygiene",
    "meal", "study", "screen_time", "cooking",
    "tidying", "exercise", "playtime", "laundry", "travel",
)
# `generic` intentionally resolves through the legacy stable theme selector.
SEMANTIC_THEMES = tuple(theme for theme in TIMER_THEME_IDS if theme != "generic")
# Compact 3x5 display glyphs for the timer's original label. Rendering these
# in the six-pixel header band keeps the character path and clock unobscured.
CAPTION_GLYPHS = {
    # Ink occupies rows 0–3; row 4 stays blank above the legacy caterpillar.
    "A": ("010", "101", "111", "101", "000"),
    "B": ("110", "101", "110", "101", "000"),
    "C": ("011", "100", "100", "011", "000"),
    "D": ("110", "101", "101", "110", "000"),
    "E": ("111", "100", "110", "111", "000"),
    "F": ("111", "100", "110", "100", "000"),
    "G": ("011", "100", "101", "011", "000"),
    "H": ("101", "101", "111", "101", "000"),
    "I": ("111", "010", "010", "111", "000"),
    "J": ("001", "001", "101", "010", "000"),
    "K": ("101", "110", "101", "101", "000"),
    "L": ("100", "100", "100", "111", "000"),
    "M": ("101", "111", "101", "101", "000"),
    "N": ("101", "111", "111", "101", "000"),
    "O": ("010", "101", "101", "010", "000"),
    "P": ("110", "101", "110", "100", "000"),
    "Q": ("010", "101", "111", "011", "000"),
    "R": ("110", "101", "110", "101", "000"),
    "S": ("011", "100", "010", "110", "000"),
    "T": ("111", "010", "010", "010", "000"),
    "U": ("101", "101", "101", "111", "000"),
    "V": ("101", "101", "101", "010", "000"),
    "W": ("101", "101", "111", "101", "000"),
    "X": ("101", "010", "010", "101", "000"),
    "Y": ("101", "101", "010", "010", "000"),
    "Z": ("111", "001", "010", "111", "000"),
    "0": ("111", "101", "101", "111", "000"),
    "1": ("010", "110", "010", "111", "000"),
    "2": ("110", "001", "010", "111", "000"),
    "3": ("110", "001", "010", "110", "000"),
    "4": ("101", "101", "111", "001", "000"),
    "5": ("111", "100", "110", "011", "000"),
    "6": ("011", "100", "110", "101", "000"),
    "7": ("111", "001", "010", "010", "000"),
    "8": ("111", "101", "111", "101", "000"),
    "9": ("111", "101", "011", "001", "000"),
    "-": ("000", "000", "111", "000", "000"),
    "/": ("001", "001", "010", "100", "000"),
    ":": ("000", "010", "000", "010", "000"),
    "~": ("000", "010", "101", "000", "000"),
    " ": ("000", "000", "000", "000", "000"),
}


def timer_caption(label, max_chars=24):
    """Return a short, display-safe timer name with unsupported glyphs removed."""
    value = str(label or "").upper()
    cleaned = "".join(char if char in CAPTION_GLYPHS else " " for char in value)
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        return "TIMER"
    if len(cleaned) > max_chars:
        return cleaned[:max(1, max_chars - 1)].rstrip() + "~"
    return cleaned
# Eight discrete 2-bit RGB palette steps for the pending loading label.
# Black is omitted because black text on a black panel disappears.
PENDING_COLOURS = (
    0x0000AA, 0x00AAFF, 0x00AA00, 0xFFAA00,
    0xFF5555, 0xAA00AA, 0xFFFFFF, 0x0000FF,
)
# All character frames are 13x13 source pixels and rendered at 2x.
CHARACTER_ROWS = {
    "bedtime": (
        "...YY...YY...", "..YYYYYYYYY..", ".YYYYYYYYYYY.",
        ".YYKYYYYKYY..", ".YYYYYYYYYYY.", "..YYYRRYYY...",
        "...YYYYYYY...", "...BBBBBBB...", "..BBBBBBBBB..",
        "..BBBBBBBBB..", "...BB...BB...", "...BB...BB...",
        "..YYY...YYY..",
    ),
    "leaving": (
        "....RRRRR....", "...RRRRRRR...", "...YYYYYYY...",
        "...YKYKY.....", "...YYYYYYY...", "....YYY......",
        "..MMBBBBBB...", "..MMBBBBBB...", "..MMBBBBBB...",
        "....BBBB.....", "....B..B.....", "...WW..WW....",
        "...WW..WW....",
    ),
    "timeout": (
        "..WWWWWWWWW..", "...W.....W...", "....WCCCW....",
        ".....WCW.....", "......W......", ".....WWW.....",
        "....WCCCW....", ".....WWW.....", "......W......",
        ".....WCW.....", "....WCCCW....", "...W.....W...",
        "..WWWWWWWWW..",
    ),
    "school": (
        "....YYYYY....", "...YYYYYYY...", "...YYKYYK....",
        "...YYYYYYY...", "....YYYY.....", "..RRBBBBBB...",
        "..RRBBBBBB...", "..RRBBBBBB...", "....BBBB.....",
        "....BB.BB....", "....BB.BB....", "...WW...WW...",
        "...WW...WW...",
    ),
    "hygiene": (
        ".............", ".......YYY...", "......YYYYY..",
        "......YYYKY..", "......YYYYRR.", ".......YYY...",
        ".Y....YYYY...", ".YYYYYYYYY...", "..YYYYYYYY...",
        "...YYYYYY....", "....YYYY.....", ".............",
        ".............",
    ),
    "meal": (
        "...RRRRRRR...", "..RRRRRRRRR..", ".RRRRRRRRRRR.",
        ".RRWWRRRWWRR.", ".RRWWRRRWWRR.", ".RRRRKKRRRRR.",
        ".RRRRRRRRRRR.", "..RRRRRRRRR..", "...RRRRRRR...",
        ".............", "...YYYYYYY...", "....YYYYY....",
        ".....YYY.....",
    ),
    "study": (
        "..YYYY.YYYY..", ".YYYYY.YYYYY.", "YYYYYY.YYYYYY",
        "YYYYYB.BYYYYY", "YYYYYB.BYYYYY", "YYYYYY.YYYYYY",
        "YYYYYY.YYYYYY", "YYYYYY.YYYYYY", "YYYYYY.YYYYYY",
        "YYYYYY.YYYYYY", "YYYYYY.YYYYYY", "YYYYYY.YYYYYY",
        "YYYYYY.YYYYYY",
    ),
    "screen_time": (
        ".............", ".............", "..YYYY.YYYY..",
        "..YYYYYYYYY..", "..YRRRYYYGY..", "..YRRRYYYGY..",
        "..YYYYYYYYY..", "...YY...YY...", "....Y...Y....",
        ".............", ".............", ".............",
        ".............",
    ),
    "cooking": (
        "....YYYYY....", "...YYYYYYY...", "..YYYYYYYYY..",
        "..YRRRRRRRY..", "..YRRRRRRRY..", "..YRRRRRRRY..",
        "..YRRRRRRRY..", "..YRRRRRRRY..", "...YYYYYYY...",
        "....YYYYY....", "....YY.YY....", "....YY.YY....",
        "...WW...WW...",
    ),
    "tidying": (".....YY......", "....YYYY.....", ".....YY......", ".....YY......", ".....YY......", ".....YY......", ".....YY......", ".....YY......", "....YYYY.....", "...YYYYYY....", "..YYYYYYYY...", "..YRYRYRYR...", "..YRYRYRYR...",),
    "exercise": ("....WWWWW....", "..WWWWWWWWW..", ".WWWKKKWWWWW.", ".WWKKKKKWWWW.", "WWWKKKKKWWWWW", "WWWWKKKWWWWWW", "WWWWWWWWWWWWW", "WWKKWWWWWKKWW", "WWKKWWWWWKKWW", ".WWWWWWWWWWW.", ".WWWWKKWWWWW.", "..WWWWWWWWW..", "....WWWWW....",),
    "playtime": (".............", ".............", "...RR..RR....", "..RRRRRRRR...", "..RRRRRRRR...", "..RRRRRRRR...", "..RRRRRRRR...", ".............", ".GG..GG......", "GGGGGGGG.....", "GGGGGGGG.....", "GGGGGGGG.....", "GGGGGGGG.....",),
    "laundry": ("..CC.....CC..", ".CCCCCCCCCCC.", "CCCCCCCCCCCCC", "CCCC.WWW.CCCC", "CCC..WWW..CCC", "CCC.......CCC", ".CC.......CC.", "..C.......C..", "..CCCCCCCCC..", "..CCCCCCCCC..", "..CCCCCCCCC..", "..CCCCCCCCC..", "..CCCCCCCCC..",),
    "travel": (".............", ".............", "...CCCCCC....", "..CCWWWWCC...", "..CWBBWBBCC..", ".CCCCCCCCCC..", "CCCCCCCCCCCCC", "CCCCCCCCCCCCC", "YCCCCCCCCCCCY", "..KK.....KK..", "..KK.....KK..", ".............", ".............",),
}
# A filled bed, open doorway and tablet silhouette: 16x18, 14x24, 16x22.
DESTINATION_ROWS = {
    "bedtime": (
        "........", "...WWW..", "...WWWW.", "YYYYYYYY",
        "YYYYYYYY", "YYYYYYYY", "WWWWWWWW", "W......W",
        "W......W",
    ),
    "leaving": (
        ".WWWWW.", ".W...W.", ".W...W.", ".W...W.",
        ".W...W.", ".W...W.", ".W...Y.", ".W...W.",
        ".W...W.", ".W...W.", ".W...W.", "WWWWWWW",
    ),
    "timeout": (
        ".WWWWWW.", "WBBBBBBW", "WBCCCCBW", "WBCCCCBW",
        "WBCCCCBW", "WBCCCCBW", "WBCCCCBW", "WBCCCCBW",
        "WBBBBBBW", "WBBBBBBW", ".WWWWWW.",
    ),
    "school": (
        "...YYYYY...", "..Y.....Y..", ".Y.......Y.", "YYYYYYYYYYY",
        "Y..BBBBB..Y", "Y..BBBBB..Y", "Y..BBBBB..Y", "Y..BBBBB..Y",
        "YYYYYYYYYYY", "Y.........Y", "Y.........Y", "YYYYYYYYYYY",
    ),
    "hygiene": (
        ".......WW..", "......W..W.", "......W....",
        "WWWWWWWWWWW", ".WCCCCCCCW.", ".WCCCCCCCW.",
        "..WWWWWWW..", "...W...W...", "..WW...WW..",
        "...........",
    ),
    "meal": (
        "...WWWWW...", "..W.....W..", ".W.......W.", "W.........W",
        "W.........W", "W.........W", ".W.......W.", "..W.....W..",
        "...WWWWW...", "...........",
    ),
    "study": (
        "YYYYYYYYYYY", "Y.........Y", "Y..BBBBB..Y", "Y..BBBBB..Y",
        "Y..BBBBB..Y", "Y..BBBBB..Y", "Y..BBBBB..Y", "Y.........Y",
        "YYYYYYYYYYY", "...........",
    ),
    "screen_time": (
        ".WWWWWWWWWW.", "WBBBBBBBBBBW", "WBCCCCCCCCBW",
        "WBCCCCCCCCBW", "WBCCCCCCCCBW", "WBCCCCCCCCBW",
        "WBCCCCCCCCBW", "WBBBBBBBBBBW", ".WWWWWWWWWW.",
    ),
    "cooking": (
        "...WWWWWWW...", "..W.......W..", ".W.........W.",
        "W...........W", "W...........W", "W...........W",
        "WWWWWWWWWWWWW", "...WW...WW...", "...WW...WW...",
    ),
    "tidying": ("..W.....W..", "..WYYYYYW..", ".WWWWWWWWW.", "WBBBBBBBBBW", "WBBYYYYYBBW", "WBBY...YBBW", "WBBYYYYYBBW", "WBBBBBBBBBW", "WWWWWWWWWWW",),
    "exercise": ("WWWWWWWWWWW", "W.........W", "W.W.W.W.W.W", "W..W.W.W..W", "W.W.W.W.W.W", "W..W.W.W..W", "W.W.W.W.W.W", "W.........W",),
    "playtime": ("....YY.....", "...YYYY....", "...YYYY....", "...YYYY....", "..RR..RR...", "..RR..RR...", "..RR..RR...", "BBBB.GGGG..", "BBBB.GGGG..", "BBBB.GGGG..",),
    "laundry": ("WWWWWWWWWWW", "WBBWWYYWWBW", "WWWWWWWWWWW", "W...CCC...W", "W..C...C..W", "W.C.BBB.C.W", "W.C.BBB.C.W", "W..C...C..W", "W...CCC...W", "W.........W", "WWWWWWWWWWW",),
    "travel": (".WWWWWWWWW.", "WCCCCCCCCCW", "WCBBBCBBBCW", "WCBBBCBBBCW", "WCCCCCCCCCW", "WYYYYYYYYYW", ".WWWWWWWWW.", "..W.....W..", ".WW.....WW.",),
}
CHARACTER_COLORS = {
    "bedtime": (0, 0xFFFF00, 0xFFFFFF, 0x0000FF, 0xFF0000, 0x000000),
    "leaving": (0, 0xFF0000, 0xFFFF00, 0x0000FF, 0xFF00FF, 0xFFFFFF, 0x000000),
    "timeout": (0, 0xFFFFFF, 0x00FFFF),
    "school": (0, 0xFFFF00, 0xFF0000, 0x0000FF, 0x000000, 0xFFFFFF),
    "hygiene": (0, 0xFFFF00, 0xFF0000, 0x000000),
    "meal": (0, 0xFF0000, 0xFFFFFF, 0x000000, 0xFFFF00),
    "study": (0, 0xFFFF00, 0x0000FF),
    "screen_time": (0, 0xFFFF00, 0xFF0000, 0x00FF00),
    "cooking": (0, 0xFFFF00, 0xFF0000, 0xFFFFFF),
    "tidying": (0, 16776960, 16711680,),
    "exercise": (0, 16777215, 0,),
    "playtime": (0, 16711680, 65280,),
    "laundry": (0, 65535, 16777215,),
    "travel": (0, 65535, 16777215, 255, 16776960, 0,),
}
CHARACTER_COLORS_2BIT = {
    "bedtime": (0, 0xFFAA00, 0xFFFFFF, 0x0000AA, 0xFF5555, 0x000000),
    "leaving": (0, 0xFF5555, 0xFFAA00, 0x0000AA, 0xAA00AA, 0xFFFFFF, 0x000000),
    "timeout": (0, 0xFFFFFF, 0x00AAFF),
    "school": (0, 0xFFAA00, 0xFF5555, 0x0000AA, 0x000000, 0xFFFFFF),
    "hygiene": (0, 0xFFAA00, 0xFF5555, 0x000000),
    "meal": (0, 0xFF5555, 0xFFFFFF, 0x000000, 0xFFAA00),
    "study": (0, 0xFFAA00, 0x0000AA),
    "screen_time": (0, 0xFFAA00, 0xFF5555, 0x00AA00),
    "cooking": (0, 0xFFAA00, 0xFF5555, 0xFFFFFF),
    "tidying": (0, 16776960, 16711680,),
    "exercise": (0, 16777215, 0,),
    "playtime": (0, 16711680, 65280,),
    "laundry": (0, 65535, 16777215,),
    "travel": (0, 65535, 16777215, 255, 16776960, 0,),
}
DESTINATION_COLORS = {
    "bedtime": (0, 0xFFFFFF, 0xFFFF00),
    "leaving": (0, 0xFFFFFF, 0xFFFF00),
    "timeout": (0, 0xFFFFFF, 0x0000FF, 0x00FFFF),
    "school": (0, 0xFFFFFF, 0xFFFF00, 0x0000FF),
    "hygiene": (0, 0xFFFFFF, 0x00FFFF),
    "meal": (0, 0xFFFFFF, 0xFFFF00),
    "study": (0, 0xFFFFFF, 0x0000FF),
    "screen_time": (0, 0xFFFFFF, 0x0000FF, 0x00FFFF),
    "cooking": (0, 0xFFFFFF, 0xFFFF00),
    "tidying": (0, 16777215, 16776960, 255,),
    "exercise": (0, 16777215,),
    "playtime": (0, 16776960, 16711680, 255, 65280,),
    "laundry": (0, 16777215, 255, 16776960, 65535,),
    "travel": (0, 16777215, 65535, 255, 16776960,),
}
DESTINATION_COLORS_2BIT = {
    "bedtime": (0, 0xFFFFFF, 0xFFAA00),
    "leaving": (0, 0xFFFFFF, 0xFFAA00),
    "timeout": (0, 0xFFFFFF, 0x0000AA, 0x00AAFF),
    "school": (0, 0xFFFFFF, 0xFFAA00, 0x0000AA),
    "hygiene": (0, 0xFFFFFF, 0x00AAFF),
    "meal": (0, 0xFFFFFF, 0xFFAA00),
    "study": (0, 0xFFFFFF, 0x0000AA),
    "screen_time": (0, 0xFFFFFF, 0x0000AA, 0x00AAFF),
    "cooking": (0, 0xFFFFFF, 0xFFAA00),
    "tidying": (0, 16777215, 16776960, 255,),
    "exercise": (0, 16777215,),
    "playtime": (0, 16776960, 16711680, 255, 65280,),
    "laundry": (0, 16777215, 255, 16776960, 65535,),
    "travel": (0, 16777215, 65535, 255, 16776960,),
}
CHARACTER_SYMBOLS = {
    "bedtime": {".": 0, "Y": 1, "K": 5, "B": 3, "R": 4},
    "leaving": {".": 0, "R": 1, "Y": 2, "K": 6, "B": 3, "M": 4, "W": 5},
    "timeout": {".": 0, "W": 1, "C": 2},
    "school": {".": 0, "Y": 1, "R": 2, "B": 3, "K": 4, "W": 5},
    "hygiene": {".": 0, "Y": 1, "R": 2, "K": 3},
    "meal": {".": 0, "R": 1, "W": 2, "K": 3, "Y": 4},
    "study": {".": 0, "Y": 1, "B": 2},
    "screen_time": {".": 0, "Y": 1, "R": 2, "G": 3},
    "cooking": {".": 0, "Y": 1, "R": 2, "W": 3},
    "tidying": {".": 0, "Y": 1, "R": 2},
    "exercise": {".": 0, "W": 1, "K": 2},
    "playtime": {".": 0, "R": 1, "G": 2},
    "laundry": {".": 0, "C": 1, "W": 2},
    "travel": {".": 0, "C": 1, "W": 2, "B": 3, "Y": 4, "K": 5},
}
DESTINATION_SYMBOLS = {
    "bedtime": {".": 0, "W": 1, "Y": 2},
    "leaving": {".": 0, "W": 1, "Y": 2},
    "timeout": {".": 0, "W": 1, "B": 2, "C": 3},
    "school": {".": 0, "Y": 1, "B": 2},
    "hygiene": {".": 0, "W": 1, "C": 2},
    "meal": {".": 0, "W": 1},
    "study": {".": 0, "Y": 1, "B": 2},
    "screen_time": {".": 0, "W": 1, "B": 2, "C": 3},
    "cooking": {".": 0, "W": 1},
    "tidying": {".": 0, "W": 1, "Y": 2, "B": 3},
    "exercise": {".": 0, "W": 1},
    "playtime": {".": 0, "Y": 1, "R": 2, "B": 3, "G": 4},
    "laundry": {".": 0, "W": 1, "B": 2, "Y": 3, "C": 4},
    "travel": {".": 0, "W": 1, "C": 2, "B": 3, "Y": 4},
}
SEMANTIC_BACKGROUND_COLORS = {
    "bedtime": (0x000000, 0x0000FF, 0x000000, 0x0000FF,
                0xFFFF00, 0xFFFFFF, 0x0000FF, 0x000000),
    "leaving": (0x000000, 0x0000FF, 0x00FF00, 0x00FF00,
                0xFFFF00, 0xFF0000, 0x00FFFF, 0xFFFFFF),
    "timeout": (0x000000, 0x0000FF, 0x000000, 0x0000FF,
                0x00FFFF, 0xFFFFFF, 0x0000FF, 0x000000),
    "school": (0x000000, 0x0000FF, 0x00FF00, 0x0000FF,
               0xFFFF00, 0xFFFFFF, 0x00FFFF, 0x000000),
    "hygiene": (0x000000, 0x0000FF, 0x000000, 0x00FFFF,
                0xFFFFFF, 0xFFFF00, 0x0000FF, 0x000000),
    "meal": (0x000000, 0x0000FF, 0x000000, 0x00FF00,
             0xFFFF00, 0xFFFFFF, 0xFF0000, 0x000000),
    "study": (0x000000, 0x0000FF, 0x000000, 0x0000FF,
              0xFFFF00, 0xFFFFFF, 0x00FFFF, 0x000000),
    "screen_time": (0x000000, 0x0000FF, 0x000000, 0x0000FF,
                    0x00FFFF, 0xFFFFFF, 0xFF00FF, 0x000000),
    "cooking": (0x000000, 0x0000FF, 0x000000, 0x00FF00,
                0xFFFF00, 0xFFFFFF, 0xFF0000, 0x000000),
    "tidying": (0, 0, 255, 255, 16776960, 16777215, 65535, 0,),
    "exercise": (0, 0, 255, 255, 65280, 16777215, 65535, 0,),
    "playtime": (0, 0, 255, 255, 16711935, 16777215, 65535, 0,),
    "laundry": (0, 0, 255, 255, 65535, 16777215, 65535, 0,),
    "travel": (0, 0, 255, 255, 65535, 16777215, 65535, 0,),
}
SEMANTIC_BACKGROUND_COLORS_2BIT = {
    "bedtime": (0x000000, 0x000055, 0x000000, 0x000055,
                0xFFAA00, 0xFFFFFF, 0x0000AA, 0x000000),
    "leaving": (0x000000, 0x000055, 0x005500, 0x00AA00,
                0xFFAA00, 0xFF0000, 0x00AAFF, 0xFFFFFF),
    "timeout": (0x000000, 0x000055, 0x000000, 0x000055,
                0x00AAFF, 0xFFFFFF, 0x0000AA, 0x000000),
    "school": (0x000000, 0x000055, 0x005500, 0x0000AA,
               0xFFAA00, 0xFFFFFF, 0x00AAFF, 0x000000),
    "hygiene": (0x000000, 0x000055, 0x000000, 0x00AAFF,
                0xFFFFFF, 0xFFAA00, 0x0000AA, 0x000000),
    "meal": (0x000000, 0x000055, 0x000000, 0x005500,
             0xFFAA00, 0xFFFFFF, 0xFF5555, 0x000000),
    "study": (0x000000, 0x000055, 0x000000, 0x0000AA,
              0xFFAA00, 0xFFFFFF, 0x00AAFF, 0x000000),
    "screen_time": (0x000000, 0x000055, 0x000000, 0x0000AA,
                    0x00AAFF, 0xFFFFFF, 0xAA00AA, 0x000000),
    "cooking": (0x000000, 0x000055, 0x000000, 0x005500,
                0xFFAA00, 0xFFFFFF, 0xFF5555, 0x000000),
    "tidying": (0, 0, 255, 255, 16776960, 16777215, 65535, 0,),
    "exercise": (0, 0, 255, 255, 65280, 16777215, 65535, 0,),
    "playtime": (0, 0, 255, 255, 16711935, 16777215, 65535, 0,),
    "laundry": (0, 0, 255, 255, 65535, 16777215, 65535, 0,),
    "travel": (0, 0, 255, 255, 65535, 16777215, 65535, 0,),
}
SEMANTIC_ACCENT_COLORS = {
    "bedtime": 0xFFFFFF,
    "leaving": 0x00FFFF,
    "timeout": 0x00FFFF,
    "school": 0xFFFF00,
    "hygiene": 0xFFFFFF,
    "meal": 0xFFFF00,
    "study": 0x00FFFF,
    "screen_time": 0x00FFFF,
    "cooking": 0xFFFF00,
    "tidying": 16776960,
    "exercise": 65280,
    "playtime": 16711935,
    "laundry": 65535,
    "travel": 65535,
}
SEMANTIC_ACCENT_COLORS_2BIT = {
    "bedtime": 0xFFFFFF,
    "leaving": 0x00AAFF,
    "timeout": 0x00AAFF,
    "school": 0xFFAA00,
    "hygiene": 0xFFFFFF,
    "meal": 0xFFAA00,
    "study": 0x00AAFF,
    "screen_time": 0x00AAFF,
    "cooking": 0xFFAA00,
    "tidying": 16776960,
    "exercise": 65280,
    "playtime": 16711935,
    "laundry": 65535,
    "travel": 65535,
}
SEMANTIC_ACCENT_ROWS = {
    "bedtime": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "leaving": ("SSSS", "SSSS"),
    "timeout": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "school": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "hygiene": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "meal": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "study": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "screen_time": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "cooking": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S.."),
    "tidying": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S..",),
    "exercise": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S..",),
    "playtime": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S..",),
    "laundry": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S..",),
    "travel": ("..S..", ".SSS.", "SSSSS", ".SSS.", "..S..",),
}

# Shared asset view for renderers and simulator parity tests. It returns
# references to existing rows/palettes and is called only when needed, avoiding
# a second module-level dictionary copy on the constrained board.
def timer_theme_asset(theme):
    if theme not in SEMANTIC_THEMES:
        raise ValueError("unknown semantic timer theme")
    return {
        "character_rows": CHARACTER_ROWS[theme],
        "character_symbols": CHARACTER_SYMBOLS[theme],
        "character_colors": CHARACTER_COLORS[theme],
        "character_colors_2bit": CHARACTER_COLORS_2BIT[theme],
        "destination_rows": DESTINATION_ROWS[theme],
        "destination_symbols": DESTINATION_SYMBOLS[theme],
        "destination_colors": DESTINATION_COLORS[theme],
        "destination_colors_2bit": DESTINATION_COLORS_2BIT[theme],
        "background_colors": SEMANTIC_BACKGROUND_COLORS[theme],
        "background_colors_2bit": SEMANTIC_BACKGROUND_COLORS_2BIT[theme],
        "accent_rows": SEMANTIC_ACCENT_ROWS[theme],
        "accent_color": SEMANTIC_ACCENT_COLORS[theme],
        "accent_color_2bit": SEMANTIC_ACCENT_COLORS_2BIT[theme],
        "marker_color": 0xFFFF00,
        "marker_color_2bit": 0xFFAA00,
    }


def destination_position(theme, clock_x):
    """Keep the fixed item safely next to the clock even with HH:MM:SS."""
    rows = DESTINATION_ROWS[theme]
    width, height = len(rows[0]) * 2, len(rows) * 2
    return max(0, int(clock_x) - width - 4), (32 - height) // 2


def semantic_character_position(theme, clock_x, progress, completed=False,
                                vertical_offset=0):
    width = len(CHARACTER_ROWS[theme][0]) * 2
    height = len(CHARACTER_ROWS[theme]) * 2
    target_x = destination_position(theme, clock_x)[0] - width - 3
    # Keep the character fully inside the 256px view from the first frame.
    # Its progress path ends beside the destination without crossing it.
    x = (target_x if completed else
         int(round(target_x * max(0, min(1, progress)))))
    base_y = 32 - height
    return x, max(0, min(32 - height, base_y + int(vertical_offset)))


def semantic_marker_x(theme, clock_x, index):
    """10 progress markers avoid the destination itself."""
    target = destination_position(theme, clock_x)[0] - 6
    return int(round(13 + (target - 13) * ((index + 1) / 10))) - 3


def semantic_background_index(theme, x, y):
    """Static scene rasterized only after completion; eight colour indices."""
    if theme == "bedtime":
        if y >= 29:
            return 6
        return 5 if (x * 11 + y * 17) % 113 == 0 else 1
    if theme == "leaving":
        if y >= 27:
            return 2
        if 5 <= y <= 25 and x % 55 in (0, 1):
            return 7
        return 3 if y >= 22 else 1
    if theme == "timeout":
        if y >= 29:
            return 6
        return 4 if (x * 17 + y * 11) % 127 == 0 else 1
    if theme in ("school", "meal", "cooking"):
        if y >= 28:
            return 2
        return 4 if (x * 13 + y * 7) % 101 == 0 else 1
    if theme in ("hygiene", "study", "screen_time", "tidying", "exercise",
                 "playtime", "laundry", "travel"):
        if y >= 29:
            return 3
        return 5 if (x * 7 + y * 19) % 109 == 0 else 1
    raise ValueError("unknown semantic timer theme")


def semantic_accent_positions(theme, seconds):
    tick = int(max(0, seconds) * 4)
    if theme == "bedtime":
        return ((19 + tick % 7, 5), (92 + tick % 5, 13))
    if theme == "leaving":
        return ((26 + tick % 10, 8), (103 + tick % 10, 14))
    if theme == "timeout":
        return ((26 + tick % 7, 10), (107 - tick % 7, 17))
    return ((22 + tick % 8, 6), (112 - tick % 6, 16))
