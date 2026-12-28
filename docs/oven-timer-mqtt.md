# Oven snapshot (LED #398 / HA #114)

Producer: antonio1000homens/homeassistant#114. Topic `led/timers/oven`, retained,
QoS 1. Every message is a complete authoritative snapshot. The two-field legacy
countdown payloads remain accepted and mean preheat inactive.

```json
{"state":"active","ends_at":1800000000,"preheat":{"active":true,"current":85,"target":180,"observed_at":1799999940}}
```

`state` and `ends_at` describe only the cooking countdown. Active countdowns
use integer UTC Unix seconds, future and no more than seven days ahead. Preheat
is independent: `active` is a boolean and `current`/`target` are finite Celsius
numbers in the supported sensor range (-100 to 1000) while active, or both null
while inactive. New active-preheat snapshots include `observed_at`, the integer
UTC Unix second of the latest verified source observation, not the publish time.
An idle countdown requires `ends_at: null`. Invalid snapshots are rejected
atomically and leave the last accepted snapshot intact. A
structurally valid retained countdown that has already expired is discarded
while valid preheat is restored. Before clock sync the countdown deadline is
cached and shown only after sync; preheat temperatures remain visible with a
stale marker until the clock is ready. Missing observation time stays stale;
after sync, observations older than 24 hours or more than five minutes in the
future are marked stale with a `~` prefix. Stale temperatures remain visible
and are not treated as confirmed off; there is no expiry or periodic refresh
requirement. During temporary unknown, unavailable or invalid source telemetry,
HA preserves the last confirmed active preheat and its original `observed_at`;
it must not publish inactive or refresh the timestamp from cached values. After
restart without a known authoritative baseline, it defers publishing until the
source state is known. A verified off state or verified exit from preheat
publishes an inactive preheat branch. Recovery publishes a complete snapshot
from a fresh source observation and advances `observed_at` only for that
observation. The countdown switches to a monotonic
deadline once synchronized and expires without clearing preheat. No per-second
MQTT traffic or invented countdown during preheat. The LED readout rounds up to
whole minutes (HH:MM above an hour). Reconnect subscribes again to the retained
topic, preserving the last state through disconnects and reboot. Alexa stores
remain independent.

Preheat only shows current/target Celsius. When both preheat and countdown are
active, the temperature pair and countdown share the oven's single six-second
round-robin slot. Timer-only snapshots retain the existing oven icon, label and
clock. A valid inactive preheat snapshot clears temperatures; an idle countdown
alone does not clear active preheat. Both inactive releases the oven slot.

## Presentation
Six-second round robin across individual Alexa timer IDs (including paused)
and the oven. Start with an Alexa timer if available; preserve existing Alexa
completion priority. Routine screen rotation remains paused while timers are
active. Transient reminder/assistant alerts interrupt, but concurrent due
alerts are queued FIFO (max eight, deduplicated, expired entries discarded)
with a six-second gap for timers between queued alerts. Existing football
presentation priority is unchanged. Scheduled reminder snapshots remain
single-source authoritative. The cooking icon is a small indexed oven with
three animated heat waves, an amber Oven label or temperature pair, and the
existing clock on the right.
No full-screen animation buffers or per-frame sprite allocations.

## Verification
Run repository CI and verify physical legacy and extended payloads, preheat
temperature changes, independent countdown expiry/clear, reconnect, boot before
clock sync, multiple Alexa IDs and oven, concurrent reminder alerts, 1/2-bit
visibility, GC and frame cadence. Firmware must be deployed and confirmed on the
LED before the Home Assistant publisher switches to this unified payload.
Physical acceptance is separate from the consumer regression tests below.

## LED #398 deployment evidence

On 2026-12-28, the updated application was uploaded to the MatrixPortal S3 at
`192.168.8.88`. All 38 staged application files passed SHA-256 readback and the
board resumed on CircuitPython 10.3.0-dirty. Startup serial confirmed the oven
topic subscription, screen fetch, and normal rotation loop. A QoS 1 retained
MQTT exercise sent preheat-only, temperature-update, preheat-plus-countdown,
extended timer-only, legacy countdown, and legacy idle snapshots. Serial showed
the oven timer screen starting and clearing. The test restored the retained
snapshot present before the exercise and received PUBACK. The full repository
suite passed 873 tests. For a 60.1-second synthetic preheat-only sample at the
configured B8 preset (8 FPS target) and one-bit colour depth, `FRAME PACE`
measured 7.92 FPS, 30 late frames, a maximum late streak of 24, five gaps over
200 ms, zero gaps over 500 ms and zero HUB75 refresh failures. Heap trace low
water was 966,880 bytes. Serial telemetry was enabled temporarily for the
sample; the original board-local settings were restored immediately afterward.
Direct visual confirmation of the four panels remains pending, so this log
does not claim visual acceptance.

## Standalone kitchen timer (#370)

The cooking topic remains led/timers/oven. The independent generic panel
timer uses led/timers/oven/kitchen (MQTT_OVEN_KITCHEN_TIMER_TOPIC), retained
QoS 1, same strict state/ends_at payload and separate OvenTimerState instance.
Cooking, kitchen and Alexa timers cycle in six-second slots; cancellation or
expiry clears only its own store. Both oven-related timers require synchronized
wall clock before activation and count down locally. Oven and Kitchen Timer
readouts both show whole minutes. Kitchen Timer uses a clock sprite and no
heating animation; all existing alert priorities remain.
The actual physical minute-minder capability and HA binding are unverified
(antonio1000homens/homeassistant#93). No need to enable heating to test the
standalone timer. Do not merge/deploy before producer and physical acceptance.
