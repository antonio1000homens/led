from contextlib import redirect_stdout
from io import StringIO
import unittest

from flash_events import (
    ASSISTANT_MESSAGE_LINE_SECONDS,
    ASSISTANT_MESSAGE_LINES_PER_PAGE,
    FlashState,
    assistant_message_lines,
    assistant_message_page,
    parse_assistant_response,
    parse_hp_printer_event,
    parse_flash_event,
    _iso_epoch,
)
from mqtt_client import (
    FlashMqttClient,
    MQTT_LOOP_INTERVAL_SECONDS,
    MQTT_SOCKET_TIMEOUT_SECONDS,
)


EVENT = {
    "id": "reminder-1",
    "type": "reminder",
    "event": "due",
    "label": "Take washing out",
    "due_at": "2026-09-21T18:00:00+01:00",
    "expires_at": "2026-09-21T18:05:00+01:00",
    "source": "alexa",
}
ASSISTANT = {
    "schema_version": 1, "id": "reply-1", "type": "assistant_response",
    "event": "due", "label": "Collection is tomorrow.",
    "due_at": "2099-01-01T12:00:00Z", "published_at": "2099-01-01T12:00:00Z",
    "expires_at": "2099-01-01T12:02:00Z", "source": "homeassistant",
    "room": "living_room",
}


def hp_printer_screen(status_at, total_remaining=50):
    return {
        "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
        "duration_seconds": 8, "source": "homeassistant", "status_at": status_at,
        "counter_read_at": None, "period_start": "2098-12-01",
        "renewal_date": "2099-01-02", "monthly_allowance": 50,
        "monthly_remaining": max(0, total_remaining - 2),
        "rollover_remaining": min(2, total_remaining),
        "total_remaining": total_remaining, "low_threshold": 40,
        "overprint_pages": None,
        "status": "low" if total_remaining <= 40 else "ok", "stale": False,
    }


def hp_printer_event(event_id, reason, published_at, screen):
    return {
        "schema_version": 1, "type": "hp_printer", "event": "due",
        "id": event_id, "published_at": published_at,
        "expires_at": "2099-01-01T12:05:01Z", "source": "homeassistant",
        "reason": reason, "screen": screen,
    }


class FlashEventTests(unittest.TestCase):
    def test_hp_printer_event_contract_dedup_and_stale_revision(self):
        screen = {
            "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
            "duration_seconds": 8, "source": "homeassistant",
            "status_at": "2099-01-01T12:00:00Z", "counter_read_at": None,
            "period_start": "2098-12-01", "renewal_date": "2099-01-02",
            "monthly_allowance": 50, "monthly_remaining": 48,
            "rollover_remaining": 2, "total_remaining": 50,
            "low_threshold": 40, "overprint_pages": None, "status": "ok", "stale": False,
        }
        event = {"schema_version": 1, "type": "hp_printer", "event": "due",
                 "id": "print-1", "published_at": "2099-01-01T12:00:01Z",
                 "expires_at": "2099-01-01T12:05:01Z", "source": "homeassistant",
                 "reason": "printed", "delta_pages": 2, "screen": screen}
        self.assertIsNotNone(parse_hp_printer_event(event, 0))
        self.assertIsNone(parse_hp_printer_event(dict(event, expires_at="2099-01-01T12:05:02Z"), 0))
        state = FlashState(enabled=True)
        self.assertFalse(state.accept(event, 5, epoch_now=0))
        self.assertTrue(state.tick(10, 0))
        self.assertEqual(state.screen()["kind"], "hp_printer_flash")
        self.assertFalse(state.accept(event, 6, epoch_now=0))
        older = dict(event, id="old", published_at="2099-01-01T12:00:02Z",
                     screen=dict(screen, status_at="2099-01-01T11:59:00Z"))
        self.assertFalse(state.accept(older, 6, epoch_now=0))
        self.assertIsNone(parse_hp_printer_event(dict(event, delta_pages=-1), 0))

    def test_hp_duration_uses_flash_portal_setting(self):
        state = FlashState(enabled=True, duration_seconds=10)
        event = hp_printer_event("duration-1", "low_balance", "2099-01-01T12:00:01Z",
                                 hp_printer_screen("2099-01-01T12:00:00Z"))
        self.assertTrue(state.accept(event, 0, epoch_now=0))
        self.assertEqual(state.screen()["duration_seconds"], 10)

    def test_hp_print_burst_coalesces_latest_balance_and_positive_deltas(self):
        screen = {
            "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
            "duration_seconds": 8, "source": "homeassistant",
            "status_at": "2099-01-01T12:00:00Z", "counter_read_at": None,
            "period_start": None, "renewal_date": None,
            "monthly_allowance": 50, "monthly_remaining": 48,
            "rollover_remaining": 2, "total_remaining": 50,
            "low_threshold": 40, "overprint_pages": None, "status": "ok", "stale": False,
        }
        def event(event_id, minute, balance, delta):
            current = dict(screen, status_at=f"2099-01-01T12:{minute:02d}:00Z",
                           total_remaining=balance, monthly_remaining=balance - 2)
            return {"schema_version": 1, "type": "hp_printer", "event": "due",
                    "id": event_id, "published_at": f"2099-01-01T12:{minute:02d}:01Z",
                    "expires_at": f"2099-01-01T12:{minute + 5:02d}:01Z", "source": "homeassistant",
                    "reason": "printed", "delta_pages": delta, "screen": current}
        state = FlashState(enabled=True)
        self.assertFalse(state.accept(event("p1", 0, 50, 1), 10, epoch_now=0))
        self.assertFalse(state.accept(event("p2", 1, 49, 2), 12, epoch_now=0))
        self.assertFalse(state.tick(14, 0))
        self.assertFalse(state.tick(16, 0))
        self.assertTrue(state.tick(17, 0))
        visible = state.screen()
        self.assertEqual(visible["total_remaining"], 49)
        self.assertEqual(visible["delta_pages"], 3)

    def test_hp_alert_uses_standard_flash_queue(self):
        screen = {
            "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
            "duration_seconds": 8, "source": "homeassistant",
            "status_at": "2099-01-01T12:00:00Z", "counter_read_at": None,
            "period_start": None, "renewal_date": None, "monthly_allowance": 50,
            "monthly_remaining": 48, "rollover_remaining": 2, "total_remaining": 50,
            "low_threshold": 40, "overprint_pages": None, "status": "ok", "stale": False,
        }
        event = {"schema_version": 1, "type": "hp_printer", "event": "due",
                 "id": "alert-1", "published_at": "2099-01-01T12:00:01Z",
                 "expires_at": "2099-01-01T12:05:01Z", "source": "homeassistant",
                 "reason": "low_balance", "screen": screen}
        state = FlashState(enabled=True, queue_concurrent=True)
        due = {**EVENT, "due_at": "2026-09-21T17:00:00Z", "expires_at": "2026-09-21T17:05:00Z"}
        self.assertTrue(state.accept(due, 0, epoch_now=_iso_epoch(due["due_at"])))
        self.assertFalse(state.accept(event, 1, epoch_now=0))
        self.assertFalse(state.tick(4, 0))
        self.assertFalse(state.tick(10, 0))
        self.assertTrue(state.tick(11, 0))
        self.assertEqual(state.screen()["kind"], "hp_printer_flash")

        immediate = FlashState(enabled=True)
        self.assertTrue(immediate.accept(event, 0, epoch_now=0))
        self.assertEqual(immediate.screen()["reason"], "low_balance")

    def test_print_batch_waits_behind_standard_hp_alert(self):
        alert_screen = hp_printer_screen("2099-01-01T12:00:00Z", 40)
        alert = hp_printer_event(
            "low-1", "low_balance", "2099-01-01T12:00:01Z", alert_screen,
        )
        printed_screen = hp_printer_screen("2099-01-01T12:01:00Z", 39)
        printed = hp_printer_event(
            "print-1", "printed", "2099-01-01T12:01:01Z", printed_screen,
        )
        printed["delta_pages"] = 2
        state = FlashState(enabled=True, queue_concurrent=True)
        self.assertTrue(state.accept(alert, 0, epoch_now=0))
        self.assertFalse(state.accept(printed, 1, epoch_now=0))
        self.assertTrue(state.tick(17, 0))
        self.assertEqual(state.screen()["reason"], "printed")

    def test_queued_hp_event_uses_latest_retained_balance_at_display(self):
        original = hp_printer_screen("2099-01-01T12:00:00Z", 40)
        alert = hp_printer_event(
            "renewal-1", "renewed", "2099-01-01T12:00:01Z", original,
        )
        latest = hp_printer_screen("2099-01-01T12:01:00Z", 72)
        state = FlashState(enabled=True, queue_concurrent=True)
        due = {**EVENT, "due_at": "2026-09-21T17:00:00Z", "expires_at": "2026-09-21T17:05:00Z"}
        self.assertTrue(state.accept(due, 0, epoch_now=_iso_epoch(due["due_at"])))
        self.assertFalse(state.accept(alert, 1, epoch_now=0))
        self.assertFalse(state.tick(5, 0, hp_current_screen=latest))
        self.assertTrue(state.tick(11, 0, hp_current_screen=latest))
        visible = state.screen()
        self.assertEqual(visible["reason"], "renewed")
        self.assertEqual(visible["status_at"], latest["status_at"])
        self.assertEqual(visible["total_remaining"], 72)

    def test_assistant_text_wraps_into_quote_style_pages(self):
        self.assertEqual(
            assistant_message_lines("Alpha beta gamma delta epsilon"),
            ["Alpha beta gamma delta epsilon"],
        )
        self.assertEqual(
            assistant_message_lines("a" * 45),
            ["a" * 42, "aaa"],
        )
        label = " ".join("word%02d" % index for index in range(30))
        lines = assistant_message_lines(label)
        self.assertEqual(len(assistant_message_page(label, 0)[1]), ASSISTANT_MESSAGE_LINES_PER_PAGE)
        self.assertEqual(assistant_message_page(label, 2.5)[0], 1)
        self.assertEqual(assistant_message_page(label, 0)[1], lines[:3])
        self.assertEqual(assistant_message_page(label, 2.5)[1], lines[3:6])

    def test_assistant_flash_last_long_enough_to_show_each_line(self):
        label = " ".join(("a" * 42,) * 20)
        state = FlashState(duration_seconds=15, enabled=True)
        event = {**ASSISTANT, "label": label}
        self.assertTrue(state.accept(event, 10, epoch_now=0))
        page_count = (len(assistant_message_lines(label)) + ASSISTANT_MESSAGE_LINES_PER_PAGE - 1) // ASSISTANT_MESSAGE_LINES_PER_PAGE
        expected_duration = page_count * ASSISTANT_MESSAGE_LINE_SECONDS
        self.assertEqual(state.screen()["duration_seconds"], expected_duration)
        self.assertTrue(state.active(10 + expected_duration - 0.1))
        self.assertFalse(state.active(10 + expected_duration))

    def test_assistant_response_contract_and_expiry(self):
        self.assertEqual(parse_assistant_response(ASSISTANT, 0)["id"], "reply-1")
        self.assertIsNone(parse_assistant_response({**ASSISTANT, "schema_version": 2}, 0))
        self.assertIsNone(parse_assistant_response({**ASSISTANT, "expires_at": "2099-01-01T12:00:00Z"}, 0))
        self.assertIsNone(parse_assistant_response({**ASSISTANT, "expires_at": "2099-01-01T12:01:59Z"}, 0))
        self.assertIsNone(parse_assistant_response(ASSISTANT, _iso_epoch(ASSISTANT["expires_at"])))

    def test_assistant_priority_preempts_active_flash_and_keeps_queue_order(self):
        state = FlashState(enabled=True, queue_concurrent=True)
        event_epoch = _iso_epoch(EVENT["due_at"])
        self.assertTrue(state.accept(EVENT, 0, epoch_now=event_epoch))
        queued = {**EVENT, "id": "reminder-2", "label": "Another reminder"}
        self.assertFalse(state.accept(queued, 1, epoch_now=event_epoch))
        self.assertTrue(state.accept(ASSISTANT, 2, epoch_now=0))
        self.assertEqual(state.screen()["title"], "ASSISTANT")
        self.assertEqual([item["id"] for item in state.queued], [EVENT["id"], queued["id"]])
        self.assertFalse(state.tick(8, event_epoch))
        self.assertTrue(state.tick(13, event_epoch))
        self.assertEqual(state.screen()["label"], EVENT["label"])
        self.assertTrue(state.tick(24, event_epoch))
        self.assertEqual(state.screen()["label"], queued["label"])

    def test_new_assistant_replaces_assistant_and_duplicate_is_ignored(self):
        state = FlashState(enabled=True)
        self.assertTrue(state.accept(ASSISTANT, 0, epoch_now=0))
        self.assertFalse(state.accept(ASSISTANT, 1, epoch_now=0))
        newer = {**ASSISTANT, "id": "reply-2", "label": "New reply"}
        self.assertFalse(state.accept(newer, 2, epoch_now=0))
        self.assertEqual(state.screen()["label"], ASSISTANT["label"])
        self.assertTrue(state.tick(5, 0))
        self.assertEqual(state.screen()["label"], "New reply")

    def test_assistant_id_does_not_collide_with_reminder_id(self):
        state = FlashState(enabled=True)
        same_id_reminder = {**EVENT, "id": "reply-1"}
        self.assertTrue(state.accept(same_id_reminder, 0, epoch_now=_iso_epoch(EVENT["due_at"])))
        self.assertTrue(state.accept(ASSISTANT, 6, epoch_now=0))
        self.assertEqual(state.screen()["title"], "ASSISTANT")

    def test_assistant_does_not_change_pending_reminder_snapshot(self):
        state = FlashState(enabled=True)
        scheduled = {**EVENT, "event": "scheduled",
                     "published_at": "2026-09-21T17:59:00+01:00"}
        state.accept(scheduled, 0, epoch_now=_iso_epoch("2026-09-21T17:59:00+01:00"))
        pending = dict(state.pending)
        self.assertTrue(state.accept(ASSISTANT, 1, epoch_now=0))
        self.assertEqual(state.pending, pending)
        self.assertEqual(state.screen()["title"], "ASSISTANT")

    def test_payload_decoding_accepts_json_strings_bytes_and_dicts(self):
        import json
        encoded = json.dumps(EVENT)
        self.assertEqual(parse_flash_event(encoded, 0)["id"], "reminder-1")
        self.assertEqual(parse_flash_event(encoded.encode("utf-8"), 0)["id"], "reminder-1")
        self.assertEqual(parse_flash_event(EVENT, 0)["id"], "reminder-1")
        self.assertIsNone(parse_flash_event("not-json", 0))

    def test_valid_event_is_normalized_and_expiry_is_checked(self):
        event = parse_flash_event(EVENT, 1790000000)
        self.assertEqual(event["label"], "Take washing out")
        self.assertIsNone(parse_flash_event(EVENT, 1790010400))

    def test_iso8601_fractional_seconds_keep_the_timezone_offset(self):
        payload = {
            **EVENT,
            "due_at": "2026-09-21T18:00:00.123456+01:00",
            "expires_at": "2026-09-21T18:05:00.987654+01:00",
        }
        self.assertIsNotNone(parse_flash_event(payload, 0))
        utc_payload = {
            **EVENT,
            "expires_at": "2026-09-21T17:05:00.123456Z",
        }
        self.assertIsNotNone(parse_flash_event(utc_payload, 0))

    def test_home_assistant_contract_with_published_at_and_offset_is_supported(self):
        import json
        payload = {
            "id": "sensor.echo_living_room_next_reminder|2099-09-21T18:00:00+01:00|Take washing out",
            "type": "reminder",
            "event": "due",
            "label": "Take washing out",
            "due_at": "2099-09-21T18:00:00+01:00",
            "published_at": "2099-09-21T17:42:12+01:00",
            "expires_at": "2099-09-21T18:05:00+01:00",
            "source": "alexa",
        }
        event = parse_flash_event(json.dumps(payload), 4080585600)
        self.assertEqual(event, {
            "id": payload["id"],
            "type": "reminder",
            "label": payload["label"],
            "due_at": payload["due_at"],
            "expires_at": payload["expires_at"],
            "source": "alexa",
        })

    def test_due_occurrence_payload_with_local_offset_is_accepted(self):
        import json
        payload = {
            "id": "alexa|sensor.echo_next_reminder|1790000000|reminder-42",
            "type": "reminder",
            "event": "due",
            "label": "Take washing out",
            "due_at": "2026-09-21T18:00:00+01:00",
            "published_at": "2026-09-21T18:00:01+01:00",
            "expires_at": "2026-09-21T18:05:00+01:00",
            "source": "alexa",
        }
        parsed = parse_flash_event(json.dumps(payload), 1790000001)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["id"], payload["id"])
        self.assertEqual(parsed["due_at"], payload["due_at"])

    def test_recurring_occurrences_with_same_alexa_id_are_distinct(self):
        state = FlashState(enabled=True)
        first = {
            **EVENT,
            "id": "alexa|sensor.echo_next_reminder|1790000000|reminder-42",
        }
        second = {
            **EVENT,
            "id": "alexa|sensor.echo_next_reminder|1790604800|reminder-42",
            "due_at": "2026-09-28T18:00:00+01:00",
            "expires_at": "2026-09-28T18:05:00+01:00",
        }
        self.assertTrue(state.accept(first, 0, epoch_now=_iso_epoch(EVENT["due_at"])))
        self.assertTrue(state.accept(second, 1, epoch_now=_iso_epoch(second["due_at"])))
        self.assertEqual(state.screen()["id"], "flash-" + second["id"])

    def test_malformed_event_is_ignored(self):
        for value in (
            {},
            {**EVENT, "type": "other"},
            {**EVENT, "expires_at": "bad"},
            {**EVENT, "due_at": "2026-09-21T18:00:00"},
        ):
            self.assertIsNone(parse_flash_event(value, 0))

    def test_discovery_or_non_due_event_is_ignored(self):
        self.assertIsNone(parse_flash_event({key: value for key, value in EVENT.items() if key != "event"}, 0))
        self.assertIsNotNone(parse_flash_event({**EVENT, "event": "scheduled"}, 0))

    def test_duplicate_is_ignored_and_new_event_replaces_active(self):
        state = FlashState(enabled=True, duration_seconds=5)
        self.assertTrue(state.accept(EVENT, 0))
        self.assertFalse(state.accept(EVENT, 1))
        replacement = {**EVENT, "id": "reminder-2", "label": "Close the door"}
        self.assertTrue(state.accept(replacement, 2))
        self.assertEqual(state.screen()["label"], "Close the door")
        self.assertTrue(state.active(6))
        self.assertFalse(state.active(8))

    def test_disabled_state_does_not_parse_or_retain_events(self):
        state = FlashState(enabled=False)
        self.assertFalse(state.accept(EVENT, 0))
        self.assertIsNone(state.screen())
        state.configure(enabled=True, duration_seconds=10)
        self.assertTrue(state.accept(EVENT, 0, epoch_now=_iso_epoch(EVENT["due_at"])))
        state.configure(enabled=False)
        self.assertIsNone(state.screen())

    def test_epoch_expiry_and_monotonic_duration_are_separate(self):
        state = FlashState(enabled=True, duration_seconds=5)
        self.assertTrue(state.accept(EVENT, 100.0, epoch_now=_iso_epoch(EVENT["due_at"])))
        self.assertTrue(state.active(104.9))
        self.assertFalse(state.active(105.1))
        self.assertFalse(state.accept(EVENT, 200.0, epoch_now=1790010400))


class ScheduledReminderTests(unittest.TestCase):
    def setUp(self):
        self.state = FlashState(enabled=True)
        self.due = _iso_epoch(EVENT["due_at"])
        self.payload = {**EVENT, "event": "scheduled",
                        "published_at": "2026-09-21T17:59:00+01:00"}

    def test_minute_republication_does_not_fire_early_or_restart_flash(self):
        self.assertFalse(self.state.accept(self.payload, 0, self.due - 60))
        self.assertFalse(self.state.accept(self.payload, 59, self.due - 1))
        self.assertFalse(self.state.active(59))
        self.assertTrue(self.state.tick(60, self.due))
        self.assertFalse(self.state.accept(self.payload, 61, self.due + 1))
        self.assertEqual(self.state.started_at, 60)
        self.assertFalse(self.state.tick(66, self.due + 6))
        self.assertFalse(self.state.accept(self.payload, 67, self.due + 7))

    def test_cancellation_and_older_replay(self):
        self.state.accept(self.payload, 0, self.due - 60)
        clear = {"type": "reminder", "event": "clear",
                 "published_at": "2026-09-21T17:59:30+01:00"}
        self.state.accept(clear, 30, self.due - 30)
        self.state.accept(self.payload, 31, self.due - 29)
        self.assertFalse(self.state.tick(60, self.due))
        self.assertIsNone(self.state.pending)

    def test_edit_replaces_future_occurrence(self):
        self.state.accept(self.payload, 0, self.due - 60)
        edited = {**self.payload, "id": "edited",
                  "due_at": "2026-09-21T18:01:00+01:00",
                  "published_at": "2026-09-21T17:59:30+01:00"}
        self.state.accept(edited, 30, self.due - 30)
        self.assertFalse(self.state.tick(60, self.due))
        self.assertTrue(self.state.tick(120, self.due + 60))
        self.assertEqual(self.state.event["id"], "edited")

    def test_late_receipt_and_expiry(self):
        self.assertTrue(self.state.accept(self.payload, 0, self.due + 60))
        other = FlashState(enabled=True)
        self.assertFalse(other.accept(self.payload, 0, self.due + 300))
        self.assertIsNone(other.pending)
        other.accept(self.payload, 0, self.due - 1)
        self.assertFalse(other.tick(400, self.due + 300))
        self.assertIsNone(other.pending)

    def test_clock_required_and_disable_cancels_pending(self):
        self.assertFalse(self.state.accept(self.payload, 0))
        self.assertIsNone(self.state.pending)
        self.state.accept(self.payload, 0, self.due - 60)
        self.assertFalse(self.state.tick(60, None))
        self.state.configure(enabled=False)
        self.state.configure(enabled=True)
        self.assertFalse(self.state.tick(60, self.due))

    def test_invalid_snapshot_does_not_replace_valid_schedule(self):
        self.state.accept(self.payload, 0, self.due - 60)
        for invalid in ({**self.payload, "due_at": None},
                        {**self.payload, "published_at": "invalid"},
                        {**self.payload, "expires_at": self.payload["due_at"]}):
            self.assertFalse(self.state.accept(invalid, 1, self.due - 59))
        self.assertTrue(self.state.tick(60, self.due))


class FakeSettings:
    MQTT_BROKER = "broker.example"
    MQTT_PORT = 1883
    MQTT_USERNAME = "user"
    MQTT_PASSWORD = "password"
    MQTT_TOPIC = "led/flash/reminder"
    MQTT_ASSISTANT_RESPONSE_TOPIC = "led/flash/assistant-response"
    MQTT_SCREENS_TOPIC = "led/screens/+"
    MQTT_FOOTBALL_TOPIC = "led/football/+"
    MQTT_OVEN_TIMER_TOPIC = "led/timers/oven"


class FakeMqtt:
    def __init__(self, callback_payload=None, fail_loop=False, callback_topic=None):
        self.callback_payload = callback_payload
        self.fail_loop = fail_loop
        self.callback_topic = callback_topic or FakeSettings.MQTT_TOPIC
        self.on_message = None
        self.subscriptions = []
        self.connected = False
        self.loop_calls = 0
        self.loop_timeouts = []
        self.disconnect_calls = 0
        self.published = []

    def connect(self):
        self.connected = True

    def disconnect(self):
        self.disconnect_calls += 1
        self.connected = False

    def subscribe(self, topic, qos=0):
        self.subscriptions.append((topic, qos))

    def publish(self, topic, payload, retain=False, qos=0):
        self.published.append((topic, payload, retain, qos))

    def loop(self, timeout=0):
        self.loop_calls += 1
        self.loop_timeouts.append(timeout)
        if self.fail_loop:
            raise OSError("broker disconnected")
        if self.callback_payload is not None and self.on_message:
            self.on_message(self, self.callback_topic, self.callback_payload)
            self.callback_payload = None


class MqttTransportTests(unittest.TestCase):
    def test_custom_oven_topic_is_subscribed_again_after_reconnect(self):
        class CustomSettings(FakeSettings):
            MQTT_OVEN_TIMER_TOPIC = "home/oven/countdown"
            MQTT_OVEN_KITCHEN_TIMER_TOPIC = "home/oven/minute_minder"

        first = FakeMqtt(fail_loop=True)
        second = FakeMqtt()
        clients = [first, second]
        transport = FlashMqttClient(
            CustomSettings, lambda topic, payload: None,
            mqtt_factory=lambda settings: clients.pop(0),
        )
        transport.poll(0)
        transport.poll(5)
        expected = [
            ("led/flash/reminder", 1),
            ("led/flash/assistant-response", 1),
            ("led/screens/+", 1),
            ("led/football/+", 1),
            ("led/timer/+", 1),
            ("home/oven/countdown", 1),
            ("home/oven/minute_minder", 1),
            ("led/flash/hp-printer", 1),
        ]
        self.assertEqual(second.subscriptions, expected)

    def test_invalid_alexa_wildcard_does_not_block_oven_subscription(self):
        class InvalidAlexaSettings(FakeSettings):
            MQTT_TIMER_TOPIC = "led/timer"

        client = FakeMqtt()
        transport = FlashMqttClient(
            InvalidAlexaSettings, lambda topic, payload: None,
            mqtt_factory=lambda settings: client,
        )
        transport.poll(0)

        self.assertTrue(transport.connected)
        self.assertIn(("led/timers/oven", 1), client.subscriptions)
        self.assertNotIn(("led/timer", 1), client.subscriptions)

    def test_retained_oven_snapshot_routes_after_reconnect(self):
        from timer_state import OvenTimerState, accept_timer_message

        retained = '{"state":"active","ends_at":1800000060}'
        first = FakeMqtt(fail_loop=True)
        second = FakeMqtt(
            callback_payload=retained,
            callback_topic="led/timers/oven",
        )
        clients = [first, second]
        oven = OvenTimerState()
        routed = []

        def receive(topic, payload):
            routed.append(accept_timer_message(
                topic, payload, "led/timer/+", "led/timers/oven", {}, oven,
                1800000000, 1800000000, 1,
            ))

        transport = FlashMqttClient(
            FakeSettings, receive, mqtt_factory=lambda settings: clients.pop(0),
        )
        transport.poll(0)
        transport.poll(5)

        self.assertIn(("led/timers/oven", 1), second.subscriptions)
        self.assertEqual(routed, [(True, True, True, "accepted")])
        self.assertEqual(oven.selected(1800000000, 2)["remaining_seconds"], 59)

    def test_startup_delay_prevents_mqtt_connection_until_deadline(self):
        attempts = []

        def factory(settings):
            attempts.append(True)
            return FakeMqtt()

        transport = FlashMqttClient(
            FakeSettings,
            lambda payload: None,
            mqtt_factory=factory,
            startup_delay_seconds=30,
            started_at=100,
        )
        transport.poll(129.999)
        self.assertEqual(attempts, [])
        transport.poll(130)
        self.assertEqual(attempts, [True])
        self.assertTrue(transport.connected)

    def test_health_checkpoint_exception_does_not_prevent_mqtt_connection(self):
        client = FakeMqtt()
        transport = FlashMqttClient(
            FakeSettings, lambda topic, payload: None,
            mqtt_factory=lambda settings: client,
            on_connecting=lambda: (_ for _ in ()).throw(MemoryError("allocation")),
        )
        transport.poll(0)
        self.assertTrue(transport.connected)

    def test_runtime_disable_disconnects_and_stops_polling_until_reenabled(self):
        first = FakeMqtt()
        second = FakeMqtt()
        clients = [first, second]
        transport = FlashMqttClient(FakeSettings, lambda payload: None, mqtt_factory=lambda settings: clients.pop(0))
        transport.poll(0)
        self.assertTrue(transport.connected)

        transport.set_enabled(False)
        self.assertFalse(transport.connected)
        self.assertEqual(first.disconnect_calls, 1)
        loop_calls_at_disable = first.loop_calls
        transport.poll(1)
        self.assertEqual(first.loop_calls, loop_calls_at_disable)
        self.assertEqual(len(clients), 1)

        transport.set_enabled(True)
        transport.poll(2)
        self.assertTrue(transport.connected)
        self.assertEqual(second.subscriptions, [("led/flash/reminder", 1), ("led/flash/assistant-response", 1), ("led/screens/+", 1), ("led/football/+", 1), ("led/timer/+", 1), ("led/timers/oven", 1), ("led/timers/oven/kitchen", 1), ("led/flash/hp-printer", 1)])

    def test_runtime_disable_before_first_poll_prevents_connection(self):
        attempts = []

        def factory(settings):
            attempts.append(True)
            return FakeMqtt()

        transport = FlashMqttClient(FakeSettings, lambda payload: None, mqtt_factory=factory)
        transport.set_enabled(False)
        transport.poll(0)
        self.assertEqual(attempts, [])
        transport.set_enabled(True)
        transport.poll(1)
        self.assertEqual(attempts, [True])

    def test_connects_qos_one_and_delivers_string_payload(self):
        received = []
        client = FakeMqtt(json_payload := '{"id":"x","type":"reminder","label":"Hi","expires_at":"2099-01-01T00:00:00Z"}')
        transport = FlashMqttClient(FakeSettings, lambda topic, payload: received.append((topic, payload)), mqtt_factory=lambda settings: client)
        transport.poll(0)
        self.assertEqual(client.subscriptions, [("led/flash/reminder", 1), ("led/flash/assistant-response", 1), ("led/screens/+", 1), ("led/football/+", 1), ("led/timer/+", 1), ("led/timers/oven", 1), ("led/timers/oven/kitchen", 1), ("led/flash/hp-printer", 1)])
        self.assertEqual(received, [("led/flash/reminder", json_payload)])
        self.assertEqual(client.loop_timeouts, [MQTT_SOCKET_TIMEOUT_SECONDS])

    def test_message_handler_exception_does_not_disconnect_mqtt(self):
        payload = "private timer label must not appear in logs"
        client = FakeMqtt(callback_payload=payload)
        transport = FlashMqttClient(
            FakeSettings,
            lambda topic, message: (_ for _ in ()).throw(ValueError("bad timer")),
            mqtt_factory=lambda settings: client,
        )
        output = StringIO()

        with redirect_stdout(output):
            transport.poll(0)

        self.assertTrue(transport.connected)
        self.assertTrue(client.connected)
        self.assertEqual(client.disconnect_calls, 0)
        self.assertIn("MQTT message handler failed type=ValueError", output.getvalue())
        self.assertNotIn(payload, output.getvalue())
        self.assertNotIn("bad timer", output.getvalue())

    def test_mqtt_disconnect_log_includes_exception_type_only(self):
        client = FakeMqtt(fail_loop=True)
        transport = FlashMqttClient(
            FakeSettings, lambda topic, message: None,
            mqtt_factory=lambda settings: client,
        )
        output = StringIO()

        with redirect_stdout(output):
            transport.poll(0)

        self.assertFalse(transport.connected)
        self.assertIn("MQTT disconnected type=OSError", output.getvalue())
        self.assertNotIn("broker disconnected", output.getvalue())

    def test_idle_loop_is_bounded_but_not_run_on_every_frame(self):
        client = FakeMqtt()
        transport = FlashMqttClient(FakeSettings, lambda payload: None, mqtt_factory=lambda settings: client)
        transport.poll(0)
        transport.poll(0.1)
        self.assertEqual(client.loop_calls, 1)
        transport.poll(1.499)
        self.assertEqual(client.loop_calls, 1)
        self.assertEqual(MQTT_LOOP_INTERVAL_SECONDS, 1.5)
        self.assertEqual(transport.effective_poll_seconds(), 5)
        transport.poll(1.5)
        self.assertEqual(client.loop_calls, 1)
        transport.poll(5)
        self.assertEqual(client.loop_calls, 2)
        self.assertEqual(client.subscriptions, [("led/flash/reminder", 1), ("led/flash/assistant-response", 1), ("led/screens/+", 1), ("led/football/+", 1), ("led/timer/+", 1), ("led/timers/oven", 1), ("led/timers/oven/kitchen", 1), ("led/flash/hp-printer", 1)])

    def test_initial_failure_is_contained_and_later_connect_retries(self):
        attempts = []
        def factory(settings):
            attempts.append(1)
            if len(attempts) == 1:
                raise OSError("offline")
            return FakeMqtt()
        transport = FlashMqttClient(FakeSettings, lambda payload: None, mqtt_factory=factory)
        transport.poll(0)
        self.assertFalse(transport.connected)
        transport.poll(31)
        self.assertTrue(transport.connected)
        self.assertEqual(len(attempts), 2)

    def test_health_keeps_only_newest_snapshot_until_reconnect(self):
        first = FakeMqtt(fail_loop=True)
        second = FakeMqtt()
        clients = [first, second]
        transport = FlashMqttClient(
            FakeSettings, lambda topic, payload: None,
            mqtt_factory=lambda settings: clients.pop(0),
        )
        transport.poll(0)
        transport.publish_health("old", 0)
        transport.publish_health("new", 1)
        self.assertEqual(transport.pending_health, "new")
        transport.poll(5)
        self.assertTrue(transport.connected)
        self.assertEqual(second.published, [
            ("led/board/health", "new", True, 0),
        ])

    def test_connected_health_snapshot_is_retained(self):
        client = FakeMqtt()
        transport = FlashMqttClient(FakeSettings, lambda topic, payload: None, mqtt_factory=lambda settings: client)
        transport.poll(0)
        self.assertTrue(transport.publish_health('{"sequence":1}', 1))
        self.assertEqual(client.published, [
            ("led/board/health", '{"sequence":1}', True, 0),
        ])

    def test_disconnect_is_contained_and_reconnect_resubscribes(self):
        first = FakeMqtt(fail_loop=True)
        second = FakeMqtt()
        clients = [first, second]
        transport = FlashMqttClient(FakeSettings, lambda payload: None, mqtt_factory=lambda settings: clients.pop(0))
        transport.poll(0)
        self.assertFalse(transport.connected)
        self.assertEqual(first.disconnect_calls, 1)
        transport.poll(5)
        self.assertTrue(transport.connected)
        self.assertEqual(clients, [])
        self.assertEqual(second.subscriptions, [("led/flash/reminder", 1), ("led/flash/assistant-response", 1), ("led/screens/+", 1), ("led/football/+", 1), ("led/timer/+", 1), ("led/timers/oven", 1), ("led/timers/oven/kitchen", 1), ("led/flash/hp-printer", 1)])

    def test_mqtt_outage_does_not_block_http_screen_fetch(self):
        from screen_client import ScreenClient

        transport = FlashMqttClient(
            FakeSettings,
            lambda payload: None,
            mqtt_factory=lambda settings: FakeMqtt(fail_loop=True),
        )
        transport.poll(0)

        class Response:
            status_code = 200
            closed = False

            def json(self):
                return {"screens": [{"id": "departures"}]}

            def close(self):
                self.closed = True

        class Session:
            def get(self, url):
                self.url = url
                return Response()

        class Settings:
            SCREEN_API_URL = "https://led.example"

        payload = ScreenClient(Settings, session=Session()).fetch()
        self.assertEqual(payload["screens"][0]["id"], "departures")


if __name__ == "__main__":
    unittest.main()
