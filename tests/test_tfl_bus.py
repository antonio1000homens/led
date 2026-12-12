import json
import unittest
from datetime import datetime, timezone

from tfl_bus import DEFAULT_STOPS, TflBusProvider
from publisher import Publisher
from runtime_config import default_runtime_config

NOW = datetime(2026, 11, 12, 20, 0, tzinfo=timezone.utc)


class Response:
    def __init__(self, data):
        self.data = data
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return json.dumps(self.data).encode()


def prediction(stop, line, vehicle, time="2026-11-12T20:05:00Z"):
    return {"naptanId": stop, "lineName": line, "vehicleId": vehicle,
            "expectedArrival": time, "destinationName": "Kingston"}


class TflBusProviderTests(unittest.TestCase):
    def test_nonempty_response_without_requested_stop_is_invalid(self):
        provider = TflBusProvider(opener=lambda request, timeout: Response([{"unexpected": True}]))
        with self.assertRaisesRegex(ValueError, "requested stop"):
            provider.fetch_stop("j", NOW)

    def test_empty_response_is_valid_empty_result(self):
        provider = TflBusProvider(opener=lambda request, timeout: Response([]))
        result = provider.fetch_stop("j", NOW)
        self.assertEqual(result["departures"], [])

    def test_live_only_multiple_routes_and_exact_stops(self):
        self.assertEqual({k:v["stop_id"] for k,v in DEFAULT_STOPS.items()},
                         {"j":"490015206J", "l":"490015206L"})
        calls = []
        def opener(request, timeout):
            calls.append(request.full_url)
            stop = request.full_url.rsplit("/", 2)[-2]
            return Response([prediction(stop,"SL7","a"), prediction(stop,"SL7","a"),
                prediction(stop,"SL7","b"), prediction(stop,"213","c"),
                prediction("wrong","131","d"), prediction(stop,"131","e",None),
                prediction(stop,"131","f","2026-11-12T19:59:00Z")])
        result = TflBusProvider(opener=opener).fetch(NOW)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all("app_key" not in url for url in calls))
        for side in result.values():
            self.assertEqual([r["route"] for r in side["departures"]],["SL7","SL7","213"])
            self.assertTrue(all(r["time_basis"] == "live_prediction" for r in side["departures"]))

    def test_stop_failure_isolated_and_empty_replaces_cache(self):
        config = default_runtime_config({})["feeds"]["sl7_bus"]
        config["enabled"] = True
        def opener(request, timeout):
            if "206J" in request.full_url:
                raise TimeoutError("offline")
            return Response([])
        publisher = object.__new__(Publisher)
        publisher.tfl_bus_provider = TflBusProvider(opener=opener)
        state = publisher._refresh_buses({}, config, NOW)
        self.assertTrue(state["data"]["j"]["stale"])
        self.assertFalse(state["data"]["l"]["stale"])
        self.assertEqual(state["data"]["l"]["departures"], [])
        screen = publisher._bus_combined(state["data"],config,now=NOW)
        self.assertEqual(screen["directions"]["j"]["status"],"unavailable")
        self.assertEqual(screen["directions"]["l"]["status"],"empty")
        config["j_enabled"] = False
        self.assertNotIn("j", publisher._refresh_buses(state,config,NOW)["data"])

    def test_last_good_cache_expiry_and_route_filter(self):
        config = default_runtime_config({})["feeds"]["sl7_bus"]
        config["j_routes"] = "213"
        publisher = object.__new__(Publisher)
        def opener(request, timeout):
            stop = request.full_url.rsplit("/", 2)[-2]
            return Response([prediction(stop,"SL7","a"),prediction(stop,"213","b")])
        publisher.tfl_bus_provider = TflBusProvider(opener=opener)
        state = publisher._refresh_buses({}, config, NOW)
        def offline(request, timeout):
            raise TimeoutError("offline")
        publisher.tfl_bus_provider = TflBusProvider(opener=offline)
        from datetime import timedelta
        later = NOW + timedelta(seconds=60)
        state = publisher._refresh_buses(state, config, later)
        screen = publisher._bus_combined(state["data"], config, now=later)
        self.assertEqual([r["route"] for r in screen["directions"]["j"]["departures"]], ["213"])
        self.assertTrue(screen["directions"]["j"]["stale"])
        expired = publisher._bus_combined(state["data"], config, now=NOW + timedelta(seconds=181))
        self.assertTrue(all(side["status"] == "unavailable" and not side["departures"]
                            for side in expired["directions"].values()))

    def test_retry_after_is_honoured_independently(self):
        from datetime import timedelta
        from urllib.error import HTTPError
        config = default_runtime_config({})["feeds"]["sl7_bus"]
        publisher = object.__new__(Publisher)
        calls = []
        def opener(request, timeout):
            calls.append(request.full_url)
            if "206J" in request.full_url:
                raise HTTPError(request.full_url, 429, "Rate limited", {"Retry-After":"180"}, None)
            return Response([])
        publisher.tfl_bus_provider = TflBusProvider(opener=opener)
        state = publisher._refresh_buses({}, config, NOW)
        self.assertEqual(len(calls), 2)
        state = publisher._refresh_buses(state, config, NOW + timedelta(seconds=60))
        self.assertEqual(len(calls), 3)
        self.assertIn("206L", calls[-1])
        self.assertTrue(state["data"]["j"]["stale"])
        publisher._refresh_buses(state, config, NOW + timedelta(seconds=180))
        self.assertEqual(len(calls), 5)
