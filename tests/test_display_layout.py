import sys
import types
import unittest
from datetime import datetime, timezone
from unittest import mock


sys.modules.setdefault("board", types.SimpleNamespace(GP0=0))

import display as led_display
import matrix_config as rail_config
from flash_events import assistant_message_page


class FakePixels:
    def __init__(self):
        self.shown = 0

    def fill(self, color):
        del color

    def show(self):
        self.shown += 1

    def __setitem__(self, key, value):
        del key, value


class CapturingFixture(led_display.FixtureDisplay):
    def __init__(self):
        self.pixels = None
        self.drawn = []

    def _text(self, value, x, y, color):
        self.drawn.append((str(value), int(x), int(y), color))

    def _text_scaled(self, value, x, y, color, scale=1):
        self._text(value, x, y, color)


class CapturingGroup(list):
    def __init__(self, *, scale=1, x=0, y=0):
        super().__init__()
        self.scale = scale
        self.x = x
        self.y = y
        self.hidden = False


class CapturingBitmap:
    def __init__(self, width, height, colors):
        self.width, self.height, self.colors = width, height, colors

    def __setitem__(self, key, value):
        del key, value

    def fill(self, value):
        del value


class CapturingPalette:
    def __init__(self, count):
        self.values = [None] * count

    def __setitem__(self, key, value):
        self.values[key] = value

    def make_transparent(self, index):
        del index


class CapturingTileGrid:
    def __init__(self, bitmap, pixel_shader, x=0, y=0):
        self.bitmap = bitmap
        self.pixel_shader = pixel_shader
        self.x, self.y = x, y
        self.flip_x = False


class CapturingLabel:
    def __init__(self, font, **kwargs):
        del font
        self.__dict__.update(kwargs)


def weekly_days():
    icons = ("clear_day", "partly_cloudy_day", "cloudy", "rain", "fog", "snow", "storm")
    weekdays = ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")
    return [
        {
            "date": "2026-10-{:02d}".format(4 + index),
            "weekday": weekdays[index],
            "temperature_max_c": 16 - index,
            "temperature_min_c": 9 - index,
            "weather_code": index,
            "icon": icons[index],
        }
        for index in range(7)
    ]



def today_blocks():
    icons = ("clear_day", "cloudy", "partly_cloudy_day", "clear_night", "rain", "cloudy")
    return [
        {
            "label": label,
            "temperature_c": 10 + index,
            "weather_code": index,
            "icon": icons[index],
        }
        for index, label in enumerate(("Now", "2pm", "6pm", "10pm", "2am", "6am"))
    ]


class DisplayLayoutTests(unittest.TestCase):
    def setUp(self):
        self._scene_diagnostics_enabled = led_display.MATRIX_SCENE_DIAGNOSTICS_ENABLED
        led_display.MATRIX_SCENE_DIAGNOSTICS_ENABLED = True

    def tearDown(self):
        led_display.MATRIX_SCENE_DIAGNOSTICS_ENABLED = self._scene_diagnostics_enabled

    def test_retained_display_memory_counts_shared_bitmap_once_with_row_padding(self):
        class Bitmap:
            def __init__(self):
                self.width = 1
                self.height = 32
                self.bits_per_value = 1

        class Palette:
            def make_transparent(self, index):
                del index

        class TileGrid:
            def __init__(self, bitmap, pixel_shader):
                self.bitmap = bitmap
                self.pixel_shader = pixel_shader

        class Group(list):
            pass

        cache_names = (
            "_ENERGY_ICON_ASSETS", "_BLACK_MASK_ASSETS", "_TIMER_SPRITE_ASSETS",
            "_WEATHER_ICON_ASSETS", "_CHRISTMAS_SLEIGH_ASSET",
        )
        previous_caches = {name: getattr(led_display, name) for name in cache_names}
        try:
            bitmap = Bitmap()
            palette = Palette()
            root = Group((TileGrid(bitmap, palette),))
            led_display._ENERGY_ICON_ASSETS = ((bitmap, palette, 127),)
            led_display._BLACK_MASK_ASSETS = {}
            led_display._TIMER_SPRITE_ASSETS = {}
            led_display._WEATHER_ICON_ASSETS = {}
            led_display._CHRISTMAS_SLEIGH_ASSET = None

            display = object.__new__(led_display.MatrixDisplay)
            display.label_type = CapturingLabel
            display.display = types.SimpleNamespace(root_group=root)
            display._static_group = root

            stats = display.retained_display_memory()

            self.assertEqual(stats, {
                "display_objects": 4,
                "groups": 1,
                "labels": 0,
                "tilegrids": 1,
                "bitmaps": 1,
                "palettes": 1,
                "bitmap_payload_bytes": 128,
            })
        finally:
            for name, value in previous_caches.items():
                setattr(led_display, name, value)

    def test_scene_diagnostics_disabled_skips_owner_walk_but_keeps_eviction(self):
        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=None)
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)
        display._retained_scene_groups = mock.Mock(
            side_effect=AssertionError("detailed owner walk must be disabled")
        )

        with mock.patch.object(led_display, "MATRIX_SCENE_DIAGNOSTICS_ENABLED", False):
            evicted = display.evict_inactive_scenes([])

        self.assertEqual(evicted, ())
        self.assertFalse(hasattr(display, "_scene_lifecycle_owner_ids"))
        self.assertFalse(hasattr(display, "_scene_lifecycle_builds"))
        display.discard_prepared_rail_scene.assert_called_once_with(
            reason="inactive_screen"
        )

    def test_electricity_layout_cycles_today_and_week_views(self):
        screen = {"duration_seconds": 10, "costs_include_standing_charge": True}
        self.assertEqual(led_display._electricity_layout(screen, 0)[0][0], "TODAY COST")
        self.assertEqual(led_display._electricity_layout(screen, 5)[0][0], "THIS WEEK COST")
        self.assertEqual(led_display._electricity_layout(screen, 10)[0][0], "TODAY COST")

    def test_electricity_layout_distinguishes_zero_partial_and_stale(self):
        now = 1791392400
        screen = dict(power_w=0, today_kwh=12.18, week_kwh=None,
                      power_at="2026-10-07T17:00:00Z", history_at="2026-10-07T16:00:00Z",
                      power_w_status="ok", today_kwh_status="partial", week_kwh_status="unavailable",
                      today_electricity_cost_gbp=4.25, today_electricity_cost_status="partial",
                      today_electricity_cost_at="2026-10-07T16:00:00Z",
                      today_gas_cost_gbp=None, today_gas_cost_status="unavailable",
                      today_gas_cost_at=None)
        layout = led_display._electricity_layout(screen, now, view="today")
        self.assertEqual([row[0] for row in layout],
                         ["TODAY USAGE", "NOW 0.00kW", "", "£4.25", "N/A", "?"])
        self.assertEqual(layout[2][1], 0xFFAA00)
        later = led_display._electricity_layout(screen, now + 10801, view="today")
        self.assertEqual(later[1][0], "NOW 0.00kW")
        self.assertEqual(later[2][0], "")
        self.assertEqual(later[3][1], 0xFFAA00)
        week = led_display._electricity_layout(screen, now, view="week")
        self.assertEqual(week[0][0], "THIS WEEK USAGE")
        for text, _, x, y, scale in layout + later + week:
            self.assertLessEqual(x + len(text) * 6 * scale, 256)
            self.assertLessEqual(y + 7 * scale + 1, 32)

    def test_electricity_now_shows_hourly_pounds_without_source_time(self):
        now = 1791392400
        screen = dict(costs_include_standing_charge=True, power_w=3173, power_w_status="ok",
                      power_at="2026-10-07T17:00:00Z", power_cost_gbp_per_hour=0.919535)
        heading, power, *_ = led_display._electricity_layout(screen, now, view="today")
        self.assertEqual(power[0], "NOW 3.17kW £0.92/h")
        self.assertGreater(power[2], heading[2] + len(heading[0]) * 6)
        self.assertLessEqual(power[2] + len(power[0]) * 6, 256)
        self.assertEqual(led_display._electricity_layout(screen, now + 301, view="today")[1][1], 0xFFAA00)
        screen.update(power_w=0, power_cost_gbp_per_hour=0)
        self.assertEqual(led_display._electricity_layout(screen, now, view="today")[1][0],
                         "NOW 0.00kW £0.00/h")
        screen["power_cost_gbp_per_hour"] = None
        self.assertEqual(led_display._electricity_layout(screen, now, view="today")[1][0], "NOW 0.00kW £?/h")

    def test_energy_icons_and_cost_columns_fit(self):
        pixels = list(led_display._electricity_icon_pixels())
        self.assertEqual({color for _, _, color in pixels}, {0xFFFF00, 0x00AAFF})
        for x, y, color in pixels:
            left = 4 if color == 0xFFFF00 else 132
            self.assertTrue(left <= x < left + 20)
            self.assertTrue(9 <= y < 29)
        now = 1791392400
        stamp = "2026-10-07T17:00:00Z"
        screen = dict(power_w=0, power_w_status="ok", power_at=stamp)
        for period in ("today", "week"):
            for fuel in ("electricity", "gas"):
                screen[period + "_" + fuel + "_cost_gbp"] = 9999.99
                screen[period + "_" + fuel + "_cost_status"] = "ok"
                screen[period + "_" + fuel + "_cost_at"] = stamp
            layout = led_display._electricity_layout(screen, now, view=period)
            for text, _, x, y, scale in layout[-4:]:
                self.assertGreaterEqual(x, 28 if x < 128 else 156)
                self.assertLessEqual(x + len(text) * 6 * scale, 128 if x < 128 else 256)
                self.assertLessEqual(y + 7 * scale + 1, 32)
            self.assertEqual(layout[-1][0], "£9999.99")
            self.assertEqual(layout[-1][4], 2)
        screen["today_electricity_cost_status"] = "partial"
        self.assertEqual(led_display._electricity_layout(screen, now, view="today")[-4][0], "PART")

    def test_energy_icon_assets_are_cropped_and_preserve_exact_pixels(self):
        expected = {}
        for x, y, color in led_display._electricity_icon_pixels():
            index = 0 if color == 0xFFFF00 else 1
            expected.setdefault(index, set()).add((x - led_display.ENERGY_FUEL_ICONS[index][0], y - 9))

        for index in range(2):
            with self.subTest(icon=index):
                self.assertEqual(set(led_display._energy_icon_pixels_local(index)), expected[index])
                self.assertTrue(all(0 <= x < 20 and 0 <= y < 20
                                    for x, y in led_display._energy_icon_pixels_local(index)))

    def test_energy_icon_assets_are_shared_and_keep_independent_palettes(self):
        class Bitmap:
            def __init__(self, width, height, depth):
                self.width, self.height, self.depth = width, height, depth
                self.pixels = {}

            def __setitem__(self, point, value):
                self.pixels[point] = value

        class Palette:
            def __init__(self, size):
                self.colors = [None] * size
                self.transparent = None

            def __setitem__(self, index, value):
                self.colors[index] = value

            def make_transparent(self, index):
                self.transparent = index

        fake_displayio = types.SimpleNamespace(Bitmap=Bitmap, Palette=Palette)
        old_assets = led_display._ENERGY_ICON_ASSETS
        try:
            led_display._ENERGY_ICON_ASSETS = None
            first = led_display._energy_icon_assets(fake_displayio)
            again = led_display._energy_icon_assets(fake_displayio)
            self.assertIs(first, again)
            self.assertEqual([(bitmap.width, bitmap.height, bitmap.depth) for bitmap, _, _ in first],
                             [(20, 20, 2), (20, 20, 2)])
            for index, (bitmap, palette, x) in enumerate(first):
                self.assertEqual(x, led_display.ENERGY_FUEL_ICONS[index][0])
                self.assertEqual(palette.colors[1], led_display.ENERGY_FUEL_ICONS[index][1])
                self.assertEqual(palette.transparent, 0)
                self.assertEqual({point for point, value in bitmap.pixels.items() if value == 1},
                                 set(led_display._energy_icon_pixels_local(index)))
        finally:
            led_display._ENERGY_ICON_ASSETS = old_assets

    def test_black_mask_assets_share_geometry_with_a_fixed_cache_bound(self):
        class Bitmap:
            def __init__(self, width, height, depth):
                self.width, self.height, self.depth = width, height, depth

        class Palette:
            def __init__(self, size):
                self.colors = [None] * size

            def __setitem__(self, index, value):
                self.colors[index] = value

        fake_displayio = types.SimpleNamespace(Bitmap=Bitmap, Palette=Palette)
        old_assets = led_display._BLACK_MASK_ASSETS
        try:
            led_display._BLACK_MASK_ASSETS = {}
            first = led_display._black_mask_asset(fake_displayio, 256, 8)
            self.assertIs(first, led_display._black_mask_asset(fake_displayio, 256, 8))
            self.assertEqual((first[0].width, first[0].height, first[0].depth), (256, 8, 2))
            self.assertEqual(first[1].colors, [0x000000, 0x000000])
            for size in range(led_display._BLACK_MASK_ASSET_LIMIT):
                led_display._black_mask_asset(fake_displayio, size + 1, 3)
            self.assertEqual(len(led_display._BLACK_MASK_ASSETS), led_display._BLACK_MASK_ASSET_LIMIT)
            uncached = led_display._black_mask_asset(fake_displayio, 999, 3)
            self.assertNotIn((999, 3), led_display._BLACK_MASK_ASSETS)
            self.assertIsNot(uncached, led_display._black_mask_asset(fake_displayio, 999, 3))
        finally:
            led_display._BLACK_MASK_ASSETS = old_assets

    def test_timer_sprite_assets_share_immutable_art_and_isolate_palette_variants(self):
        class Bitmap:
            def __init__(self, width, height, depth):
                self.width, self.height, self.depth = width, height, depth
                self.pixels = {}

            def __setitem__(self, point, value):
                self.pixels[point] = value

        class Palette:
            def __init__(self, size):
                self.colors = [None] * size
                self.transparent = None

            def __setitem__(self, index, value):
                self.colors[index] = value

            def make_transparent(self, index):
                self.transparent = index

        fake_displayio = types.SimpleNamespace(Bitmap=Bitmap, Palette=Palette)
        old_assets = led_display._TIMER_SPRITE_ASSETS
        try:
            led_display._TIMER_SPRITE_ASSETS = {}
            sprite = led_display._timer_sprite_asset(
                fake_displayio, (".A", "AA"), (0, 0xFFFFFF), {".": 0, "A": 1}, 2
            )
            same = led_display._timer_sprite_asset(
                fake_displayio, [".A", "AA"], [0, 0xFFFFFF], {"A": 1, ".": 0}, 2
            )
            other_palette = led_display._timer_sprite_asset(
                fake_displayio, (".A", "AA"), (0, 0xFFAA00), {".": 0, "A": 1}, 2
            )
            self.assertIs(sprite, same)
            self.assertIsNot(sprite[1], other_palette[1])
            self.assertEqual(sprite[1].colors, [0, 0xFFFFFF])
            self.assertEqual(other_palette[1].colors, [0, 0xFFAA00])
            self.assertEqual(sprite[0].width, 4)
            self.assertEqual(sprite[0].height, 4)
            self.assertEqual(len(led_display._TIMER_SPRITE_ASSETS), 2)
            for index in range(led_display._TIMER_SPRITE_ASSET_LIMIT):
                led_display._timer_sprite_asset(
                    fake_displayio, ("A" * (index + 1),), (0, 0xFFFFFF),
                    {"A": 1}, 1,
                )
            self.assertEqual(len(led_display._TIMER_SPRITE_ASSETS),
                             led_display._TIMER_SPRITE_ASSET_LIMIT)
        finally:
            led_display._TIMER_SPRITE_ASSETS = old_assets

    def test_weather_icons_share_exact_indexed_geometry_with_stale_variant_palette(self):
        class Bitmap:
            def __init__(self, width, height, depth):
                self.width, self.height, self.depth = width, height, depth
                self.pixels = {}

            def __setitem__(self, point, value):
                self.pixels[point] = value

        class Palette:
            def __init__(self, size):
                self.colors = [None] * size
                self.transparent = None

            def __setitem__(self, index, value):
                self.colors[index] = value

            def make_transparent(self, index):
                self.transparent = index

        fake_displayio = types.SimpleNamespace(Bitmap=Bitmap, Palette=Palette)
        old_assets = led_display._WEATHER_ICON_ASSETS
        try:
            led_display._WEATHER_ICON_ASSETS = {}
            rows = led_display._weather_sprite_rows("sunny")
            fresh = led_display._weather_icon_asset(fake_displayio, rows, False)
            again = led_display._weather_icon_asset(fake_displayio, rows, False)
            stale = led_display._weather_icon_asset(fake_displayio, rows, True)
            self.assertIs(fresh, again)
            self.assertIsNot(fresh[1], stale[1])
            self.assertEqual((fresh[0].width, fresh[0].height, fresh[0].depth), (14, 14, 9))
            self.assertEqual(fresh[1].colors[1], led_display._weather_sprite_color("Y", False))
            self.assertEqual(stale[1].colors[1], led_display._weather_sprite_color("Y", True))
            self.assertEqual(fresh[1].transparent, 0)
            expected = {
                (x, y): led_display.WEATHER_SPRITE_CHAR_INDEX[pixel]
                for y, row in enumerate(rows) for x, pixel in enumerate(row)
            }
            self.assertEqual(fresh[0].pixels, expected)
            for index in range(led_display._WEATHER_ICON_ASSET_LIMIT):
                first_row = "".join("Y" if index & (1 << bit) else "." for bit in range(6)) + "." * 8
                variant = (first_row,) + ("." * 14,) * 13
                led_display._weather_icon_asset(fake_displayio, variant)
            self.assertEqual(len(led_display._WEATHER_ICON_ASSETS),
                             led_display._WEATHER_ICON_ASSET_LIMIT)
        finally:
            led_display._WEATHER_ICON_ASSETS = old_assets

    def test_christmas_sleigh_art_is_shared_between_independent_scene_tiles(self):
        class Bitmap:
            def __init__(self, width, height, depth):
                self.width, self.height, self.depth = width, height, depth
                self.pixels = {}

            def __setitem__(self, point, value):
                self.pixels[point] = value

        class Palette:
            def __init__(self, size):
                self.colors = [None] * size
                self.transparent = None

            def __setitem__(self, index, value):
                self.colors[index] = value

            def make_transparent(self, index):
                self.transparent = index

        old_asset = led_display._CHRISTMAS_SLEIGH_ASSET
        try:
            led_display._CHRISTMAS_SLEIGH_ASSET = None
            fake_displayio = types.SimpleNamespace(Bitmap=Bitmap, Palette=Palette)
            first = led_display._christmas_sleigh_asset(fake_displayio)
            second = led_display._christmas_sleigh_asset(fake_displayio)
            self.assertIs(first, second)
            self.assertEqual((first[0].width, first[0].height),
                             (led_display.CHRISTMAS_SLEIGH_WIDTH,
                              led_display.CHRISTMAS_SLEIGH_HEIGHT))
            self.assertGreater(len(first[0].pixels), 0)
            self.assertEqual(first[1].transparent, 0)
            red = led_display.CHRISTMAS_SLEIGH_PALETTE["R"]
            self.assertEqual(first[1].colors[1], (red[0] << 16) | (red[1] << 8) | red[2])
        finally:
            led_display._CHRISTMAS_SLEIGH_ASSET = old_asset

    def test_football_live_updates_do_not_invalidate_name_art_key(self):
        display = object.__new__(led_display.MatrixDisplay)
        class ScoreBitmap:
            width = 40
            height = 16

            def __init__(self):
                self.fills = 0
                self.pixels = {}

            def fill(self, value):
                self.fills += 1
                self.pixels.clear()

            def __setitem__(self, point, value):
                self.pixels[point] = value

        class Label:
            text = "72"
            x = 0
            y = 5

        class Glyph:
            width = 1
            height = 1

            class Bitmap:
                def __getitem__(self, point):
                    del point
                    return 1

            bitmap = Bitmap()

        class Font:
            def __init__(self):
                self.loaded = []

            def load_glyphs(self, value):
                self.loaded.append(value)

            def get_glyph(self, _code):
                return Glyph()

        display.font = Font()
        screen = {
            "status": "IN", "team_key": "arsenal", "team_name": "Arsenal",
            "opponent_long_name": "Chelsea", "team_homeaway": "home",
            "home_team": "Arsenal", "away_team": "Chelsea",
            "clock": "72", "home_score": 1, "away_score": 0,
        }
        team_color = led_display.FOOTBALL_TEAM_COLORS.get("arsenal")
        scene = {"key": (
            "IN", "arsenal", "Arsenal", "Chelsea", None, "home", None,
            "Arsenal", "Chelsea", team_color,
        ), "clock_label": Label(), "score_palette": [0, 0xFFFFFF],
            "score_bitmap": ScoreBitmap(), "score_text": "1-0"}

        first = display._set_football_content(scene, screen, (), [1, 2, 3, 4])
        screen.update(clock="73", home_score=2, away_score=0, goal_flash_active=True)
        second = display._set_football_content(
            scene, screen, (), [1, 2, 3, 0xFF3300], phase=0.25
        )

        self.assertTrue(first)
        self.assertTrue(second)
        self.assertEqual(display.font.loaded, ["2-0"])
        self.assertEqual(scene["clock_label"].text, "73")
        self.assertEqual(scene["score_text"], "2-0")
        self.assertEqual(scene["score_palette"][1], 0xFF3300)
        self.assertEqual(scene["score_bitmap"].fills, 1)
        self.assertEqual(scene["key"], (
            "IN", "arsenal", "Arsenal", "Chelsea", None, "home", None,
            "Arsenal", "Chelsea", team_color,
        ))

    def test_consecutive_football_fixture_pushes_reuse_both_scene_slots(self):
        class Group:
            def __init__(self):
                self.children = []
                self.hidden = False
                self.x = 0

            def append(self, child):
                self.children.append(child)

        class Bitmap:
            def __init__(self, *args):
                self.args = args

        class BallGrid:
            bitmap = None

        class Label:
            text = ""
            x = 0

        def make_scene():
            return {
                "group": Group(), "due_group": Group(), "countdown": Label(),
                "ball_grid": BallGrid(), "frame": -1,
                "content_signature": None,
            }

        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=None)
        display._football_group = None
        display._football_current = None
        display._football_screen_id = None
        display._football_previous_phase = None
        display._football_previous_animation_speed = None
        display._football_outgoing = None
        slots = (make_scene(), make_scene())
        created = []

        def new_scene():
            scene = slots[len(created)]
            created.append(scene)
            return scene

        display._new_football_scene = new_scene
        display._set_football_content = mock.Mock(return_value=True)
        display._animation_class = mock.Mock(return_value="football")
        display._record_animation_update = mock.Mock()
        display._refresh = mock.Mock(return_value=True)

        def present(group):
            display.display.root_group = group

        display._present = present
        fake_displayio = types.SimpleNamespace(Group=Group, Bitmap=Bitmap)
        with mock.patch.dict(sys.modules, {"displayio": fake_displayio}), \
                mock.patch.object(led_display, "draw_football_rolling_indexed"), \
                mock.patch.object(led_display, "football_screen_lines", return_value=[]), \
                mock.patch.object(led_display, "football_due_in", return_value="DUE"), \
                mock.patch.object(led_display, "football_countdown_x", return_value=0):
            first = {"id": "fixture-a", "status": "PRE", "animation_speed": 64}
            second = {"id": "fixture-b", "status": "PRE", "animation_speed": 64}
            third = {"id": "fixture-c", "status": "PRE", "animation_speed": 64}

            display._show_football(first, 5.0, 1000)
            self.assertIs(display._football_current, slots[0])

            display._show_football(second, 0.0, 1001)
            self.assertIs(display._football_current, slots[1])
            self.assertIs(display._football_outgoing, slots[0])
            self.assertFalse(slots[0]["group"].hidden)
            self.assertFalse(slots[1]["group"].hidden)

            display._show_football(third, 0.0, 1002)
            self.assertIs(display._football_current, slots[0])
            self.assertIsNone(display._football_outgoing)
            self.assertFalse(slots[0]["group"].hidden)
            self.assertTrue(slots[1]["group"].hidden)
            self.assertIs(display._football_slots[0], slots[0])
            self.assertIs(display._football_slots[1], slots[1])

    def test_inactive_scene_eviction_keeps_scheduled_and_visible_scene_owners(self):
        display = object.__new__(led_display.MatrixDisplay)
        visible_weather = object()
        stale_weather = object()
        scheduled_todoist = object()
        inactive_timer = object()
        inactive_christmas = object()
        display.display = types.SimpleNamespace(root_group=visible_weather)
        display._weather_groups = {
            "weather_today": visible_weather,
            "weather_weekly": stale_weather,
        }
        display._weather_keys = {"weather_today": "keep", "weather_weekly": "drop"}
        display._todoist_group = scheduled_todoist
        display._todoist_rows = []
        display._todoist_events = ("large",)
        display._timer_group = inactive_timer
        display._timer_scene_key = ("expired",)
        display._christmas_group = inactive_christmas
        display._christmas_snow_grid = object()
        display._christmas_snow_bitmap = object()
        display._christmas_countdown = object()
        display._christmas_days = 8
        display._christmas_flakes = []
        display._christmas_snow_visible = True
        display._christmas_intro_group = object()
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        evicted = display.evict_inactive_scenes([
            {"kind": "weather_today"},
            {"kind": "calendar_agenda", "source": "todoist"},
        ])

        self.assertIn("weather:weather_weekly", evicted)
        self.assertIn("alexa_timer", evicted)
        self.assertIn("christmas", evicted)
        self.assertIn("christmas_intro", evicted)
        self.assertIs(display._weather_groups["weather_today"], visible_weather)
        self.assertNotIn("weather_weekly", display._weather_groups)
        self.assertEqual(display._weather_keys, {"weather_today": "keep"})
        self.assertIs(display._todoist_group, scheduled_todoist)
        self.assertIsNone(display._timer_group)
        self.assertIsNone(display._timer_scene_key)
        self.assertIsNone(display._christmas_group)
        self.assertIsNone(display._christmas_intro_group)
        display.discard_prepared_rail_scene.assert_called_once_with(reason="inactive_screen")

    def test_scene_eviction_keeps_paired_intro_and_both_live_football_slots(self):
        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=None)
        tracker = object()
        christmas_intro = object()
        football_root = object()
        football_slots = ({"group": object()}, {"group": object()})
        display._christmas_group = tracker
        display._christmas_intro_group = christmas_intro
        display._football_group = football_root
        display._football_slots = football_slots
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        display.evict_inactive_scenes([
            {"kind": "christmas_tracker_intro"},
            {"kind": "football_score"},
        ])
        self.assertIs(display._christmas_group, tracker)
        self.assertIs(display._christmas_intro_group, christmas_intro)
        display.evict_inactive_scenes([{"kind": "football_score"}])
        self.assertIs(display._football_group, football_root)
        self.assertIs(display._football_slots, football_slots)

    def test_each_intro_pair_is_kept_when_only_its_partner_is_active(self):
        pairs = (
            ("steam_train_intro", "rail_combined", "_steam_train_group"),
            ("bus_intro", "bus_departures", "_bus_intro_group"),
            ("bus_intro", "bus_departures_combined", "_bus_intro_group"),
            ("christmas_tracker_intro", "christmas_tracker", "_christmas_intro_group"),
            ("scouts_intro", "scouts_next_events", "_scouts_intro_group"),
        )
        for intro_kind, partner_kind, owner_name in pairs:
            with self.subTest(intro=intro_kind, partner=partner_kind):
                display = object.__new__(led_display.MatrixDisplay)
                display.display = types.SimpleNamespace(root_group=None)
                intro_group = object()
                setattr(display, owner_name, intro_group)
                display.discard_prepared_rail_scene = mock.Mock(return_value=False)

                evicted = display.evict_inactive_scenes([{"kind": partner_kind}])

                self.assertNotIn(intro_kind, evicted)
                self.assertIs(getattr(display, owner_name), intro_group)

    def test_timer_scene_stays_pinned_while_active_and_releases_after_completion(self):
        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=None)
        timer_group = object()
        timer_bitmap = object()
        multi_timer_group = object()
        multi_timer_bitmap = object()
        display._timer_group = timer_group
        display._multi_timer_group = multi_timer_group
        display._multi_timer_bitmap = multi_timer_bitmap
        display._multi_timer_key = 3
        display._multi_timer_cache = [object(), None, object()]
        display._timer_scene_key = ("kitchen", "timer-1")
        display._timer_clock_bitmap = timer_bitmap
        display._timer_actor_frames = [object(), object()]
        display._timer_markers = [object()]
        display._timer_accents = [object()]
        display._oven_preheat_current = 42
        display._oven_preheat_target = 200
        display._oven_preheat_stale = False
        display._oven_preheat_text = "42/200°"
        display._oven_preheat_label = object()
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        evicted_while_active = display.evict_inactive_scenes(
            [], pinned_kinds=("alexa_timer",)
        )

        self.assertNotIn("alexa_timer", evicted_while_active)
        self.assertIs(display._timer_group, timer_group)
        self.assertIs(display._multi_timer_group, multi_timer_group)
        self.assertIn(multi_timer_group, display._retained_scene_groups())
        self.assertIs(display._timer_clock_bitmap, timer_bitmap)
        self.assertEqual(len(display._timer_actor_frames), 2)

        evicted_after_completion = display.evict_inactive_scenes([])

        self.assertIn("alexa_timer", evicted_after_completion)
        self.assertIsNone(display._timer_group)
        self.assertIsNone(display._multi_timer_group)
        self.assertIsNone(display._multi_timer_bitmap)
        self.assertIsNone(display._multi_timer_key)
        self.assertEqual(display._multi_timer_cache, [])
        self.assertIsNone(display._timer_scene_key)
        self.assertIsNone(display._timer_clock_bitmap)
        self.assertEqual(display._timer_actor_frames, [])
        self.assertEqual(display._timer_markers, [])
        self.assertEqual(display._timer_accents, [])
        self.assertIsNone(display._oven_preheat_current)
        self.assertIsNone(display._oven_preheat_target)
        self.assertIsNone(display._oven_preheat_stale)
        self.assertIsNone(display._oven_preheat_text)
        self.assertIsNone(display._oven_preheat_label)

    def test_expired_flash_scene_stays_visible_then_releases(self):
        display = object.__new__(led_display.MatrixDisplay)
        flash_group = object()
        flash_motion = object()
        flash_key = ("message-1", "page-1")
        display.display = types.SimpleNamespace(root_group=None)
        display._flash_group = flash_group
        display._flash_motion = flash_motion
        display._flash_key = flash_key
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        active = display.evict_inactive_scenes([{"kind": "flash"}])
        self.assertNotIn("flash", active)
        self.assertIs(display._flash_group, flash_group)

        display.display.root_group = flash_group
        visible = display.evict_inactive_scenes([])
        self.assertNotIn("flash", visible)
        self.assertIs(display._flash_group, flash_group)

        display.display.root_group = object()
        expired = display.evict_inactive_scenes([])
        self.assertIn("flash", expired)
        self.assertIsNone(display._flash_group)
        self.assertIsNone(display._flash_motion)
        self.assertIsNone(display._flash_key)

    def test_repeated_flash_scene_cycles_do_not_accumulate_scene_owners(self):
        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=None)
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        for cycle in range(20):
            group = object()
            display._flash_group = group
            display._flash_motion = object()
            display._flash_key = ("message-{}".format(cycle),)

            active = display.evict_inactive_scenes([{"kind": "flash"}])
            self.assertNotIn("flash", active)
            self.assertIn(id(group), display._scene_lifecycle_owner_ids)

            display.display.root_group = group
            visible = display.evict_inactive_scenes([])
            self.assertNotIn("flash", visible)
            self.assertIs(display._flash_group, group)

            display.display.root_group = object()
            expired = display.evict_inactive_scenes([])
            self.assertIn("flash", expired)
            self.assertIsNone(display._flash_group)
            self.assertNotIn(id(group), display._scene_lifecycle_owner_ids)

    def test_hp_printer_scene_stays_pinned_then_releases_after_screen_inactive(self):
        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=None)
        group = object()
        content = object()
        bitmap = object()
        palette = object()
        icon = object()
        labels = (object(), object())
        display._hp_printer_group = group
        display._hp_printer_content = content
        display._hp_printer_bitmap = bitmap
        display._hp_printer_palette = palette
        display._hp_printer_icon = icon
        display._hp_printer_labels = labels
        display._hp_printer_key = ("printer", "hp_printer")
        display._hp_printer_paper_height = 6
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        evicted_while_active = display.evict_inactive_scenes([
            {"kind": "hp_printer_flash"},
        ])

        self.assertNotIn("hp_printer", evicted_while_active)
        self.assertIs(display._hp_printer_group, group)
        self.assertIs(display._hp_printer_bitmap, bitmap)

        evicted_after_inactive = display.evict_inactive_scenes([])

        self.assertIn("hp_printer", evicted_after_inactive)
        for name in (
            "_hp_printer_group", "_hp_printer_content", "_hp_printer_bitmap",
            "_hp_printer_palette", "_hp_printer_icon", "_hp_printer_key",
            "_hp_printer_paper_height",
        ):
            self.assertIsNone(getattr(display, name))
        self.assertEqual(display._hp_printer_labels, ())

    def test_new_malden_bus_scene_is_counted_pinned_and_evicted(self):
        display = object.__new__(led_display.MatrixDisplay)
        scene_root = object()
        display.display = types.SimpleNamespace(root_group=None)
        display._new_malden_bus_scene = (("payload", "12:00"), scene_root, [])
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        active = display.evict_inactive_scenes([{
            "kind": "bus_departures_combined", "bus_layout": "new_malden_j_l",
        }])

        self.assertNotIn("new_malden_bus", active)
        self.assertIs(display._new_malden_bus_scene[1], scene_root)
        self.assertIn(id(scene_root), display._scene_lifecycle_owner_ids)

        evicted = display.evict_inactive_scenes([])

        self.assertIn("new_malden_bus", evicted)
        self.assertIsNone(display._new_malden_bus_scene)

    def test_visible_new_malden_bus_scene_survives_inactive_eviction(self):
        display = object.__new__(led_display.MatrixDisplay)
        scene_root = object()
        scene = (("payload", "12:00"), scene_root, [])
        display.display = types.SimpleNamespace(root_group=scene_root)
        display._new_malden_bus_scene = scene
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        evicted = display.evict_inactive_scenes([])

        self.assertNotIn("new_malden_bus", evicted)
        self.assertIs(display._new_malden_bus_scene, scene)
        self.assertIn(id(scene_root), display._scene_lifecycle_owner_ids)

    def test_diagnostic_scene_stays_pinned_while_visible_then_releases(self):
        display = object.__new__(led_display.MatrixDisplay)
        group = object()
        palette = object()
        label = object()
        display.display = types.SimpleNamespace(root_group=group)
        display._diagnostic_group = group
        display._diagnostic_palette = palette
        display._diagnostic_counter_label = label
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        visible = display.evict_inactive_scenes([])

        self.assertNotIn("diagnostic", visible)
        self.assertIn(id(group), display._scene_lifecycle_owner_ids)
        self.assertIs(display._diagnostic_group, group)
        self.assertIs(display._diagnostic_palette, palette)
        self.assertIs(display._diagnostic_counter_label, label)

        display.display.root_group = object()
        inactive = display.evict_inactive_scenes([])

        self.assertIn("diagnostic", inactive)
        self.assertIsNone(display._diagnostic_group)
        self.assertIsNone(display._diagnostic_palette)
        self.assertIsNone(display._diagnostic_counter_label)

    def test_evicted_intro_rebuilds_through_prepare_path_when_reactivated(self):
        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=None)
        previous_group = object()
        display._steam_train_group = previous_group
        display._steam_train_words = "All aboard"
        display._steam_train_speed = 24.0
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        def rebuild(screen):
            display._steam_train_group = object()
            display._steam_train_words = str(screen.get("words") or "")
            display._steam_train_speed = 24.0

        display._build_steam_train_scene = mock.Mock(side_effect=rebuild)
        screen = {"kind": "steam_train_intro", "words": "All aboard"}
        self.assertFalse(display.prepare_intro(screen))

        evicted = display.evict_inactive_scenes([])

        self.assertIn("steam_train_intro", evicted)
        self.assertIsNone(display._steam_train_group)
        self.assertIsNone(display._steam_train_words)

        self.assertTrue(display.prepare_intro(screen))
        display._build_steam_train_scene.assert_called_once_with(screen)
        self.assertIsNotNone(display._steam_train_group)
        self.assertIsNot(display._steam_train_group, previous_group)

    def test_scene_eviction_keeps_visible_static_root(self):
        display = object.__new__(led_display.MatrixDisplay)
        visible = object()
        display.display = types.SimpleNamespace(root_group=visible)
        display._static_group = visible
        display._static_key = ("today", "visible")
        display._static_kind = "today"
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        display.evict_inactive_scenes([])

        self.assertIs(display._static_group, visible)
        self.assertEqual(display._static_key, ("today", "visible"))

    def test_brightness_overlay_moves_without_retaining_previous_root(self):
        class Group:
            def __init__(self):
                self.children = []

            def append(self, child):
                self.children.append(child)

            def remove(self, child):
                self.children.remove(child)

        display = object.__new__(led_display.MatrixDisplay)
        overlay = object()
        old_root = Group()
        new_root = Group()
        display._brightness_overlay = overlay
        display._brightness_overlay_parent = None

        display._attach_brightness_overlay(old_root)
        self.assertIs(display._brightness_overlay_parent, old_root)
        self.assertEqual(old_root.children, [overlay])

        new_root.append(object())
        display._attach_brightness_overlay(new_root, bring_to_front=True)

        self.assertIs(display._brightness_overlay_parent, new_root)
        self.assertEqual(old_root.children, [])
        self.assertIs(new_root.children[-1], overlay)

    def test_visible_today_root_keeps_its_date_animation_state(self):
        display = object.__new__(led_display.MatrixDisplay)
        visible = object()
        palette = [0] * 13
        states = [-1] * 3
        display.display = types.SimpleNamespace(root_group=visible)
        display._static_group = visible
        display._static_key = ("today", "visible")
        display._static_kind = "today"
        display._today_date_palette = palette
        display._today_date_column_states = states
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        display.evict_inactive_scenes([])

        self.assertIs(display._static_group, visible)
        self.assertIs(display._today_date_palette, palette)
        self.assertIs(display._today_date_column_states, states)
        self.assertTrue(display._update_today_date_colors(0.0))
        self.assertTrue(all(state >= 0 for state in states))
        self.assertTrue(any(palette[1:]))

        display.display.root_group = object()
        display.evict_inactive_scenes([])

        self.assertIsNone(display._static_group)
        self.assertIsNone(display._today_date_palette)
        self.assertEqual(display._today_date_column_states, [])

    def test_persistent_today_scene_stays_alive_while_visible_then_releases(self):
        display = object.__new__(led_display.MatrixDisplay)
        root = object()
        palette = [0] * 13
        states = [-1] * 3
        display.display = types.SimpleNamespace(root_group=root)
        display._static_group = None
        display._static_kind = None
        display._today_scene = ("today-key", root, object())
        display._today_date_palette = palette
        display._today_date_column_states = states
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        visible = display.evict_inactive_scenes([])

        self.assertNotIn("today", visible)
        self.assertIs(display._today_scene[1], root)
        self.assertIs(display._today_date_palette, palette)
        self.assertIs(display._today_date_column_states, states)

        display.display.root_group = object()
        inactive = display.evict_inactive_scenes([])

        # The persistent Today owner has no separate eviction counter entry.
        self.assertNotIn("today", inactive)
        self.assertIsNone(display._today_scene)
        self.assertIsNone(display._today_date_palette)
        self.assertEqual(display._today_date_column_states, [])

    def test_persistent_forecast_energy_and_queue_owners_follow_visibility_and_schedule(self):
        display = object.__new__(led_display.MatrixDisplay)
        forecast_root = object()
        electricity_root = object()
        queue_root = object()
        display.display = types.SimpleNamespace(root_group=forecast_root)
        display._weather_scenes = {"weather_weekly": (forecast_root, object())}
        display._weather_keys = {"weather_weekly": "forecast-key"}
        display._electricity_group = electricity_root
        display._electricity_slots = (object(),)
        display._electricity_key = "energy-key"
        display._electricity_label_scales = [1, 2]
        display._queue_scene = (queue_root, object(), object(), object(), object(), ())
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        evicted = display.evict_inactive_scenes([
            {"kind": "electricity"}, {"kind": "theme_park_queues"},
        ])

        self.assertNotIn("forecast:weather_weekly", evicted)
        self.assertNotIn("electricity", evicted)
        self.assertNotIn("theme_park_queues", evicted)
        self.assertIs(display._weather_scenes["weather_weekly"][0], forecast_root)
        self.assertIs(display._electricity_group, electricity_root)
        self.assertIs(display._queue_scene[0], queue_root)

        display.display.root_group = object()
        inactive = display.evict_inactive_scenes([])

        self.assertIn("forecast:weather_weekly", inactive)
        self.assertIn("electricity", inactive)
        self.assertIn("theme_park_queues", inactive)
        self.assertEqual(display._weather_scenes, {})
        self.assertEqual(display._weather_keys, {})
        self.assertIsNone(display._electricity_group)
        self.assertEqual(display._electricity_slots, ())
        self.assertIsNone(display._electricity_key)
        self.assertEqual(display._electricity_label_scales, [])
        self.assertIsNone(display._queue_scene)

    def test_hp_printer_scale_cache_is_released_with_inactive_scene(self):
        display = object.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=object())
        display._hp_printer_group = object()
        display._hp_printer_labels = (object(), object(), object())
        display._hp_printer_label_scales = [1, 2, 2]
        display.discard_prepared_rail_scene = mock.Mock(return_value=False)

        evicted = display.evict_inactive_scenes([])

        self.assertIn("hp_printer", evicted)
        self.assertEqual(display._hp_printer_labels, ())
        self.assertEqual(display._hp_printer_label_scales, [])

    def test_energy_budget_thresholds_use_displayed_pence_and_neutral_amber(self):
        now = 1791392400
        stamp = "2026-10-07T17:00:00Z"
        screen = {
            "duration_seconds": 10, "power_w": 1500, "power_at": stamp,
            "power_w_status": "ok", "_energy_budgets": {
                "daily_electricity_budget_gbp": 5.0, "daily_gas_budget_gbp": 5.0,
                "weekly_electricity_budget_gbp": 5.0, "weekly_gas_budget_gbp": 1.0,
            },
        }
        for period, electricity, gas in (("today", 4.999, 5.01), ("week", 5.01, 0.99)):
            for fuel, value in (("electricity", electricity), ("gas", gas)):
                screen[period + "_" + fuel + "_cost_gbp"] = value
                screen[period + "_" + fuel + "_cost_at"] = stamp
                screen[period + "_" + fuel + "_cost_status"] = "ok"
        today = led_display._electricity_layout(screen, now, view="today")
        self.assertEqual(today[3][1], 0xFFAA00)  # 4.999 displays as £5.00, equal to budget.
        self.assertEqual(today[5][1], 0xFF2020)  # Gas above budget.
        week = led_display._electricity_layout(screen, now, view="week")
        self.assertEqual(week[2][1], 0xFF2020)  # Above budget.
        self.assertEqual(week[4][1], 0x00FF00)  # Gas below budget.
        screen["_energy_budgets"]["weekly_gas_budget_gbp"] = None
        self.assertEqual(led_display._electricity_layout(screen, now, view="week")[4][1], 0xFFAA00)
        screen["today_electricity_cost_status"] = "partial"
        self.assertEqual(led_display._electricity_layout(screen, now, view="today")[3][1], 0xFFAA00)
        self.assertEqual(led_display._electricity_layout(screen, now + 301, view="today")[3][1], 0xFFAA00)

    def test_hp_printer_renderer_reuses_bitmap_during_slide_and_paper_animation(self):
        displayio = types.SimpleNamespace(
            Group=CapturingGroup, Bitmap=CapturingBitmap,
            Palette=CapturingPalette, TileGrid=CapturingTileGrid,
        )
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        display.font = object()
        display.label_type = CapturingLabel
        display.display = types.SimpleNamespace(root_group=None)
        display._attach_brightness_overlay = lambda group: None
        display._refresh = lambda animation_class=None: None
        display._record_animation_update = lambda *args: None
        screen = {
            "id": "hp-flash-unit", "kind": "hp_printer_flash", "total_remaining": 48,
            "monthly_remaining": 0, "monthly_allowance": 50, "rollover_remaining": 48,
            "renewal_date": "2026-11-30", "low_threshold": 40,
            "reason": "printed", "delta_pages": 2, "days_to_cycle": 3,
        }
        with mock.patch.dict(sys.modules, {"displayio": displayio}):
            display._show_hp_printer(screen, 0)
            group, bitmap = display._hp_printer_group, display._hp_printer_bitmap
            entry_x = display._hp_printer_icon.x
            self.assertTrue(display._hp_printer_content.hidden)
            display._show_hp_printer(screen, 2)
        self.assertIs(display._hp_printer_group, group)
        self.assertIs(display._hp_printer_bitmap, bitmap)
        self.assertGreater(entry_x, display._hp_printer_icon.x)
        self.assertEqual(display._hp_printer_icon.x, 0)
        self.assertEqual(display._hp_printer_paper_height, 6)
        self.assertEqual([label.text for label in display._hp_printer_labels],
                         ["HP INSTANT INK", "+2 PRINTED", "MONTHLY", "0",
                          "ROLLOVER", "48", "TOTAL LEFT", "48"])
        self.assertFalse(display._hp_printer_content.hidden)
        self.assertEqual(display._hp_printer_palette.values[1], 0x00AAFF)
        self.assertEqual(display._hp_printer_labels[3].color, 0x40A0FF)
        self.assertEqual(display._hp_printer_labels[5].color, 0xE040D0)
        self.assertEqual(display._hp_printer_labels[7].color, 0x32DC5A)
        self.assertEqual([display._hp_printer_labels[i].scale for i in (3, 5, 7)], [2, 2, 2])

    def test_hp_printer_daily_layout_preserves_unknown_and_warning_states(self):
        screen = {"kind": "hp_printer_flash", "reason": "daily",
                  "days_to_cycle": 23, "monthly_remaining": 0,
                  "rollover_remaining": 35, "total_remaining": 35,
                  "low_threshold": 40}
        layout = led_display._hp_printer_layout(screen)
        self.assertEqual([item[0] for item in layout],
                         ["HP INSTANT INK", "RENEW IN 23D", "MONTHLY", "0",
                          "ROLLOVER", "35", "TOTAL LEFT", "35"])
        self.assertEqual(layout[-1][1], 0xFFAA00)
        self.assertEqual(layout[3][1], 0x40A0FF)
        screen.update(kind="hp_printer", stale=True, monthly_remaining=None,
                      rollover_remaining=None, total_remaining=None, days_to_cycle=None)
        layout = led_display._hp_printer_layout(screen)
        self.assertEqual(layout[0][0], "HP INSTANT INK STALE")
        self.assertEqual(layout[1][0], "RENEW ?")
        self.assertEqual([layout[i][0] for i in (3, 5, 7)], ["?", "?", "?"])
        self.assertEqual(layout[-1][1], 0xFFAA00)
        screen.update(stale=False, monthly_remaining=0, rollover_remaining=0, total_remaining=0)
        self.assertEqual(led_display._hp_printer_layout(screen)[-1][1], 0xFF2814)

    def test_hp_printer_renewal_label_handles_today_and_maximum_width(self):
        screen = {"kind": "hp_printer", "days_to_cycle": 0, "stale": False,
                  "monthly_remaining": 50, "rollover_remaining": 0,
                  "total_remaining": 50, "low_threshold": 40}
        layout = led_display._hp_printer_layout(screen)
        self.assertEqual(layout[1][0], "RENEW TODAY")
        screen.update(days_to_cycle=999, stale=True)
        layout = led_display._hp_printer_layout(screen)
        self.assertEqual(layout[1][0], "RENEW IN 999D")
        self.assertLessEqual(layout[0][2] + len(layout[0][0]) * 5, layout[1][2])
        self.assertLessEqual(layout[1][2] + len(layout[1][0]) * 6, 256)

    def test_hp_printer_layout_stays_within_physical_columns(self):
        for value in (0, 400, 12345, 123456, 12345678901, None):
            screen = {"kind": "hp_printer_flash", "reason": "printed",
                      "delta_pages": 12345678901234567890, "stale": True,
                      "monthly_remaining": value, "rollover_remaining": value,
                      "total_remaining": value}
            layout = led_display._hp_printer_layout(screen)
            for index, (text, _, x, y, scale) in enumerate(layout):
                right = (101 if index in (2, 3) else 180 if index in (4, 5) else 256)
                self.assertLessEqual(x + len(text) * 6 * scale, right)
                self.assertLessEqual(y + 7 * scale, 32)
            title, detail = layout[:2]
            self.assertLessEqual(title[2] + len(title[0]) * 5, detail[2])

    def test_football_scene_uses_supported_group_constructor(self):
        class Group(list):
            def __init__(self, x=0, y=0):
                super().__init__()
                self.x, self.y, self.hidden = x, y, False

        class Bitmap:
            def __init__(self, width, height, colors):
                self.width, self.height, self.colors = width, height, colors

        class Palette(list):
            def __init__(self, count):
                super().__init__([0] * count)

            def make_transparent(self, index):
                self.transparent = index

        class TileGrid:
            def __init__(self, bitmap, pixel_shader, x=0, y=0):
                self.bitmap, self.pixel_shader = bitmap, pixel_shader
                self.x, self.y, self.hidden = x, y, False

        class Label:
            def __init__(self, font, **attributes):
                self.__dict__.update(attributes)

        displayio = types.SimpleNamespace(
            Group=Group, Bitmap=Bitmap, Palette=Palette, TileGrid=TileGrid,
        )
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        display.font = object()
        display.label_type = Label
        display._football_rotation_bitmaps = [object()]
        with mock.patch.dict(sys.modules, {"displayio": displayio}):
            scene = display._new_football_scene()

        self.assertTrue(scene["live_group"].hidden)
        self.assertEqual(scene["live_group"].x, led_display.FOOTBALL_LIVE_RIGHT_X)

    def test_new_malden_columns_cycle_independently_and_expire(self):
        now = int(datetime(2026, 10, 13, 15, 0, tzinfo=timezone.utc).timestamp())
        def row(route, minute):
            return {"route": route, "destination": "Kingston", "time_basis": "live_prediction",
                    "estimated": "2026-10-13T15:{:02d}:00Z".format(minute)}
        screen = {"bus_layout": "new_malden_j_l", "stale_after_seconds": 180,
                  "upcoming_bus_pause_seconds": 2, "directions": {
                      "j": {"status": "ok", "observed_at": "2026-10-13T15:00:00Z",
                            "departures": [row("SL7", 2), row("213", 5), row("265", 7), row("K1", 9)]},
                      "l": {"status": "ok", "observed_at": "2026-10-13T15:00:00Z",
                            "departures": [row("131", 4)]}}}
        first = led_display.new_malden_bus_rows(screen, now, 0)
        later = led_display.new_malden_bus_rows(screen, now, 2.81)
        self.assertEqual([r[0] for r in first[0][4]], ["SL7", "213", "265"])
        self.assertEqual([r[0] for r in later[0][4]], ["SL7", "265", "K1"])
        self.assertEqual([r[3] for r in first[0][4]], ["1st", "2nd", "3rd"])
        self.assertEqual([r[3] for r in later[0][4]], ["1st", "3rd", "4th"])
        self.assertEqual(first[0][4][0], later[0][4][0])
        self.assertEqual(first[1], later[1])
        self.assertEqual(first[1][4][0][3], "1st")
        self.assertEqual(led_display.new_malden_bus_rows(screen, now, 6.81), first)
        self.assertEqual(led_display.new_malden_upcoming_positions(4, 0), [(1, 16), (2, 24)])
        self.assertEqual(led_display.new_malden_upcoming_positions(4, 2.4), [(1, 13), (2, 21), (3, 29)])
        self.assertEqual(led_display.new_malden_upcoming_positions(4, 2.81), [(2, 16), (3, 24)])
        self.assertEqual(led_display.new_malden_upcoming_positions(4, 5.7), [])
        self.assertEqual(led_display.new_malden_upcoming_positions(4, 6.41), [(1, 24)])
        self.assertEqual(led_display.new_malden_upcoming_positions(2, 2.4), [(1, 16)])
        promoted = led_display.new_malden_bus_rows(screen, now + 121, 0)
        self.assertEqual(promoted[0][4][0][0], "213")
        self.assertEqual(promoted[0][4][0][3], "1st")
        expired = led_display.new_malden_bus_rows(screen, now + 181, 0)
        self.assertTrue(all(side[2] == "unavailable" and not side[4] for side in expired))

    def test_combined_sl7_rows_hide_expired_departures_and_keep_upcoming_rows(self):
        now = int(datetime(2026, 10, 13, 15, 0, tzinfo=timezone.utc).timestamp())
        screen = {
            "kind": "bus_departures_combined",
            "directions": {
                "new-malden": {
                    "status": "ok",
                    "departures": [
                        {"planned": "2026-10-13T14:58:00Z", "estimated": "2026-10-13T14:58:00Z",
                         "local_time": "15:58", "destination": "West Croydon"},
                        {"planned": "2026-10-13T15:05:00Z", "estimated": "2026-10-13T15:05:00Z",
                         "local_time": "16:05", "destination": "West Croydon"},
                    ],
                },
                "heathrow": {"status": "empty", "departures": []},
            },
        }

        rows = led_display.split_sl7_rows(screen, now)

        self.assertEqual(rows[0][4], [("5m", "16:05", False, False)])
        self.assertEqual(rows[1][4], [])

    def test_assistant_flash_displays_quote_style_page_and_advances(self):
        fixture = CapturingFixture()
        screen = {
            "kind": "flash",
            "title": "ASSISTANT",
            "label": "Alpha beta gamma delta",
        }
        fixture._draw_screen(screen, phase=0)
        self.assertIn(("ASSISTANT", 0, 1, (255, 170, 0)), fixture.drawn)
        self.assertTrue(any(item[0] == "Alpha beta gamma delta" for item in fixture.drawn))

        fixture.drawn.clear()
        long_text = " ".join("word%02d" % index for index in range(30))
        screen["label"] = long_text
        fixture._draw_screen(screen, phase=2.5)
        self.assertTrue(any(item[0] in assistant_message_page(long_text, 2.5)[1] for item in fixture.drawn))

    def test_assistant_maximum_length_line_is_centered_without_clipping(self):
        fixture = CapturingFixture()
        fixture._draw_screen({
            "kind": "flash",
            "title": "ASSISTANT",
            "label": "a" * 42,
        }, phase=0)

        line = next(item for item in fixture.drawn if item[0] == "a" * 42)
        self.assertEqual(line[1], 0)
        self.assertLessEqual(
            line[1] + 42 * led_display.ASSISTANT_MESSAGE_CHAR_ADVANCE,
            led_display.DISPLAY_WIDTH,
        )

    def test_rail_prebuild_bitmap_and_post_build_gc_defaults(self):
        self.assertFalse(led_display.MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT)
        self.assertTrue(led_display.MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT)
        self.assertFalse(rail_config.MATRIX_RAIL_PREBUILD_EXPERIMENT)
        self.assertEqual(rail_config.MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES, 1024 * 1024)
        self.assertEqual(rail_config.MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES, 512 * 1024)

    def test_rail_gc_waits_for_departure_rows_to_stop(self):
        display = types.SimpleNamespace(
            _rail_summary_seconds=0,
            _rail_calling_seconds=300,
            _rail_scroll_speed=20.0,
            _rail_calling_labels=[{"station_width": 6}],
        )
        screen = {
            "kind": "rail_combined",
            "services": [{}, {}, {}, {}, {}],
            "upcoming_train_pause_seconds": 2,
        }
        # The calling line is in its end pause, while the lower rows are
        # crossing the reset entrance at this phase.
        with mock.patch.object(led_display, "MATRIX_RAIL_ROWS_SCROLL", True):
            self.assertFalse(
                led_display.MatrixDisplay.rail_gc_safe_to_collect(
                    display, screen, 47.4
                )
            )
        with mock.patch.object(led_display, "MATRIX_RAIL_ROWS_SCROLL", False):
            self.assertTrue(
                led_display.MatrixDisplay.rail_gc_safe_to_collect(
                    display, screen, 11.5
                )
            )

    def test_rail_prebuild_obeys_heap_guard_without_touching_visible_root(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        visible_root = object()
        display.display = types.SimpleNamespace(root_group=visible_root)
        display._rail_group = None
        display._rail_scenes = {}
        display._rail_services = None
        display._rail_title = None
        display._rail_stale = None
        display._rail_weather = None
        display._rail_presentation = None
        display._rail_calling_seconds_cached = None
        display._rail_summary_seconds_cached = None
        display._rail_station_speed_cached = None
        display._rail_station_spacing_cached = None
        display._rail_rows_scroll_cached = None
        display._rail_static_rows_bitmap_cached = None
        display._rail_pause_seconds_cached = None
        screen = {"kind": "rail_combined", "services": [{"id": "one"}]}
        with mock.patch.object(display, "_heap_free", return_value=1000), \
                mock.patch.object(display, "_build_rail_scene") as build:
            self.assertFalse(display.prepare_rail_scene(screen, minimum_free_bytes=600,
                                                        maximum_scene_bytes=500))
        build.assert_not_called()
        self.assertIs(display.display.root_group, visible_root)

    def test_rail_scene_discard_releases_only_hidden_cache(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        visible_root = object()
        hidden_rail = object()
        display.display = types.SimpleNamespace(root_group=visible_root)
        display._rail_group = hidden_rail
        display._rail_scenes = {"calling": object()}
        display._rail_services = [{"id": "old"}]
        display._rail_prebuilt_pending = True
        display._rail_calling_labels = []
        display._rail_departure_rows = []
        display._rail_phase = None
        display._rail_clock_group = None
        display._rail_clock_label = None
        display._rail_weather_group = None
        with mock.patch.object(display, "_heap_free", side_effect=[900, 900]):
            self.assertTrue(display.discard_prepared_rail_scene(reason="changed"))
        self.assertIs(display.display.root_group, visible_root)
        self.assertIsNone(display._rail_group)
        self.assertEqual(display._rail_scenes, {})
        self.assertIsNone(display._rail_services)
        self.assertEqual(display._rail_last_discard_reason, "changed")
        self.assertFalse(display._rail_prebuilt_pending)

        display._rail_group = hidden_rail
        display.display.root_group = hidden_rail
        self.assertFalse(display.discard_prepared_rail_scene(reason="active"))
        self.assertIs(display._rail_group, hidden_rail)
        self.assertIs(display.display.root_group, hidden_rail)

    def test_rail_prebuild_keeps_scene_hidden_and_does_not_refresh(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        visible_root = object()
        display.display = types.SimpleNamespace(root_group=visible_root, refresh=mock.Mock())
        display._rail_group = None
        display._rail_scenes = {}
        screen = {"kind": "rail_combined", "services": [{"id": "one"}], "title": "Departures"}

        def build(payload, clock_time, phase):
            del clock_time, phase
            display._rail_group = object()
            display._rail_services = payload["services"]
            display._rail_title = payload.get("title")
            display._rail_stale = False
            display._rail_weather = None
            display._rail_presentation = None
            display._rail_calling_seconds_cached = led_display.RAIL_CALLING_SECONDS
            display._rail_summary_seconds_cached = led_display.RAIL_SUMMARY_SECONDS
            display._rail_station_speed_cached = None
            display._rail_station_spacing_cached = None
            display._rail_rows_scroll_cached = led_display.MATRIX_RAIL_ROWS_SCROLL
            display._rail_static_rows_bitmap_cached = led_display.MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT
            display._rail_pause_seconds_cached = 2

        with mock.patch.object(display, "_heap_free", side_effect=[10000, 9500, 9400, 9000]), \
                mock.patch.object(display, "_build_rail_scene", side_effect=build):
            self.assertTrue(display.prepare_rail_scene(screen, minimum_free_bytes=1000,
                                                       maximum_scene_bytes=1000))
        self.assertTrue(display.rail_scene_prebuilt(screen))
        self.assertIs(display.display.root_group, visible_root)
        display.display.refresh.assert_not_called()

    def test_rail_scene_cache_identity_includes_payload_and_render_settings(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        display._rail_group = object()
        display._rail_services = [{"id": "one"}]
        display._rail_title = "Departures"
        display._rail_stale = False
        display._rail_weather = None
        display._rail_presentation = {"calling_seconds": 30}
        display._rail_calling_seconds_cached = 30
        display._rail_summary_seconds_cached = 0
        display._rail_station_speed_cached = 20
        display._rail_station_spacing_cached = 3
        display._rail_rows_scroll_cached = led_display.MATRIX_RAIL_ROWS_SCROLL
        display._rail_static_rows_bitmap_cached = led_display.MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT
        display._rail_pause_seconds_cached = 2
        screen = {
            "kind": "rail_combined", "services": [{"id": "one"},],
            "title": "Departures", "stale": False,
            "rail_presentation": {"calling_seconds": 30},
            "calling_seconds": 30, "summary_seconds": 0,
            "station_scroll_speed": 20, "station_list_spacing": 3,
            "upcoming_train_pause_seconds": 2,
        }
        self.assertTrue(display.rail_scene_ready(screen))
        self.assertIsNone(display.rail_scene_invalidation_reason(screen))
        original_services = display._rail_services
        self.assertIsNot(original_services, screen["services"])
        self.assertTrue(display._refresh_rail_snapshot_refs(screen))
        self.assertIs(display._rail_services, screen["services"])
        self.assertIsNone(display._rail_cache_mismatch_reason(screen))
        with mock.patch.object(led_display, "MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT", False):
            self.assertFalse(display.rail_scene_ready(screen))
        screen["services"] = [{"id": "changed"}]
        self.assertFalse(display.rail_scene_ready(screen))
        self.assertEqual(
            display.rail_scene_invalidation_reason(screen), "departures_changed"
        )
        self.assertEqual(display._rail_cache_mismatch_reason(screen), "departures_changed")
        screen["services"] = [{"id": "one"}]
        screen["station_scroll_speed"] = 24
        self.assertFalse(display.rail_scene_ready(screen))
        self.assertEqual(
            display._rail_cache_mismatch_reason(screen),
            "station_scroll_speed_changed",
        )

    def test_rail_prebuild_reuses_equivalent_cached_scene(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        display.display = types.SimpleNamespace(root_group=object())
        display._rail_group = object()
        display._rail_scenes = {}
        display._rail_services = [{"id": "one"}]
        display._rail_title = "Departures"
        display._rail_stale = False
        display._rail_weather = None
        display._rail_presentation = None
        display._rail_calling_seconds_cached = led_display.RAIL_CALLING_SECONDS
        display._rail_summary_seconds_cached = led_display.RAIL_SUMMARY_SECONDS
        display._rail_station_speed_cached = None
        display._rail_station_spacing_cached = None
        display._rail_rows_scroll_cached = led_display.MATRIX_RAIL_ROWS_SCROLL
        display._rail_static_rows_bitmap_cached = led_display.MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT
        display._rail_pause_seconds_cached = 2
        screen = {"kind": "rail_combined", "services": [{"id": "one"}], "title": "Departures"}
        with mock.patch.object(display, "_build_rail_scene") as build, \
                mock.patch.object(display, "_heap_free") as heap_free:
            self.assertTrue(display.prepare_rail_scene(screen))
        build.assert_not_called()
        heap_free.assert_not_called()

    def test_equal_http_snapshot_replacement_reuses_rail_scene(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        old_services = [{"id": "one", "scheduled": "12:34"}]
        old_weather = {"icon": "clear_day", "temperature_c": 16}
        old_presentation = {"calling_text": "CALLING AT Waterloo"}
        rail_root = object()
        display.display = types.SimpleNamespace(root_group=object())
        display._rail_group = rail_root
        display._rail_services = old_services
        display._rail_title = "Departures"
        display._rail_stale = False
        display._rail_weather = old_weather
        display._rail_presentation = old_presentation
        display._rail_calling_seconds_cached = led_display.RAIL_CALLING_SECONDS
        display._rail_summary_seconds_cached = led_display.RAIL_SUMMARY_SECONDS
        display._rail_station_speed_cached = None
        display._rail_station_spacing_cached = None
        display._rail_rows_scroll_cached = led_display.MATRIX_RAIL_ROWS_SCROLL
        display._rail_static_rows_bitmap_cached = led_display.MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT
        display._rail_pause_seconds_cached = 2
        display._rail_prebuilt_pending = False
        display._rail_phase = "calling"
        display._rail_first_refresh_pending = False
        display.telemetry_enabled = False
        display._update_rail_scene = mock.Mock(return_value=False)
        display._build_rail_scene = mock.Mock()
        display._attach_brightness_overlay = mock.Mock()
        display._animation_class = mock.Mock(return_value="departures_calling")
        display._record_animation_update = mock.Mock()
        display._refresh = mock.Mock()
        display._heap_free = mock.Mock(return_value=None)
        new_services = [{"id": "one", "scheduled": "12:34"}]
        new_weather = {"icon": "clear_day", "temperature_c": 16}
        new_presentation = {"calling_text": "CALLING AT Waterloo"}
        screen = {
            "kind": "rail_combined",
            "services": new_services,
            "title": "Departures",
            "stale": False,
            "weather": new_weather,
            "rail_presentation": new_presentation,
        }

        display._show_rail(screen, "12:34", 0)

        display._build_rail_scene.assert_not_called()
        self.assertIs(display._rail_services, new_services)
        self.assertIs(display._rail_weather, new_weather)
        self.assertIs(display._rail_presentation, new_presentation)
        self.assertIs(display.display.root_group, rail_root)

    def test_rail_prebuild_rejects_stale_or_empty_payload(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        display.discard_prepared_rail_scene = mock.Mock()
        with mock.patch.object(display, "_build_rail_scene") as build:
            self.assertFalse(display.prepare_rail_scene({
                "kind": "rail_combined", "services": [{"id": "one"}], "stale": True,
            }))
            self.assertFalse(display.prepare_rail_scene({
                "kind": "rail_combined", "services": [], "stale": False,
            }))
        self.assertEqual(display.discard_prepared_rail_scene.call_count, 2)
        build.assert_not_called()

    def test_static_rail_row_experiment_uses_one_bitmap_per_service(self):
        import sys

        class GlyphBitmap:
            def __getitem__(self, key):
                return key == (0, 0)

        class Glyph:
            width = 2
            height = 3
            dx = 0
            dy = 0
            shift_x = 3
            bitmap = GlyphBitmap()

        class Font:
            ascent = 7

            def load_glyphs(self, codepoints):
                del codepoints

            def get_glyph(self, codepoint):
                del codepoint
                return Glyph()

        previous = sys.modules.get("displayio")
        sys.modules["displayio"] = types.SimpleNamespace(
            Group=CapturingGroup, Bitmap=CapturingBitmap,
            Palette=CapturingPalette, TileGrid=CapturingTileGrid,
        )
        try:
            display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
            display.font = Font()
            group = CapturingGroup()
            with mock.patch.object(led_display, "MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT", True):
                display._rail_service(
                    group,
                    {"scheduled": "12:34", "destination": "Waterloo", "platform": "2",
                     "cancelled": True, "status": "CANCELLED"},
                    0xFF3300,
                    0,
                    12,
                    250,
                )
            self.assertEqual(len(group), 1)
            self.assertIsInstance(group[0], CapturingTileGrid)
            self.assertEqual(group[0].x, 0)
            self.assertEqual(group[0].pixel_shader.values[1], 0xFF3300)
        finally:
            if previous is None:
                del sys.modules["displayio"]
            else:
                sys.modules["displayio"] = previous

    def test_failed_cold_rail_build_restores_disabled_gc_state(self):
        import sys

        class FakeGC:
            def __init__(self):
                self.disabled = 0

            def disable(self):
                self.disabled += 1

        previous = sys.modules.get("gc")
        fake_gc = FakeGC()
        sys.modules["gc"] = fake_gc
        try:
            display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
            display._rail_cache_mismatch_reason = mock.Mock(
                return_value="departures_changed"
            )
            display._rail_prebuilt_pending = True
            display._heap_free = mock.Mock(return_value=1000)
            display._build_rail_scene = mock.Mock(side_effect=MemoryError("full"))
            with mock.patch.object(led_display, "MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT", True):
                with self.assertRaises(MemoryError):
                    display._show_rail({"kind": "rail_combined", "services": [{}]}, "12:00", 0)
            self.assertEqual(fake_gc.disabled, 1)
            self.assertFalse(display._rail_prebuilt_pending)
        finally:
            if previous is None:
                del sys.modules["gc"]
            else:
                sys.modules["gc"] = previous

    def test_prebuilt_scene_marker_is_consumed_at_handoff(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        visible_root = object()
        rail_root = object()
        display.display = types.SimpleNamespace(root_group=visible_root)
        display._rail_group = rail_root
        display._rail_prebuilt_pending = True
        display._rail_cache_mismatch_reason = mock.Mock(return_value=None)
        display._rail_phase = "calling"
        display._rail_first_refresh_pending = False
        display._rail_update_phase = 0
        display._heap_free = mock.Mock(return_value=None)
        display._update_rail_scene = mock.Mock(return_value=False)
        display._attach_brightness_overlay = mock.Mock()
        display._animation_class = mock.Mock(return_value="departures_calling")
        display._record_animation_update = mock.Mock()
        display._refresh = mock.Mock()
        display.telemetry_enabled = False
        screen = {"kind": "rail_combined", "services": [{"id": "one"}]}

        display._show_rail(screen, "12:00", 0)

        self.assertIs(display.display.root_group, rail_root)
        self.assertFalse(display._rail_prebuilt_pending)
        display._refresh.assert_called_once_with("departures_calling")

    def test_dad_jokes_wrap_across_full_width_and_advance_pages(self):
        self.assertEqual(led_display.NOVELTY_LINE_CHARS, 51)
        screen = {"kind": "dad_joke", "joke": "A" * 51 + " " + "B" * 51}
        self.assertEqual(led_display._novelty_lines(screen), ["A" * 51, "B" * 51])

        screen = {"kind": "dad_joke", "joke": " ".join(["punchline"] * 28),
                  "duration_seconds": 15}
        lines = led_display._novelty_lines(screen)
        self.assertGreater(len(lines), 3)
        self.assertTrue(all(len(line) <= 51 for line in lines))
        self.assertEqual(led_display._novelty_page(screen, 0), lines[:3])
        last_page_start = ((len(lines) - 1) // 3) * 3
        self.assertEqual(led_display._novelty_page(screen, 14.9), lines[last_page_start:])

    def test_novelty_screens_are_shifted_up_two_pixels(self):
        for kind, heading, field in (
            ("dad_joke", "DAD JOKE", "joke"),
            ("random_fact", "DID YOU KNOW?", "fact"),
        ):
            with self.subTest(kind=kind):
                display = CapturingFixture()
                display._draw_screen({"kind": kind, field: "A short test"}, 0)
                self.assertIn((heading, 0, 3, (255, 170, 0)), display.drawn)
                self.assertIn(("A short test", 0, 12, (255, 255, 255)), display.drawn)

    def test_loading_title_matches_upcoming_header_position(self):
        display = CapturingFixture()
        display.pixels = FakePixels()
        display.show_loading()
        self.assertIn(("UPCOMING", 0, 0, (255, 170, 0)), display.drawn)

    def test_bin_collection_one_and_two_collection_layout(self):
        display = CapturingFixture()
        display._draw_screen({
            "kind": "bin_collection", "title": "NEXT COLLECTION",
            "collection_date": "2026-10-13",
            "collections": [{"id": "mixed", "label": "Mixed recycling"}],
            "slide_speed": 20,
        }, 4, clock_date="2026-10-07")
        self.assertIn(("NEXT COLLECTION", 0, 5, (255, 170, 0)), display.drawn)
        self.assertIn(("Mixed recycling", 88, 16, (255, 255, 255)), display.drawn)
        self.assertIn(("DUE IN 6 DAYS", 167, 16, (170, 170, 170)), display.drawn)
        display.drawn = []
        display._draw_screen({
            "kind": "bin_collection", "title": "NEXT COLLECTION",
            "collection_date": "2026-10-13",
            "collections": [{"id": "mixed", "label": "Mixed recycling"}],
            "slide_speed": 20,
        }, 5, clock_date="2026-10-07")
        self.assertIn(("DUE IN 6 DAYS", 167, 16, (170, 170, 170)), display.drawn)

        display.drawn = []
        display._draw_screen({
            "kind": "bin_collection", "title": "NEXT COLLECTION",
            "collection_date": "2026-10-13",
            "collections": [{"id": "mixed", "label": "Mixed recycling"},
                            {"id": "paper", "label": "Paper"}],
            "slide_speed": 20,
        }, 4, clock_date="2026-10-07")
        # The combined collection label shares this row with the due date,
        # so it is clipped to the space available beside the parked lorry.
        self.assertIn(("Mixed recycling / P", 88, 16, (255, 255, 255)), display.drawn)

    def test_bin_collection_long_label_stops_beside_parked_lorry(self):
        display = CapturingFixture()
        screen = {"kind": "bin_collection", "title": "NEXT COLLECTION",
                  "collection_date": "2026-10-13", "slide_speed": 20,
                  "collections": [{"id": "x", "label": "A very long collection label for the MatrixPortal"}]}
        display._draw_screen(screen, 4)
        first = next(item for item in display.drawn if item[0].startswith("A very long"))
        display.drawn = []
        display._draw_screen(screen, 5)
        second = next(item for item in display.drawn if item[0].startswith("A very long"))
        self.assertEqual(first[1], second[1])
        self.assertEqual(first[1], led_display.BIN_LORRY_WIDTH + led_display.HEADER_GAP)
        self.assertNotEqual(first[0], screen["collections"][0]["label"])

    def test_bin_collection_date_follows_lorry_in_from_right(self):
        display = CapturingFixture()
        screen = {"kind": "bin_collection", "title": "NEXT COLLECTION",
                  "collection_date": "2026-10-13", "slide_speed": 20,
                  "collections": [{"id": "x", "label": "Mixed recycling"}]}
        display._draw_screen(screen, 3, clock_date="2026-10-07")
        self.assertNotIn(("DUE IN 6 DAYS", 120, 25, (170, 170, 170)), display.drawn)
        self.assertIn(("Mixed recycling", 152, 16, (255, 255, 255)), display.drawn)
        self.assertIn(("DUE IN 6 DAYS", 231, 16, (170, 170, 170)), display.drawn)
        display._draw_screen(screen, 5, clock_date="2026-10-07")
        self.assertIn(("DUE IN 6 DAYS", 167, 16, (170, 170, 170)), display.drawn)

    def test_bin_collection_stops_animating_after_lorry_enters(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        screen = {"kind": "bin_collection", "slide_speed": 20,
                  "collections": [{"id": "x", "label": "X" * 50}]}
        with mock.patch.object(led_display, "MATRIX_ANIMATION_PROFILE", "baseline"):
            self.assertTrue(display.animation_active(screen, 0))
            parked_phase = led_display.BIN_LORRY_SECONDS
            self.assertFalse(display.animation_active(screen, parked_phase))
            self.assertEqual(display.animation_cadence(screen, parked_phase), 0)
            self.assertEqual(led_display._bin_collection_footer_x(screen, 5), 0)

    def test_bin_collection_hardware_layout_keeps_normal_clock_header(self):
        import sys
        import types

        previous = sys.modules.get("displayio")
        sys.modules["displayio"] = types.SimpleNamespace(
            Group=CapturingGroup, Bitmap=CapturingBitmap,
            Palette=CapturingPalette, TileGrid=CapturingTileGrid,
        )
        try:
            display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
            display.label_type = CapturingLabel
            display.font = object()
            display.display = types.SimpleNamespace(root_group=None)
            display._mask = lambda *args: None
            display._present = lambda group: setattr(display, "shown", group)
            display._refresh = lambda animation_class=None: None
            display._attach_brightness_overlay = lambda group: None
            display._record_animation_update = lambda *args: None
            display._bin_group = None
            display._bin_key = None
            display._bin_weather = None
            display._bin_header_kind = None
            display._bin_content_group = None
            display._bin_lorry_group = None
            display._bin_lorry_grid = None
            screen = {"kind": "bin_collection", "title": "NEXT COLLECTION",
                      "collection_date": "2026-10-13", "slide_speed": 20,
                      "collections": [{"id": "mixed", "label": "Mixed recycling"}],
                      "weather": None}
            display._show_bin_collection(screen, "21:00", "2026-10-07", 2)
            self.assertFalse(display._bin_content_group.hidden)
            self.assertFalse(display._bin_lorry_group.hidden)
            self.assertEqual(display._bin_lorry_group.x, led_display._bin_lorry_x(2))
            self.assertEqual(display._bin_lorry_grid.x, 0)
            footer_mid_x = display._bin_footer_group.x
            self.assertEqual(footer_mid_x, display._bin_lorry_group.x)
            display._show_bin_collection(screen, "21:00", "2026-10-07", 3)
            self.assertFalse(display._bin_content_group.hidden)
            self.assertFalse(display._bin_lorry_group.hidden)
            self.assertEqual(display._bin_lorry_group.x, led_display._bin_lorry_x(3))
            display._show_bin_collection(screen, "21:00", "2026-10-07", 4)
            self.assertFalse(display._bin_content_group.hidden)
            self.assertFalse(display._bin_lorry_group.hidden)
            self.assertEqual(display._bin_lorry_group.x, 0)
            self.assertEqual(display._bin_date.y, 16)
            self.assertEqual((display._bin_title.text, display._bin_date.text),
                             ("NEXT COLLECTION", "DUE IN 6 DAYS"))
            self.assertEqual(display._bin_label.text, "Mixed recycling")
            self.assertEqual(display._bin_lorry_label.text, "Mixed recycling")
            self.assertEqual(display._bin_footer_group.x, 0)
            self.assertFalse(display._bin_lorry_grid.flip_x)
            self.assertEqual(display._bin_clock_label.text, "21:00")
            self.assertFalse(hasattr(display, "_bin_bins_group"))
            long_screen = dict(screen)
            long_screen["collections"] = [{"id": "custom", "label": "Mixed recycling " * 5}]
            display._show_bin_collection(long_screen, "21:00", "2026-10-07", 4)
            start_x = display._bin_lorry_group.x
            display._show_bin_collection(long_screen, "21:00", "2026-10-07", 5)
            self.assertEqual(start_x, 0)
            self.assertEqual(display._bin_lorry_group.x, 0)
            self.assertLess(len(display._bin_lorry_label.text), len("Mixed recycling " * 5))
            root = display._bin_group
            title_label = display._bin_title
            date_label = display._bin_date
            lorry_label = display._bin_lorry_label
            updated = dict(long_screen)
            updated.update({
                "title": "COLLECTION UPDATE",
                "collection_date": "2026-10-20",
                "stale": True,
                "weather": {"temperature_c": 18, "icon": "cloudy"},
            })
            display._show_bin_collection(updated, "21:01", "2026-10-07", 6)
            self.assertIs(display._bin_group, root)
            self.assertIs(display._bin_title, title_label)
            self.assertIs(display._bin_date, date_label)
            self.assertIs(display._bin_lorry_label, lorry_label)
            self.assertEqual(title_label.text, "COLLECTION UPDATE")
            self.assertNotEqual(date_label.text, "DUE IN 6 DAYS")
            self.assertEqual(display._bin_stale.x, led_display.STALE_X)
        finally:
            if previous is None:
                del sys.modules["displayio"]
            else:
                sys.modules["displayio"] = previous
    def test_todoist_due_labels_are_right_aligned_for_every_row(self):
        display = CapturingFixture()
        screen = {
            "kind": "calendar_agenda",
            "source": "todoist",
            "title": "TODOIST",
            "events": [
                {"start": "2026-09-15T23:59:00+01:00", "date_text": "15/09", "time_text": "23:59", "title": "Today task"},
                {"start": "2026-09-16T00:01:00+01:00", "date_text": "16/09", "time_text": "00:01", "title": "Tomorrow task"},
                {"start": "2026-09-17", "date_text": "17/09", "all_day": True, "title": "Later task"},
            ],
        }

        display._draw_screen(screen, phase=10, clock_date="2026-09-15")

        due_rows = [item for item in display.drawn if item[0] in ("TODAY", "DUE 1 DAY", "DUE 2 DAYS")]
        self.assertEqual([item[0] for item in due_rows], ["TODAY", "DUE 1 DAY", "DUE 2 DAYS"])
        for text, x, _y, _color in due_rows:
            self.assertEqual(x + len(text) * led_display.WEATHER_FONT_WIDTH, led_display.DISPLAY_WIDTH)

    def test_todoist_due_labels_ignore_hours(self):
        display = CapturingFixture()
        screen = {
            "kind": "calendar_agenda",
            "source": "todoist",
            "events": [
                {"start": "2026-09-15T00:01:00+01:00", "date_text": "15/09", "time_text": "00:01", "title": "Early"},
                {"start": "2026-09-15T23:59:00+01:00", "date_text": "15/09", "time_text": "23:59", "title": "Late"},
            ],
        }

        display._draw_screen(screen, phase=10, clock_date="2026-09-15")

        self.assertEqual([item[0] for item in display.drawn].count("TODAY"), 2)

    def test_overdue_todoist_label_is_red_and_right_aligned(self):
        display = CapturingFixture()
        screen = {
            "kind": "calendar_agenda",
            "source": "todoist",
            "events": [{"start": "2026-09-12", "date_text": "12/09", "all_day": True, "title": "Late task"}],
        }
        display._draw_screen(screen, phase=10, clock_date="2026-09-13")
        overdue = [item for item in display.drawn if item[0] == "OVERDUE"]
        self.assertEqual(len(overdue), 1)
        _text, x, _y, color = overdue[0]
        self.assertEqual(x + len("OVERDUE") * led_display.WEATHER_FONT_WIDTH, led_display.DISPLAY_WIDTH)
        self.assertEqual(color, (255, 51, 0))

    def test_weekly_weather_columns_use_full_width_and_keep_content_inside_each_column(self):
        layout = led_display._weekly_weather_layout(weekly_days())
        self.assertEqual(len(layout), 7)
        self.assertEqual(layout[0]["left"], 0)
        self.assertEqual(layout[-1]["right"], led_display.DISPLAY_WIDTH)
        self.assertEqual([item["icon_name"] for item in layout], [day["icon"] for day in weekly_days()])

        previous_right = 0
        for item in layout:
            self.assertEqual(item["left"], previous_right)
            self.assertLess(item["left"], item["right"])
            self.assertNotIn("min_text", item)
            self.assertGreaterEqual(item["weekday_x"], item["left"])
            self.assertLessEqual(
                item["weekday_x"] + len(item["weekday"]) * led_display.WEATHER_FONT_WIDTH,
                item["right"],
            )
            compact_width = len(item["max_text"]) * (led_display.WEEKLY_WEATHER_GLYPH_WIDTH + 1)
            self.assertGreaterEqual(item["max_x"], item["left"])
            self.assertLessEqual(item["max_x"] + compact_width, item["right"])
            self.assertGreaterEqual(item["icon_x"], item["left"])
            self.assertLessEqual(item["icon_x"] + item["icon_width"], item["right"])
            previous_right = item["right"]

    def test_weekly_weather_fixture_keeps_max_only_contract_and_empty_fallback(self):
        layout = led_display._weekly_weather_layout(weekly_days())
        self.assertEqual([item["max_text"] for item in layout],
                         ["16C", "15C", "14C", "13C", "12C", "11C", "10C"])

        display = CapturingFixture()
        display._draw_screen({"kind": "weather_weekly", "days": weekly_days()}, phase=0)
        text = [item[0] for item in display.drawn]
        self.assertEqual([value for value in text if value in ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")],
                         ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])
        self.assertFalse(any(value.startswith("MAX") or value.startswith("MIN") for value in text))

        empty = CapturingFixture()
        empty._draw_screen({"kind": "weather_weekly", "days": []}, phase=0)
        self.assertIn("Weather unavailable", [item[0] for item in empty.drawn])

    def test_today_weather_layout_has_six_ordered_full_width_blocks(self):
        layout = led_display._today_weather_layout(today_blocks())
        self.assertEqual(len(layout), 6)
        self.assertEqual(layout[0]["left"], 0)
        self.assertEqual(layout[-1]["right"], led_display.DISPLAY_WIDTH)
        self.assertEqual([item["label"] for item in layout],
                         ["Now", "2pm", "6pm", "10pm", "2am", "6am"])
        self.assertEqual([item["temp_text"] for item in layout],
                         ["10C", "11C", "12C", "13C", "14C", "15C"])
        for item in layout:
            self.assertGreaterEqual(item["icon_x"], item["left"])
            self.assertLessEqual(item["icon_x"] + item["icon_width"], item["right"])

        self.assertEqual(led_display.TODAY_WEATHER_ICON_Y, 11)
        self.assertEqual(led_display.TODAY_WEATHER_TEMPERATURE_Y, 27)

    def test_fullscreen_weather_screens_suppress_shared_header_chrome(self):
        for screen in (
            {
                "kind": "weather_weekly",
                "title": "7 DAY WEATHER",
                "days": weekly_days(),
            },
            {
                "kind": "weather_today",
                "title": "TODAY",
                "blocks": today_blocks(),
            },
            {
                "kind": "weather_sun",
                "title": "SUNRISE / SUNSET",
                "sunrise_time": "07:08",
                "sunset_time": "18:29",
            },
        ):
            with self.subTest(kind=screen["kind"]):
                display = CapturingFixture()
                display.pixels = FakePixels()
                screen.update({
                    "stale": True,
                    "weather": {"temperature_c": 17, "icon": "clear_day", "stale": True},
                })
                display.show(screen, clock_time="12:34", phase=2)
                text = [item[0] for item in display.drawn]
                self.assertNotIn("12:34", text)
                self.assertNotIn("17C", text)
                self.assertNotIn("STALE", text)
                self.assertEqual(display.pixels.shown, 1)

    def test_stale_weather_icons_use_one_bit_visible_blue(self):
        self.assertEqual(led_display._weather_sprite_color("B", stale=True), 0x0000FF)
        self.assertEqual(
            led_display._weather_sprite_color("B", stale=False),
            led_display.WEATHER_SPRITE_PALETTE["B"],
        )

    def test_sun_weather_draws_today_sunrise_and_sunset_times(self):
        display = CapturingFixture()
        display._draw_screen({
            "kind": "weather_sun",
            "sunrise_time": "07:08",
            "sunset_time": "18:29",
        }, phase=0)
        text = [item[0] for item in display.drawn]
        self.assertIn("SUNRISE", "".join(text))
        self.assertIn("07:08", text)
        self.assertIn("SUNSET", "".join(text))
        self.assertIn("18:29", text)

    def test_sun_weather_animation_runs_sunrise_then_sunset(self):
        self.assertEqual(
            led_display._sun_weather_icon_y("clear_day", 0),
            led_display.SUN_WEATHER_RISE_START_Y,
        )
        self.assertEqual(
            led_display._sun_weather_icon_y("clear_night", 0),
            led_display.SUN_WEATHER_SET_START_Y,
        )
        for phase in range(0, int(led_display.SUN_WEATHER_TOTAL_ANIMATION_SECONDS) + 1):
            sun_y = led_display._sun_weather_icon_y("clear_day", phase)
            moon_y = led_display._sun_weather_icon_y("clear_night", phase)
            self.assertGreaterEqual(sun_y, 0)
            self.assertLessEqual(
                sun_y + 21,
                32,
            )
            self.assertGreaterEqual(moon_y, 0)
            self.assertLessEqual(
                moon_y + 21,
                32,
            )

        midpoint = led_display.SUN_WEATHER_ANIMATION_SECONDS / 2
        sun_mid = led_display._sun_weather_icon_y("clear_day", midpoint)
        moon_mid = led_display._sun_weather_icon_y("clear_night", midpoint)
        self.assertLess(sun_mid, led_display.SUN_WEATHER_RISE_START_Y)
        self.assertGreater(sun_mid, led_display.SUN_WEATHER_ICON_Y)
        self.assertEqual(moon_mid, led_display.SUN_WEATHER_SET_START_Y)

        sunset_mid = led_display.SUN_WEATHER_ANIMATION_SECONDS + midpoint
        self.assertEqual(
            led_display._sun_weather_icon_y("clear_day", sunset_mid),
            led_display.SUN_WEATHER_ICON_Y,
        )
        moon_mid = led_display._sun_weather_icon_y("clear_night", sunset_mid)
        self.assertGreater(moon_mid, led_display.SUN_WEATHER_SET_START_Y)
        self.assertLess(moon_mid, led_display.SUN_WEATHER_ICON_Y)

        self.assertEqual(len(led_display._celestial_sprite_rows("clear_day")), 21)
        self.assertEqual(len(led_display._celestial_sprite_rows("clear_night")), 21)
        self.assertEqual(led_display.WEATHER_SPRITE_PALETTE["Y"], 0xFFAA00)
        self.assertEqual(led_display.WEATHER_SPRITE_PALETTE["B"], 0x0055FF)

        for phase in (
            led_display.SUN_WEATHER_TOTAL_ANIMATION_SECONDS,
            led_display.SUN_WEATHER_TOTAL_ANIMATION_SECONDS + 5,
        ):
            self.assertEqual(
                led_display._sun_weather_icon_y("clear_day", phase),
                led_display.SUN_WEATHER_ICON_Y,
            )
            self.assertEqual(
                led_display._sun_weather_icon_y("clear_night", phase),
                led_display.SUN_WEATHER_ICON_Y,
            )
            self.assertFalse(led_display._sun_weather_animation_active(phase))
        self.assertTrue(led_display._sun_weather_animation_active(led_display.SUN_WEATHER_ANIMATION_SECONDS))

    def test_departure_statuses_share_one_vertical_column(self):
        display = CapturingFixture()
        screen = {
            "kind": "rail_combined",
            "services": [
                {"time": "12:00", "destination": "Waterloo", "platform": "1", "status": "On time"},
                {"time": "12:10", "destination": "Waterloo", "platform": "2", "status": "On time"},
                {"time": "12:20", "destination": "Waterloo", "platform": "3", "status": "On time"},
                {"time": "12:30", "destination": "Waterloo", "platform": "4", "status": "On time"},
            ],
        }

        display._draw_screen(screen, phase=0, clock_date="2026-09-15")

        status_x = [x for text, x, _y, _color in display.drawn if text == "On time"]
        self.assertEqual(len(status_x), 4)
        self.assertEqual(len(set(status_x)), 1)
        ordinals = [text for text, _x, _y, _color in display.drawn if text in ("1st", "2nd", "3rd", "4th")]
        self.assertEqual(ordinals[:4], ["1st", "2nd", "3rd", "4th"])

    def test_departure_cancelled_status_fits_after_left_shifted_platform(self):
        display = CapturingFixture()
        display._draw_screen({
            "kind": "rail_combined",
            "services": [{
                "time": "12:00", "destination": "Millwall FC", "platform": "2",
                "cancelled": True, "status": "CANCELLED",
            }],
        }, phase=0, clock_date="2026-09-15")

        platform = next(item for item in display.drawn if item[0] == "P2")
        cancelled = next(item for item in display.drawn if item[0] == "CANCELLED")
        self.assertEqual(platform[1], 154)
        self.assertEqual(platform[2], cancelled[2])
        self.assertGreaterEqual(cancelled[1], platform[1] + 3 * led_display.WEATHER_FONT_WIDTH)

    def test_matrix_departure_cancelled_status_fits_after_left_shifted_platform(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        display.drawn = []
        display.font = object()
        display._text = lambda value, x, y, color: display.drawn.append(
            (str(value), int(x), int(y), color)
        )
        display._label = lambda group, value, color, x, y: display.drawn.append(
            (str(value), int(x), int(y), color)
        )
        service = {
            "scheduled": "12:00", "destination": "London Waterloo",
            "platform": "2", "cancelled": True, "status": "CANCELLED",
        }
        on_time = {
            "scheduled": "12:10", "destination": "Wimbledon",
            "platform": "3", "cancelled": False, "status": "On time",
        }

        with mock.patch.object(led_display, "MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT", False):
            display._rail_service([], service, (255, 255, 255), 0, 12, 250)
            display._rail_service([], on_time, (255, 255, 255), 0, 20, 250, ordinal=2)

        platforms = {item[0]: item for item in display.drawn if item[0] in ("P2", "P3")}
        statuses = {item[0]: item for item in display.drawn if item[0] in ("CANCELLED", "On time")}
        self.assertEqual(platforms["P2"][1], 154)
        self.assertEqual(platforms["P3"][1], 154)
        for status_name, platform_name in (("CANCELLED", "P2"), ("On time", "P3")):
            self.assertEqual(platforms[platform_name][2], statuses[status_name][2])
            self.assertGreaterEqual(
                statuses[status_name][1],
                platforms[platform_name][1] + 3 * led_display.WEATHER_FONT_WIDTH,
            )
        status_right_edges = {
            statuses[name][1] + len(name) * led_display.WEATHER_FONT_WIDTH
            for name in statuses
        }
        self.assertEqual(len(status_right_edges), 1)


if __name__ == "__main__":
    unittest.main()
