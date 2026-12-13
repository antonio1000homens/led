"""Regression coverage for the time-first SL7 two-column timetable."""

import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.modules.setdefault("board", types.SimpleNamespace(GP0=0))
import display as led_display


def combined_screen():
    return {
        "kind": "bus_departures_combined",
        "directions": {
            "new-malden": {
                "status": "ok", "stale": False, "enabled": True,
                "departures": [
                    {"local_time": "21:05", "due_text": "15m"},
                    {"local_time": "21:35", "due_text": "Due"},
                    {"local_time": "21:40", "due_text": "50m", "cancelled": True},
                ],
            },
            "heathrow": {
                "status": "ok", "stale": False, "enabled": True,
                "departures": [{"local_time": "20:54", "due_text": "4m"}],
            },
        },
    }


class Sl7ColumnTests(unittest.TestCase):
    def test_countdown_is_labelled_without_losing_due_or_cancellation(self):
        self.assertEqual(led_display.split_sl7_due_text("15m"), "Due in 15m")
        self.assertEqual(led_display.split_sl7_due_text("Due"), "Due in 0m")
        self.assertEqual(led_display.split_sl7_due_text("CXL"), "CXL")
        self.assertLessEqual(
            led_display.SL7_DUE_COLUMN_X + len("Due in 999m") * (
                led_display.WEATHER_FONT_WIDTH + led_display.WEATHER_GAP
            ), 128,
        )

    def test_matrix_first_column_is_time_second_is_due_in(self):
        display = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        display._label = mock.Mock()
        group = []
        display._bus_departures_split(group, combined_screen())
        calls = display._label.call_args_list
        self.assertIn(mock.call(group, "21:05", 0xFFFFFF, 2, 11), calls)
        self.assertIn(mock.call(group, "Due in", 0xFFAA00, 42, 11), calls)
        self.assertIn(mock.call(group, "15m", 0xFFFFFF, 84, 11), calls)
        self.assertIn(mock.call(group, "21:35", 0xFFFFFF, 2, 19), calls)
        self.assertIn(mock.call(group, "Due in", 0xFFAA00, 42, 19), calls)
        self.assertIn(mock.call(group, "0m", 0xFFFFFF, 84, 19), calls)
        self.assertIn(mock.call(group, "21:40", 0xFF3300, 2, 27), calls)
        self.assertIn(mock.call(group, "CXL", 0xFF3300, 42, 27), calls)
        self.assertIn(mock.call(group, "20:54", 0xFFFFFF, 130, 11), calls)
        self.assertIn(mock.call(group, "Due in", 0xFFAA00, 170, 11), calls)
        self.assertIn(mock.call(group, "4m", 0xFFFFFF, 212, 11), calls)

    def test_fixture_matches_time_first_and_countdown_order(self):
        display = led_display.FixtureDisplay.__new__(led_display.FixtureDisplay)
        display._text = mock.Mock()
        display._draw_screen(combined_screen(), 0)
        calls = display._text.call_args_list
        self.assertIn(mock.call("21:05", 2, 8, (255, 255, 255)), calls)
        self.assertIn(mock.call("Due in", 42, 8, (255, 170, 0)), calls)
        self.assertIn(mock.call("15m", 77, 8, (255, 255, 255)), calls)
        self.assertIn(mock.call("Due in", 42, 16, (255, 170, 0)), calls)
        self.assertIn(mock.call("0m", 77, 16, (255, 255, 255)), calls)
        self.assertIn(mock.call("CXL", 42, 24, (255, 51, 0)), calls)
        self.assertIn(mock.call("20:54", 130, 8, (255, 255, 255)), calls)
        self.assertIn(mock.call("Due in", 170, 8, (255, 170, 0)), calls)
        self.assertIn(mock.call("4m", 205, 8, (255, 255, 255)), calls)

    def test_new_malden_matrix_and_fixture_use_same_columns(self):
        from datetime import datetime, timezone
        now = int(datetime(2026, 10, 13, 15, 0, tzinfo=timezone.utc).timestamp())
        screen = {"kind": "bus_departures_combined", "bus_layout": "new_malden_j_l",
                  "directions": {"j": {"status": "ok", "observed_at": "2026-10-13T15:00:00Z",
                    "departures": [{"route": "SL7", "destination": "Croydon",
                      "time_basis": "live_prediction", "estimated": "2026-10-13T15:02:00Z"}]},
                    "l": {"status": "disabled"}}}
        matrix = led_display.MatrixDisplay.__new__(led_display.MatrixDisplay)
        matrix._label = mock.Mock()
        group = []
        matrix._bus_departures_split(group, screen, now, 0, "16:00")
        self.assertIn(mock.call(group, "1st", 0x00AAFF, 1, 11), matrix._label.call_args_list)
        self.assertIn(mock.call(group, "SL7", 0x00AAFF, 26, 11), matrix._label.call_args_list)
        self.assertIn(mock.call(group, "Croydon", 0x00AAFF, 51, 11), matrix._label.call_args_list)
        self.assertIn(mock.call(group, "2m", 0x00AAFF, 102, 11), matrix._label.call_args_list)
        self.assertIn(mock.call(group, "16:00", 0xFFAA00, 224, 3), matrix._label.call_args_list)
        self.assertIn(mock.call(group, "OFF", 0xFFFFFF, 129, 11), matrix._label.call_args_list)
        fixture = led_display.FixtureDisplay.__new__(led_display.FixtureDisplay)
        fixture._text = mock.Mock()
        fixture._draw_screen(screen, 0, clock_time="16:00", now_epoch=now)
        self.assertIn(mock.call("1st", 1, 8, (0, 170, 255)), fixture._text.call_args_list)
        self.assertIn(mock.call("2m", 102, 8, (0, 170, 255)), fixture._text.call_args_list)
        self.assertIn(mock.call("16:00", 224, 0, (255, 170, 0)), fixture._text.call_args_list)
        self.assertIn(mock.call("OFF", 129, 8, (255, 255, 255)), fixture._text.call_args_list)

    def test_ordinal_fields_fit_and_upcoming_rows_keep_normal_colors(self):
        fields = led_display.NEW_MALDEN_ROW_FIELDS
        for (offset,width),(next_offset,_) in zip(fields,fields[1:]):
            self.assertLessEqual(offset+width*6,next_offset)
        self.assertLessEqual(fields[-1][0]+fields[-1][1]*6,128)
        row = led_display._new_malden_row_fields(("SL7","Heathrow","999m","10th"))
        self.assertEqual(row, [(1,"10th",0xFFAA00),(26,"SL7",0xFFAA00),
                               (51,"Heathrow",0xFFFFFF),(102,"999m",0xFFFFFF)])
        self.assertEqual(led_display._new_malden_destination("West Croydon"),"Croydon")
        simulator = (Path(__file__).parents[1] / "simulator/index.html").read_text()
        self.assertIn("ordinal:ordinalLabel(index+1)",simulator)
        self.assertIn("first?'#00aaff':color",simulator)
        self.assertIn("departureScrollState(phase,upcoming,pause,2)", simulator)
        self.assertIn("context.rect(x,16*FONT_PIXEL_SCALE,128*FONT_PIXEL_SCALE,16*FONT_PIXEL_SCALE)", simulator)

    def test_browser_simulator_has_matching_time_first_columns(self):
        simulator = (Path(__file__).parents[1] / "simulator/index.html").read_text()
        split = simulator.split("function drawSplitSl7(screen)", 1)[1].split(
            "function drawBusDepartures", 1
        )[0]
        self.assertIn("drawLedText(String(item.local_time || '--:--').slice(0,5), x + 2 * FONT_PIXEL_SCALE, y)", split)
        self.assertIn("drawLedText('Due in ', x + 42 * FONT_PIXEL_SCALE, y)", split)
        self.assertIn("drawLedText(countdown, x + (42 + 7 * 5) * FONT_PIXEL_SCALE, y)", split)
        self.assertIn("'Due in '", split)
        self.assertIn("due === 'Due' ? '0m'", split)


if __name__ == "__main__":
    unittest.main()
