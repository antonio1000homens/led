# Oven countdown (LED #355 / HA #89)

Producer: antonio1000homens/homeassistant#90. Topic `led/timers/oven`, retained,
QoS 1. Active: `{"state":"active","ends_at":1800000000}`; idle:
`{"state":"idle","ends_at":null}`. Deadline is integer UTC Unix seconds,
strictly future, <= seven days ahead. Malformed data cannot clear a valid timer.
Before clock sync cache only the deadline; validate it when the clock is ready.
The countdown uses a monotonic deadline once synchronized. No per-second MQTT
traffic, no invented original cook duration. The LED readout rounds up to
whole minutes (HH:MM above an hour) and does not show a seconds countdown. At
zero or idle release the oven.
Reconnect subscribes again to the retained topic; Alexa stores remain independent.

## Presentation
Six-second round robin across individual Alexa timer IDs (including paused)
and the oven. Start with an Alexa timer if available; preserve existing Alexa
completion priority. Routine screen rotation remains paused while timers are
active. Transient reminder/assistant alerts interrupt, but concurrent due
alerts are queued FIFO (max eight, deduplicated, expired entries discarded)
with a six-second gap for timers between queued alerts. Existing football
presentation priority is unchanged. Scheduled reminder snapshots remain
single-source authoritative. Cooking icon is a small indexed oven with three
animated heat waves, amber Oven label and existing clock on the right.
No full-screen animation buffers or per-frame sprite allocations.

## Verification
Run repository CI and verify physical MQTT start/edit/idle/expiry, reconnect,
boot before clock sync, multiple Alexa IDs and oven, concurrent reminder alerts,
1/2-bit visibility, GC and frame cadence. No physical acceptance claimed.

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
