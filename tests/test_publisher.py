import copy
from datetime import datetime, timedelta, timezone
import unittest
from contextlib import redirect_stdout
import io
from publisher import Publisher, PublisherConfig, StaticRuntimeConfigStore
from feed_errors import ProviderFailure
from runtime_config import default_runtime_config
from server import DepartureFeed, ScreenFeed


class MemoryStore:
    def __init__(self): self.state={"version":2,"feeds":{}}; self.payload=None
    def load(self): return copy.deepcopy(self.state)
    def save(self,state): self.state=copy.deepcopy(state)
    def publish(self,payload): self.payload=copy.deepcopy(payload)
class FakeProvider:
    source="fake"
    def __init__(self,results): self.results=list(results); self.calls=0
    def fetch(self):
        result=self.results[self.calls]; self.calls+=1
        if isinstance(result,Exception): raise result
        return copy.deepcopy(result)


def weather_forecast():
    start = datetime(2026, 9, 13, tzinfo=timezone.utc)
    icons = ("clear_day", "partly_cloudy_day", "cloudy", "rain", "fog", "snow", "storm")
    codes = (0, 2, 3, 61, 45, 71, 95)
    return [
        {
            "date": (start + timedelta(days=index)).date().isoformat(),
            "weekday": (start + timedelta(days=index)).strftime("%a").upper(),
            "temperature_max_c": 18 - index,
            "temperature_min_c": 10 - index,
            "weather_code": codes[index],
            "icon": icons[index],
        }
        for index in range(7)
    ]


def weather_blocks():
    labels = ("Now", "2pm", "6pm", "10pm", "2am", "6am")
    icons = ("clear_night", "cloudy", "partly_cloudy_day", "clear_day", "rain", "cloudy")
    return [
        {
            "label": label,
            "temperature_c": 10 + index,
            "weather_code": index,
            "icon": icons[index],
        }
        for index, label in enumerate(labels)
    ]


def weather_payload(temperature=17.4, weather_code=2, icon="partly_cloudy_day"):
    return {
        "temperature_c": temperature,
        "weather_code": weather_code,
        "icon": icon,
        "is_day": True,
        "forecast": weather_forecast(),
        "today_blocks": weather_blocks(),
        "sunrise_time": "06:40",
        "sunset_time": "19:20",
        "attribution": "Weather data by Open-Meteo.com",
        "attribution_url": "https://open-meteo.com/",
    }


def screen_by_id(payload, screen_id):
    return next(screen for screen in payload["screens"] if screen["id"] == screen_id)


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,9,13,7,0,tzinfo=timezone.utc); self.utcnow=lambda:self.now; self.store=MemoryStore()
        self.config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_source="off")
    def test_persists_cache_across_separate_publisher_instances(self):
        rail=FakeProvider([[{"time":"08:01","destination":"Waterloo"}]])
        Publisher(self.config,self.store,rail_provider=rail,utcnow=self.utcnow).run(); self.now+=timedelta(seconds=30)
        Publisher(self.config,self.store,rail_provider=rail,utcnow=self.utcnow).run()
        self.assertEqual(rail.calls,1); self.assertEqual(screen_by_id(self.store.payload, "departures")["services"][0]["time"],"08:01")
        self.assertEqual(self.store.state["feeds"]["departures"]["last_success_at"],"2026-09-13T07:00:00Z")
    def test_refreshes_after_ttl_and_keeps_last_good_data_stale_on_failure(self):
        rail=FakeProvider([[{"time":"08:01","destination":"Waterloo"}],RuntimeError("upstream failure must not leak")])
        Publisher(self.config,self.store,rail_provider=rail,utcnow=self.utcnow).run(); self.now+=timedelta(seconds=61)
        payload=Publisher(self.config,self.store,rail_provider=rail,utcnow=self.utcnow).run()
        screen = screen_by_id(payload, "departures")
        self.assertEqual(rail.calls, 2)
        self.assertTrue(screen["stale"])
        self.assertEqual(screen["services"], [])
        self.assertEqual(screen["empty_state"], "No Services")

    def test_retry_at_ttl_edge_tolerates_scheduled_invocation_jitter(self):
        self.now = self.now.replace(microsecond=228000)
        rail = FakeProvider([
            [{"time": "10:01", "destination": "Waterloo"}],
            RuntimeError("temporary upstream failure"),
            [{"time": "10:02", "destination": "Waterloo"}],
        ])

        Publisher(self.config, self.store, rail_provider=rail, utcnow=self.utcnow).run()
        self.now += timedelta(seconds=60)
        failed = Publisher(self.config, self.store, rail_provider=rail, utcnow=self.utcnow).run()
        self.assertTrue(screen_by_id(failed, "departures")["stale"])
        self.assertEqual(rail.calls, 2)

        # A call 59 seconds after the failure remains too early. The next
        # scheduled start is 59.982 seconds later, but crosses the 60-second
        # wall-clock second bucket and must not miss this poll.
        self.now += timedelta(seconds=59)
        early = Publisher(self.config, self.store, rail_provider=rail, utcnow=self.utcnow).run()
        self.assertTrue(screen_by_id(early, "departures")["stale"])
        self.assertEqual(rail.calls, 2)

        self.now += timedelta(milliseconds=982)
        recovered = Publisher(self.config, self.store, rail_provider=rail, utcnow=self.utcnow).run()
        screen = screen_by_id(recovered, "departures")
        self.assertFalse(screen["stale"])
        self.assertEqual(screen["services"][0]["time"], "10:02")
        self.assertEqual(rail.calls, 3)

    def test_refresh_failure_keeps_last_good_cache_and_records_safe_diagnostics(self):
        publisher = Publisher(self.config, self.store, rail_provider=FakeProvider([]),
                              utcnow=self.utcnow)
        error = ProviderFailure("http_rejection", "millwall", 503)
        error.__cause__ = RuntimeError("token=SECRET provider body=PRIVATE")
        previous = {
            "data": {"fixtures": ["last-good"]},
            "last_success_at": "2026-09-13T06:00:00Z",
            "stale": False,
        }
        output = io.StringIO()
        with redirect_stdout(output):
            failed = publisher._refresh(
                "football_fixtures", previous, 900,
                lambda: (_ for _ in ()).throw(error), self.now,
            )
        self.assertEqual(failed["data"], previous["data"])
        self.assertEqual(failed["last_success_at"], previous["last_success_at"])
        self.assertTrue(failed["stale"])
        self.assertEqual(failed["error_class"], "RuntimeError")
        self.assertEqual(failed["error_stage"], "http_rejection")
        self.assertEqual(failed["http_status"], 503)
        self.assertEqual(failed["error_source"], "millwall")
        self.assertNotIn("SECRET", output.getvalue())
        self.assertNotIn("PRIVATE", output.getvalue())

        recovered = publisher._refresh(
            "football_fixtures", failed, 900,
            lambda: {"fixtures": []}, self.now, force=True,
        )
        self.assertFalse(recovered["stale"])
        self.assertNotIn("error_class", recovered)
        self.assertNotIn("error_stage", recovered)
    def test_cold_rail_failure_publishes_safe_unavailable_screen(self):
        payload=Publisher(self.config,self.store,rail_provider=FakeProvider([RuntimeError("sensitive response")]),utcnow=self.utcnow).run(); screen=screen_by_id(payload, "departures")
        self.assertEqual(screen["source"],"unavailable"); self.assertTrue(screen["stale"]); self.assertEqual(screen["services"],[])
        self.assertIsNone(screen["empty_state"])
    def test_empty_departures_publish_no_services_page_for_configured_duration(self):
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_WEATHER_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        runtime["feeds"]["departures"]["screen_duration_seconds"]=12
        runtime["feeds"]["departures"]["no_services_duration_seconds"]=5
        screen=Publisher(
            self.config,
            self.store,
            rail_provider=FakeProvider([[]]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        screen = screen_by_id(screen, "departures")
        self.assertEqual(screen["services"],[])
        self.assertEqual(screen["empty_state"],"No Services")
        self.assertEqual(screen["duration_seconds"],5)
        self.assertFalse(screen["stale"])
        self.assertNotIn("rail_presentation", screen)
        self.assertNotIn("effective_duration_seconds", screen)

    def test_departures_filter_past_rows_and_only_keep_delays_with_future_estimates(self):
        runtime = default_runtime_config({"LED_THORPE_PARK_SOURCE": "off", "LED_WEATHER_SOURCE": "off"})
        runtime["feeds"]["departures"]["upcoming_train_count"] = 3
        rail = FakeProvider([[
            {"time": "07:59", "status": "On time", "destination": "Departed"},
            {"time": "08:01", "status": "On time", "destination": "Future"},
            {"time": "07:55", "status": "08:10", "destination": "Revised"},
            {"time": "07:50", "status": "Delayed", "destination": "Expired delay without estimate"},
            {"time": "08:02", "status": "Delayed", "destination": "Future delay without estimate"},
            {"time": "07:45", "status": "07:58", "destination": "Expired revised"},
        ]])
        result = Publisher(
            self.config, self.store, rail_provider=rail, utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        screen = screen_by_id(result, "departures")
        self.assertEqual([row["destination"] for row in screen["services"]],
                         ["Future", "Revised", "Future delay without estimate"])
        self.assertIsNone(screen["empty_state"])

    def test_departure_at_2237_is_filtered_at_2238_without_future_revised_time(self):
        now = datetime(2026, 10, 15, 21, 38, tzinfo=timezone.utc)
        runtime = default_runtime_config({"LED_THORPE_PARK_SOURCE": "off", "LED_WEATHER_SOURCE": "off"})
        result = Publisher(
            self.config, self.store,
            rail_provider=FakeProvider([[
                {"time": "22:37", "status": "Delayed", "destination": "Past, no estimate"},
                {"time": "22:37", "status": "22:40", "destination": "Future revised time"},
            ]]),
            utcnow=lambda: now, runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        screen = screen_by_id(result, "departures")
        self.assertEqual([row["destination"] for row in screen["services"]], ["Future revised time"])

    def test_departures_filtered_to_empty_use_no_services_state(self):
        runtime = default_runtime_config({"LED_THORPE_PARK_SOURCE": "off", "LED_WEATHER_SOURCE": "off"})
        runtime["feeds"]["departures"]["no_services_duration_seconds"] = 5
        result = Publisher(
            self.config, self.store,
            rail_provider=FakeProvider([[{"time": "07:59", "status": "On time"}]]),
            utcnow=self.utcnow, runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        screen = screen_by_id(result, "departures")
        self.assertEqual(screen["services"], [])
        self.assertEqual(screen["empty_state"], "No Services")
        self.assertEqual(screen["duration_seconds"], 5)

    def test_steam_train_intro_precedes_departures_and_uses_runtime_settings(self):
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_WEATHER_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        runtime["feeds"]["steam_train"]["animation_speed"]=30
        runtime["feeds"]["steam_train"]["words"]="choo choo"
        payload=Publisher(
            self.config,
            self.store,
            rail_provider=FakeProvider([[{"time":"08:01","destination":"Waterloo"}]]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertEqual([screen["id"] for screen in payload["screens"]], ["steam-train", "departures"])
        steam=payload["screens"][0]
        self.assertEqual(steam["kind"], "steam_train_intro")
        self.assertEqual(steam["animation_speed"], 30)
        self.assertEqual(steam["words"], "choo choo")
        self.assertAlmostEqual(steam["duration_seconds"], 256 / 30 + 1)

        runtime["feeds"]["steam_train"]["enabled"]=False
        payload=Publisher(
            self.config,
            MemoryStore(),
            rail_provider=FakeProvider([[{"time":"08:01","destination":"Waterloo"}]]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertEqual([screen["id"] for screen in payload["screens"]], ["departures"])

    def test_departures_contract_publishes_current_and_configured_next_services(self):
        rail=FakeProvider([[
            {"time":"08:01","destination":"Waterloo"},
            {"time":"08:11","destination":"Waterloo"},
            {"time":"08:21","destination":"Waterloo"},
            {"time":"08:31","destination":"Waterloo"},
        ]])
        payload=Publisher(self.config,self.store,rail_provider=rail,utcnow=self.utcnow).run()
        screen=screen_by_id(payload, "departures")
        self.assertEqual([service["time"] for service in screen["services"]],["08:01","08:11","08:21","08:31"])
        self.assertEqual(screen["upcoming_train_count"], 4)
        self.assertEqual(screen["upcoming_train_pause_seconds"], 2)
        self.assertIsNone(screen["empty_state"])
        self.assertIn("rail_presentation", screen)
        self.assertEqual(screen["rail_presentation"]["calling_text"], "CALLING AT: Waterloo only")
        self.assertEqual(
            screen["effective_duration_seconds"],
            screen["rail_presentation"]["effective_duration_seconds"],
        )
    def test_production_and_local_screen_feed_prepare_equivalent_rail_metadata(self):
        services = [
            {
                "time": "08:01",
                "destination": "Waterloo",
                "stops": [
                    {"station": "Wimbledon", "time": "08:11"},
                    {"station": "Clapham Junction", "time": "08:19"},
                ],
            },
            {"time": "08:11", "destination": "Waterloo", "stops": []},
            {"time": "08:21", "destination": "Waterloo", "stops": []},
        ]
        production = Publisher(
            self.config,
            MemoryStore(),
            rail_provider=FakeProvider([services]),
            utcnow=self.utcnow,
        ).run()
        local = ScreenFeed(
            DepartureFeed(
                FakeProvider([services]),
                "NEM",
                60,
                monotonic=lambda: 0,
                utcnow=self.utcnow,
            ),
            utcnow=self.utcnow,
        ).get()

        production_screen = screen_by_id(production, "departures")
        local_screen = screen_by_id(local, "departures")
        self.assertEqual(
            local_screen["rail_presentation"],
            production_screen["rail_presentation"],
        )
        self.assertEqual(
            local_screen["effective_duration_seconds"],
            production_screen["effective_duration_seconds"],
        )
        self.assertEqual(
            local_screen["calling_seconds"],
            production_screen["calling_seconds"],
        )

    def test_queue_and_weather_ttls_are_independent_and_contract_is_preserved(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",rail_ttl=60,thorpe_park_ttl=300,weather_ttl=600,thorpe_park_rides=("Hyperia","Stealth","The Swarm","Colossus"))
        rail=FakeProvider([[{"time":"08:01","destination":"Waterloo"}],[{"time":"08:02"}]])
        rides=[{"name":name,"open":True,"wait_minutes":wait,"last_updated":"","land":""} for name,wait in (("Hyperia",25),("Stealth",10),("The Swarm",15),("Colossus",20))]
        queues=FakeProvider([rides]); chessington=FakeProvider([[{"name":"Mandrill Mayhem","open":True,"wait_minutes":30,"last_updated":"","land":""}]])
        weather=FakeProvider([weather_payload()])
        first=Publisher(config,self.store,rail_provider=rail,queue_provider=queues,weather_provider=weather,utcnow=self.utcnow,chessington_provider=chessington).run(); self.now+=timedelta(seconds=61)
        second=Publisher(config,self.store,rail_provider=rail,queue_provider=queues,weather_provider=weather,utcnow=self.utcnow,chessington_provider=chessington).run()
        self.assertEqual(rail.calls,2); self.assertEqual(queues.calls,1); self.assertEqual(chessington.calls,1); self.assertEqual(weather.calls,1)
        self.assertEqual([s["id"] for s in first["screens"]],["steam-train","departures","queue-times","weather-sun","weather-today","weather-weekly"])
        queue_screen=screen_by_id(second, "queue-times")
        self.assertEqual(queue_screen["kind"],"theme_park_queues")
        self.assertEqual([park["feed_id"] for park in queue_screen["parks"]],["thorpe_park","chessington"])
        self.assertEqual([r["name"] for r in queue_screen["parks"][0]["rides"]],["Hyperia","Stealth","The Swarm","Colossus"])
        self.assertEqual(queue_screen["entries_per_page"],3); self.assertEqual(queue_screen["parks"][1]["rides"][0]["name"],"Mandrill Mayhem")
        weekly=next(screen for screen in second["screens"] if screen["kind"]=="weather_weekly")
        self.assertEqual(len(weekly["days"]),7)
        self.assertEqual([day["date"] for day in weekly["days"]],[day["date"] for day in weather_forecast()])
        self.assertEqual(second["weather"]["temperature_c"],17.4)
        self.assertNotIn("forecast",second["weather"])
        self.assertNotIn("today_blocks",second["weather"])
        self.assertNotIn("sunrise_time",second["weather"])
        self.assertTrue(all("weather" not in screen for screen in second["screens"]))
    def test_all_closed_queue_pages_are_omitted_per_park(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_rides=("Hyperia",),weather_source="off")
        rail=FakeProvider([[{"time":"08:01","destination":"Waterloo"}]])
        queues=FakeProvider([[{"name":"Hyperia","open":False,"wait_minutes":0,"last_updated":"","land":""}]])
        chessington=FakeProvider([[{"name":"Mandrill Mayhem","open":False,"wait_minutes":0,"last_updated":"","land":""}]])
        payload=Publisher(config,self.store,rail_provider=rail,queue_provider=queues,utcnow=self.utcnow,chessington_provider=chessington).run()
        self.assertEqual([screen["id"] for screen in payload["screens"]],["steam-train","departures"])
    def test_closed_park_is_skipped_without_hiding_open_park(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_rides=("Hyperia",),weather_source="off")
        rail=FakeProvider([[{"time":"08:01","destination":"Waterloo"}]])
        queues=FakeProvider([[{"name":"Hyperia","open":False,"wait_minutes":0,"last_updated":"","land":""}]])
        chessington=FakeProvider([[{"name":"Mandrill Mayhem","open":True,"wait_minutes":15,"last_updated":"","land":""}]])
        payload=Publisher(config,self.store,rail_provider=rail,queue_provider=queues,utcnow=self.utcnow,chessington_provider=chessington).run()
        self.assertEqual([screen["id"] for screen in payload["screens"]],["steam-train","departures","queue-times"])
        self.assertEqual([park["feed_id"] for park in screen_by_id(payload, "queue-times")["parks"]],["chessington"])
    def test_calendar_has_independent_ttl_and_six_event_contract(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_source="off",calendar_source="todoist",todoist_oauth_secret_arn="arn:test:todoist",calendar_ttl=300,calendar_max_events=6,calendar_duration=10,calendar_page_seconds=5)
        rail=FakeProvider([[{"time":"08:01","destination":"Waterloo"}],[{"time":"08:02"}]])
        events=[{"start":f"2026-09-{13+i:02d}T18:00:00+01:00","date_text":f"{13+i:02d}/09","time_text":"18:00","title":f"Event {i+1}"} for i in range(6)]; calendar=FakeProvider([events])
        first=Publisher(config,self.store,rail_provider=rail,utcnow=self.utcnow,calendar_provider=calendar).run(); self.now+=timedelta(seconds=61)
        second=Publisher(config,self.store,rail_provider=rail,utcnow=self.utcnow,calendar_provider=calendar).run(); screen=screen_by_id(first, "calendar")
        self.assertEqual(calendar.calls,1); self.assertEqual(screen["id"],"calendar"); self.assertGreaterEqual(screen["duration_seconds"],10); self.assertEqual(len(screen["events"]),6); self.assertFalse(screen_by_id(second, "calendar")["stale"])
    def test_cached_calendar_retains_active_event_once_it_becomes_overdue_before_ttl(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_source="off",calendar_source="todoist",todoist_oauth_secret_arn="arn:test:todoist",calendar_ttl=300)
        rail=FakeProvider([[{"time":"08:01"}]])
        calendar=FakeProvider([[
            {"start":"2026-09-13T08:01:00+01:00","all_day":False,"date_text":"13/09","time_text":"08:01","title":"Soon overdue"},
            {"start":"2026-09-13T09:00:00+01:00","all_day":False,"date_text":"13/09","time_text":"09:00","title":"Still upcoming"},
        ]])
        first=Publisher(config,self.store,rail_provider=rail,utcnow=self.utcnow,calendar_provider=calendar).run()
        self.assertEqual([event["title"] for event in screen_by_id(first, "calendar")["events"]],["Soon overdue","Still upcoming"])
        self.now+=timedelta(minutes=2)
        second=Publisher(config,self.store,rail_provider=rail,utcnow=self.utcnow,calendar_provider=calendar).run()
        self.assertEqual(calendar.calls,1)
        self.assertEqual([event["title"] for event in screen_by_id(second, "calendar")["events"]],["Soon overdue","Still upcoming"])
        self.assertFalse(screen_by_id(second, "calendar")["stale"])

    def test_calendar_keeps_cached_data_stale_after_failure_and_retains_overdue_event(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_source="off",calendar_source="todoist",todoist_oauth_secret_arn="arn:test:todoist",calendar_ttl=60)
        rail=FakeProvider([[{"time":"08:01"}],[{"time":"08:02"}]])
        calendar=FakeProvider([[
            {"start":"2026-09-13T08:01:00+01:00","all_day":False,"date_text":"13/09","time_text":"08:01","title":"Expires"},
            {"start":"2026-09-13T09:00:00+01:00","all_day":False,"date_text":"13/09","time_text":"09:00","title":"Keep me"},
        ],RuntimeError("private upstream error")])
        Publisher(config,self.store,rail_provider=rail,utcnow=self.utcnow,calendar_provider=calendar).run(); self.now+=timedelta(seconds=61)
        screen=screen_by_id(Publisher(config,self.store,rail_provider=rail,utcnow=self.utcnow,calendar_provider=calendar).run(), "calendar")
        self.assertTrue(screen["stale"])
        self.assertEqual([event["title"] for event in screen["events"]],["Expires","Keep me"])

    def test_cached_calendar_retains_all_day_task_until_local_day_ends(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_source="off",calendar_source="todoist",todoist_oauth_secret_arn="arn:test:todoist",calendar_ttl=300)
        rail=FakeProvider([[{"time":"08:01"}]])
        calendar=FakeProvider([[
            {"start":"2026-09-13","all_day":True,"date_text":"13/09","time_text":"ALL","title":"All day today"},
        ]])
        screen=screen_by_id(Publisher(config,self.store,rail_provider=rail,utcnow=self.utcnow,calendar_provider=calendar).run(), "calendar")
        self.assertEqual([event["title"] for event in screen["events"]],["All day today"])
    def test_cold_calendar_failure_does_not_break_departures(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_source="off",calendar_source="todoist",todoist_oauth_secret_arn="arn:test:todoist")
        payload=Publisher(config,self.store,rail_provider=FakeProvider([[{"time":"08:01","destination":"Waterloo"}]]),utcnow=self.utcnow,calendar_provider=FakeProvider([RuntimeError("private upstream error")])).run()
        self.assertEqual(screen_by_id(payload, "departures")["source"],"national_rail"); self.assertEqual(screen_by_id(payload, "calendar")["source"],"unavailable")
    def test_empty_calendar_is_successful_not_stale(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_source="off",calendar_source="todoist",todoist_oauth_secret_arn="arn:test:todoist")
        screen=screen_by_id(Publisher(config,self.store,rail_provider=FakeProvider([[{"time":"08:01"}]]),utcnow=self.utcnow,calendar_provider=FakeProvider([[]])).run(), "calendar")
        self.assertEqual(screen["events"],[]); self.assertFalse(screen["stale"]); self.assertEqual(screen["title"],"UPCOMING")

    def test_legacy_weather_cache_is_refreshed_immediately_before_weekly_publish(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off")
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        legacy_data={"source":"open_meteo","temperature_c":17.4,"weather_code":2,"icon":"partly_cloudy_day","is_day":True}
        self.store.state["feeds"]["weather"]={
            "last_attempt_at":"2026-09-13T07:00:00Z",
            "last_success_at":"2026-09-13T07:00:00Z",
            "stale":False,
            "data":legacy_data,
        }
        weather=FakeProvider([weather_payload(18.0, 1, "clear_day")])
        payload=Publisher(
            config,self.store,
            rail_provider=FakeProvider([[{"time":"08:01"}]]),
            weather_provider=weather,utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()

        self.assertEqual(weather.calls,1)
        weekly=next(screen for screen in payload["screens"] if screen["kind"]=="weather_weekly")
        self.assertEqual(weekly["days"],weather_forecast())
        self.assertEqual(payload["weather"]["temperature_c"],18.0)

    def test_legacy_weather_cache_is_retained_stale_if_forced_upgrade_fails(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off")
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        legacy_data={"source":"open_meteo","temperature_c":17.4,"weather_code":2,"icon":"partly_cloudy_day","is_day":True}
        self.store.state["feeds"]["weather"]={
            "last_attempt_at":"2026-09-13T07:00:00Z",
            "last_success_at":"2026-09-13T07:00:00Z",
            "stale":False,
            "data":legacy_data,
        }
        weather=FakeProvider([RuntimeError("weather upstream down")])
        payload=Publisher(
            config,self.store,
            rail_provider=FakeProvider([[{"time":"08:01"}]]),
            weather_provider=weather,utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()

        self.assertEqual(weather.calls,1)
        self.assertTrue(payload["weather"]["stale"])
        self.assertEqual(payload["weather"]["temperature_c"],17.4)
        weekly=payload["screens"][-1]
        self.assertTrue(weekly["stale"])
        self.assertEqual(weekly["days"],[])

    def test_weather_runtime_duration_and_stale_forecast_are_preserved(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off",weather_ttl=60)
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        runtime["feeds"]["weather"]["screen_duration_seconds"]=13
        runtime["feeds"]["weather"]["poll_seconds"]=60
        weather=FakeProvider([
            weather_payload(),
            RuntimeError("weather upstream down"),
        ])
        rail=FakeProvider([[{"time":"08:01"}],[{"time":"08:02"}]])
        store=StaticRuntimeConfigStore(runtime)
        Publisher(config,self.store,rail_provider=rail,weather_provider=weather,utcnow=self.utcnow,runtime_config_store=store).run()
        self.now+=timedelta(seconds=61)
        payload=Publisher(config,self.store,rail_provider=rail,weather_provider=weather,utcnow=self.utcnow,runtime_config_store=store).run()
        weekly=next(screen for screen in payload["screens"] if screen["kind"]=="weather_weekly")
        self.assertEqual(weather.calls,2)
        self.assertEqual(weekly["duration_seconds"],13)
        self.assertTrue(weekly["stale"])
        self.assertEqual(weekly["days"],weather_forecast())

    def test_weather_screen_controls_are_independent_and_keep_relative_order(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off")
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        runtime["feeds"]["weather"]["overview_enabled"]=False
        runtime["feeds"]["weather"]["today_duration_seconds"]=11
        runtime["feeds"]["weather"]["sun_duration_seconds"]=7
        payload=Publisher(
            config,self.store,
            rail_provider=FakeProvider([[{"time":"08:01"}]]),
            weather_provider=FakeProvider([weather_payload()]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        weather_screens=[screen for screen in payload["screens"] if screen["kind"].startswith("weather_")]
        self.assertEqual([screen["kind"] for screen in weather_screens],["weather_sun","weather_today"])
        self.assertEqual([screen["duration_seconds"] for screen in weather_screens],[7,11])

        runtime["feeds"]["weather"]["today_enabled"]=False
        runtime["feeds"]["weather"]["sun_enabled"]=False
        payload=Publisher(
            config,MemoryStore(),
            rail_provider=FakeProvider([[{"time":"08:01"}]]),
            weather_provider=FakeProvider([weather_payload()]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertFalse(any(screen["kind"].startswith("weather_") for screen in payload["screens"]))
        self.assertIn("weather", payload)

    def test_standalone_today_toggle_preserves_weather_forecast_screens(self):
        config = PublisherConfig(
            bucket="test-bucket", national_rail_token="test-token",
            thorpe_park_source="off", weather_source="open_meteo",
        )
        runtime = default_runtime_config({
            "LED_THORPE_PARK_SOURCE": "off", "LED_CALENDAR_SOURCE": "off",
        })
        runtime["feeds"]["today"].update(enabled=True, screen_duration_seconds=23)
        runtime["feeds"]["weather"]["today_duration_seconds"] = 12
        rail = FakeProvider([[{"time": "08:01"}]])
        weather = FakeProvider([weather_payload()])

        def publish():
            return Publisher(
                config, self.store, rail_provider=rail, weather_provider=weather,
                utcnow=self.utcnow, runtime_config_store=StaticRuntimeConfigStore(runtime),
            ).run()

        enabled = publish()
        standalone = screen_by_id(enabled, "today")
        self.assertEqual((standalone["kind"], standalone["duration_seconds"]), ("today", 23))
        self.assertEqual(enabled["weather"]["temperature_c"], 17.4)
        forecast_ids = [screen["id"] for screen in enabled["screens"] if screen["kind"].startswith("weather_")]
        self.assertEqual(forecast_ids, ["weather-sun", "weather-today", "weather-weekly"])
        self.assertEqual(screen_by_id(enabled, "weather-today")["duration_seconds"], 12)

        runtime["feeds"]["today"]["enabled"] = False
        disabled = publish()
        self.assertNotIn("today", [screen["id"] for screen in disabled["screens"]])
        self.assertEqual(
            [screen["id"] for screen in disabled["screens"] if screen["kind"].startswith("weather_")],
            forecast_ids,
        )
        self.assertEqual(screen_by_id(disabled, "weather-today")["duration_seconds"], 12)
        self.assertEqual(weather.calls, 1)  # Today visibility does not reset the shared cache.
        self.assertIn("weather", disabled)

    def test_standalone_today_uses_shared_weather_poll_when_forecast_is_disabled(self):
        config = PublisherConfig(
            bucket="test-bucket", national_rail_token="test-token",
            thorpe_park_source="off", weather_source="open_meteo",
        )
        runtime = default_runtime_config({
            "LED_THORPE_PARK_SOURCE": "off", "LED_CALENDAR_SOURCE": "off",
        })
        runtime["feeds"]["weather"]["enabled"] = False
        runtime["feeds"]["today"]["enabled"] = True
        weather = FakeProvider([weather_payload()])
        payload = Publisher(
            config, self.store, rail_provider=FakeProvider([[{"time": "08:01"}]]),
            weather_provider=weather, utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertEqual(weather.calls, 1)
        self.assertEqual(screen_by_id(payload, "today")["kind"], "today")
        self.assertFalse(any(screen["kind"].startswith("weather_") for screen in payload["screens"]))

    def test_cold_weather_failure_keeps_other_screens_and_emits_unavailable_weekly_screen(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off")
        weather=FakeProvider([RuntimeError("weather unavailable")])
        payload=Publisher(
            config,self.store,
            rail_provider=FakeProvider([[{"time":"08:01","destination":"Waterloo"}]]),
            weather_provider=weather,utcnow=self.utcnow,
        ).run()
        self.assertEqual([screen["kind"] for screen in payload["screens"]],["steam_train_intro","rail_combined","weather_weekly"])
        weekly=payload["screens"][-1]
        self.assertEqual(weekly["source"],"unavailable")
        self.assertTrue(weekly["stale"])
        self.assertEqual(weekly["days"],[])

    def test_disabled_weather_is_not_polled_and_does_not_emit_weekly_screen(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",thorpe_park_source="off")
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_WEATHER_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        weather=FakeProvider([])
        payload=Publisher(
            config,self.store,
            rail_provider=FakeProvider([[{"time":"08:01"}]]),
            weather_provider=weather,utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertEqual(weather.calls,0)
        self.assertNotIn("weather_weekly",[screen["kind"] for screen in payload["screens"]])

    def test_disabled_feed_is_not_polled_and_is_omitted(self):
        runtime=default_runtime_config({"LED_THORPE_PARK_SOURCE":"off","LED_WEATHER_SOURCE":"off","LED_CALENDAR_SOURCE":"off"})
        runtime["feeds"]["departures"]["enabled"]=False
        rail=FakeProvider([])
        payload=Publisher(self.config,self.store,rail_provider=rail,utcnow=self.utcnow,runtime_config_store=StaticRuntimeConfigStore(runtime)).run()
        self.assertEqual(rail.calls,0); self.assertEqual(payload["screens"],[])

    def test_runtime_queue_settings_and_ride_order_reach_combined_screen(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",weather_source="off")
        runtime=default_runtime_config({"LED_WEATHER_SOURCE":"off"}); runtime["config_version"]=9
        runtime["feeds"]["departures"]["screen_duration_seconds"]=12
        runtime["feeds"]["queue_times"]["screen_duration_seconds"]=19
        runtime["feeds"]["queue_times"]["queue_scroll_speed"]=42
        runtime["feeds"]["queue_times"]["queue_scroll_pause_seconds"]=3
        runtime["feeds"]["queue_times"]["splash_enabled"]=True
        runtime["feeds"]["thorpe_park"]["rides"]=["Stealth","Hyperia"]
        runtime["feeds"]["thorpe_park"]["screen_duration_seconds"]=14
        runtime["feeds"]["chessington"]["rides"]=["Vampire"]
        runtime["feeds"]["chessington"]["screen_duration_seconds"]=11
        rides=[{"name":"Hyperia","open":True,"wait_minutes":20},{"name":"Stealth","open":True,"wait_minutes":5}]
        chess=[{"name":"Vampire","open":True,"wait_minutes":30}]
        payload=Publisher(config,self.store,rail_provider=FakeProvider([[{"time":"08:01"}]]),queue_provider=FakeProvider([rides]),chessington_provider=FakeProvider([chess]),utcnow=self.utcnow,runtime_config_store=StaticRuntimeConfigStore(runtime)).run()
        self.assertEqual(payload["config_version"],9)
        self.assertEqual(screen_by_id(payload, "departures")["duration_seconds"],12)
        queue_screen=screen_by_id(payload, "queue-times")
        self.assertEqual(queue_screen["id"],"queue-times")
        self.assertEqual(queue_screen["duration_seconds"],19)
        self.assertEqual(queue_screen["queue_scroll_speed"],42)
        self.assertEqual(queue_screen["queue_scroll_pause_seconds"],3)
        self.assertTrue(queue_screen["splash_enabled"])
        self.assertEqual([ride["name"] for ride in queue_screen["parks"][0]["rides"]],["Stealth","Hyperia"])
        self.assertEqual([ride["name"] for ride in queue_screen["parks"][1]["rides"]],["Vampire"])

    def test_flash_runtime_settings_are_published_without_event_payload(self):
        runtime = default_runtime_config({"LED_WEATHER_SOURCE": "off"})
        runtime["config_version"] = 12
        runtime["feeds"]["flash"]["enabled"] = True
        runtime["feeds"]["flash"]["screen_duration_seconds"] = 10
        payload = Publisher(
            self.config,
            self.store,
            rail_provider=FakeProvider([[{"time": "08:01"}]]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertEqual(payload["flash"], {
            "enabled": True, "screen_duration_seconds": 10,
            "hp_printer_duration_seconds": 10,
        })
        self.assertNotIn("event", payload["flash"])

    def test_adaptive_mqtt_display_settings_reach_board_payload(self):
        runtime = default_runtime_config({"LED_WEATHER_SOURCE": "off"})
        runtime["config_version"] = 17
        runtime["display"].update({
            "mqtt_adaptive_enabled": True,
            "mqtt_idle_poll_seconds": 10,
            "mqtt_live_poll_seconds": 1.5,
        })
        payload = Publisher(
            self.config, self.store,
            rail_provider=FakeProvider([[{"time": "08:01"}]]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertEqual(payload["config_version"], 17)
        self.assertEqual(payload["display"]["mqtt_idle_poll_seconds"], 10)
        self.assertEqual(payload["display"]["mqtt_live_poll_seconds"], 1.5)
        self.assertTrue(payload["display"]["mqtt_adaptive_enabled"])
        self.assertNotIn("MQTT_BROKER", payload["display"])

    def test_energy_budget_settings_reach_board_mqtt_configuration(self):
        runtime = default_runtime_config({"LED_WEATHER_SOURCE": "off"})
        runtime["feeds"]["energy_budgets"].update({
            "daily_electricity_budget_gbp": 6.25,
            "daily_gas_budget_gbp": 2.50,
            "weekly_electricity_budget_gbp": 35.00,
            "weekly_gas_budget_gbp": None,
        })
        payload = Publisher(
            self.config, self.store,
            rail_provider=FakeProvider([[{"time": "08:01"}]]),
            utcnow=self.utcnow,
            runtime_config_store=StaticRuntimeConfigStore(runtime),
        ).run()
        self.assertEqual(payload["mqtt"]["energy_budgets"], runtime["feeds"]["energy_budgets"])

    def test_disappeared_ride_is_flagged_without_breaking_park(self):
        config=PublisherConfig(bucket="test-bucket",national_rail_token="test-token",weather_source="off")
        runtime=default_runtime_config({"LED_WEATHER_SOURCE":"off"})
        runtime["feeds"]["thorpe_park"]["rides"]=["Hyperia","Renamed Ride"]
        runtime["feeds"]["chessington"]["enabled"]=False
        rides=[{"name":"Hyperia","open":True,"wait_minutes":20}]
        payload=Publisher(config,self.store,rail_provider=FakeProvider([[{"time":"08:01"}]]),queue_provider=FakeProvider([rides]),utcnow=self.utcnow,runtime_config_store=StaticRuntimeConfigStore(runtime)).run()
        queue_screen=screen_by_id(payload, "queue-times")
        park=queue_screen["parks"][0]
        self.assertEqual([ride["name"] for ride in park["rides"]],["Hyperia"])
        self.assertEqual(park["missing_configured_rides"],["Renamed Ride"])


if __name__=="__main__": unittest.main()
