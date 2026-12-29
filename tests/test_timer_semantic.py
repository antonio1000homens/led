"""Regression checks for semantic Alexa timer themes and fixed right-side objects."""
import unittest
import json
import subprocess
import sys
import types
from unittest.mock import patch
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "matrixportal" / "firmware"))
from timer_state import TimerState, validate_snapshot
from timer_visuals import finish_pose, clock_layout
from timer_semantic import (
    SEMANTIC_THEMES, PENDING_COLOURS, CHARACTER_ROWS, DESTINATION_ROWS,
    TIMER_THEME_IDS, timer_theme_asset, CAPTION_GLYPHS,
    CHARACTER_COLORS, CHARACTER_SYMBOLS, DESTINATION_COLORS,
    DESTINATION_SYMBOLS, destination_position, semantic_character_position,
    semantic_marker_x, semantic_background_index,
    timer_caption, CHARACTER_COLORS_2BIT, DESTINATION_COLORS_2BIT,
    SEMANTIC_BACKGROUND_COLORS_2BIT,
)


class SemanticTimerTests(unittest.TestCase):
    def test_destinations_and_characters_fit_all_clock_widths(self):
        self.assertEqual(len(PENDING_COLOURS), 8)
        self.assertNotIn(0, PENDING_COLOURS)  # black text would disappear
        self.assertEqual(len(set(PENDING_COLOURS)), 8)  # 2-bit stepped palette
        for theme in ("bedtime", "leaving"):
            # The K eyes are real opaque black pixels, not index-zero holes.
            black_index = CHARACTER_SYMBOLS[theme]["K"]
            self.assertGreater(black_index, 0)
            self.assertEqual(CHARACTER_COLORS[theme][black_index], 0)
        for theme in SEMANTIC_THEMES:
            self.assertEqual(len(CHARACTER_ROWS[theme]), 13)
            self.assertTrue(all(len(row) == 13 for row in CHARACTER_ROWS[theme]))
            for rows, symbols, colors in (
                (CHARACTER_ROWS[theme], CHARACTER_SYMBOLS[theme], CHARACTER_COLORS[theme]),
                (DESTINATION_ROWS[theme], DESTINATION_SYMBOLS[theme], DESTINATION_COLORS[theme]),
            ):
                self.assertTrue(all(set(row) <= set(symbols) for row in rows))
                self.assertLessEqual(max(symbols.values()), len(colors) - 1)
                # Legacy one-bit colors stay quantized; 2-bit values are
                # checked separately below where the hardware palette is used.
                self.assertTrue(all(channel in (0, 255)
                    for color in colors for channel in
                    ((color >> 16) & 255, (color >> 8) & 255, color & 255)))
            for text in ("00:00", "9:59:59", "10:00:00"):
                clock_x = clock_layout(text)[0]
                dx, dy = destination_position(theme, clock_x)
                dest_rows = DESTINATION_ROWS[theme]
                self.assertTrue(all(len(row) == len(dest_rows[0]) for row in dest_rows))
                width, height = len(dest_rows[0]) * 2, len(dest_rows) * 2
                self.assertLessEqual(dx + width, clock_x - 4)
                self.assertGreaterEqual(dy, 0)
                self.assertLessEqual(dy + height, 32)
                end_x = dx - 3
                for progress in (0, .25, .5, .75, 1):
                    x, y = semantic_character_position(theme, clock_x, progress)
                    self.assertGreaterEqual(x, 0)
                    self.assertLessEqual(x + 26, end_x)
                    self.assertGreaterEqual(y, 0)
                    self.assertLessEqual(y + 26, 32)
                self.assertGreater(semantic_marker_x(theme, clock_x, 9), 100)
                self.assertLess(semantic_marker_x(theme, clock_x, 9), dx)
            for y in range(32):
                for x in range(194):
                    self.assertIn(semantic_background_index(theme, x, y), range(8))
            self.assertEqual(finish_pose(theme, 1.5), finish_pose(theme, 5))
            self.assertTrue(all((channel % 85) == 0 for color in
                CHARACTER_COLORS_2BIT[theme] for channel in
                ((color >> 16) & 255, (color >> 8) & 255, color & 255)))
            for palette in (CHARACTER_COLORS_2BIT[theme],
                            DESTINATION_COLORS_2BIT[theme],
                            SEMANTIC_BACKGROUND_COLORS_2BIT[theme]):
                self.assertTrue(all(channel in (0, 85, 170, 255) for color in palette
                    for channel in ((color >> 16) & 255, (color >> 8) & 255, color & 255)))
        self.assertEqual(timer_caption("Brush teeth 🪥", 24), "BRUSH TEETH")
        self.assertEqual(timer_caption("A very long named kitchen timer", 12), "A VERY LONG~")

    def test_matrix_renderer_transitions_without_clock_or_destination_overlap(self):
        allocated_bitmaps = []
        class Bitmap:
            def __init__(self, w, h, n):
                self.width, self.height = w, h
                self.values = {}
                allocated_bitmaps.append((w, h, n))
            def __setitem__(self, key, value):
                x, y = key
                assert 0 <= x < self.width and 0 <= y < self.height
                self.values[key] = value
            def fill(self, n):
                self.values.clear()
        class Palette(list):
            def __init__(self, n):
                super().__init__([0] * n)
            def make_transparent(self, index):
                pass
        class Grid:
            def __init__(self, bitmap, pixel_shader, x=0, y=0):
                self.bitmap, self.pixel_shader = bitmap, pixel_shader
                self.x, self.y = x, y
        fake = types.SimpleNamespace(
            Group=list, Bitmap=Bitmap, Palette=Palette, TileGrid=Grid)
        sys.modules.setdefault("board", types.SimpleNamespace(GP0=0))
        with patch.dict(sys.modules, {"displayio": fake}):
            from display import MatrixDisplay
            for bit_depth in (1, 2):
                for theme in SEMANTIC_THEMES:
                    with self.subTest(theme=theme, bit_depth=bit_depth), \
                            patch("display.MATRIX_BIT_DEPTH", bit_depth):
                        renderer = MatrixDisplay.__new__(MatrixDisplay)
                        renderer.display = types.SimpleNamespace(root_group=None)
                        renderer._present = lambda group: setattr(renderer.display, "root_group", group)
                        renderer._refresh = lambda *_args: True
                        renderer.font = object()
                        renderer.label_type = lambda *_args, **kwargs: types.SimpleNamespace(**kwargs)
                        screen = {"kind": "alexa_timer", "timer_id": "abc",
                                  "device": "living-room-alexa",
                                  "theme_status": "pending", "remaining_seconds": 120,
                                  "state": "running", "progress": 0.0}
                        renderer._show_alexa_timer(screen, 0)
                        self.assertFalse(renderer._timer_actor_frames)
                        self.assertIsNotNone(renderer._timer_pending_label)
                        self.assertEqual(renderer._timer_clock_grid.x, 195)
                        screen.update(theme_status="ready", theme=theme,
                                      remaining_seconds=60, progress=.5)
                        renderer._show_alexa_timer(screen, 1)
                        self.assertEqual(renderer._timer_pending_label, None)
                        self.assertEqual(len(renderer._timer_actor_frames), 1)
                        self.assertEqual(sum(tile.x == -20
                                             for tile in renderer._timer_markers), 5)
                        marker_color = renderer._timer_markers[0].pixel_shader[1]
                        self.assertEqual(marker_color, 0xFFFF00)
                        actor = renderer._timer_actor_frames[0]
                        self.assertEqual((actor.x, actor.y),
                                         semantic_character_position(theme, 195, .5))
                        ready_group = renderer.display.root_group
                        bitmap_count = len(allocated_bitmaps)
                        previous_x = actor.x
                        screen.update(remaining_seconds=50, progress=.8)
                        renderer._show_alexa_timer(screen, 1.1)
                        self.assertIs(renderer.display.root_group, ready_group)
                        self.assertEqual(len(allocated_bitmaps), bitmap_count)
                        self.assertGreater(renderer._timer_actor_frames[0].x, previous_x)
                        dx, dy = destination_position(theme, 195)
                        destination_tiles = [item for item in renderer.display.root_group
                                             if isinstance(item, Grid) and item.x == dx and item.y == dy]
                        self.assertTrue(destination_tiles)
                        self.assertFalse(any(isinstance(item, Grid)
                            and (item.bitmap.width, item.bitmap.height) == (194, 32)
                            for item in renderer.display.root_group))
                        ready_group = renderer.display.root_group
                        screen.update(state="complete", remaining_seconds=0,
                                      progress=1.0, completion_elapsed_seconds=0)
                        renderer._show_alexa_timer(screen, 0)
                        self.assertIsNot(renderer.display.root_group, ready_group)
                        self.assertTrue(any(isinstance(item, Grid) and
                            (item.bitmap.width, item.bitmap.height) == (194, 32)
                            for item in renderer.display.root_group))

    def test_software_fallback_completion_and_pending_stale_marker(self):
        # Exercise both early-return branches; completion must initialize
        # elapsed and show the green clock without breaking STALE status.
        import display
        for theme in SEMANTIC_THEMES:
            for state in ("pending", "complete"):
                with self.subTest(theme=theme, state=state):
                    renderer = display.FixtureDisplay.__new__(display.FixtureDisplay)
                    pixels, labels = [], []
                    renderer._pixel = lambda x, y, rgb: pixels.append((x, y, rgb))
                    renderer._text = lambda text, x, y, rgb: labels.append((text, rgb))
                    screen = {"kind": "alexa_timer", "theme": theme,
                              "device": "living-room-alexa",
                              "timer_id": "abc", "state": ("running" if state == "pending"
                                                          else "complete"),
                              "theme_status": state, "remaining_seconds": 0,
                              "progress": 1.0, "completion_elapsed_seconds": .5,
                              "upstream_stale": True}
                    renderer._draw_screen(screen, .5)
                    self.assertIn("STALE", [label for label, _ in labels])
                    if state == "pending":
                        self.assertIn("Timer Started:", [label for label, _ in labels])
                    else:
                        self.assertIn((0, 255, 0), [rgb for _, _, rgb in pixels])

    def test_simulator_loading_and_rounding_match_hardware(self):
        simulator = (ROOT / "simulator/index.html").read_text()
        self.assertIn("function timerPythonRound(n)", simulator)
        self.assertIn("timerPythonRound(target*Math.max", simulator)
        self.assertIn("return timerPythonRound(13+(end-13)", simulator)
        self.assertIn("done,semantic)", simulator)
        self.assertIn("'#0000aa','#00aaff','#00aa00','#ffaa00'", simulator)
        self.assertIn("drawTimerCaption(screen.label", simulator)

    def test_simulator_embeds_the_shared_firmware_sprite_assets(self):
        simulator = (ROOT / "simulator/index.html").read_text()
        start = simulator.index("const TIMER_THEME_ASSETS=") + len("const TIMER_THEME_ASSETS=")
        end = simulator.index(";", start)
        embedded = json.loads(simulator[start:end])
        assets = {theme: timer_theme_asset(theme) for theme in SEMANTIC_THEMES}
        expected = {
            theme: {
                field: ({key: value for key, value in asset[field].items()}
                        if isinstance(asset[field], dict) else list(asset[field])
                        if isinstance(asset[field], tuple) else asset[field])
                for field in asset
            }
            for theme, asset in assets.items()
        }
        self.assertEqual(embedded, expected)
        self.assertEqual(tuple(TIMER_THEME_IDS), (
            "bedtime", "leaving", "timeout", "generic", "school", "hygiene",
            "meal", "study", "screen_time", "cooking",
            "tidying", "exercise", "playtime", "laundry", "travel"))
        glyph_start = simulator.index("const TIMER_CAPTION_GLYPHS=") + len("const TIMER_CAPTION_GLYPHS=")
        glyph_end = simulator.index(";", glyph_start)
        self.assertEqual(json.loads(simulator[glyph_start:glyph_end]),
                         {key: list(value) for key, value in CAPTION_GLYPHS.items()})

    def test_legacy_caption_clears_caterpillar_top_row_in_renderer_and_simulator(self):
        # Keep the compact 3x5 cell, with its fifth row blank because the
        # legacy 28x14 caterpillar is bottom-aligned at y=4 on the 32-row panel.
        self.assertTrue(all(rows[4] == "000" for rows in CAPTION_GLYPHS.values()))
        allocated = []
        class Bitmap:
            def __init__(self, width, height, count):
                self.width, self.height, self.values = width, height, {}
                allocated.append(self)
            def __setitem__(self, key, value):
                self.values[key] = value
            def fill(self, value):
                self.values.clear()
        class Palette(list):
            def __init__(self, count):
                super().__init__([0] * count)
            def make_transparent(self, index):
                pass
        class Grid:
            def __init__(self, bitmap, pixel_shader, x=0, y=0):
                self.bitmap, self.pixel_shader = bitmap, pixel_shader
                self.x, self.y = x, y
        fake = types.SimpleNamespace(Group=list, Bitmap=Bitmap,
                                     Palette=Palette, TileGrid=Grid)
        with patch.dict(sys.modules, {
            "board": types.SimpleNamespace(GP0=0),
            "displayio": fake,
        }):
            from display import MatrixDisplay
            renderer = MatrixDisplay.__new__(MatrixDisplay)
            renderer.display = types.SimpleNamespace(root_group=None)
            renderer._present = lambda group: setattr(renderer.display, "root_group", group)
            renderer._refresh = lambda *_args: True
            renderer.font = object()
            renderer.label_type = lambda *_args, **kwargs: types.SimpleNamespace(**kwargs)
            renderer._show_alexa_timer({
                "kind": "alexa_timer", "timer_id": "legacy", "label": "Brush teeth",
                "theme": "caterpillar", "state": "running", "progress": .5,
                "remaining_seconds": 60,
            }, 0)
            caption = next(tile for tile in renderer.display.root_group
                           if isinstance(tile, Grid) and tile.bitmap.height == 5)
            actor = renderer._timer_actor_frames[0]
            self.assertEqual((actor.bitmap.width, actor.bitmap.height, actor.y), (56, 28, 4))
            self.assertEqual(caption.y, 0)
            self.assertTrue(caption.bitmap.values)
            self.assertLess(max(y for _, y in caption.bitmap.values), actor.y)

        simulator = (ROOT / "simulator/index.html").read_text()
        glyph_start = simulator.index("const TIMER_CAPTION_GLYPHS=") + len("const TIMER_CAPTION_GLYPHS=")
        glyph_end = simulator.index(";", glyph_start)
        self.assertTrue(all(rows[4] == "000" for rows in
                            json.loads(simulator[glyph_start:glyph_end]).values()))
        start = simulator.index("const ALEXA_ACTOR_SOURCE_SIZES")
        end = simulator.index("const ALEXA_TIMER_FONT", start)
        geometry = simulator[start:end] + """
process.stdout.write(JSON.stringify(alexaTimerActorPosition('caterpillar',195,100)));
"""
        result = subprocess.run(["node", "-e", geometry], capture_output=True,
                                text=True, check=True)
        self.assertEqual(json.loads(result.stdout)[1], 4)

    def test_simulator_preview_has_pending_midpoint_and_completion_for_all_themes(self):
        simulator = (ROOT / "simulator/index.html").read_text()
        start = simulator.index("function alexaTimerThemePreviewScreens(device)")
        end = simulator.index("document.getElementById('timer-preview')", start)
        harness = simulator[start:end] + """
process.stdout.write(JSON.stringify(alexaTimerThemePreviewScreens('living-room-alexa')));
"""
        result = subprocess.run(["node", "-e", harness], capture_output=True,
                                text=True, check=True)
        screens = json.loads(result.stdout)
        self.assertEqual(len(screens), len(TIMER_THEME_IDS) * 3)
        self.assertEqual({screen["state"] for screen in screens}, {"running", "complete"})
        for theme in TIMER_THEME_IDS:
            entries = [screen for screen in screens if "-" + theme + "-" in screen["id"]]
            self.assertEqual(len(entries), 3)
            self.assertEqual(entries[0]["theme_status"], "pending")
            self.assertEqual(entries[1]["progress"], .5)
            self.assertEqual(entries[2]["remaining_seconds"], 0)

    @staticmethod
    def snapshot(timestamp, timers):
        return {"schema_version": 1, "event": "upsert", "source": "homeassistant",
                "device": "living-room-alexa", "published_at": timestamp, "timers": timers}

    def test_pending_to_ready_preserves_deadline_progress_and_completion(self):
        state = TimerState()
        running = {"timer_id": "abc", "state": "running",
                   "ends_at": "2026-11-02T20:05:00Z", "duration_seconds": 300,
                   "label": "Brush your teeth", "theme_status": "pending"}
        # 20:00:00 UTC epoch.
        t0 = 1793650000
        from timer_state import iso_epoch
        t0 = iso_epoch("2026-11-02T20:00:00Z")
        self.assertEqual(state.accept(self.snapshot("2026-11-02T20:00:00Z",
                                                    [running]), t0, 100), (True, "accepted"))
        initial = dict(state.selected(t0, 100))
        self.assertEqual(initial["theme_status"], "pending")
        self.assertIsNone(initial["theme"])
        self.assertEqual(initial["remaining_seconds"], 300)
        self.assertAlmostEqual(initial["progress"], 0)
        self.assertTrue(state.accept(self.snapshot("2026-11-02T20:00:02Z",
                                                  [running]), t0 + 2, 102)[0])
        self.assertEqual(state.selected(t0 + 5, 105)["theme"], "generic")
        self.assertEqual(state.selected(t0 + 5, 105)["theme_status"], "ready")
        updated = dict(running, theme_status="ready", theme="bedtime")
        self.assertTrue(state.accept(self.snapshot("2026-11-02T20:02:30Z",
                                                  [updated]), t0 + 150, 250)[0])
        current = state.selected(t0 + 150, 250)
        self.assertEqual(current["theme"], "bedtime")
        self.assertEqual(current["remaining_seconds"], 150)
        self.assertAlmostEqual(current["progress"], .5)
        finished = state.selected(t0 + 300, 400)
        self.assertEqual(finished["state"], "complete")
        self.assertEqual(finished["theme"], "bedtime")
        self.assertEqual(state.selected(t0 + 301, 401)["theme"], "bedtime")

    def test_shared_ha_two_timer_fixtures_keep_identity_progress_and_pause(self):
        pending_path = ROOT / "tests/fixtures/alexa_timer_themes_pending.json"
        ready_path = ROOT / "tests/fixtures/alexa_timer_themes_ready.json"
        with pending_path.open() as stream:
            pending = json.load(stream)
        with ready_path.open() as stream:
            ready = json.load(stream)
        self.assertEqual((pending["timers"][0]["timer_id"],
                          pending["timers"][1]["timer_id"]), ("abc123", "def456"))
        state = TimerState()
        from timer_state import iso_epoch
        t0 = iso_epoch(pending["published_at"])
        self.assertTrue(state.accept(pending, t0, 1000)[0])
        pending_visible = dict(state.selected(t0 + 2, 1002))
        self.assertEqual(pending_visible["theme_status"], "pending")
        self.assertAlmostEqual(pending_visible["progress"], 2 / 300)
        self.assertTrue(state.accept(ready, t0 + 2, 1002)[0])
        mid = dict(state.selected(t0 + 150, 1150))
        self.assertEqual((mid["timer_id"], mid["theme"]), ("abc123", "bedtime"))
        self.assertAlmostEqual(mid["progress"], .5)
        paused = dict(state.selected(t0 + 150, 1150, preferred_id="def456"))
        self.assertEqual((paused["timer_id"], paused["theme"], paused["state"]),
                         ("def456", "leaving", "paused"))
        self.assertEqual(paused["remaining_seconds"], 420)

    def test_theme_rendering_keeps_b8_timer_frame_cadence(self):
        import display
        from matrix_config import MATRIX_BIT_DEPTH, MATRIX_EXPERIMENT_PRESET
        renderer = display.MatrixDisplay.__new__(display.MatrixDisplay)
        self.assertEqual((MATRIX_BIT_DEPTH, MATRIX_EXPERIMENT_PRESET), (2, "B8"))
        for theme in SEMANTIC_THEMES:
            with self.subTest(theme=theme):
                screen = {"kind": "alexa_timer", "state": "running", "theme": theme}
                self.assertEqual(renderer.animation_cadence(screen, 0),
                                 display.MATRIX_REFRESH_FPS)
        alternating = {"kind": "alexa_timer", "state": "paused",
                       "timer_alternating": True}
        self.assertEqual(renderer.animation_cadence(alternating, 0),
                         display.MATRIX_REFRESH_FPS)

    def test_expanded_theme_ids_are_accepted_in_one_snapshot(self):
        themes = ("tidying", "exercise", "playtime", "laundry", "travel")
        timers = [{"timer_id": theme, "state": "paused", "remaining_seconds": 20,
                   "theme_status": "ready", "theme": theme} for theme in themes]
        validate_snapshot(self.snapshot("2026-11-02T20:00:00Z", timers),
                          "living-room-alexa")

    def test_invalid_theme_values_are_rejected_without_mutation(self):
        base = {"timer_id": "abc", "state": "paused",
                "remaining_seconds": 20}
        for bad in (
            {"theme": "naughty"},
            {"theme": "generic", "theme_status": "pending"},
            {"theme_status": "ready"},
            {"theme_status": "unknown"},
            {"theme": 12},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_snapshot(self.snapshot("2026-11-02T20:00:00Z",
                                                [dict(base, **bad)]), "living-room-alexa")
        validate_snapshot(self.snapshot("2026-11-02T20:00:00Z", [base]),
                          "living-room-alexa")


if __name__ == "__main__":
    unittest.main()
