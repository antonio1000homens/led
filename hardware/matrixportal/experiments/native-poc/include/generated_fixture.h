#pragma once
static constexpr char kWorkloadFixture[] = R"NATIVE_FIXTURE({"rail": {"kind": "rail_combined", "title": "NEM departures", "services": [{"time": "12:04", "destination": "Waterloo", "platform": "1", "status": "On time", "calling_at": ["Clapham Junction 12:12", "Wimbledon 12:19"]}, {"time": "12:16", "destination": "Shepperton", "platform": "2", "status": "12:18"}, {"time": "12:27", "destination": "Waterloo", "platform": "1", "status": "CANCELLED"}], "weather": {"icon": "partly_cloudy_day", "temperature_c": 17}}, "today": {"kind": "today", "title": "TODAY", "weather": {"icon": "partly_cloudy_day", "temperature_c": 17}}})NATIVE_FIXTURE";
static constexpr char kTimerEventsFixture[] = R"NATIVE_FIXTURE([
  {"schema_version":1,"event":"upsert","source":"homeassistant","device":"living-room-alexa","published_at":"2026-12-30T12:00:00Z","timers":[{"timer_id":"native-poc-timer","state":"running","started_at":"2026-12-30T11:55:00Z","ends_at":"2026-12-30T12:05:00Z","duration_seconds":600,"label":"Brush teeth"}]},
  {"schema_version":1,"event":"clear","source":"homeassistant","device":"living-room-alexa","published_at":"2026-12-30T12:00:05Z"}
]
)NATIVE_FIXTURE";
