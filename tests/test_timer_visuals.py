"""Contracts for the four child-friendly LED timer themes."""
import json
import shutil
import subprocess
import sys
import unittest
import types
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "matrixportal" / "firmware"))
sys.path.insert(0, str(ROOT / "shared"))

from timer_visuals import (
    TIMER_THEMES, CLOCK_FONT, BACKGROUND_COLORS, SPRITE_ROWS,
    SPRITE_SYMBOLS, SPRITE_COLORS, ACCENT_ROWS, accent_positions,
    background_index, clock_layout, finish_pose, rotate_sprite, theme_for_timer,
    TIMER_ACTOR_SCALE, TIMER_APPLE_SCALE, actor_size, actor_position,
)


class TimerVisualTests(unittest.TestCase):
    def test_preheat_only_is_a_frame_paced_oven_heat_animation(self):
        import display

        renderer = display.MatrixDisplay.__new__(display.MatrixDisplay)
        screen = {
            "kind": "alexa_timer", "state": "preheating",
            "preheat_active": True, "preheat_current": 85, "preheat_target": 180,
        }
        self.assertEqual(renderer.animation_cadence(screen, 0), display.MATRIX_REFRESH_FPS)
        self.assertTrue(renderer.animation_active(screen, 0))
        self.assertEqual(renderer._animation_class(screen, 0), "oven_heat")
        self.assertEqual(renderer.animation_sleep_seconds(screen, 0),
                         1.0 / display.MATRIX_REFRESH_FPS)
        inactive = dict(screen, preheat_active=False)
        self.assertEqual(renderer.animation_cadence(inactive, 0), 0)
        self.assertFalse(renderer.animation_active(inactive, 0))

    def test_unnamed_timers_always_use_racing_car_theme(self):
        for timer_id in ("alexa-1", "timer/3", "morning", "a-longer-test-id"):
            self.assertEqual(theme_for_timer(timer_id), "race")
        self.assertEqual(theme_for_timer(""), "race")

    def test_unmapped_labels_choose_a_stable_theme_from_the_label(self):
        self.assertEqual({theme_for_timer("child-{}".format(i), "label-{}".format(i))
                          for i in range(40)}, set(TIMER_THEMES))
        for label in ("Laundry", "  laundry  ", "Kitchen timer"):
            self.assertEqual(theme_for_timer("first-id", label),
                             theme_for_timer("different-id", label))
            self.assertIn(theme_for_timer("first-id", label), TIMER_THEMES)
        for theme in TIMER_THEMES:
            self.assertEqual(theme_for_timer("timer-id", theme), theme)
            self.assertEqual(theme_for_timer("timer-id", " " + theme.upper() + " "),
                             theme)
        self.assertEqual(theme_for_timer("first-id", "Pasta"),
                         theme_for_timer("second-id", " pasta "))

    def test_clock_uses_compact_font_and_rightmost_pixel(self):
        for label in ("00:00", "59:59", "1:00:00", "12:34:56"):
            x, y, scale, width = clock_layout(label)
            self.assertEqual(x + width, 255)
            self.assertGreaterEqual(x, 0)
            self.assertLessEqual(x, 200)
            self.assertLessEqual(y + 7 * scale, 32)
            self.assertTrue(all(c in CLOCK_FONT for c in label))
        self.assertEqual(clock_layout("00:00"), (195, 5, 3, 60))

    def test_finishing_characters_stop_moving_after_1_point_5_seconds(self):
        for theme in TIMER_THEMES:
            self.assertEqual(finish_pose(theme, 1.5), finish_pose(theme, 5))
        self.assertEqual(finish_pose("caterpillar", 1.5), (0, 0, 0))
        self.assertLess(finish_pose("caterpillar", .35)[2], 0)
        self.assertEqual(finish_pose("race", 1.5), (0, 0, 0))
        self.assertEqual(finish_pose("rocket", 1.5), (3, 0, 7))
        self.assertEqual(finish_pose("stars", 1.5), (0, 0, 0))
        self.assertNotEqual(finish_pose("race", .5), finish_pose("race", 1.5))

    def test_all_background_palettes_and_sprites_fit_matrix(self):
        for theme in TIMER_THEMES:
            self.assertEqual(len(BACKGROUND_COLORS[theme]), 8)
            self.assertTrue(ACCENT_ROWS[theme])
            for y in range(32):
                for x in range(194):
                    self.assertIn(background_index(theme, x, y), range(8))
            self.assertNotEqual(accent_positions(theme, 0),
                                accent_positions(theme, 1))
            if theme in SPRITE_ROWS:
                rows = SPRITE_ROWS[theme]
                self.assertLessEqual(max(len(row) for row in rows), 24)
                self.assertLessEqual(len(rows), 16)
                for row in rows:
                    self.assertTrue(set(row) <= set(SPRITE_SYMBOLS[theme]))
                self.assertTrue(all(0 <= idx < len(SPRITE_COLORS[theme])
                                    for idx in SPRITE_SYMBOLS[theme].values()))
                for turn in range(4):
                    rotated = rotate_sprite(rows, turn)
                    self.assertEqual(len(rotated), len(rows[0]) if turn % 2 else len(rows))

    def test_large_icons_fit_all_frames_rendered_on_the_panel(self):
        sys.modules.setdefault("board", types.SimpleNamespace(GP0=0))
        from display import TIMER_CATERPILLAR_ROWS, TIMER_APPLE_ROWS
        self.assertEqual(TIMER_ACTOR_SCALE, 2)
        self.assertEqual(TIMER_APPLE_SCALE, 2)
        self.assertEqual((len(TIMER_CATERPILLAR_ROWS[0]),
                          len(TIMER_CATERPILLAR_ROWS)), (28, 14))
        self.assertEqual((len(TIMER_APPLE_ROWS[0]) * TIMER_APPLE_SCALE,
                          len(TIMER_APPLE_ROWS) * TIMER_APPLE_SCALE), (16, 18))
        for theme in TIMER_THEMES:
            rows = TIMER_CATERPILLAR_ROWS if theme == "caterpillar" else SPRITE_ROWS[theme]
            # Caterpillars bob and lift but never rotate in the renderer.
            # The other themes emit all four quarter-turn frames at finish.
            turns_to_check = (range(1) if theme == "caterpillar" else range(4))
            for turns in turns_to_check:
                rotated = rotate_sprite(rows, turns)
                width, height = actor_size(theme, turns)
                self.assertEqual(width, max(len(row) for row in rotated) * 2)
                self.assertEqual(height, len(rotated) * 2)
                self.assertGreaterEqual(height, 22)
                self.assertLessEqual(height, 32)
                self.assertLessEqual(width, 56)
                for clock_x in (191, 195, 199):
                    x, y = actor_position(theme, clock_x, 173,
                                          complete=True, turns=turns,
                                          vertical_offset=-7)
                    self.assertGreaterEqual(x, 0)
                    self.assertGreaterEqual(y, 0)
                    self.assertLessEqual(x + width, clock_x - 2)
                    self.assertLessEqual(y + height, 32)
            for progress_head in (12, 80, 150, 173):
                x, y = actor_position(theme, 195, progress_head, bob=1)
                w, h = actor_size(theme)
                self.assertLessEqual(x + w, 193)
                self.assertGreaterEqual(y, 0)
                self.assertLessEqual(y + h, 32)

    def test_rotate_sprite_pads_ragged_rows_without_string_ljust(self):
        self.assertEqual(rotate_sprite(("AB", "C"), 0), ("AB", "C."))
        self.assertEqual(rotate_sprite(("AB", "C"), 1), ("CA", ".B"))

    def test_completion_sprite_rotations_use_positive_indexing(self):
        rows = ("ABC", "DEF")
        self.assertEqual(rotate_sprite(rows, 0), ("ABC", "DEF"))
        self.assertEqual(rotate_sprite(rows, 1), ("DA", "EB", "FC"))
        self.assertEqual(rotate_sprite(rows, 2), ("FED", "CBA"))
        self.assertEqual(rotate_sprite(rows, 3), ("CF", "BE", "AD"))
        source = (ROOT / "hardware/matrixportal/firmware/timer_visuals.py").read_text()
        self.assertNotIn("[::-1]", source)

    def test_running_state_has_no_scenery_or_completion_words(self):
        display = (ROOT / "hardware/matrixportal/firmware/display.py").read_text()
        render = display[display.index("    def _show_alexa_timer("):
                         display.index("    def _todoist_cache_matches(")]
        self.assertIn("if complete:", render)
        self.assertIn("background_index(theme, x, y)", render)
        self.assertNotIn('"YUM!"', render)
        self.assertNotIn('"WIN!"', render)
        self.assertNotIn('"LANDED!"', render)

    def test_multi_timer_scene_reuses_bitmap_across_progress_handoff_and_pages(self):
        class Group(list):
            pass

        class Bitmap:
            allocations = 0

            def __init__(self, width, height, count):
                type(self).allocations += 1
                self.width, self.height, self.count = width, height, count
                self.data = {}

            def __setitem__(self, pos, color):
                x, y = pos
                if not (0 <= x < self.width and 0 <= y < self.height):
                    raise AssertionError("multi timer write outside native matrix: {}".format(pos))
                if color:
                    self.data[pos] = color
                else:
                    self.data.pop(pos, None)

            def fill(self, _color):
                self.data.clear()

        class Palette(list):
            def __init__(self, count):
                super().__init__([0] * count)

            def make_transparent(self, _index):
                pass

        class Grid:
            def __init__(self, bitmap, pixel_shader=None, x=0, y=0):
                self.bitmap, self.pixel_shader = bitmap, pixel_shader
                self.x, self.y = x, y

        fake_displayio = types.SimpleNamespace(Group=Group, Bitmap=Bitmap,
                                               Palette=Palette, TileGrid=Grid)
        with patch.dict(sys.modules, {"displayio": fake_displayio}):
            import display
            renderer = display.MatrixDisplay.__new__(display.MatrixDisplay)
            renderer.display = types.SimpleNamespace(root_group=None)
            renderer._present = lambda group: setattr(renderer.display, "root_group", group)
            renderer._refresh = lambda *_args: True
            timers = [{"device": "living-room-alexa", "timer_id": "t{}".format(index),
                       "display_label": "Timer {}".format(index),
                       "label": "Timer {}".format(index), "theme": "school",
                       "theme_status": "pending" if index == 0 else "ready",
                       "state": "running", "remaining_seconds": 300 - index * 20,
                       "progress": index / 10}
                      for index in range(8)]
            screen = {"kind": "alexa_timer", "state": "running", "timers": timers,
                      "timer_page": 0}
            renderer._show_alexa_timer(screen, 0)
            bitmap = renderer._multi_timer_bitmap
            self.assertEqual((bitmap.width, bitmap.height), (256, 32))
            self.assertEqual(Bitmap.allocations, 1)
            timers[0].update(theme_status="ready", theme="bedtime", progress=0.5)
            renderer._show_alexa_timer(screen, 0.5)
            self.assertIs(renderer._multi_timer_bitmap, bitmap)
            screen["timer_page"] = 1
            renderer._show_alexa_timer(screen, 6)
            self.assertIs(renderer._multi_timer_bitmap, bitmap)
            screen["timer_page"] = 2
            renderer._show_alexa_timer(screen, 12)
            self.assertIs(renderer._multi_timer_bitmap, bitmap)
            self.assertEqual(Bitmap.allocations, 1)
            # The final two-item page occupies the same three-row layout and
            # clears the unused bottom slot rather than leaving old timers.
            self.assertFalse(any(y >= 22 for _x, y in bitmap.data))
            for timer_count, final_page, empty_y in ((4, 1, 11), (5, 1, 22)):
                edge_timers = [dict(timer, timer_id="e{}".format(index),
                                    label="Edge {}".format(index),
                                    display_label="Edge {}".format(index))
                               for index, timer in enumerate(timers[:timer_count])]
                edge_screen = {"kind": "alexa_timer", "state": "running",
                               "timers": edge_timers, "timer_page": 0}
                renderer._show_alexa_timer(edge_screen, 0)
                edge_screen["timer_page"] = final_page
                renderer._show_alexa_timer(edge_screen, 6)
                self.assertIs(renderer._multi_timer_bitmap, bitmap)
                self.assertFalse(any(y >= empty_y for _x, y in bitmap.data))
            two_panes = [{"device": "living-room-alexa", "timer_id": "left",
                          "label": "Long countdown", "theme": "meal",
                          "theme_status": "ready", "state": "running",
                          "remaining_seconds": 604800, "progress": 0.5},
                         {"device": "hall-alexa", "timer_id": "right",
                          "label": "Other room", "theme": "school",
                          "theme_status": "ready", "state": "running",
                          "remaining_seconds": 300, "progress": 0.2}]
            renderer._show_alexa_timer({"kind": "alexa_timer", "state": "running",
                                        "timers": two_panes}, 0)
            two_bitmap = renderer._multi_timer_bitmap
            self.assertEqual((two_bitmap.width, two_bitmap.height), (256, 32))
            self.assertTrue(any(88 <= x < 128 and y >= 23
                                for x, y in two_bitmap.data))
            self.assertTrue(any(216 <= x < 256 and y >= 23
                                for x, y in two_bitmap.data))
            left_clock_pixels = [x for x, y in two_bitmap.data if 23 <= y < 30 and x < 128]
            self.assertTrue(left_clock_pixels)
            self.assertLess(max(left_clock_pixels), 128)

            # A full-width focus scene must not discard the retained overview
            # bitmap. Returning to the overview should present the same group.
            renderer.font = object()
            renderer.label_type = lambda *_args, **kwargs: types.SimpleNamespace(**kwargs)
            overview_group = renderer._multi_timer_group
            focused_timer = dict(two_panes[0], state="running", progress=0.5)
            renderer._show_alexa_timer({
                "kind": "alexa_timer", "id": "focused", "state": "running",
                "timer_id": focused_timer["timer_id"], "device": focused_timer["device"],
                "label": focused_timer["label"], "theme": focused_timer["theme"],
                "remaining_seconds": focused_timer["remaining_seconds"],
                "progress": focused_timer["progress"], "timer_focus": True,
                "timers": [focused_timer],
            }, 18)
            self.assertIs(renderer._multi_timer_bitmap, two_bitmap)
            self.assertIs(renderer._multi_timer_group, overview_group)
            renderer._show_alexa_timer({
                "kind": "alexa_timer", "state": "running", "timers": two_panes,
            }, 19)
            self.assertIs(renderer.display.root_group, overview_group)
            self.assertIs(renderer._multi_timer_bitmap, two_bitmap)

    def test_matrix_scene_is_reused_and_background_exists_only_when_complete(self):
        class Group(list):
            pass

        class Bitmap:
            def __init__(self, width, height, count):
                self.width, self.height, self.count = width, height, count
                self.data = {}

            def __setitem__(self, pos, color):
                x, y = pos
                if not (0 <= x < self.width and 0 <= y < self.height):
                    raise AssertionError("bitmap write out of bounds: {} in {}x{}".format(
                        pos, self.width, self.height))
                self.data[pos] = color

            def fill(self, color):
                self.data.clear()

        class Palette(list):
            def __init__(self, count):
                super().__init__([0] * count)

            def make_transparent(self, index):
                pass

        class Grid:
            def __init__(self, bitmap, pixel_shader=None, x=0, y=0):
                self.bitmap, self.pixel_shader = bitmap, pixel_shader
                self.x, self.y = x, y

        fake_displayio = types.SimpleNamespace(
            Group=Group, Bitmap=Bitmap, Palette=Palette, TileGrid=Grid)
        sys.modules.setdefault("board", types.SimpleNamespace(GP0=0))
        with patch.dict(sys.modules, {"displayio": fake_displayio}):
            import display
            for theme in TIMER_THEMES:
                with self.subTest(theme=theme):
                    renderer = display.MatrixDisplay.__new__(display.MatrixDisplay)
                    renderer.display = types.SimpleNamespace(root_group=None)
                    presentations = []

                    def present_when_positioned(group):
                        # A scene must not become visible while the active
                        # sprite is still off-screen and markers overlap at 0,0.
                        self.assertTrue(any(tile.x != -100
                                            for tile in renderer._timer_actor_frames))
                        self.assertFalse(any(tile.x == 0 and tile.y == 0
                                             for tile in renderer._timer_markers))
                        presentations.append(group)
                        renderer.display.root_group = group

                    renderer._present = present_when_positioned
                    renderer._refresh = lambda *_args: True
                    renderer.font = object()
                    renderer.label_type = lambda *_args, **kwargs: types.SimpleNamespace(**kwargs)
                    screen = {"kind": "alexa_timer", "timer_id": theme,
                              "theme": theme, "state": "running",
                              "remaining_seconds": 120, "progress": 0.0}
                    renderer._show_alexa_timer(screen, 0)
                    self.assertEqual(len(presentations), 1)
                    running_group = renderer.display.root_group
                    active_actor = renderer._timer_actor_frames[0]
                    expected_width, expected_height = actor_size(theme)
                    self.assertEqual((active_actor.bitmap.width,
                                      active_actor.bitmap.height),
                                     (expected_width, expected_height))
                    if theme == "caterpillar":
                        self.assertEqual(
                            (renderer._timer_markers[0].bitmap.width,
                             renderer._timer_markers[0].bitmap.height), (16, 18))
                        self.assertEqual(renderer._timer_markers[0].y, 12)
                    self.assertFalse(any(isinstance(item, Grid) and
                                         (item.bitmap.width, item.bitmap.height) == (194, 32)
                                         for item in running_group))
                    screen["remaining_seconds"], screen["progress"] = 60, .5
                    renderer._show_alexa_timer(screen, 1)
                    self.assertEqual(len(presentations), 1)
                    self.assertIs(renderer.display.root_group, running_group)

                    screen["state"] = "paused"
                    renderer._show_alexa_timer(screen, 1)
                    self.assertEqual(len(presentations), 2)
                    paused_group = renderer.display.root_group
                    self.assertFalse(any(isinstance(item, Grid) and
                                         (item.bitmap.width, item.bitmap.height) == (194, 32)
                                         for item in paused_group))

                    screen.update(state="complete", remaining_seconds=0,
                                  progress=1, completion_elapsed_seconds=0)
                    renderer._show_alexa_timer(screen, 0)
                    self.assertEqual(len(presentations), 3)
                    complete_group = renderer.display.root_group
                    for turn, actor in enumerate(renderer._timer_actor_frames):
                        width, height = actor_size(theme, turn)
                        self.assertEqual((actor.bitmap.width, actor.bitmap.height),
                                         (width, height))
                    for moment in (0.3, 0.6, 0.95, 1.3, 1.5, 4.0):
                        screen["completion_elapsed_seconds"] = moment
                        renderer._show_alexa_timer(screen, moment)
                        active = [actor for actor in renderer._timer_actor_frames
                                  if actor.x != -100]
                        self.assertEqual(len(active), 1)
                        actor = active[0]
                        self.assertGreaterEqual(actor.y, 0)
                        self.assertLessEqual(actor.y + actor.bitmap.height, 32)
                        self.assertLessEqual(actor.x + actor.bitmap.width,
                                             renderer._timer_clock_grid.x - 2)
                    screen["completion_elapsed_seconds"] = 0
                    renderer._show_alexa_timer(screen, 0)
                    backgrounds = [item for item in complete_group
                                   if isinstance(item, Grid)
                                   and (item.bitmap.width, item.bitmap.height) == (194, 32)]
                    self.assertEqual(len(backgrounds), 1)
                    accent_positions_at_start = [(tile.x, tile.y)
                                                 for tile in renderer._timer_accents]
                    screen["completion_elapsed_seconds"] = 1.0
                    renderer._show_alexa_timer(screen, 1)
                    self.assertIs(renderer.display.root_group, complete_group)
                    self.assertIs(renderer.display.root_group[0], backgrounds[0])
                    self.assertNotEqual(accent_positions_at_start,
                                        [(tile.x, tile.y) for tile in renderer._timer_accents])
                    screen["completion_elapsed_seconds"] = 4.0
                    renderer._show_alexa_timer(screen, 4)
                    self.assertIs(renderer.display.root_group, complete_group)
                    self.assertEqual(len(presentations), 3)

                    # 10:00:00 -> 9:59:59 shortens the clock by one glyph
                    # without changing scale; the bitmap must be rebuilt.
                    screen.update(state="running", remaining_seconds=36000,
                                  progress=0)
                    renderer._show_alexa_timer(screen, 0)
                    ten_hours_group = renderer.display.root_group
                    self.assertEqual(len(presentations), 4)
                    self.assertEqual(renderer._timer_clock_bitmap.width, 64)
                    self.assertEqual(renderer._timer_clock_grid.x, 191)
                    screen["remaining_seconds"] = 35999
                    renderer._show_alexa_timer(screen, 0)
                    nine_hours_group = renderer.display.root_group
                    self.assertIsNot(ten_hours_group, nine_hours_group)
                    self.assertEqual(len(presentations), 5)
                    self.assertEqual(renderer._timer_clock_bitmap.width, 56)
                    self.assertEqual(renderer._timer_clock_grid.x, 199)
                    # Same-length changes retain the new group and bitmap.
                    screen["remaining_seconds"] = 35998
                    renderer._show_alexa_timer(screen, 0)
                    self.assertIs(renderer.display.root_group, nine_hours_group)
                    self.assertEqual(len(presentations), 5)
                    # An edited timer can gain an hour digit again.
                    screen["remaining_seconds"] = 36000
                    renderer._show_alexa_timer(screen, 0)
                    self.assertIsNot(renderer.display.root_group, nine_hours_group)
                    self.assertEqual(len(presentations), 6)
                    self.assertEqual(renderer._timer_clock_bitmap.width, 64)
                    self.assertEqual(renderer._timer_clock_grid.x, 191)

    def test_kitchen_timer_renders_its_clock_label_without_oven_heat(self):
        class Group(list):
            pass

        class Bitmap:
            def __init__(self, width, height, count):
                self.width, self.height, self.count = width, height, count
                self.data = {}

            def __setitem__(self, pos, color):
                x, y = pos
                if not (0 <= x < self.width and 0 <= y < self.height):
                    raise AssertionError("bitmap write out of bounds")
                self.data[pos] = color

            def fill(self, color):
                self.data.clear()

        class Palette(list):
            def __init__(self, count):
                super().__init__([0] * count)

            def make_transparent(self, index):
                pass

        class Grid:
            def __init__(self, bitmap, pixel_shader=None, x=0, y=0):
                self.bitmap, self.pixel_shader = bitmap, pixel_shader
                self.x, self.y = x, y

        fake_displayio = types.SimpleNamespace(
            Group=Group, Bitmap=Bitmap, Palette=Palette, TileGrid=Grid)
        sys.modules.setdefault("board", types.SimpleNamespace(GP0=0))
        with patch.dict(sys.modules, {"displayio": fake_displayio}):
            import display
            renderer = display.MatrixDisplay.__new__(display.MatrixDisplay)
            renderer.display = types.SimpleNamespace(root_group=None)
            renderer.font = object()
            renderer.label_type = lambda *_args, **kwargs: types.SimpleNamespace(**kwargs)
            renderer._present = lambda group: setattr(renderer.display, "root_group", group)
            renderer._refresh = lambda *_args: True

            renderer._show_alexa_timer({
                "kind": "alexa_timer", "theme": "kitchen",
                "remaining_seconds": 180, "state": "running",
            }, 0)
            kitchen_group = renderer.display.root_group
            labels = [item for item in kitchen_group if hasattr(item, "text")]
            self.assertEqual([(item.text, item.x, item.y) for item in labels],
                             [("Kitchen Timer", 42, 11)])
            self.assertEqual(renderer._oven_waves, [])
            self.assertTrue(renderer._timer_clock_bitmap.data)

            renderer._show_alexa_timer({
                "kind": "alexa_timer", "theme": "cooking",
                "remaining_seconds": 180, "state": "running",
            }, 1)
            from timer_visuals import (
                OVEN_LABEL_ROWS, OVEN_LABEL_SCALE, OVEN_SYMBOLS,
                oven_label_position,
            )
            oven_group = renderer.display.root_group
            self.assertFalse(any(hasattr(item, "text") for item in oven_group))
            label_width = len(OVEN_LABEL_ROWS[0]) * OVEN_LABEL_SCALE
            label_height = len(OVEN_LABEL_ROWS) * OVEN_LABEL_SCALE
            wordmarks = [item for item in oven_group
                         if hasattr(item, "bitmap")
                         and (item.bitmap.width, item.bitmap.height)
                         == (label_width, label_height)]
            self.assertEqual(len(wordmarks), 1)
            wordmark = wordmarks[0]
            self.assertEqual((wordmark.x, wordmark.y),
                             oven_label_position(clock_layout("03")[0]))
            expected = {
                (x * OVEN_LABEL_SCALE + dx, y * OVEN_LABEL_SCALE + dy):
                    OVEN_SYMBOLS[char]
                for y, row in enumerate(OVEN_LABEL_ROWS)
                for x, char in enumerate(row) if char != "."
                for dx in range(OVEN_LABEL_SCALE)
                for dy in range(OVEN_LABEL_SCALE)
            }
            self.assertEqual(wordmark.bitmap.data, expected)
            self.assertEqual(len(renderer._oven_waves), 3)
            renderer._show_alexa_timer({
                "kind": "alexa_timer", "theme": "cooking",
                "remaining_seconds": 119, "state": "running",
            }, 1.5)
            self.assertIs(renderer.display.root_group, oven_group)
            self.assertIn(wordmark, oven_group)

            renderer._show_alexa_timer({
                "kind": "alexa_timer", "theme": "cooking",
                "remaining_seconds": 119, "state": "running",
                "preheat_active": True, "preheat_current": 85,
                "preheat_target": 180,
            }, 2)
            both_group = renderer.display.root_group
            from timer_visuals import (
                oven_preheat_label_scale, oven_preheat_label_position,
                oven_preheat_label_y,
            )
            preheat_label = renderer._oven_preheat_label
            label_scale = oven_preheat_label_scale("85/180C", clock_layout("01")[0])
            self.assertEqual((preheat_label.bitmap.width, preheat_label.bitmap.height),
                             (len("85/180C") * 4 * label_scale, 5 * label_scale))
            self.assertEqual(preheat_label.y, oven_preheat_label_y(label_scale))
            self.assertEqual(preheat_label.x, oven_preheat_label_position(
                "85/180C", clock_layout("01")[0], label_scale))
            self.assertTrue(renderer._timer_clock_bitmap.data)
            self.assertEqual(len(renderer._oven_waves), 3)

            from timer_state import format_minute_countdown
            from timer_visuals import (
                oven_preheat_label_position, oven_preheat_label_text,
            )
            for current, target, remaining in (
                (9, 180, 119), (100, 180, 119), (180, 180, 3540),
                (180, 180, 3600), (180, 180, 99*3600), (180, 180, 100*3600),
            ):
                renderer._show_alexa_timer({
                    "kind": "alexa_timer", "theme": "cooking",
                    "remaining_seconds": remaining, "state": "running",
                    "preheat_active": True, "preheat_current": current,
                    "preheat_target": target,
                }, 2.5)
                text = oven_preheat_label_text(current, target)
                clock_x = clock_layout(format_minute_countdown(remaining))[0]
                label_scale = oven_preheat_label_scale(text, clock_x)
                label = renderer._oven_preheat_label
                self.assertEqual((label.bitmap.width, label.bitmap.height),
                                 (len(text) * 4 * label_scale, 5 * label_scale))
                self.assertEqual(label.x, oven_preheat_label_position(
                    text, clock_x, label_scale))
                self.assertEqual(label.y, oven_preheat_label_y(label_scale))
                self.assertLessEqual(label.x + len(text) * 4 * label_scale + 8,
                                     clock_x)

            renderer._show_alexa_timer({
                "kind": "alexa_timer", "theme": "cooking",
                "remaining_seconds": None, "state": "preheating",
                "preheat_active": True, "preheat_current": 90,
                "preheat_target": 200, "preheat_stale": True,
            }, 3)
            label = renderer._oven_preheat_label
            label_scale = oven_preheat_label_scale("~90/200C", 256)
            self.assertEqual((label.bitmap.width, label.bitmap.height),
                             (len("~90/200C") * 4 * label_scale, 5 * label_scale))
            self.assertEqual(label.x, oven_preheat_label_position(
                "~90/200C", 256, label_scale))
            self.assertEqual(label.y, oven_preheat_label_y(label_scale))
            self.assertIsNone(renderer._timer_clock_bitmap)
            preheat_group = renderer.display.root_group
            positions_before = tuple((tile.x, tile.y) for tile in renderer._oven_waves)
            renderer._show_alexa_timer({
                "kind": "alexa_timer", "theme": "cooking",
                "remaining_seconds": None, "state": "preheating",
                "preheat_active": True, "preheat_current": 90,
                "preheat_target": 200, "preheat_stale": True,
            }, 3.2)
            self.assertIs(renderer.display.root_group, preheat_group)
            self.assertNotEqual(positions_before,
                                tuple((tile.x, tile.y) for tile in renderer._oven_waves))

    @unittest.skipUnless(shutil.which("node"), "Node.js needed for simulator parity")
    def test_multi_timer_simulator_uses_firmware_ceiling_for_fractional_seconds(self):
        from timer_state import format_countdown
        html = (ROOT / "simulator/index.html").read_text()
        start = html.index("    function alexaTimerMultiCountdown(")
        end = html.index("\n    function ", start + 10)
        function = html[start:end]
        values = [59.2, 1.2, 3601.2, 0.01, 0]
        harness = function + "\nprocess.stdout.write(JSON.stringify([" + ",".join(
            "alexaTimerMultiCountdown({})".format(value) for value in values
        ) + "]));\n"
        result = subprocess.run(["node", "-e", harness], capture_output=True,
                                text=True, check=True)
        self.assertEqual(json.loads(result.stdout),
                         [format_countdown(value) for value in values])
        self.assertEqual(format_countdown(1.2), "00:02")
        self.assertEqual(format_countdown(3601.2), "1:00:02")

    @unittest.skipUnless(shutil.which("node"), "Node.js needed for simulator parity")
    def test_simulator_and_firmware_geometry_agree(self):
        html = (ROOT / "simulator/index.html").read_text()
        helpers = html[html.index("    const ALEXA_TIMER_THEMES ="):
                       html.index("    function drawCalendarDue(")]
        harness = helpers + """
process.stdout.write(JSON.stringify({
  theme: alexaTimerTheme('child-7'),
  labelledTheme: alexaTimerTheme('first-id',' PaStA '),
  explicitLabelTheme: alexaTimerTheme('timer-id','STARS'),
  clock: alexaTimerClockLayout('00:00'),
  rocket: alexaTimerFinishPose('rocket',1.5),
  race: alexaTimerFinishPose('race',1.5),
  gardenIndex: alexaTimerBackgroundIndex('caterpillar',8,28),
  accents: alexaTimerAccentPositions('rocket',1),
  iconSize: alexaTimerActorSize('race',1),
  caterSize: alexaTimerActorSize('caterpillar',0),
  actorAtFinish: alexaTimerActorPosition('rocket',195,173,true,3,7,0)
}));
"""
        result = subprocess.run(["node", "-e", harness], capture_output=True,
                                text=True, check=True)
        values = json.loads(result.stdout)
        self.assertEqual(values["theme"], theme_for_timer("child-7"))
        self.assertEqual(values["theme"], "race")
        self.assertEqual(values["labelledTheme"],
                         theme_for_timer("first-id", "Pasta"))
        self.assertEqual(values["explicitLabelTheme"], "stars")
        self.assertEqual(values["labelledTheme"], theme_for_timer("second-id", "pasta"))
        self.assertEqual(values["explicitLabelTheme"], theme_for_timer("other-id", "stars"))
        x, y, scale, _ = clock_layout("00:00")
        self.assertEqual(values["clock"], {"x": x, "y": y, "scale": scale})
        self.assertEqual(values["rocket"],
                         {"rotation": 3, "dy": finish_pose("rocket", 1.5)[2]})
        self.assertEqual(values["race"],
                         {"rotation": 0, "dy": finish_pose("race", 1.5)[2]})
        self.assertEqual(values["gardenIndex"], background_index("caterpillar",8,28))
        self.assertEqual(values["accents"], [list(pt) for pt in accent_positions("rocket",1)])
        self.assertEqual(values["iconSize"], list(actor_size("race",1)))
        self.assertEqual(values["caterSize"], list(actor_size("caterpillar",0)))
        self.assertEqual(values["actorAtFinish"],
                         list(actor_position("rocket",195,173,complete=True,
                                             turns=3,vertical_offset=7)))


if __name__ == "__main__":
    unittest.main()
