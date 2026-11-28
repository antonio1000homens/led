import unittest
from timer_state import TimerState, OvenTimerState, TimerRotation, iso_epoch
from timer_visuals import OVEN_ROWS, OVEN_SYMBOLS, oven_heat_positions, clock_layout
from flash_events import FlashState

class OvenTests(unittest.TestCase):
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

    def test_sprite_fits(self):
        self.assertTrue(all(c in OVEN_SYMBOLS for row in OVEN_ROWS for c in row))
        self.assertLessEqual(len(OVEN_ROWS)*2+4,32)
        self.assertLess(86+30,clock_layout("168:00:00")[0])
        self.assertNotEqual(oven_heat_positions(0),oven_heat_positions(1))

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
        rot = TimerRotation()
        def pick(sec, hidden=False):
            return rot.select({"living-room-alexa":a}, o, now+sec, sec, now+sec, hidden=hidden)["timer_id"]
        self.assertEqual(pick(0), "a")
        self.assertEqual(pick(3, True), "a")
        self.assertEqual(pick(15, True), "a")
        self.assertEqual(pick(16), "a")
        self.assertEqual(pick(19), "primary")
