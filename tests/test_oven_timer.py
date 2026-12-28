import unittest
from timer_state import (TimerState, OvenTimerState, TimerRotation, iso_epoch,
                         accept_timer_message)
from timer_visuals import OVEN_ROWS, OVEN_SYMBOLS, oven_heat_positions, clock_layout
from flash_events import FlashState
import settings

class OvenTests(unittest.TestCase):
    def test_unified_snapshot_combinations_and_legacy_payloads(self):
        now = 1800000000
        oven = OvenTimerState()
        snapshots = (
            ({"state":"idle", "ends_at":None,
              "preheat":{"active":False,"current":None,"target":None}}, False, None),
            ({"state":"idle", "ends_at":None,
              "preheat":{"active":True,"current":85,"target":180}}, True, None),
            ({"state":"active", "ends_at":now+120,
              "preheat":{"active":False,"current":None,"target":None}}, False, 120),
            ({"state":"active", "ends_at":now+120,
              "preheat":{"active":True,"current":85.5,"target":180}}, True, 120),
        )
        for payload, preheating, remaining in snapshots:
            self.assertTrue(oven.accept(payload, now, 10)[0])
            selected = oven.selected(now, 10)
            self.assertEqual(selected is not None, preheating or remaining is not None)
            if selected is not None:
                self.assertEqual(selected["preheat_active"], preheating)
                self.assertEqual(selected["remaining_seconds"], remaining)
        self.assertTrue(oven.accept({"state":"active", "ends_at":now+90}, now, 20)[0])
        self.assertFalse(oven.selected(now, 20)["preheat_active"])
        self.assertTrue(oven.accept({"state":"idle", "ends_at":None}, now, 21)[0])
        self.assertIsNone(oven.selected(now, 21))

    def test_preheat_persists_independently_and_updates_do_not_reset_countdown(self):
        now = 1800000000
        oven = OvenTimerState()
        first = {"state":"active", "ends_at":now+300,
                 "preheat":{"active":True,"current":80,"target":180}}
        self.assertTrue(oven.accept(first, now, 10)[0])
        self.assertEqual(oven.selected(now, 10)["remaining_seconds"], 300)
        second = dict(first, preheat={"active":True,"current":85,"target":180})
        self.assertTrue(oven.accept(second, now+30, 40)[0])
        selected = oven.selected(now+30, 40)
        self.assertEqual(selected["remaining_seconds"], 270)
        self.assertEqual(selected["preheat_current"], 85.0)
        self.assertTrue(oven.accept({"state":"idle", "ends_at":None,
            "preheat":{"active":True,"current":95,"target":180}}, now+31, 41)[0])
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

    def test_preheat_validation_size_clock_gate_and_kitchen_isolation(self):
        now = 1800000000
        oven = OvenTimerState()
        payload = '{"state":"active","ends_at":%d,"preheat":{"active":true,"current":85,"target":180}}' % (now+60)
        self.assertTrue(oven.accept(payload, None, 0)[0])
        self.assertEqual(oven.selected(None, 1)["state"], "preheating")
        self.assertEqual(oven.selected(now, 2)["remaining_seconds"], 60)
        self.assertFalse(oven.accept(" " * 257, now, 3)[0])
        for bad in (
            {"state":"idle","ends_at":now},
            {"state":"active","ends_at":True,"preheat":{"active":False,"current":None,"target":None}},
            {"state":"idle","ends_at":None,"preheat":{"active":False,"current":85,"target":None}},
            {"state":"idle","ends_at":None,"preheat":{"active":True,"current":float("inf"),"target":180}},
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

    def test_cycle_multiple_ids_and_oven_without_reset_on_repeated_reads(self):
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
            return rot.select({"living-room-alexa":a}, o, now+sec, sec, now+sec)["timer_id"]
        self.assertEqual(pick(0), "a")
        self.assertEqual(pick(5), "a")
        self.assertEqual(pick(6), "b")
        self.assertEqual(pick(12), "primary")
        self.assertEqual(pick(18), "a")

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
