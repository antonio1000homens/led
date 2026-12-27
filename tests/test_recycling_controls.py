"""Regress recycling admin/firmware policy without changing the MQTT protocol."""
import copy
import unittest
from datetime import datetime, timezone
from pathlib import Path

from config_api import _status_payload
from mqtt_screens import MqttScreenState, recycling_policy
from runtime_config import (
    RuntimeConfigValidationError, default_runtime_config, schema_metadata,
    validate_feed_patch, validate_runtime_config,
)
from screen_client import ClockState, ScreenRotation


def timestamp(iso):
    return int(datetime.fromisoformat(iso).timestamp())


def snapshot(collection_date="2026-10-13", expires_at="2026-10-14T00:00:00+01:00"):
    return {
        "schema_version": 1, "event": "upsert",
        "published_at": "2026-10-07T09:00:00+01:00",
        "expires_at": expires_at,
        "source": "homeassistant",
        "screen": {
            "id": "homeassistant-next-bin", "kind": "bin_collection",
            "title": "NEXT COLLECTION", "collection_date": collection_date,
            "duration_seconds": 8, "slide_speed": 20,
            "collections": [{"id": "mixed", "label": "Mixed recycling"}],
        },
    }


class RecyclingPolicyTests(unittest.TestCase):
    def setUp(self):
        self.epoch = timestamp("2026-10-11T10:00:00+01:00")
        self.mqtt = MqttScreenState()
        self.raw = snapshot()
        self.assertTrue(self.mqtt.accept(
            "led/screens/homeassistant-next-bin", self.raw, self.epoch
        ))

    def test_defaults_registry_schema_validation_and_dynamodb_migration(self):
        defaults = default_runtime_config({})
        expected = {
            "enabled": True, "screen_duration_seconds": 20,
            "slide_speed": 15, "schedule_windows": [],
        }
        self.assertEqual(defaults["feeds"]["recycling"], expected)
        schema = schema_metadata()["feeds"]["recycling"]
        self.assertTrue(schema["virtual"])
        self.assertEqual(schema["provider"], "Home Assistant · local MQTT")
        self.assertEqual(set(schema["mutable_fields"]), set(expected))
        self.assertIn("schedule_windows", schema["mutable_fields"])
        old = copy.deepcopy(defaults)
        old["feeds"].pop("recycling")
        old["feeds"].pop("hp_printer")
        self.assertEqual(validate_runtime_config(old)["feeds"]["recycling"], expected)
        self.assertEqual(validate_runtime_config(old)["feeds"]["hp_printer"], defaults["feeds"]["hp_printer"])
        updated = validate_runtime_config(defaults)
        self.assertEqual(updated["feeds"]["recycling"], expected)
        self.assertEqual(validate_feed_patch("recycling", expected), expected)
        self.assertEqual(defaults["feeds"]["hp_printer"], {"enabled": True, "screen_duration_seconds": 20, "schedule_windows": []})
        self.assertIn("schedule_windows", schema_metadata()["feeds"]["hp_printer"]["mutable_fields"])

    def test_rejects_invalid_admin_values_and_unknown_fields(self):
        cases = [
            {"enabled": "true"}, {"screen_duration_seconds": 1},
            {"screen_duration_seconds": 301}, {"slide_speed": 0},
            {"slide_speed": 121}, {"slide_speed": True},
            {"days_before_collection": False}, {"poll_seconds": 60},
        ]
        for invalid in cases:
            with self.subTest(invalid=invalid):
                with self.assertRaises(RuntimeConfigValidationError):
                    validate_feed_patch("recycling", invalid)

    def test_window_duration_speed_and_source_snapshot_immutability(self):
        effective = self.mqtt.effective_screens(self.epoch, "2026-10-11")
        self.assertEqual(len(effective), 1)
        self.assertEqual(effective[0]["duration_seconds"], 20)
        self.assertEqual(effective[0]["slide_speed"], 15)
        self.assertEqual(self.mqtt.screens(self.epoch)[0], self.raw["screen"])
        self.assertIsNot(effective[0], self.mqtt.screens(self.epoch)[0])
        self.mqtt.configure_recycling({
            "enabled": True,
            "screen_duration_seconds": 40, "slide_speed": 60,
        })
        changed = self.mqtt.effective_screens(self.epoch, "2026-10-07")
        self.assertEqual((changed[0]["duration_seconds"], changed[0]["slide_speed"]), (40, 60))
        self.assertEqual(self.mqtt.screens(self.epoch)[0]["duration_seconds"], 8)
        self.mqtt.configure_recycling({"enabled": False})
        self.assertEqual(self.mqtt.effective_screens(self.epoch, "2026-10-13"), [])
        self.assertEqual(len(self.mqtt.screens(self.epoch)), 1)

    def test_mqtt_recycling_policy_reads_nested_shape_and_legacy_fallback(self):
        nested = {"enabled": False, "screen_duration_seconds": 40}
        legacy = {"enabled": True, "screen_duration_seconds": 20}
        self.assertEqual(recycling_policy({"mqtt": {"recycling": nested}}), nested)
        self.assertEqual(recycling_policy({"mqtt": {}, "recycling": legacy}), legacy)
        self.assertEqual(recycling_policy({"mqtt": {"recycling": "invalid"}, "recycling": legacy}), legacy)
        self.assertIsNone(recycling_policy({"mqtt": "invalid"}))

    def test_firmware_fetch_uses_the_module_level_policy_reader(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "code.py").read_text()
        publisher = (root / "backend" / "publisher.py").read_text()
        self.assertIn("from mqtt_screens import MqttScreenState, recycling_policy, hp_printer_policy", source)
        self.assertIn("mqtt_screens.configure_recycling(recycling_policy(payload))", source)
        self.assertIn("mqtt_screens.configure_hp_printer(hp_printer_policy(payload))", source)
        self.assertIn('"hp_printer": copy.deepcopy(config_feeds["hp_printer"])', publisher)
        self.assertNotIn("mqtt_screens.recycling_policy", source)

    def test_past_recycling_snapshot_stays_cached_and_newer_future_snapshot_returns(self):
        mqtt = MqttScreenState()
        past = snapshot("2026-10-12")
        past.pop("expires_at")
        self.assertTrue(mqtt.accept("led/screens/homeassistant-next-bin", past, self.epoch))
        self.assertEqual(mqtt.effective_screens(self.epoch, "2026-10-13"), [])
        self.assertEqual(mqtt.screens(self.epoch)[0]["collection_date"], "2026-10-12")
        future = snapshot("2026-10-20")
        future.pop("expires_at")
        future["published_at"] = "2026-10-07T10:00:00+01:00"
        self.assertTrue(mqtt.accept("led/screens/homeassistant-next-bin", future, self.epoch))
        self.assertEqual(mqtt.effective_screens(self.epoch, "2026-10-13")[0]["collection_date"], "2026-10-20")

    def test_midnight_and_zero_day_window_and_clock_not_synchronized(self):
        self.mqtt.configure_recycling({"schedule_windows": []})
        self.assertEqual(len(self.mqtt.effective_screens(self.epoch, "2026-10-12")), 1)
        self.assertEqual(len(self.mqtt.effective_screens(self.epoch, "2026-10-13")), 1)
        self.assertEqual(len(self.mqtt.effective_screens(self.epoch, "")), 0)
        clock = ClockState()
        clock.sync("2026-10-12T22:59:59Z", 100)
        self.assertEqual(clock.date_text(100), "2026-10-12")
        self.assertEqual(clock.date_text(101), "2026-10-13")
        self.assertEqual(len(self.mqtt.effective_screens(self.epoch, clock.date_text(101))), 1)

    def test_year_rollover_and_bst_gmt_date_arithmetic(self):
        mqtt = MqttScreenState()
        value = snapshot("2027-01-02", "2027-01-03T00:00:00+00:00")
        epoch = timestamp("2026-12-31T10:00:00+00:00")
        self.assertTrue(mqtt.accept("led/screens/homeassistant-next-bin", value, epoch))
        self.assertEqual(len(mqtt.effective_screens(epoch, "2026-12-31")), 1)
        self.assertEqual(len(mqtt.effective_screens(epoch, "2026-12-30")), 1)
        # Calendar-day window must not be implemented as 2*86400 UTC seconds.
        clock = ClockState()
        clock.sync("2026-10-25T00:59:59Z", 100)
        self.assertEqual(clock.date_text(100), "2026-10-25")
        self.assertEqual(clock.date_text(101), "2026-10-25")
        self.assertEqual(len(self.mqtt.effective_screens(self.epoch, "2026-10-13")), 1)

    def test_expiry_clear_and_phase_preservation(self):
        http = [{"id": "http", "kind": "message", "duration_seconds": 40}]
        rotation = ScreenRotation()
        rotation.update_sources(http, self.mqtt.effective_screens(self.epoch, "2026-10-11"), 0)
        rotation.index = 0
        rotation.started_at = -3
        self.mqtt.configure_recycling({"slide_speed": 55})
        rotation.update_sources(http, self.mqtt.effective_screens(self.epoch, "2026-10-11"), 4)
        active, phase = rotation.current(4)
        self.assertEqual((active["id"], phase), ("http", 7))
        self.mqtt.configure_recycling({"enabled": False})
        rotation.update_sources(http, self.mqtt.effective_screens(self.epoch, "2026-10-11"), 5)
        self.assertEqual(rotation.current(5)[0]["id"], "http")
        self.mqtt.configure_recycling({"enabled": True})
        self.assertEqual(self.mqtt.expire(timestamp("2026-10-13T23:00:00+00:00")), ["homeassistant-next-bin"])
        self.assertEqual(self.mqtt.effective_screens(timestamp("2026-10-13T23:00:00+00:00"), "2026-10-13"), [])

    def test_enabled_recycling_health_is_unobservable_not_ok(self):
        class Status:
            def feed_state(self):
                return {}
            def screens_state(self):
                return {}
        config = default_runtime_config({})
        feeds = _status_payload(config, Status())["feeds"]
        self.assertEqual(feeds["recycling"]["health"], "unavailable")
        config["feeds"]["recycling"]["enabled"] = False
        self.assertEqual(_status_payload(config, Status())["feeds"]["recycling"]["health"], "disabled")

    def test_hp_is_in_normal_rotation_and_independent_of_flash_configuration(self):
        hp = {"id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
              "duration_seconds": 8, "source": "homeassistant", "status_at": "2026-10-07T17:00:00Z",
              "counter_read_at": None, "period_start": None, "renewal_date": None,
              "monthly_allowance": None, "monthly_remaining": None, "rollover_remaining": None,
              "total_remaining": None, "low_threshold": None, "overprint_pages": None,
              "days_to_cycle": None, "status": "unknown", "stale": False}
        message = {"schema_version": 1, "event": "upsert", "published_at": "2026-10-07T18:00:00Z", "screen": hp}
        mqtt = MqttScreenState()
        self.assertTrue(mqtt.accept("led/screens/hp-printer", message, self.epoch))
        effective = mqtt.effective_screens(self.epoch, "2026-10-11")
        self.assertEqual(effective[0]["kind"], "hp_printer")
        self.assertEqual(effective[0]["duration_seconds"], 20)
        mqtt.configure_hp_printer({"enabled": False})
        self.assertEqual(mqtt.effective_screens(self.epoch, "2026-10-11"), [])
        self.assertEqual(len(mqtt.screens(self.epoch)), 1)

    def test_hp_visibility_window_transition_uses_cached_snapshot_without_republish(self):
        hp = {"id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
              "duration_seconds": 8, "source": "homeassistant", "status_at": "2026-10-07T17:00:00Z",
              "counter_read_at": None, "period_start": None, "renewal_date": None,
              "monthly_allowance": 50, "monthly_remaining": 48, "rollover_remaining": 2,
              "total_remaining": 50, "low_threshold": 40, "overprint_pages": None,
              "days_to_cycle": None, "status": "ok", "stale": False}
        mqtt = MqttScreenState()
        self.assertTrue(mqtt.accept("led/screens/hp-printer", {
            "schema_version": 1, "event": "upsert", "published_at": "2026-10-07T18:00:00Z",
            "screen": hp}, self.epoch))
        mqtt.configure_hp_printer({"enabled": True, "schedule_windows": [
            {"cron": "0 8 * * *", "duration_minutes": 60}]})
        rotation = ScreenRotation()
        rotation.set_schedule_epoch(timestamp("2026-10-11T06:59:00+00:00"))
        rotation.update_sources([], mqtt.effective_screens(self.epoch, "2026-10-11"), 0)
        self.assertEqual(rotation.current(0)[0]["id"], "schedule-idle")
        rotation.set_schedule_epoch(timestamp("2026-10-11T07:00:00+00:00"))
        self.assertEqual(rotation.current(1)[0]["id"], "hp-printer")
        rotation.set_schedule_epoch(timestamp("2026-10-11T08:00:00+00:00"))
        self.assertEqual(rotation.current(21)[0]["id"], "schedule-idle")
        rotation.set_schedule_epoch(timestamp("2026-10-12T07:00:00+00:00"))
        self.assertEqual(rotation.current(22)[0]["id"], "hp-printer")
        self.assertEqual(len(mqtt.screens(self.epoch)), 1)

    def test_admin_and_simulator_display_distinguish_preview_from_mqtt(self):
        root = Path(__file__).resolve().parents[1]
        admin = (root / "simulator" / "admin.html").read_text()
        simulator = (root / "simulator" / "index.html").read_text()
        self.assertIn("Not available from LED control plane", admin)
        self.assertNotIn("days_before_collection", admin)
        self.assertIn("schedule_windows", admin)
        self.assertIn("recyclingPolicy.screen_duration_seconds", simulator)
        self.assertIn("ignores admin enable and schedule windows", simulator)


if __name__ == "__main__":
    unittest.main()
