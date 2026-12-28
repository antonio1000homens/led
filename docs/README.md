# Documentation

Cross-cutting repository documentation lives here. Hardware-specific documentation
lives beside the hardware it describes.

## Repository

- [Deployment](DEPLOYMENT.md) — AWS, CloudFront, Cloudflare, SSM and production rollout.
- [Control plane](CONTROL_PLANE.md) — admin/control API architecture and security boundaries.
- [GitHub Actions ownership](WORKFLOWS.md) — path-scoped CI/CD responsibilities.

## Hardware documentation

- [MatrixPortal S3](../hardware/matrixportal/README.md)
  - [Performance and refresh architecture](../hardware/matrixportal/docs/matrixportal-performance.md)
  - [Hardware refresh experiment record](../hardware/matrixportal/docs/HARDWARE_REFRESH_EXPERIMENT.md)
  - [MQTT hardware validation](../hardware/matrixportal/docs/MQTT_HARDWARE_VALIDATION.md)
- [Enclosure](../hardware/enclosure/README.md)
  - Direct-mount design docs are under `hardware/enclosure/docs/`.

## HP Instant Ink direct MQTT

Home Assistant may publish one retained QoS 1 status snapshot to
`led/screens/hp-printer` (schema version 1, screen ID `hp-printer`, kind
`hp_printer`) and non-retained QoS 1 notifications to
`led/flash/hp-printer`. The LED validates and renders the supplied values; HA
remains the source of truth. Unknown counts must be JSON `null`, never zero.
Use `published_at` and `status_at` as ISO timestamps, and local
`period_start` / `renewal_date` as Europe/London calendar dates. Retained
status omits `expires_at` and survives broker reconnects and board restarts
until a newer upsert or clear. Home Assistant refreshes the retained snapshot
on metric changes, local date changes, MQTT reconnect, startup and an hourly
heartbeat. Clear the screen slot
with the existing version 1 `event: clear` envelope.

The status screen accepts nonnegative integer page counts, validates the total
against monthly and rollover counts when all are known, and displays unknown
values as `?`. Its valid retained snapshot is cached until a newer upsert or
clear and participates in normal screen rotation (default 20 seconds). The
normal screen shows `RENEW IN 2D`, `RENEW TODAY`, or `RENEW ?` in the top-right.
The LED recalculates this label from cached `renewal_date` and its synchronized
Europe/London date, so a retained screen stays current while Home Assistant or
MQTT is unavailable. Invalid, past or unavailable dates show `RENEW ?`; page
balances continue to use the retained payload. The independent HP status
control has its own enable and visibility windows;
disabling it does not disable print notification overlays. Routine status
refresh does not create a print notification. Retained and daily presentation
payloads include nullable, nonnegative `days_to_cycle`; print notifications
show a positive `delta_pages` count and separate monthly,
rollover, and total balances. Set `stale: true` when counter freshness cannot
be established.
The publisher should wait for these availability-guarded entities to settle
before constructing a coherent snapshot: `input_number.hp_printer_pages_monthly_allowance`,
`sensor.hp_printer_pages_allowance_remaining`,
`sensor.hp_printer_pages_rollover_remaining`,
`sensor.hp_printer_total_free_pages_remaining`,
`sensor.hp_printer_next_renewal_date`,
`input_datetime.hp_printer_this_period_start_date`,
`input_number.hp_printer_free_pages_remaining_notification`, and
`input_datetime.hp_printer_last_successful_counter_read`. Include
`sensor.hp_printer_pages_overprint` only when valid.

Transient notifications use `type: hp_printer`, `event: due`, a unique `id`,
`reason` (`printed`, `daily`, `low_balance`, `exhausted`, `renewed`,
`rollover_adjusted`, `allowance_adjusted`, `correction`, or `overprint`),
`published_at`, `expires_at` (at most five minutes later), and the complete
current `screen` object. `delta_pages` is a positive page count for `printed`
events and is absent for daily status. Never send a notification for startup,
reconnect, unchanged heartbeat, or an unavailable / restored transition. The
HA publisher uses the existing SNMP lifetime counter by explicit owner
acceptance; its unit and equivalence to HP-billable pages remain unverified,
and a positive correction is indistinguishable from printing. The board
deduplicates IDs, rejects expired and older status revisions, and uses the HP
printer overlay duration from the LED portal
(default ten seconds). Ordinary `printed` events share a five-second quiet
window capped at fifteen seconds from the first page; the latest complete
balance is shown and known positive page deltas are summed. Balance-threshold,
exhaustion, renewal, correction, rollover and overprint events bypass that
window. The browser simulator's **Preview HP Instant Ink** and **Preview HP
allowance notification** controls render credential-free status and animation
fixtures without a Home Assistant deployment or live MQTT connection.

HP alerts use the standard flash queue. They wait behind active or queued
flashes and use the configured HP overlay duration when displayed.

Persistent retained status omits `expires_at`; older snapshots with a valid
explicit expiry remain supported during rollout. Reconnect and reboot restore
the snapshot from the broker's retained value. Example retained status:

```json
{"schema_version":1,"event":"upsert","published_at":"2026-11-29T10:48:00Z","source":"homeassistant","screen":{"id":"hp-printer","kind":"hp_printer","title":"HP INSTANT INK","duration_seconds":10,"source":"homeassistant","status_at":"2026-11-29T10:48:00Z","counter_read_at":"2026-11-29T10:45:00Z","period_start":"2026-10-30","renewal_date":"2026-11-30","monthly_allowance":50,"monthly_remaining":50,"rollover_remaining":263,"total_remaining":313,"low_threshold":40,"overprint_pages":0,"days_to_cycle":1,"status":"ok","stale":false}}
```

Example notification envelope (the `screen` field is the complete status
object above):

```json
{"schema_version":1,"type":"hp_printer","event":"due","id":"hp-print-20261129T104800Z","published_at":"2026-11-29T10:48:00Z","expires_at":"2026-11-29T10:53:00Z","source":"homeassistant","reason":"printed","delta_pages":2,"screen":{"id":"hp-printer","kind":"hp_printer","title":"HP INSTANT INK","duration_seconds":10,"source":"homeassistant","status_at":"2026-11-29T10:48:00Z","counter_read_at":"2026-11-29T10:45:00Z","period_start":"2026-10-30","renewal_date":"2026-11-30","monthly_allowance":50,"monthly_remaining":48,"rollover_remaining":263,"total_remaining":311,"low_threshold":40,"overprint_pages":0,"days_to_cycle":1,"status":"ok","stale":false}}
```

## Electricity usage (LED #385)

The retained QoS 1 `led/screens/electricity` topic uses schema version 1,
ID and kind `electricity`. It is a normal rotation screen, not an overlay.
See [electricity MQTT contract](electricity-mqtt.md) for producer and commissioning requirements.

## Persistent MQTT screen lifecycle (LED #396)

`led/screens/+` accepts version 1 upserts and clears. `bin_collection`,
`hp_printer`, and `electricity` may omit `expires_at` (or send null) to keep a
validated snapshot until a valid newer upsert or clear. Explicit future expiry
remains supported. Other kinds require an explicit future expiry. Invalid or
out-of-order messages leave the prior snapshot intact; reconnect replays
retained values. Identical data refreshes update ordering metadata without
restarting the current rotation phase.

Snapshot storage is separate from visibility. Feed enable, schedule windows,
and source validity decide whether a cached item is eligible for rotation.
Empty windows mean unrestricted visibility. Closing a window or disabling a
feed hides its snapshot without clearing it; reopening or re-enabling makes it
eligible without republishing. Recycling requires a synchronized
Europe/London date and a collection date today or later. Past dates are kept
in cache but hidden, and there is no days-before-collection window.

Deploy the LED consumer/admin PR first, then deploy the HA publisher PR that
omits expiry for persistent status snapshots. Temporary notifications still
expire. HP status lifecycle remains independent of flash notification enable
and duration. Configure these controls through the admin migration and
validation paths; do not edit live DynamoDB directly.
