"""Exercise firmware sleep/clock functions without importing hardware code.py."""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

from flash_events import FlashState, _iso_epoch


class ReminderClockLoopTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.due = _iso_epoch("2026-10-04T12:00:00Z")
        self.flash = FlashState(enabled=True)
        self.flash.accept({
            "id": "sleep-reminder", "type": "reminder", "event": "scheduled",
            "label": "Test", "due_at": "2026-10-04T12:00:00Z",
            "expires_at": "2026-10-04T12:05:00Z",
            "published_at": "2026-10-04T11:59:00Z",
        }, 0, self.due - 1)
        self.pauses = []
        self.polls = []
        self.reports = []
        self.scope = {
            "time": SimpleNamespace(monotonic=lambda: self.now, sleep=self.sleep),
            "ticks_ms": lambda: round(self.now * 1000),
            "clock": SimpleNamespace(epoch=lambda now: self.due - 1 + now,
                                     date_text=lambda now: "2026-10-04"),
            "flash": self.flash, "flash_resume": None, "last_render_key": "old",
            "rotation": SimpleNamespace(
                pause=self.pause, freeze=self.pause, screens=[{"kind": "quotes"}],
                current=lambda now: ({"kind": "quotes"}, 0),
                is_maintenance_screen=lambda screen: True,
            ),
            "display": SimpleNamespace(animation_active=lambda screen, phase: False),
            "mqtt": SimpleNamespace(
                poll=lambda now, allow_connect=False: self.polls.append((now, allow_connect)),
                report_if_due=lambda now: self.reports.append(now),
            ),
            "buttons": None,
            "mqtt_screens": SimpleNamespace(
                expire=lambda epoch, expire_lessons=True: [],
                lesson_visibility_changed=lambda epoch, date: False,
            ),
            "mqtt_screens_changed": False,
            "mqtt_screens_update_pending": False,
            "last_lesson_check": None,
            "timer_update_pending": False,
            "_apply_pending_mqtt_screen_updates": lambda now: False,
            "_BUTTON_POLL_SECONDS": 0.05, "_MQTT_SLEEP_POLL_SECONDS": 0.25,
        }
        root = Path(__file__).resolve().parents[1]
        tree = ast.parse((root / "code.py").read_text())
        names = {"_sleep_interruptible", "_reminder_epoch", "_flash_started",
                 "_service_reminder_clock", "_mqtt_connection_allowed"}
        functions = ast.Module(body=[node for node in tree.body
                                    if isinstance(node, ast.FunctionDef)
                                    and node.name in names], type_ignores=[])
        exec(compile(functions, "code.py", "exec"), self.scope)

    def sleep(self, seconds):
        self.now += seconds

    def pause(self, now):
        self.pauses.append(now)
        return ("departures", 2.5)

    def test_static_sleep_wakes_at_local_due_time(self):
        self.scope["_sleep_interruptible"](30, service_mqtt=True)
        self.assertGreaterEqual(self.now, 1)
        self.assertLess(self.now, 1.06)
        self.assertEqual(len(self.pauses), 1)
        self.assertTrue(self.reports)
        self.assertEqual(self.scope["flash_resume"], ("departures", 2.5))
        self.assertTrue(self.flash.active(self.now))
        self.assertIsNone(self.scope["last_render_key"])

    def test_due_checks_during_frames_do_not_poll_or_pause_twice(self):
        self.now = 0.9
        self.assertFalse(self.scope["_service_reminder_clock"](0.9))
        self.now = 1.0
        self.assertTrue(self.scope["_service_reminder_clock"](1.0))
        self.now = 1.1
        self.assertFalse(self.scope["_service_reminder_clock"](1.1))
        self.assertEqual(self.polls, [])
        self.assertEqual(self.pauses, [1000])

    def test_static_sleep_wakes_immediately_for_an_accepted_timer_snapshot(self):
        def accept_timer(now, allow_connect=False):
            self.polls.append((now, allow_connect))
            self.scope["timer_update_pending"] = True

        self.scope["mqtt"].poll = accept_timer
        self.scope["_sleep_interruptible"](30, service_mqtt=True)

        self.assertGreater(self.now, 0)
        self.assertLess(self.now, 0.1)
        self.assertEqual(len(self.polls), 1)
        self.assertFalse(self.scope["timer_update_pending"])

    def test_static_sleep_wakes_for_individual_lesson_expiry(self):
        self.scope["mqtt_screens"].lesson_visibility_changed = (
            lambda epoch, date: epoch >= self.due
        )
        # The reminder is due at the same time; the lesson transition must
        # wake the rotation even though the overall MQTT slot has not expired.
        self.scope["_sleep_interruptible"](30, service_mqtt=True)
        self.assertGreaterEqual(self.now, 1)
        self.assertLess(self.now, 1.06)
        self.assertTrue(self.scope["mqtt_screens_update_pending"])

    def test_static_sleep_wakes_after_applying_preexisting_screen_update(self):
        # The main loop can stage an expiry just before rendering, then clear
        # its changed flag before this sleep. Applying the pending rotation
        # update must wake the display rather than leave the expired page up.
        self.scope["mqtt_screens_update_pending"] = True
        self.scope["mqtt_screens_changed"] = False
        self.scope["_service_reminder_clock"] = lambda now: False
        applied = []

        def apply(now):
            if self.scope["mqtt_screens_update_pending"]:
                self.scope["mqtt_screens_update_pending"] = False
                applied.append(now)
                return True
            return False

        self.scope["_apply_pending_mqtt_screen_updates"] = apply
        self.scope["_sleep_interruptible"](20, service_mqtt=True)
        self.assertEqual(len(applied), 1)
        self.assertLess(self.now, 0.1)

    def test_pending_timer_snapshot_skips_static_sleep(self):
        self.scope["timer_update_pending"] = True
        self.scope["_sleep_interruptible"](30, service_mqtt=True)

        self.assertEqual(self.now, 0)
        self.assertEqual(self.polls, [])
        self.assertFalse(self.scope["timer_update_pending"])


if __name__ == "__main__":
    unittest.main()
