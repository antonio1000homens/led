import ast
from pathlib import Path
import types
import unittest
from timer_state import (TimerState, OvenTimerState, TimerRotation, iso_epoch,
                         accept_timer_message)
from timer_visuals import (
    OVEN_ROWS, OVEN_SYMBOLS, oven_heat_positions, clock_layout,
    oven_preheat_label_text, oven_preheat_label_scale,
    oven_preheat_label_position, oven_preheat_label_y,
)
from timer_state import PREHEAT_STALE_AFTER_SECONDS, format_minute_countdown
from flash_events import FlashState
import settings

class OvenTests(unittest.TestCase):
    def test_preheat_only_uses_the_frame_paced_matrix_scheduler(self):
        tree = ast.parse((Path(__file__).parents[1] / "code.py").read_text())
        helper = next(node for node in tree.body
                      if isinstance(node, ast.FunctionDef)
                      and node.name == "_smooth_oven_timer")
        assignment = next(node for node in ast.walk(tree)
                          if isinstance(node, ast.Assign)
                          and any(isinstance(target, ast.Name)
                                  and target.id == "smooth_animation"
                                  for target in node.targets))
        self.assertTrue(any(isinstance(node, ast.Call)
                            and isinstance(node.func, ast.Name)
                            and node.func.id == "_smooth_oven_timer"
                            for node in ast.walk(assignment.value)))
        scope = {"settings": types.SimpleNamespace(DISPLAY_BACKEND="matrix")}
        exec(compile(ast.Module(body=[helper], type_ignores=[]), "code.py", "exec"), scope)
        is_smooth = scope["_smooth_oven_timer"]
        self.assertTrue(is_smooth({"kind": "alexa_timer", "state": "running"}))
        self.assertTrue(is_smooth({"kind": "alexa_timer", "state": "complete"}))
        self.assertTrue(is_smooth({
            "kind": "alexa_timer", "state": "preheating", "preheat_active": True,
        }))
        self.assertTrue(is_smooth({
            "kind": "alexa_timer", "state": "paused", "timer_alternating": True,
        }))
        self.assertFalse(is_smooth({
            "kind": "alexa_timer", "state": "preheating", "preheat_active": False,
        }))
        scope["settings"].DISPLAY_BACKEND = "simulator"
        self.assertFalse(is_smooth({
            "kind": "alexa_timer", "state": "preheating", "preheat_active": True,
        }))

    def test_unified_snapshot_combinations_and_legacy_payloads(self):
        now = 1800000000
        oven = OvenTimerState()
        snapshots = (
            ({"state":"idle", "ends_at":None,
              "preheat":{"active":False,"current":None,"target":None}}, False, None),
            ({"state":"idle", "ends_at":None,
              "preheat":{"active":True,"current":85,"target":180,"observed_at":now}}, True, None),
            ({"state":"active", "ends_at":now+120,
              "preheat":{"active":False,"current":None,"target":None}}, False, 120),
            ({"state":"active", "ends_at":now+120,
              "preheat":{"active":True,"current":85.5,"target":180,"observed_at":now}}, True, 120),
        )
        for payload, preheating, remaining in snapshots:
            self.assertTrue(oven.accept(payload, now, 10)[0])
            selected = oven.selected(now, 10)
            self.assertEqual(selected is not None, preheating or remaining is not None)
            if selected is not None:
                self.assertEqual(selected["preheat_active"], preheating)
                self.assertEqual(selected["remaining_seconds"], remaining)
                self.assertFalse(selected["preheat_stale"])
        self.assertTrue(oven.accept({"state":"active", "ends_at":now+90}, now, 20)[0])
        self.assertFalse(oven.selected(now, 20)["preheat_active"])
        self.assertTrue(oven.accept({"state":"idle", "ends_at":None}, now, 21)[0])
        self.assertIsNone(oven.selected(now, 21))

    def test_preheat_persists_independently_and_updates_do_not_reset_countdown(self):
        now = 1800000000
        oven = OvenTimerState()
        first = {"state":"active", "ends_at":now+300,
                 "preheat":{"active":True,"current":80,"target":180,"observed_at":now}}
        self.assertTrue(oven.accept(first, now, 10)[0])
        self.assertEqual(oven.selected(now, 10)["remaining_seconds"], 300)
        rotation = TimerRotation()
        rotation.select({}, oven, now, 10, now)
        rotation_until = rotation.until
        second = dict(first, preheat={"active":True,"current":85,"target":180,"observed_at":now+30})
        self.assertTrue(oven.accept(second, now+30, 40)[0])
        selected = oven.selected(now+30, 40)
        self.assertEqual(selected["remaining_seconds"], 270)
        self.assertEqual(selected["preheat_current"], 85.0)
        rotation.select({}, oven, now+30, 11, now+30)
        self.assertEqual(rotation.until, rotation_until)
        self.assertTrue(oven.accept({"state":"idle", "ends_at":None,
            "preheat":{"active":True,"current":95,"target":180,"observed_at":now+31}}, now+31, 41)[0])
        self.assertEqual(oven.selected(None, 42)["preheat_target"], 180.0)
        self.assertTrue(oven.accept({"state":"idle", "ends_at":None,
            "preheat":{"active":False,"current":None,"target":None}}, now+32, 42)[0])
        self.assertIsNone(oven.selected(now+32, 42))

    def test_expired_retained_countdown_does_not_block_preheat_and_invalid_keeps_state(self):
        now = 1800000000
        oven = OvenTimerState()
        self.assertTrue(oven.accept({"state":"active", "ends_at":now+60,
            "preheat":{"active":True,"current":80,"target":180}}, now, 0)[0])
        expired = {"state":"active", "ends_at":now-1,
                   "preheat":{"active":True,"current":90,"target":180}}
        self.assertTrue(oven.accept(expired, now, 1)[0])
        self.assertIsNone(oven.ends_epoch)
        self.assertEqual(oven.selected(None, 1)["preheat_current"], 90.0)
        invalid = {"state":"idle", "ends_at":None,
                   "preheat":{"active":True,"current":True,"target":180}}
        self.assertFalse(oven.accept(invalid, now, 2)[0])
        self.assertEqual(oven.selected(None, 2)["preheat_current"], 90.0)
        self.assertTrue(oven.accept({"state":"active","ends_at":now-1,
            "preheat":{"active":False,"current":None,"target":None}}, now, 3)[0])
        self.assertIsNone(oven.selected(now, 3))

    def test_expired_retained_deadline_before_clock_sync_keeps_preheat(self):
        now = 1800000000
        oven = OvenTimerState()
        payload = {"state":"active", "ends_at":now-5,
                   "preheat":{"active":True,"current":90,"target":180,
                              "observed_at":now-1}}
        self.assertTrue(oven.accept(payload, None, 0)[0])
        before_sync = oven.selected(None, 1)
        self.assertEqual(before_sync["state"], "preheating")
        self.assertEqual(before_sync["preheat_current"], 90.0)
        self.assertTrue(before_sync["preheat_stale"])
        self.assertEqual(oven.ends_epoch, now-5)
        after_sync = oven.selected(now, 2)
        self.assertEqual(after_sync["state"], "preheating")
        self.assertIsNone(after_sync["remaining_seconds"])
        self.assertIsNone(oven.ends_epoch)
        self.assertEqual(after_sync["preheat_current"], 90.0)
        self.assertFalse(after_sync["preheat_stale"])
        self.assertEqual(after_sync["preheat_observed_at"], now-1)

    def test_retained_preheat_is_marked_stale_after_grace_but_is_not_cleared(self):
        now = 1800000000
        oven = OvenTimerState()
        self.assertTrue(oven.accept({"state":"idle", "ends_at":None,
            "preheat":{"active":True,"current":100,"target":200,"observed_at":now}}, now, 0)[0])
        self.assertFalse(oven.selected(now, 1)["preheat_stale"])
        self.assertFalse(oven.selected(now+3600, 3601)["preheat_stale"])
        stale = oven.selected(now+PREHEAT_STALE_AFTER_SECONDS+1,
                              PREHEAT_STALE_AFTER_SECONDS+2)
        self.assertTrue(stale["preheat_stale"])
        self.assertEqual(stale["preheat_current"], 100.0)
        self.assertEqual(stale["preheat_target"], 200.0)
        self.assertEqual(oven_preheat_label_text(100, 200, stale["preheat_stale"]), "~100/200C")

    def test_retained_preheat_reconnect_reboot_and_fresh_recovery(self):
        now = 1800000000
        retained = {"state":"idle", "ends_at":None,
                    "preheat":{"active":True,"current":85,"target":180,"observed_at":now}}
        live = OvenTimerState()
        self.assertTrue(live.accept(retained, now, 10)[0])
        # MQTT disconnect does not clear the last retained values.
        self.assertEqual(live.selected(now+600, 610)["preheat_current"], 85.0)
        self.assertEqual(live.selected(now+600, 610)["preheat_observed_at"], now)

        # Unknown or invalid source telemetry must not become an idle snapshot
        # or replace the last verified observation time.
        unavailable = {"state":"idle", "ends_at":None,
                       "preheat":{"active":True,"current":None,"target":180,
                                  "observed_at":now+600}}
        self.assertFalse(live.accept(unavailable, now+600, 611)[0])
        preserved = live.selected(now+600, 611)
        self.assertTrue(preserved["preheat_active"])
        self.assertEqual(preserved["preheat_current"], 85.0)
        self.assertEqual(preserved["preheat_observed_at"], now)

        # A board reboot starts with an empty store and restores from the
        # broker's retained complete snapshot, including an old/stale one.
        rebooted = OvenTimerState()
        self.assertTrue(rebooted.accept(retained, now+PREHEAT_STALE_AFTER_SECONDS+1, 0)[0])
        restored = rebooted.selected(now+PREHEAT_STALE_AFTER_SECONDS+1, 1)
        self.assertTrue(restored["preheat_stale"])
        self.assertEqual(restored["preheat_current"], 85.0)

        recovered = {"state":"idle", "ends_at":None,
                     "preheat":{"active":True,"current":92,"target":180,
                                "observed_at":now+PREHEAT_STALE_AFTER_SECONDS+2}}
        self.assertTrue(rebooted.accept(recovered, now+PREHEAT_STALE_AFTER_SECONDS+2, 2)[0])
        refreshed = rebooted.selected(now+PREHEAT_STALE_AFTER_SECONDS+2, 2)
        self.assertFalse(refreshed["preheat_stale"])
        self.assertEqual(refreshed["preheat_current"], 92.0)

    def test_temperature_label_geometry_at_supported_values_and_clock_widths(self):
        for current, target in ((9, 180), (100, 180), (180, 180)):
            for stale in (False, True):
                text = oven_preheat_label_text(current, target, stale)
                for countdown in (None, 59*60, 60*60, 99*3600, 100*3600, 168*3600):
                    clock_left = (256 if countdown is None else
                                  clock_layout(format_minute_countdown(countdown))[0])
                    scale = oven_preheat_label_scale(text, clock_left)
                    width = len(text) * 4 * scale
                    x = oven_preheat_label_position(text, clock_left, scale)
                    self.assertGreaterEqual(x, 60)
                    self.assertLessEqual(x + width + 8, clock_left)
                    self.assertEqual(oven_preheat_label_y(scale), (32 - 5 * scale) // 2)
                    self.assertIn(scale, (2, 3, 4))

    def test_preheat_validation_size_clock_gate_and_kitchen_isolation(self):
        now = 1800000000
        oven = OvenTimerState()
        payload = '{"state":"active","ends_at":%d,"preheat":{"active":true,"current":85,"target":180}}' % (now+60)
        self.assertTrue(oven.accept(payload, None, 0)[0])
        self.assertEqual(oven.selected(None, 1)["state"], "preheating")
        self.assertTrue(oven.selected(None, 1)["preheat_stale"])
        self.assertEqual(oven.selected(now, 2)["remaining_seconds"], 60)
        self.assertFalse(oven.accept(" " * 257, now, 3)[0])
        for bad in (
            {"state":"idle","ends_at":now},
            {"state":"active","ends_at":True,"preheat":{"active":False,"current":None,"target":None}},
            {"state":"idle","ends_at":None,"preheat":{"active":False,"current":85,"target":None}},
            {"state":"idle","ends_at":None,"preheat":{"active":True,"current":float("inf"),"target":180}},
            {"state":"idle","ends_at":None,"preheat":{"active":True,"current":85,"target":180,"observed_at":True}},
        ):
            self.assertFalse(oven.accept(bad, now, 3)[0])
        kitchen = OvenTimerState("oven-kitchen", "kitchen", "Kitchen Timer", "kitchen", allow_preheat=False)
        self.assertFalse(kitchen.accept({"state":"idle","ends_at":None,
            "preheat":{"active":True,"current":85,"target":180}}, now, 0)[0])

    def test_default_oven_topic_is_explicit_and_separate_from_alexa(self):
        self.assertEqual(settings.MQTT_TIMER_TOPIC, "led/timer/+")
        self.assertEqual(settings.MQTT_OVEN_TIMER_TOPIC, "led/timers/oven")

    def test_topic_router_accepts_ha_contract_without_changing_alexa_contract(self):
        now = iso_epoch("2026-11-28T17:00:00Z")
        oven = OvenTimerState()
        alexa = TimerState("living-room-alexa")
        stores = {"living-room-alexa": alexa}

        handled, is_oven, accepted, reason = accept_timer_message(
            "led/timers/oven",
            '{"state":"active","ends_at":%d}' % (now + 60),
            "led/timer/+", "led/timers/oven", stores, oven,
            now, now, 0,
        )
        self.assertEqual((handled, is_oven, accepted, reason),
                         (True, True, True, "accepted"))
        self.assertEqual(oven.selected(now, 1)["remaining_seconds"], 59)

        handled, is_oven, accepted, reason = accept_timer_message(
            "led/timers/oven", '{"state":"active","ends_at":%d}' % (now + 90),
            "broken-wildcard", "led/timers/oven", stores, oven,
            now, now, 1,
        )
        self.assertEqual((handled, is_oven, accepted, reason),
                         (True, True, True, "accepted"))
        self.assertEqual(oven.selected(now + 1, 2)["remaining_seconds"], 89)

        snapshot = {
            "schema_version": 1,
            "event": "upsert",
            "source": "homeassistant",
            "device": "living-room-alexa",
            "published_at": "2026-11-28T17:00:00Z",
            "timers": [{"timer_id": "a", "state": "running",
                        "ends_at": "2026-11-28T17:01:00Z"}],
        }
        handled, is_oven, accepted, reason = accept_timer_message(
            "led/timer/living-room-alexa", snapshot,
            "led/timer/+", "led/timers/oven", stores, oven,
            now, now, 0,
        )
        self.assertEqual((handled, is_oven, accepted, reason),
                         (True, False, True, "accepted"))
        self.assertEqual(alexa.selected(now, 1)["timer_id"], "a")

        handled, _, _, reason = accept_timer_message(
            "led/timers/not-oven", '{"state":"idle","ends_at":null}',
            "led/timer/+", "led/timers/oven", stores, oven,
            now, now, 0,
        )
        self.assertFalse(handled)
        self.assertEqual(reason, "unhandled_topic")

    def test_topic_router_honours_custom_oven_topic_and_missing_clock(self):
        now = 1800000000
        oven = OvenTimerState()
        handled, is_oven, accepted, reason = accept_timer_message(
            "home/oven/countdown", '{"state":"active","ends_at":1800000060}',
            "led/timer/+", "home/oven/countdown", {}, oven,
            None, None, 0,
        )
        self.assertEqual((handled, is_oven, accepted, reason),
                         (True, True, True, "accepted"))
        self.assertIsNone(oven.selected(None, 1))
        self.assertEqual(oven.selected(now, 2)["remaining_seconds"], 60)
        handled, is_oven, accepted, reason = accept_timer_message(
            "home/oven/countdown", '{"state":"active","ends_at":true}',
            "led/timer/+", "home/oven/countdown", {}, oven,
            now, now, 3,
        )
        self.assertEqual((handled, is_oven, accepted), (True, True, False))
        self.assertIn("invalid oven deadline", reason)

    def test_lifecycle_and_clock(self):
        t = OvenTimerState()
        now = 1800000000
        self.assertTrue(t.accept('{"state":"active","ends_at":1800000060}', None, 0)[0])
        self.assertIsNone(t.selected(None, 1))
        self.assertEqual(t.selected(now, 2)["remaining_seconds"], 60)
        self.assertEqual(t.selected(now + 10, 12)["remaining_seconds"], 50)
        self.assertFalse(t.accept({"state":"active","ends_at":True}, now, 12)[0])
        self.assertTrue(t.accept({"state":"active","ends_at":now+120}, now+10, 12)[0])
        self.assertEqual(t.selected(now+10, 12)["remaining_seconds"], 110)
        self.assertIsNone(t.selected(now+120, 122))
        self.assertFalse(t.accept({"state":"active","ends_at":now+120}, now+120, 122)[0])
        self.assertTrue(t.accept({"state":"active","ends_at":now+180}, now+120, 122)[0])
        self.assertTrue(t.accept({"state":"idle","ends_at":None}, now+121, 123)[0])
        self.assertIsNone(t.selected(now+121, 123))

    def test_grouped_alexa_timers_rotate_with_oven_without_reset_on_repeated_reads(self):
        now = iso_epoch("2026-11-28T12:00:00Z")
        a = TimerState()
        a.accept({"schema_version":1,"event":"upsert","source":"homeassistant",
                  "device":"living-room-alexa","published_at":"2026-11-28T12:00:00Z",
                  "timers":[{"timer_id":"a","state":"running","ends_at":"2026-11-28T12:05:00Z"},
                            {"timer_id":"b","state":"paused","remaining_seconds":20}]}, now, 0)
        o = OvenTimerState()
        o.accept({"state":"active","ends_at":now+180}, now, 0)
        rot = TimerRotation()
        def pick(sec):
            return rot.select({"living-room-alexa":a}, o, now+sec, sec, now+sec)
        self.assertEqual([item["timer_id"] for item in pick(0)["timers"]], ["a", "b"])
        self.assertEqual([item["timer_id"] for item in pick(5)["timers"]], ["a", "b"])
        self.assertEqual(pick(6)["timer_id"], "primary")
        self.assertEqual([item["timer_id"] for item in pick(12)["timers"]], ["a", "b"])
        self.assertEqual(pick(18)["timer_id"], "primary")

    def test_integrated_timer_presentation_uses_a_session_clock_and_stable_membership(self):
        now = iso_epoch("2027-01-15T08:00:00Z")
        device = "living-room-alexa"
        store = TimerState(device)
        def snapshot(published_at, count, label_prefix="Timer", theme="meal",
                     theme_status="ready"):
            timers = [{"timer_id": "t{}".format(index), "state": "paused",
                       "remaining_seconds": 300 - index,
                       "duration_seconds": 360,
                       "label": "{} {}".format(label_prefix, index),
                       "theme_status": theme_status,
                       "theme": None if theme_status == "pending" else theme}
                      for index in range(count)]
            return {"schema_version": 1, "event": "upsert", "source": "homeassistant",
                    "device": device, "published_at": published_at, "timers": timers}

        self.assertTrue(store.accept(snapshot("2027-01-15T08:00:00Z", 8,
                                             theme_status="pending"), now, 36000)[0])
        rotation = TimerRotation()
        states = {device: store}
        def present(seconds, visible=True, epoch_offset=None):
            epoch_offset = seconds if epoch_offset is None else epoch_offset
            selected = rotation.select(states, OvenTimerState(), now + epoch_offset,
                                       36000 + seconds, now + epoch_offset)
            return rotation.presentation_screen(selected, 36000 + seconds, visible)

        first, first_phase = present(0)
        self.assertEqual((first["timer_page"], first["timer_focus"], first_phase),
                         (0, False, 0))
        self.assertEqual(len(first["timers"]), 8)
        self.assertEqual(first["state"], "paused")

        # A complete MQTT refresh changes caption/theme data, not membership,
        # so it must not restart the session-relative presentation clock.
        self.assertTrue(store.accept(snapshot("2027-01-15T08:00:02Z", 8,
                                             "Changed", "school", "ready"),
                                     now + 2, 36002)[0])
        refreshed, _ = present(2)
        self.assertFalse(refreshed["timer_focus"])
        focused, _ = present(6)
        self.assertEqual((focused["timer_page"], focused["timer_focus"],
                          focused["timer_id"], focused["label"], focused["theme"]),
                         (0, True, "t0", "Changed 0", "school"))
        self.assertEqual(focused["state"], focused["timers"][0]["state"])
        self.assertEqual(focused["progress"], focused["timers"][0]["progress"])

        # A higher-priority scene freezes the session; its time is not charged
        # to the overview/focus cycle when the timer presentation resumes.
        interrupted, _ = present(10, visible=False)
        self.assertTrue(interrupted["timer_focus"])
        resumed, _ = present(100)
        self.assertTrue(resumed["timer_focus"])
        next_page, _ = present(102)
        self.assertEqual((next_page["timer_page"], next_page["timer_focus"]), (1, False))
        self.assertEqual(next_page["timers"][0]["timer_id"], "t0")

        # A changed identity set deterministically restarts on overview page 0.
        self.assertTrue(store.accept(snapshot("2027-01-15T08:01:43Z", 4), now + 103,
                                     36103)[0])
        changed, _ = present(103)
        self.assertEqual((changed["timer_page"], changed["timer_focus"],
                          len(changed["timers"])), (0, False, 4))

        one, _ = rotation.presentation_screen({
            "device": device, "timer_id": "only", "state": "paused",
            "remaining_seconds": 10,
        }, 36200)
        self.assertFalse(one["timer_focus"])
        two, _ = rotation.presentation_screen({
            "device": device, "timer_id": "one", "state": "paused",
            "remaining_seconds": 10,
            "timers": [
                {"device": device, "timer_id": "one", "state": "paused",
                 "remaining_seconds": 10},
                {"device": "hall-alexa", "timer_id": "one", "state": "paused",
                 "remaining_seconds": 10},
            ],
        }, 36201)
        self.assertFalse(two["timer_focus"])
        self.assertEqual(len(two["timers"]), 2)

    def test_integrated_eight_timer_session_visits_each_page_while_paused(self):
        timers = [{"device": "living-room-alexa", "timer_id": "t{}".format(index),
                   "state": "paused", "remaining_seconds": 120,
                   "duration_seconds": 180, "progress": .25,
                   "label": "Timer {}".format(index), "theme": "meal",
                   "theme_status": "ready"}
                  for index in range(8)]
        active = {"device": "living-room-alexa", "timer_id": "t0",
                  "state": "paused", "timers": timers}
        rotation = TimerRotation()
        expected = [
            (0, False, None), (0, True, "t0"),
            (1, False, None), (1, True, "t3"),
            (2, False, None), (2, True, "t6"),
            (0, False, None),
        ]
        for seconds, expectation in zip(range(0, 42, 6), expected):
            with self.subTest(seconds=seconds):
                screen, _ = rotation.presentation_screen(active, 36000 + seconds)
                focused_id = screen["timer_id"] if screen["timer_focus"] else None
                self.assertEqual((screen["timer_page"], screen["timer_focus"],
                                  focused_id), expectation)
                self.assertTrue(screen["timer_alternating"])
                if screen["timer_focus"]:
                    self.assertEqual(screen["state"], "paused")
                    self.assertEqual(screen["theme"], "meal")

    def test_focused_timer_completion_uses_one_full_width_hold_then_restarts_overview(self):
        now = iso_epoch("2027-01-15T08:00:00Z")
        device = "living-room-alexa"
        store = TimerState(device)
        timers = [
            {"timer_id": "focus", "state": "running",
             "ends_at": "2027-01-15T08:00:07Z", "duration_seconds": 60,
             "label": "Focused"},
            {"timer_id": "later", "state": "running",
             "ends_at": "2027-01-15T08:01:00Z", "duration_seconds": 120,
             "label": "Later"},
            {"timer_id": "last", "state": "paused", "remaining_seconds": 90,
             "duration_seconds": 120, "label": "Last"},
        ]
        self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
            "source": "homeassistant", "device": device,
            "published_at": "2027-01-15T08:00:00Z", "timers": timers}, now, 9000)[0])
        rotation = TimerRotation()
        states = {device: store}
        oven = OvenTimerState()
        def present(seconds):
            selected = rotation.select(states, oven, now + seconds, 9000 + seconds,
                                       now + seconds)
            return rotation.presentation_screen(selected, 9000 + seconds)

        overview, _ = present(0)
        focused, _ = present(6)
        self.assertFalse(overview["timer_focus"])
        self.assertEqual((focused["timer_focus"], focused["timer_id"]), (True, "focus"))

        completed, completion_phase = present(7)
        self.assertEqual((completed["state"], completed["timer_id"],
                          completed["timer_focus"], completed["timers"][0]["timer_id"],
                          completed["progress"], completed["completion_elapsed_seconds"]),
                         ("complete", "focus", False, "focus", 1.0, 0.0))
        self.assertEqual(completion_phase, 0.0)
        held, _ = present(11)
        self.assertEqual((held["timer_id"], held["completion_elapsed_seconds"]),
                         ("focus", 4.0))
        returned, _ = present(12)
        self.assertEqual((returned["timer_page"], returned["timer_focus"],
                          [item["timer_id"] for item in returned["timers"]]),
                         (0, False, ["last", "later"]))

    def test_group_includes_same_label_timers_from_both_rooms(self):
        now = 1800000000
        living = TimerState("living-room-alexa")
        hall = TimerState("hall-alexa")
        for store, device in ((living, "living-room-alexa"), (hall, "hall-alexa")):
            self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
                "source": "homeassistant", "device": device,
                "published_at": "2027-01-15T08:00:00Z", "timers": [{
                    "timer_id": "tea", "state": "running",
                    "ends_at": "2027-01-15T08:05:00Z", "duration_seconds": 300,
                    "label": "Tea", "theme_status": "ready", "theme": "meal"}]}, now, 0)[0])
        selected = TimerRotation().select({"living-room-alexa": living, "hall-alexa": hall},
            OvenTimerState(), now, 0, now)
        self.assertEqual(len(selected["timers"]), 2)
        self.assertEqual({item["device"] for item in selected["timers"]},
                         {"living-room-alexa", "hall-alexa"})
        self.assertEqual({item["display_label"] for item in selected["timers"]},
                         {"Tea Living", "Tea Hall"})

    def test_eight_timer_group_is_bounded_and_simultaneous_completion_is_serial(self):
        now = 1800000000
        store = TimerState("living-room-alexa")
        timers = [{"timer_id": "t{}".format(i), "state": "running",
                   "ends_at": "2027-01-15T08:00:0{}Z".format(i + 1),
                   "duration_seconds": 60, "label": "Timer {}".format(i)}
                  for i in range(8)]
        self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
            "source": "homeassistant", "device": "living-room-alexa",
            "published_at": "2027-01-15T08:00:00Z", "timers": timers}, now, 0)[0])
        rotation = TimerRotation()
        selected = rotation.select({"living-room-alexa": store}, OvenTimerState(),
                                   now, 0, now)
        self.assertEqual(len(selected["timers"]), 8)
        initial_screen, _ = rotation.presentation_screen(selected, 0)
        self.assertFalse(initial_screen["timer_focus"])
        first = rotation.select({"living-room-alexa": store}, OvenTimerState(),
                                now + 1, 1, now + 1)
        self.assertEqual((first["state"], first["timer_id"]), ("complete", "t0"))
        first_screen, _ = rotation.presentation_screen(first, 1)
        self.assertEqual((first_screen["state"], first_screen["timer_id"],
                          first_screen["timer_focus"],
                          first_screen["completion_elapsed_seconds"]),
                         ("complete", "t0", False, 0.0))
        held = rotation.select({"living-room-alexa": store}, OvenTimerState(),
                               now + 3, 3, now + 3)
        self.assertEqual((held["state"], held["timer_id"]), ("complete", "t0"))
        held_screen, _ = rotation.presentation_screen(held, 3)
        self.assertEqual((held_screen["timer_id"],
                          held_screen["completion_elapsed_seconds"]), ("t0", 2.0))
        second = rotation.select({"living-room-alexa": store}, OvenTimerState(),
                                 now + 6, 6, now + 6)
        self.assertEqual((second["state"], second["timer_id"]), ("complete", "t1"))
        second_screen, _ = rotation.presentation_screen(second, 6)
        self.assertEqual((second_screen["state"], second_screen["timer_id"],
                          second_screen["timer_focus"],
                          second_screen["completion_elapsed_seconds"]),
                         ("complete", "t1", False, 0.0))
        third = rotation.select({"living-room-alexa": store}, OvenTimerState(),
                                now + 11, 11, now + 11)
        third_screen, _ = rotation.presentation_screen(third, 11)
        self.assertEqual((third_screen["state"], third_screen["timer_id"],
                          third_screen["timer_focus"]), ("complete", "t2", False))

    def test_same_room_simultaneous_finishes_get_one_full_width_hold_each(self):
        now = 1800000000
        device = "living-room-alexa"
        store = TimerState(device)
        self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
            "source": "homeassistant", "device": device,
            "published_at": "2027-01-15T08:00:00Z", "timers": [
                {"timer_id": "a", "state": "running",
                 "ends_at": "2027-01-15T08:00:01Z", "duration_seconds": 30,
                 "label": "First"},
                {"timer_id": "b", "state": "running",
                 "ends_at": "2027-01-15T08:00:01Z", "duration_seconds": 30,
                 "label": "Second"}]}, now, 0)[0])
        rotation = TimerRotation()
        states = {device: store}

        first = rotation.select(states, OvenTimerState(), now + 1, 1, now + 1)
        self.assertEqual((first["state"], first["timer_id"], first["label"]),
                         ("complete", "a", "First"))
        self.assertEqual([item["timer_id"] for item in rotation.completion_queue],
                         ["a", "b"])

        still_first = rotation.select(states, OvenTimerState(), now + 3, 3, now + 3)
        second = rotation.select(states, OvenTimerState(), now + 6, 6, now + 6)
        still_second = rotation.select(states, OvenTimerState(), now + 10, 10, now + 10)
        self.assertEqual(still_first["timer_id"], "a")
        self.assertEqual((second["timer_id"], second["label"]), ("b", "Second"))
        self.assertEqual(still_second["timer_id"], "b")
        self.assertEqual(still_second["completion_elapsed_seconds"], 4)
        self.assertEqual([item["timer_id"] for item in rotation.completion_queue], ["b"])

    def test_explicit_clear_cancels_queued_completions(self):
        now = 1800000000
        device = "living-room-alexa"
        store = TimerState(device)
        self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
            "source": "homeassistant", "device": device,
            "published_at": "2027-01-15T08:00:00Z", "timers": [
                {"timer_id": "a", "state": "running",
                 "ends_at": "2027-01-15T08:00:01Z", "duration_seconds": 30},
                {"timer_id": "b", "state": "running",
                 "ends_at": "2027-01-15T08:00:01Z", "duration_seconds": 30}]}, now, 0)[0])
        rotation = TimerRotation()
        states = {device: store}
        self.assertEqual(rotation.select(states, OvenTimerState(),
            now + 1, 1, now + 1)["timer_id"], "a")
        clear = {"schema_version": 1, "event": "clear", "source": "homeassistant",
                 "device": device, "published_at": "2027-01-15T08:00:02Z"}
        self.assertTrue(store.accept(clear, now + 2, 2)[0])
        self.assertIsNone(rotation.select(states, OvenTimerState(), now + 2, 2, now + 2))
        self.assertEqual(rotation.completion_queue, [])

    def test_clear_before_lifecycle_pass_does_not_invent_completion(self):
        now = 1800000000
        device = "living-room-alexa"
        store = TimerState(device)
        self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
            "source": "homeassistant", "device": device,
            "published_at": "2027-01-15T08:00:00Z", "timers": [{
                "timer_id": "a", "state": "running",
                "ends_at": "2027-01-15T08:00:01Z", "duration_seconds": 30}]}, now, 0)[0])
        clear = {"schema_version": 1, "event": "clear", "source": "homeassistant",
                 "device": device, "published_at": "2027-01-15T08:00:02Z"}
        self.assertTrue(store.accept(clear, now + 2, 2)[0])
        rotation = TimerRotation()
        self.assertIsNone(rotation.select({device: store}, OvenTimerState(), now + 2, 2, now + 2))
        self.assertEqual(rotation.completion_queue, [])

    def test_completion_hold_returns_to_unchanged_group_layout(self):
        now = 1800000000
        store = TimerState("living-room-alexa")
        self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
            "source": "homeassistant", "device": "living-room-alexa",
            "published_at": "2027-01-15T08:00:00Z", "timers": [
                {"timer_id": "short", "state": "running",
                 "ends_at": "2027-01-15T08:00:01Z", "duration_seconds": 20,
                 "label": "Short"},
                {"timer_id": "long", "state": "running",
                 "ends_at": "2027-01-15T08:00:30Z", "duration_seconds": 60,
                 "label": "Long"}]}, now, 0)[0])
        rotation = TimerRotation()
        complete = rotation.select({"living-room-alexa": store}, OvenTimerState(),
                                   now + 1, 1, now + 1)
        self.assertEqual((complete["state"], complete["timer_id"]), ("complete", "short"))
        returned = rotation.select({"living-room-alexa": store}, OvenTimerState(),
                                   now + 6, 6, now + 6)
        self.assertEqual(returned["timer_id"], "long")
        self.assertEqual([item["timer_id"] for item in returned["timers"]], ["long"])

    def test_simultaneous_cross_room_completions_queue_one_full_width_hold_each(self):
        now = 1800000000
        stores = {}
        for device, timer_id in (("living-room-alexa", "living"), ("hall-alexa", "hall")):
            store = TimerState(device)
            self.assertTrue(store.accept({"schema_version": 1, "event": "upsert",
                "source": "homeassistant", "device": device,
                "published_at": "2027-01-15T08:00:00Z", "timers": [{
                    "timer_id": timer_id, "state": "running",
                    "ends_at": "2027-01-15T08:00:01Z", "duration_seconds": 20,
                    "label": "Tea"}]}, now, 0)[0])
            stores[device] = store
        rotation = TimerRotation()
        first = rotation.select(stores, OvenTimerState(), now + 1, 1, now + 1)
        held = rotation.select(stores, OvenTimerState(), now + 3, 3, now + 3)
        second = rotation.select(stores, OvenTimerState(), now + 6, 6, now + 6)
        self.assertEqual(first["device"], "hall-alexa")
        self.assertEqual(held["timer_id"], first["timer_id"])
        self.assertEqual(second["device"], "living-room-alexa")
        self.assertEqual(second["state"], "complete")
        held_second = rotation.select(stores, OvenTimerState(), now + 10, 10, now + 10)
        self.assertEqual(held_second["timer_id"], second["timer_id"])
        self.assertEqual(held_second["completion_elapsed_seconds"], 4)

    def test_preheat_only_uses_fair_primary_oven_rotation_slot(self):
        now = 1800000000
        alexa = TimerState("living-room-alexa")
        alexa.accept({"schema_version":1,"event":"upsert","source":"homeassistant",
                      "device":"living-room-alexa","published_at":"2027-01-15T08:00:00Z",
                      "timers":[{"timer_id":"a","state":"paused","remaining_seconds":90}]}, now, 0)
        oven = OvenTimerState()
        self.assertTrue(oven.accept({"state":"idle","ends_at":None,
            "preheat":{"active":True,"current":80,"target":180}}, None, 0)[0])
        rotation = TimerRotation()
        pick = lambda sec: rotation.select({"living-room-alexa":alexa}, oven,
            now+sec, sec, now+sec)
        self.assertEqual(pick(0)["timer_id"], "a")
        self.assertEqual(pick(6)["state"], "preheating")
        self.assertEqual(pick(12)["timer_id"], "a")

    def test_sprite_fits(self):
        self.assertTrue(all(c in OVEN_SYMBOLS for row in OVEN_ROWS for c in row))
        self.assertLessEqual(len(OVEN_ROWS)*2+4,32)
        self.assertLess(86+30,clock_layout("168:00:00")[0])
        self.assertNotEqual(oven_heat_positions(0),oven_heat_positions(1))

    def test_oven_wordmark_centres_between_icon_and_clock(self):
        from timer_visuals import OVEN_LABEL_ROWS, OVEN_LABEL_SCALE, oven_label_position
        self.assertEqual({len(row) for row in OVEN_LABEL_ROWS}, {23})
        self.assertTrue(all(c in OVEN_SYMBOLS for row in OVEN_LABEL_ROWS for c in row))
        width = len(OVEN_LABEL_ROWS[0]) * OVEN_LABEL_SCALE
        height = len(OVEN_LABEL_ROWS) * OVEN_LABEL_SCALE
        self.assertEqual((width, height), (69, 21))
        oven_right = 5 + len(OVEN_ROWS[0]) * 2
        for text in ("00:01", "99:59", "100:00", "10080:00", "168:00:00"):
            clock_left = clock_layout(text)[0]
            x, y = oven_label_position(clock_left)
            left_gap = x - oven_right
            right_gap = clock_left - x - width
            self.assertGreaterEqual(left_gap, 8)
            self.assertGreaterEqual(right_gap, 8)
            self.assertLessEqual(abs(left_gap - right_gap), 1)
            self.assertLessEqual(abs(y - (32 - y - height)), 1)

    def test_oven_heat_stays_inside_glass_and_moves_smoothly(self):
        from timer_visuals import OVEN_HEAT_ROWS, OVEN_COLORS, OVEN_COLORS_2BIT
        self.assertEqual({len(row) for row in OVEN_ROWS}, {26})
        self.assertEqual(len(OVEN_ROWS), 14)
        self.assertEqual(len(OVEN_COLORS), len(OVEN_SYMBOLS))
        self.assertEqual(len(OVEN_COLORS_2BIT), len(OVEN_SYMBOLS))
        width = max(map(len, OVEN_HEAT_ROWS)) * 2
        height = len(OVEN_HEAT_ROWS) * 2
        previous = None
        observed = [set(), set(), set()]
        for tick in range(17):
            # Sample just inside each animation interval to avoid float ties.
            positions = oven_heat_positions((tick + 0.1) / 6)
            self.assertEqual(len(positions), 3)
            self.assertEqual(len(set(positions)), 3)
            for index, (x, y) in enumerate(positions):
                observed[index].add(y)
                if previous is not None:
                    self.assertEqual(x, previous[index][0])
                    self.assertLessEqual(abs(y - previous[index][1]), 1)
                # Every pixel of the moving tile lies on the transparent
                # window, so it cannot overwrite controls or heating coils.
                for py in range(y, y + height):
                    for px in range(x, x + width):
                        self.assertEqual(OVEN_ROWS[(py - 4) // 2][(px - 5) // 2], ".")
                self.assertLess(x + width, clock_layout("168:00:00")[0])
            previous = positions
        self.assertTrue(all(len(values) == 5 for values in observed))
        self.assertEqual(oven_heat_positions(0), oven_heat_positions(8 / 6))

    def test_concurrent_flash_is_queued_with_timer_gap(self):
        flash = FlashState(enabled=True, duration_seconds=5, queue_concurrent=True)
        event = {"id":"a","type":"reminder","event":"due","label":"A",
                 "expires_at":"2026-11-28T12:10:00Z"}
        now = iso_epoch("2026-11-28T12:00:00Z")
        self.assertTrue(flash.accept(event,0,now))
        self.assertFalse(flash.accept(dict(event,id="b"),1,now+1))
        self.assertFalse(flash.tick(5,now+5))
        flash.clear()
        self.assertFalse(flash.tick(10,now+10))
        self.assertTrue(flash.tick(11,now+11))
        self.assertEqual(flash.event["id"],"b")

    def test_flash_does_not_consume_hidden_timer_slots(self):
        now = iso_epoch("2026-11-28T12:00:00Z")
        a = TimerState()
        a.accept({"schema_version":1,"event":"upsert","source":"homeassistant",
                  "device":"living-room-alexa","published_at":"2026-11-28T12:00:00Z",
                  "timers":[{"timer_id":"a","state":"running","ends_at":"2026-11-28T12:05:00Z"}]}, now, 0)
        o = OvenTimerState()
        o.accept({"state":"active","ends_at":now+180}, now, 0)
        kitchen = OvenTimerState("oven-kitchen", "kitchen", "Kitchen Timer", "kitchen")
        kitchen.accept({"state":"active","ends_at":now+240}, now, 0)
        rot = TimerRotation()
        def pick(sec, hidden=False):
            return rot.select({"living-room-alexa":a}, o, now+sec, sec,
                              now+sec, hidden=hidden, kitchen=kitchen)["timer_id"]
        self.assertEqual(pick(0), "a")
        self.assertEqual(pick(3, True), "a")
        self.assertEqual(pick(15, True), "a")
        self.assertEqual(pick(16), "a")
        self.assertEqual(pick(19), "primary")
        self.assertEqual(pick(25), "kitchen")

    def test_independent_kitchen_topic_and_rotation(self):
        now = 1800000000
        cooking = OvenTimerState()
        kitchen = OvenTimerState("oven-kitchen", "kitchen", "Kitchen Timer", "kitchen")
        topic = "led/timers/oven/kitchen"
        def send(target, payload, sec):
            return accept_timer_message(target, payload, "led/timer/+", "led/timers/oven",
                {}, cooking, now+sec, now+sec, sec, kitchen_topic=topic, kitchen_timer=kitchen)
        self.assertEqual(settings.MQTT_OVEN_KITCHEN_TIMER_TOPIC, topic)
        self.assertTrue(send(topic, {"state":"active","ends_at":now+120}, 0)[2])
        self.assertIsNone(cooking.selected(now, 0))
        self.assertTrue(send("led/timers/oven", {"state":"active","ends_at":now+240}, 0)[2])
        rotation = TimerRotation()
        self.assertEqual(rotation.select({}, cooking, now, 0, now, kitchen=kitchen)["timer_id"], "primary")
        selected = rotation.select({}, cooking, now+6, 6, now+6, kitchen=kitchen)
        self.assertEqual((selected["timer_id"], selected["theme"], selected["remaining_seconds"]),
                         ("kitchen", "kitchen", 114))
        self.assertTrue(send(topic, {"state":"idle","ends_at":None}, 7)[2])
        self.assertEqual(rotation.select({}, cooking, now+7, 7, now+7, kitchen=kitchen)["timer_id"], "primary")
        self.assertEqual(cooking.selected(now+7, 7)["remaining_seconds"], 233)
        self.assertFalse(send(topic, {"state":"active","ends_at":True}, 8)[2])

    def test_kitchen_clock_gate_and_visual_geometry(self):
        from timer_visuals import KITCHEN_TIMER_ROWS
        t = OvenTimerState("oven-kitchen", "kitchen", "Kitchen Timer", "kitchen")
        self.assertTrue(t.accept({"state":"active","ends_at":1800000060}, None, 0)[0])
        self.assertIsNone(t.selected(None, 1))
        self.assertEqual(t.selected(1800000000, 2)["remaining_seconds"], 60)
        self.assertIsNone(t.selected(1800000060, 62))
        self.assertTrue(all(c in OVEN_SYMBOLS for row in KITCHEN_TIMER_ROWS for c in row))
        self.assertLessEqual(len(KITCHEN_TIMER_ROWS)*2+4, 32)
        self.assertLess(42+13*6, clock_layout("168:00:00")[0])
