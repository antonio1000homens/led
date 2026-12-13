# New Malden live bus departures

TfL Unified API is the sole source. The publisher polls Stop J (`490015206J`) and Stop L (`490015206L`) once per minute when enabled, independently. No Heathrow Central, K or M requests, scheduled arrivals or Transitous fallback. All routes are included unless a per-stop comma-separated allowlist is configured. Verify real TfL payloads for both platforms before production rollout.

The existing `sl7_bus` configuration key and `sl7-combined` screen ID are retained for compatibility. The new payload has `bus_layout: new_malden_j_l` and independent `j` and `l` directions. The 256×32 split board shows J left and L right. The first live bus is pinned and subsequent rows cycle independently; no calling-at or destination scrolling. Predictions expire locally as time passes. Stale last-good TfL data is bounded by the configured freshness interval; empty responses clear cached rows. No MQTT or Home Assistant required.

The admin card is New Malden bus departures. Existing enable, schedule, duration, intro, frequency and freshness settings migrate; the former New Malden switch maps to J. L defaults enabled as a newly monitored platform, independently of the old Heathrow Central switch. Provider, separate layout and scrolling settings are retired.

Deploy firmware supporting the new layout first, then backend and admin. New firmware still supports legacy payloads; old firmware cannot display the new J/L rows (it will show unavailable legacy headings). Roll back backend and runtime configuration together if needed; retain a configuration backup before migration. Validate on the physical board and run the repository test suite.

New installations retain six upcoming predictions per stop by default, cycling two upcoming rows below the pinned next bus. Existing saved upcoming counts are preserved; raise the count above three to see additional cycling. HTTP 429 Retry-After is honoured independently per stop.

For a live pre-deployment smoke test from the checkout (requires network access):

```sh
PYTHONPATH=backend python -c 'from tfl_bus import TflBusProvider; p=TflBusProvider(); [print(key, data["stop_id"], [(row["route"],row["destination"],row["estimated"]) for row in data["departures"][:6]]) for key,data in p.fetch().items()]'
```

The next arrival in each column is labelled **1st** and rendered blue (RGB `00AAFF`). The lower two rows retain their true arrival order (2nd, 3rd, then 3rd, 4th, etc.) while the first stays pinned. Ranks are recomputed after expired predictions are removed. Destinations use static eight-character abbreviations to fit alongside the ordinal, route and countdown. Configure at least four upcoming buses per stop (six recommended) to see cycling beyond the initial three rows.

Upcoming rows now use the train departures' shared 0.8-second upward slide, configured hold, 0.4-second reset gap and 0.8-second reset entry. Only the lower 16 pixels move; the first blue row and stop headings remain fixed. The publisher extends the screen duration to fit the longest stop's full cycle. The MatrixPortal caches three moving row slots per stop and updates their positions at the existing animation cadence rather than rebuilding every frame.
