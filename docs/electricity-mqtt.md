# Energy cost MQTT screen (#392)

The electricity slot cycles between Today and This Week views over a 60-second screen duration (30 seconds per view) on the 256×32
board. Each view shows electricity and gas usage costs side by side. The Today
view also shows current electricity import power. Existing daily and weekly
electricity kWh totals and their source timestamps remain in the MQTT payload
for compatibility and diagnostics.

Values are estimated from the latest single-message MQTT usage counters multiplied by the unit rate in that same message. They include energy consumption only and exclude electricity and gas standing charges. Admin budgets compare against
these same usage-only costs. A future change to include standing charges must
add a verified standing-charge source and update the label, budget semantics
and this contract together.

Below budget is green; above budget is red. Equal to budget, unset budget,
partial, stale, and unavailable readings are amber. PART means a period or source is incomplete, and N/A with `?` means unavailable. Gas uses a 60-minute stale threshold to allow one missed 30-minute meter interval; electricity history and power use a five-minute threshold. A normal 30-minute gas update remains current. Missing data is never zero. The
simulator uses sample values, including examples of status and budget colors.

Topic: `led/screens/electricity`, retained QoS 1. Example (illustrative only):

```json
{"schema_version":1,"event":"upsert","source":"homeassistant","published_at":"2026-12-13T13:00:00Z","expires_at":"2026-12-13T13:03:00Z","screen":{"id":"electricity","kind":"electricity","title":"ENERGY COST ESTIMATE","duration_seconds":60,"source":"homeassistant","power_w":3173,"today_kwh":12.18,"week_kwh":76.52,"power_at":"2026-12-13T12:59:55Z","history_at":"2026-12-13T12:00:00Z","power_w_status":"ok","today_kwh_status":"ok","week_kwh_status":"partial","today_electricity_cost_gbp":3.53,"today_electricity_cost_status":"partial","today_electricity_cost_at":"2026-12-13T12:00:00Z","week_electricity_cost_gbp":24.64,"week_electricity_cost_status":"partial","week_electricity_cost_at":"2026-12-13T12:00:00Z","today_gas_cost_gbp":1.73,"today_gas_cost_status":"stale","today_gas_cost_at":"2026-12-13T09:00:00Z","week_gas_cost_gbp":9.16,"week_gas_cost_status":"partial","week_gas_cost_at":"2026-12-13T09:00:00Z"}}
```

The original power and electricity energy fields remain required, with
nonnegative finite JSON numbers or null, source timestamps, and status. The
four cost values and their status/timestamp triples are optional as a group so
older retained messages remain valid during rollout. When present, each
cost follows the same numeric/null/status/timestamp rules. Costs use GBP.
Statuses are `ok`, `partial`, `stale` or `unavailable`; unavailable requires
null. Source timestamps and age are checked independently of `published_at`. The board displays each fuel’s source time beside its cost and the power source time beside NOW. Home Assistant converts the timestamps to the local offset for this display. Use offset-aware ISO 8601. The time identifies the meter observation, not
calculation or publication time. The board evaluates source age independently
of publication time. Stale data is shown in amber without an OLD suffix. Future
source observations beyond one minute become N/A.

The envelope may include an optional `extensions` field for future metadata;
Home Assistant currently sends it as null. Publisher snapshots expire after
three minutes or at the next local Europe/London midnight, whichever comes
first. Publish every minute and on startup/reconnect/history refresh, while
coalescing coincident triggers. Retained version-1 clear with `published_at`
removes this slot. Existing ordering applies.

The LED admin page stores four optional GBP limits: daily electricity, daily
gas, weekly electricity and weekly gas. Blank means unconfigured; accepted
values are nonnegative GBP with at most two decimal places. Settings persist
in runtime configuration and reach the board through `mqtt.energy_budgets`.
The board compares strictly below/above; equality and unconfigured, partial,
stale or unavailable data use amber.

## Home Assistant commissioning and rollout

The #392 Home Assistant publisher consumes the existing electricity and gas MQTT snapshots. It publishes at most once per minute and after startup or broker reconnect. Daily and weekly costs are usage-only estimates (`kWh × same-message unit rate`); standing charges are excluded. Source timestamps and local day/Monday tags are preserved. It does not query Recorder or write new high-frequency Recorder statistics. Keep #385/#390 open until the migration and live period-boundary checks pass.

Rollout order: deploy the backward-compatible LED consumer and admin config,
verify the control API payload reaches the board, deploy the Home Assistant
publisher update, then inspect retained replay and physical rendering. The
LED continues to accept old #385 payloads during rollout. Roll back by
disabling the publisher and publishing a retained clear, then restore the
prior LED firmware/config if needed.
