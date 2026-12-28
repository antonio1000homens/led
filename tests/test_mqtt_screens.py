import json
import unittest

from mqtt_screens import MqttScreenState, _days_until_date, _epoch, electricity_metric_status
from screen_client import ScreenRotation


def snapshot(slot="recycling", published="2026-10-07T18:00:00+01:00", expires="2026-10-14T00:00:00+01:00", **screen_changes):
    screen = {
        "id": slot, "kind": "bin_collection", "title": "NEXT COLLECTION",
        "duration_seconds": 8, "slide_speed": 20,
        "collection_date": "2026-10-13",
        "collections": [{"id": "mixed", "label": "Mixed recycling"}],
        "source": "homeassistant", "stale": False,
    }
    screen.update(screen_changes)
    return {
        "schema_version": 1, "event": "upsert", "published_at": published,
        "expires_at": expires, "source": "homeassistant", "screen": screen,
    }


class MqttScreenStateTests(unittest.TestCase):
    def setUp(self):
        self.state = MqttScreenState()
        self.now = 1791392400

    def test_accepts_renderer_payload_and_explicit_timezone_offset(self):
        value = snapshot()
        self.assertTrue(self.state.accept("led/screens/recycling", value, self.now))
        self.assertEqual(self.state.screens(self.now), [value["screen"]])

    def test_iso_timestamp_variants_used_by_home_assistant(self):
        self.assertEqual(
            _epoch("2026-10-31T15:00Z"),
            _epoch("2026-10-31T15:00:00+00:00"),
        )
        self.assertEqual(
            _epoch("2026-10-26 22:17:27+00:00"),
            _epoch("2026-10-26T22:17:27Z"),
        )

    def test_retained_active_snapshot_recovers_into_a_fresh_state(self):
        retained = snapshot()
        rebooted_state = MqttScreenState()
        self.assertTrue(rebooted_state.accept("led/screens/recycling", retained, self.now))
        self.assertEqual(rebooted_state.screens(self.now), [retained["screen"]])

    def test_malformed_version_event_topic_and_unknown_kind_are_ignored(self):
        good = snapshot()
        cases = [
            ("led/screens/recycling", "not json"),
            ("led/screens/recycling", {**good, "schema_version": 2}),
            ("led/screens/recycling", {**good, "schema_version": True}),
            ("led/screens/recycling", {**good, "event": "replace"}),
            ("led/screens/other", good),
            ("led/screens/recycling/child", good),
            ("led/screens/a+wildcard", good),
            ("led/flash/reminder", good),
            ("led/screens/recycling", snapshot(kind="new_kind")),
        ]
        for topic, payload in cases:
            self.assertFalse(self.state.accept(topic, payload, self.now))
        self.assertEqual(self.state.screens(self.now), [])

    def test_expired_retained_snapshot_is_rejected_at_boundary(self):
        value = snapshot(expires="2026-10-07T17:00:00Z")
        self.assertFalse(self.state.accept("led/screens/recycling", value, self.now))

    def test_local_expiry_uses_epoch_and_removes_at_boundary(self):
        value = snapshot(expires="2026-10-07T18:01:00+01:00")
        self.assertTrue(self.state.accept("led/screens/recycling", value, self.now))
        expiry = 1791392460
        self.assertEqual(len(self.state.screens(expiry - 1)), 1)
        self.assertEqual(self.state.expire(expiry), ["recycling"])
        self.assertEqual(self.state.screens(expiry), [])

    def test_supported_persistent_snapshots_survive_expiry_sweeps_and_restore(self):
        for slot, kind, changes in (
            ("recycling", "bin_collection", {}),
            ("hp-printer", "hp_printer", {"status_at": "2026-10-07T17:00:00Z", "counter_read_at": None,
                "period_start": None, "renewal_date": None, "monthly_allowance": None,
                "monthly_remaining": None, "rollover_remaining": None, "total_remaining": None,
                "low_threshold": None, "overprint_pages": None, "days_to_cycle": None,
                "status": "unknown", "stale": False, "source": "homeassistant", "title": "HP INSTANT INK",
                "duration_seconds": 8}),
        ):
            screen = {"id": slot, "kind": kind, "title": "NEXT COLLECTION", "duration_seconds": 8,
                "slide_speed": 20, "collection_date": "2026-10-13",
                "collections": [{"id": "mixed", "label": "Mixed recycling"}]}
            screen.update(changes)
            msg = {"schema_version": 1, "event": "upsert", "published_at": "2026-10-07T18:00:00Z", "screen": screen}
            self.assertTrue(self.state.accept("led/screens/" + slot, msg, self.now))
            self.assertEqual(self.state.expire(self.now + 1000000), [])
            restored = MqttScreenState()
            self.assertTrue(restored.accept("led/screens/" + slot, msg, self.now))
            self.assertEqual(len(restored.screens(self.now + 1000000)), 1)

    def test_persistence_is_restricted_and_clear_still_removes(self):
        value = snapshot("legacy", kind="message")
        value.pop("expires_at")
        self.assertFalse(self.state.accept("led/screens/legacy", value, self.now))
        persistent = snapshot()
        persistent.pop("expires_at")
        self.assertTrue(self.state.accept("led/screens/recycling", persistent, self.now))
        self.assertTrue(self.state.accept("led/screens/recycling", {
            "schema_version": 1, "event": "clear", "published_at": "2026-10-07T19:00:00Z"}, self.now))
        self.assertEqual(self.state.screens(self.now), [])

    def test_identical_persistent_refresh_advances_ordering_without_reset_signal(self):
        value = snapshot()
        value.pop("expires_at")
        self.assertTrue(self.state.accept("led/screens/recycling", value, self.now))
        refreshed = dict(value, published_at="2026-10-07T18:01:00Z")
        self.assertFalse(self.state.accept("led/screens/recycling", refreshed, self.now + 5))
        older = dict(value, published_at="2026-10-07T18:00:30Z", screen=dict(value["screen"], title="older"))
        self.assertFalse(self.state.accept("led/screens/recycling", older, self.now + 5))
        self.assertEqual(self.state.screens(self.now + 1000000)[0]["title"], "NEXT COLLECTION")

    def test_identical_expiring_refresh_updates_expiry_without_reset_signal(self):
        first = snapshot(expires="2026-10-07T18:01:00Z")
        self.assertTrue(self.state.accept("led/screens/recycling", first, self.now))
        refreshed = snapshot(published="2026-10-07T18:01:00Z", expires="2026-10-07T18:02:00Z")
        self.assertFalse(self.state.accept("led/screens/recycling", refreshed, self.now + 5))
        self.assertEqual(len(self.state.screens(self.now + 61)), 1)

    def test_expiring_current_mqtt_screen_advances_to_http_screen(self):
        http = [{"id": "http", "kind": "message", "duration_seconds": 20}]
        mqtt = snapshot("bin", expires="2026-10-07T17:00:01Z")
        self.assertTrue(self.state.accept("led/screens/bin", mqtt, self.now))
        rotation = ScreenRotation()
        rotation.update_sources(http, self.state.screens(self.now), self.now)
        rotation.index = 1
        rotation.started_at = self.now - 3
        self.assertEqual(rotation.current(self.now)[0]["id"], "bin")
        expiry = self.now + 1
        self.state.expire(expiry)
        rotation.update_sources(http, self.state.screens(expiry), expiry)
        screen, phase = rotation.current(expiry)
        self.assertEqual((screen["id"], phase), ("http", 0))

    def test_older_snapshot_rejected_equal_message_is_idempotent(self):
        first = snapshot()
        self.assertTrue(self.state.accept("led/screens/recycling", first, self.now))
        self.assertFalse(self.state.accept("led/screens/recycling", first, self.now))
        older = snapshot(published="2026-10-07T16:59:59Z", title="OLDER")
        self.assertFalse(self.state.accept("led/screens/recycling", older, self.now))
        self.assertEqual(self.state.screens(self.now)[0]["title"], "NEXT COLLECTION")

    def test_clear_removes_only_its_slot(self):
        one, two = snapshot("one"), snapshot("two")
        self.assertTrue(self.state.accept("led/screens/one", one, self.now))
        self.assertTrue(self.state.accept("led/screens/two", two, self.now))
        clear = {"schema_version": 1, "event": "clear", "published_at": "2026-10-07T19:00:00Z"}
        self.assertTrue(self.state.accept("led/screens/one", clear, self.now))
        self.assertEqual([screen["id"] for screen in self.state.screens(self.now)], ["two"])

    def test_invalid_collection_data_is_rejected(self):
        for collections in ([], [{"id": "", "label": "Mixed"}], [{"id": "x", "label": " "}],
                            [{"id": "x", "label": "A"}] * 3,
                            [{"id": "x", "label": "A"}, {"id": "x", "label": "B"}]):
            self.assertFalse(self.state.accept("led/screens/recycling", snapshot(collections=collections), self.now))

    def test_duration_and_slide_speed_must_be_json_numbers(self):
        self.assertFalse(self.state.accept(
            "led/screens/recycling", snapshot(duration_seconds="8"), self.now
        ))
        self.assertFalse(self.state.accept(
            "led/screens/recycling", snapshot(slide_speed=True), self.now
        ))

    def test_slots_return_in_stable_id_order(self):
        self.state.accept("led/screens/z", snapshot("z"), self.now)
        self.state.accept("led/screens/a", snapshot("a"), self.now)
        self.assertEqual([screen["id"] for screen in self.state.screens(self.now)], ["a", "z"])

    def test_board_local_wildcard_prefix_is_used_for_topic_dispatch(self):
        state = MqttScreenState("homeassistant/screens/+")
        value = snapshot("recycling")
        self.assertTrue(state.accept("homeassistant/screens/recycling", value, self.now))
        with self.assertRaises(ValueError):
            MqttScreenState("homeassistant/#")

    def test_json_string_payload_is_accepted(self):
        self.assertTrue(self.state.accept("led/screens/recycling", json.dumps(snapshot()), self.now))

    def test_electricity_retained_rotation_expiry_and_zero(self):
        value = snapshot("electricity", kind="electricity", power_w=0,
                         today_kwh=None, week_kwh=12.18, power_w_status="ok",
                         today_kwh_status="unavailable", week_kwh_status="partial",
                         power_at="2026-10-07T17:00:00Z", history_at="2026-10-07T16:00:00Z",
                         expires="2026-10-07T17:03:00Z")
        value["extensions"] = None
        topic = "led/screens/electricity"
        self.assertTrue(self.state.accept(topic, value, self.now))
        self.assertEqual(self.state.effective_screens(self.now, "2026-10-07"), [value["screen"]])
        self.assertEqual(self.state.screens(self.now + 180), [])
        self.assertFalse(self.state.accept(topic, value, self.now + 180))

    def test_electricity_supports_explicit_null_persistent_expiry(self):
        value = snapshot("electricity", kind="electricity", power_w=0,
                         today_kwh=None, week_kwh=12.18, power_w_status="ok",
                         today_kwh_status="unavailable", week_kwh_status="partial",
                         power_at="2026-10-07T17:00:00Z", history_at="2026-10-07T16:00:00Z")
        value["expires_at"] = None
        self.assertTrue(self.state.accept("led/screens/electricity", value, self.now))
        self.assertEqual(self.state.expire(self.now + 1000000), [])
        self.assertEqual(self.state.screens(self.now + 1000000)[0]["kind"], "electricity")

    def test_electricity_rejects_invalid_values_and_source_metadata(self):
        value = snapshot("electricity", kind="electricity", power_w=0,
                         today_kwh=0, week_kwh=12.18, power_w_status="ok",
                         today_kwh_status="ok", week_kwh_status="partial",
                         power_at="2026-10-07T17:00:00Z", history_at="2026-10-07T16:00:00Z")
        for change in ({"power_w": True}, {"power_w": -1}, {"today_kwh": float("nan")},
                       {"week_kwh": float("inf")}, {"today_kwh": "0"},
                       {"history_at": None}, {"power_at": "invalid"},
                       {"week_kwh_status": "unavailable"}, {"power_w_status": "partial"},
                       {"source": "other"}, {"today_kwh_status": "unknown"},
                       {"power_cost_gbp_per_hour": "1.5"}, {"power_cost_gbp_per_hour": True},
                       {"power_cost_gbp_per_hour": -1}, {"power_cost_gbp_per_hour": float("inf")},
                       {"power_w": None, "power_w_status": "unavailable", "power_cost_gbp_per_hour": 0}):
            candidate = dict(value, screen=dict(value["screen"], **change))
            self.assertFalse(self.state.accept("led/screens/electricity", candidate, self.now), change)
        self.assertTrue(self.state.accept("led/screens/electricity", value, self.now))

    def test_gas_30_minute_update_remains_current_until_one_hour(self):
        now = 1791392400
        screen = {
            "today_gas_cost_gbp": 1.5,
            "today_gas_cost_at": "2026-10-07T16:30:00Z",
            "today_gas_cost_status": "ok",
        }
        self.assertEqual(electricity_metric_status(screen, "today_gas_cost_gbp", now), "ok")
        self.assertEqual(electricity_metric_status(screen, "today_gas_cost_gbp", now + 1800), "ok")
        self.assertEqual(electricity_metric_status(screen, "today_gas_cost_gbp", now + 3601), "stale")

    def test_electricity_costs_accept_independent_timestamps_and_keep_budget_policy_local(self):
        now = 1791392400
        screen = {
            "id": "electricity", "kind": "electricity", "title": "ENERGY COSTS",
            "duration_seconds": 10, "source": "homeassistant",
            "power_w": 2200, "power_cost_gbp_per_hour": 0.63756,
            "costs_include_standing_charge": True, "today_kwh": 12.3, "week_kwh": 81.2,
            "power_at": "2026-10-07T17:00:00Z", "history_at": "2026-10-07T16:00:00Z",
            "power_w_status": "ok", "today_kwh_status": "partial", "week_kwh_status": "ok",
        }
        for period, electricity_cost, gas_cost in (("today", 4.25, 1.5), ("week", 24.0, 9.2)):
            for fuel, cost in (("electricity", electricity_cost), ("gas", gas_cost)):
                screen[period + "_" + fuel + "_cost_gbp"] = cost
                screen[period + "_" + fuel + "_cost_status"] = "partial" if fuel == "electricity" else "ok"
                screen[period + "_" + fuel + "_cost_at"] = "2026-10-07T15:00:00Z"
        message = {
            "schema_version": 1, "event": "upsert",
            "published_at": "2026-10-07T18:00:00Z",
            "expires_at": "2026-10-07T18:03:00Z", "screen": screen,
        }
        self.state.configure_energy_budgets({
            "daily_electricity_budget_gbp": 5.0,
            "daily_gas_budget_gbp": None,
            "weekly_electricity_budget_gbp": 25.0,
            "weekly_gas_budget_gbp": 10.0,
        })
        self.assertTrue(self.state.accept("led/screens/electricity", message, now))
        effective = self.state.effective_screens(now, "2026-10-07")[0]
        self.assertEqual(effective["power_cost_gbp_per_hour"], 0.63756)
        self.assertEqual(effective["today_electricity_cost_at"], "2026-10-07T15:00:00Z")
        self.assertEqual(effective["_energy_budgets"]["daily_electricity_budget_gbp"], 5.0)
        self.assertNotIn("_energy_budgets", self.state.screens(now)[0])
        invalid = dict(message, published_at="2026-10-07T18:01:00Z", screen=dict(screen))
        invalid["screen"]["week_gas_cost_at"] = "not-a-time"
        self.assertFalse(self.state.accept("led/screens/electricity", invalid, now))

    def test_hp_printer_accepts_coherent_status_and_distinguishes_unknown_from_zero(self):
        screen = {
            "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
            "duration_seconds": 8, "source": "homeassistant",
            "status_at": "2099-01-01T12:00:00Z", "counter_read_at": None,
            "period_start": "2098-12-01", "renewal_date": "2099-01-02",
            "monthly_allowance": 50, "monthly_remaining": 0,
            "rollover_remaining": 0, "total_remaining": 0,
            "low_threshold": 40, "overprint_pages": None, "status": "exhausted", "stale": True,
        }
        value = {"schema_version": 1, "event": "upsert",
                 "published_at": "2099-01-01T12:00:00Z", "source": "homeassistant",
                 "screen": screen}
        self.assertTrue(self.state.accept("led/screens/hp-printer", value, self.now))
        unknown = dict(screen, monthly_remaining=None, total_remaining=None)
        self.assertTrue(self.state.accept("led/screens/hp-printer", dict(value,
            published_at="2099-01-01T12:01:00Z", screen=unknown), self.now))
        inconsistent = dict(screen, total_remaining=1)
        self.assertFalse(self.state.accept("led/screens/hp-printer", dict(value,
            published_at="2099-01-01T12:02:00Z", screen=inconsistent), self.now))
        malformed_date = dict(screen, renewal_date="2099-01-02extra")
        self.assertFalse(self.state.accept("led/screens/hp-printer", dict(value,
            published_at="2099-01-01T12:03:00Z", screen=malformed_date), self.now))

    def test_hp_status_is_retained_and_added_to_normal_rotation(self):
        screen = {
            "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
            "duration_seconds": 10, "source": "homeassistant",
            "status_at": "2099-01-01T12:00:00Z", "counter_read_at": None,
            "period_start": "2098-12-01", "renewal_date": "2099-01-02",
            "monthly_allowance": 50, "monthly_remaining": 48,
            "rollover_remaining": 2, "total_remaining": 50,
            "low_threshold": 40, "overprint_pages": None, "days_to_cycle": 1,
            "status": "ok", "stale": False,
        }
        self.assertTrue(self.state.accept("led/screens/hp-printer", {
            "schema_version": 1, "event": "upsert", "published_at": "2099-01-01T12:00:00Z",
            "source": "homeassistant", "screen": screen,
        }, self.now))
        self.assertEqual(len(self.state.screens(self.now)), 1)
        effective = self.state.effective_screens(self.now, "2099-01-01")[0]
        self.assertEqual(effective["kind"], "hp_printer")
        self.assertEqual(effective["days_to_cycle"], 1)
        self.assertEqual(self.state.screens(self.now)[0]["days_to_cycle"], 1)

    def test_hp_countdown_uses_synchronized_london_calendar_date(self):
        screen = {
            "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
            "duration_seconds": 10, "source": "homeassistant",
            "status_at": "2028-02-26T12:00:00Z", "counter_read_at": None,
            "period_start": "2028-01-30", "renewal_date": "2028-02-29",
            "monthly_allowance": 50, "monthly_remaining": 48,
            "rollover_remaining": 2, "total_remaining": 50,
            "low_threshold": 40, "overprint_pages": None, "days_to_cycle": 99,
            "status": "ok", "stale": False,
        }
        self.assertTrue(self.state.accept("led/screens/hp-printer", {
            "schema_version": 1, "event": "upsert", "published_at": screen["status_at"],
            "source": "homeassistant", "screen": screen,
        }, self.now))
        for today, expected in (("2028-02-26", 3), ("2028-02-27", 2),
                                ("2028-02-28", 1), ("2028-02-29", 0)):
            effective = self.state.effective_screens(self.now, today)[0]
            self.assertEqual(effective["days_to_cycle"], expected, today)
            self.assertEqual(effective["renewal_date"], "2028-02-29")
        # Presentation copies carry the recalculated value; stored MQTT data
        # retains the source value and is never rewritten by the display path.
        self.assertEqual(self.state.screens(self.now)[0]["days_to_cycle"], 99)

    def test_hp_countdown_handles_month_ends_dst_and_invalid_or_past_dates(self):
        cases = (
            ("2026-02-01", "2026-01-31", 1),
            ("2028-03-01", "2028-02-28", 2),
            ("2026-03-30", "2026-03-28", 2),  # UK spring clock change.
            ("2026-10-26", "2026-10-24", 2),  # UK autumn clock change.
            ("2026-03-30", "2026-03-31", None),
            ("not-a-date", "2026-03-30", None),
            ("2026-04-31", "2026-03-30", None),
            ("2026-03-30", "unknown", None),
            (None, "2026-03-30", None),
        )
        for target, today, expected in cases:
            with self.subTest(target=target, today=today):
                self.assertEqual(_days_until_date(target, today), expected)

    def test_hp_countdown_is_unknown_without_a_valid_cached_date_or_clock(self):
        screen = {
            "id": "hp-printer", "kind": "hp_printer", "title": "HP INSTANT INK",
            "duration_seconds": 10, "source": "homeassistant",
            "status_at": "2099-01-01T12:00:00Z", "counter_read_at": None,
            "period_start": None, "monthly_allowance": 50,
            "monthly_remaining": 48, "rollover_remaining": 2, "total_remaining": 50,
            "low_threshold": 40, "overprint_pages": None, "days_to_cycle": 3,
            "status": "ok", "stale": False,
        }
        for change, today in (({"renewal_date": None}, "2099-01-01"),
                              ({}, "not-a-date")):
            state = MqttScreenState()
            payload_screen = dict(screen, **change)
            self.assertTrue(state.accept("led/screens/hp-printer", {
                "schema_version": 1, "event": "upsert",
                "published_at": "2099-01-01T12:00:00Z", "source": "homeassistant",
                "screen": payload_screen,
            }, self.now))
            effective = state.effective_screens(self.now, today)[0]
            self.assertIsNone(effective["days_to_cycle"])

        state = MqttScreenState()
        malformed = dict(screen, renewal_date="2099-02-30")
        self.assertFalse(state.accept("led/screens/hp-printer", {
            "schema_version": 1, "event": "upsert", "published_at": screen["status_at"],
            "source": "homeassistant", "screen": malformed,
        }, self.now))


if __name__ == "__main__":
    unittest.main()
