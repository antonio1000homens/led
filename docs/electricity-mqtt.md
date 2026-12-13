# Energy cost MQTT screen (#385, #390)

The electricity slot cycles between Today and This Week views on the 256×32
board. Each view shows electricity and gas usage costs side by side. The Today
view also shows current electricity import power. Existing daily and weekly
electricity kWh totals and their source timestamps remain in the MQTT payload
for compatibility and diagnostics.

Values are Bright/Glowmarkt Recorder costs for energy consumption only; they
exclude electricity and gas standing charges. Admin budgets compare against
these same usage-only costs. A future change to include standing charges must
add a verified standing-charge source and update the label, budget semantics
and this contract together.

Below budget is green; above budget is red. Equal to budget, unset budget,
partial, stale, and unavailable readings are amber. PART means incomplete
Recorder coverage, OLD means the latest source interval is over three hours
old, and N/A with `?` means unavailable. Missing data is never zero. The
simulator uses sample values, including examples of status and budget colors.

Topic: `led/screens/electricity`, retained QoS 1. Example (illustrative only):

```json
{"schema_version":1,"event":"upsert","source":"homeassistant","published_at":"2026-12-13T13:00:00Z","expires_at":"2026-12-13T13:03:00Z","screen":{"id":"electricity","kind":"electricity","title":"ENERGY COSTS","duration_seconds":10,"source":"homeassistant","power_w":3173,"today_kwh":12.18,"week_kwh":76.52,"power_at":"2026-12-13T12:59:55Z","history_at":"2026-12-13T12:00:00Z","power_w_status":"ok","today_kwh_status":"ok","week_kwh_status":"partial","today_electricity_cost_gbp":3.53,"today_electricity_cost_status":"partial","today_electricity_cost_at":"2026-12-13T12:00:00Z","week_electricity_cost_gbp":24.64,"week_electricity_cost_status":"partial","week_electricity_cost_at":"2026-12-13T12:00:00Z","today_gas_cost_gbp":1.73,"today_gas_cost_status":"stale","today_gas_cost_at":"2026-12-13T09:00:00Z","week_gas_cost_gbp":9.16,"week_gas_cost_status":"partial","week_gas_cost_at":"2026-12-13T09:00:00Z"}}
```

The original #385 power and electricity energy fields remain required, with
nonnegative finite JSON numbers or null, source timestamps, and status. The
four cost values and their status/timestamp triples are optional as a group so
older retained #385 messages remain valid during rollout. When present, each
cost follows the same numeric/null/status/timestamp rules. Costs use GBP.
Statuses are `ok`, `partial`, `stale` or `unavailable`; unavailable requires
null. Source timestamps and age are checked independently of `published_at`.
Use offset-aware ISO 8601. History timestamps identify the latest included
interval end, not calculation or publication time. The board marks power
older than 5 minutes and history/costs older than 3 hours OLD; future source
observations beyond one minute become N/A. OLD takes precedence over PART.

The envelope may include an optional `extensions` field for future metadata;
Home Assistant currently sends it as null. Publisher snapshots expire after
three minutes or at the next local Europe/London midnight, whichever comes
first. Publish every minute and on startup/reconnect/history refresh, while
coalescing coincident triggers. Retained version-1 clear with `published_at`
removes this slot. Existing ordering applies.

## Verified Home Assistant sources

On 2026-12-13, Recorder statistic IDs were listed from the live Home Assistant
instance. Electricity and gas cost IDs are:

- `glowmarkt:dcc_sourced_725ab3ff_0b4d_426f_b6d3_c26bddcbc99d_electricity_cost`
- `glowmarkt:dcc_sourced_725ab3ff_0b4d_426f_b6d3_c26bddcbc99d_gas_cost`

Both are sum statistics in GBP with hourly `change` rows. Complete day samples
matched the corresponding imported energy times the configured unit rate:
25.135 kWh × £0.2898 = £7.284123 electricity on 10 December, and 21.758285
kWh × £0.0975 = £2.121433 gas on 10 December. These are usage costs and do not
include the configured daily standing charges. Recorder rows ended at
different times for electricity and gas on 13 December, so the publisher
keeps separate source timestamps and marks incomplete or old data.

The LED admin page stores four optional GBP limits: daily electricity, daily
gas, weekly electricity and weekly gas. Blank means unconfigured; accepted
values are nonnegative GBP with at most two decimal places. Settings persist
in runtime configuration and reach the board through `mqtt.energy_budgets`.
The board compares strictly below/above; equality and unconfigured, partial,
stale or unavailable data use amber.

## Home Assistant commissioning and rollout

The #385 Home Assistant publisher runs power publication every minute and
Recorder refresh at startup, every 30 minutes and local midnight. It queries
from local Monday midnight and aggregates daily/week values using timezone-
aware boundaries and UTC interval continuity through DST. Missing intervals
are not zero. Each refresh re-queries the current week so late/corrected Bright
rows replace cached results. Cache entries are tagged with local day and week;
rollover invalidates the old period, and a failed query fails closed. Keep
issue #385 open until live local midnight and Monday reset checks pass.

Rollout order: deploy the backward-compatible LED consumer and admin config,
verify the control API payload reaches the board, deploy the Home Assistant
publisher update, then inspect retained replay and physical rendering. The
LED continues to accept old #385 payloads during rollout. Roll back by
disabling the publisher and publishing a retained clear, then restore the
prior LED firmware/config if needed.
