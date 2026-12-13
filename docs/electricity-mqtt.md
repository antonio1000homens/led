# Electricity MQTT screen (#385)

Three fixed columns on the 256×32 board: NOW in kW, TODAY and WEEK in kWh.
Zero is real; ? / N/A is unavailable, PART means incomplete coverage and OLD
means stale. No solar, cost or export. The simulator preview is sample data.

Topic: led/screens/electricity, retained QoS 1. Example (illustrative only):

```json
{"schema_version":1,"event":"upsert","source":"homeassistant","published_at":"2026-12-13T13:00:00Z","expires_at":"2026-12-13T13:03:00Z","screen":{"id":"electricity","kind":"electricity","title":"ELECTRICITY IMPORT","duration_seconds":10,"source":"homeassistant","power_w":3173,"today_kwh":12.18,"week_kwh":76.52,"power_at":"2026-12-13T12:59:55Z","history_at":"2026-12-13T12:00:00Z","power_w_status":"ok","today_kwh_status":"ok","week_kwh_status":"partial"}}
```

All three fields are required nonnegative finite JSON numbers or null.
Each has a required status: ok, stale, unavailable, plus partial for history
only. Unavailable requires null; any numeric reading requires its source
timestamp. Both timestamp keys are required; null is permitted when no source
observation exists. Use offset-aware ISO 8601. Power represents import
(clamp valid negative net/export power to zero). History uses the latest
included interval end, not the publication/calculation time. The board
independently marks power older than 5 minutes and history older than 3 hours
OLD, and future observations beyond one minute N/A. OLD takes precedence over
PART for delayed partial data.

The envelope may include an optional `extensions` field for future metadata;
the current Home Assistant publisher sends it as null, which the LED ignores.

Publisher must expire snapshots by the earlier of publication + 3 minutes or
next local Europe/London midnight, so yesterday's retained total cannot replay
on a new day even if HA is offline. Publish the latest reading every minute and
on startup/reconnect/history refresh, coalescing coincident triggers. Retained
version-1 clear with published_at removes this slot. Existing ordering applies.

## Home Assistant commissioning

On 2026-12-13, the live Home Assistant instance (`windsor-app2`, Core 2026.12.1)
was checked read-only. It reports `Europe/London`, with power from
`sensor.smart_meter_electricity_power`. The Glowmarkt DCC Sourced electricity
import statistic was verified in Recorder. A live
`recorder.get_statistics` request using hourly `change` returned rows with
`start`, `end`, and numeric `change`; the REST response wraps the service result
under `service_response.statistics`, while HA scripts receive the service
result directly. The query contained gaps and ended before the current hour,
which supports treating incomplete totals as partial rather than zero.

The HA publisher was deployed and enabled on 2026-12-13 from Home Assistant
master commit `b85fc736`, after `ha core check` passed. Its retained MQTT
snapshot was read back and accepted by the LED consumer validator. The live
message had a current power timestamp and `ok` power status; daily and weekly
history were `partial` because the Recorder rows had gaps. Expiry was 180
seconds after publication. Two consecutive live publishes were 60 seconds
apart.

After the user's firmware update, the user confirmed the physical board showed
the electricity screen with its `OLD` history label. A fresh Recorder query at
2026-12-13 17:19 UTC still ended at 13:00 UTC, about 4.3 hours old; the live
power reading was independently fresh. Physical rendering is confirmed, while
live midnight/Monday rollover checks remain open. Keep issue #385 open until
those checks pass. Recorder calculations run locally,
not against Bright: query from local Monday midnight and aggregate today/week
using timezone-aware boundaries and UTC interval continuity through DST.
Missing/null intervals are not zero. Re-query on startup, every 30 minutes and
local midnight; cache period-tagged results, invalidate on day/week rollover,
and fail closed on query failure.

Rollback: disable the HA publisher, publish a retained clear for this topic,
then revert firmware if needed. Other slots are unaffected.
