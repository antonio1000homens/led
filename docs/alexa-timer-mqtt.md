# Alexa timer MQTT contract

The pinned timer scene uses dedicated retained topics and does not join the
normal screen rotation. Home Assistant publishes one complete snapshot per
Alexa device:

- Living room: `led/timer/living-room-alexa` (`living-room-alexa` device)
- Hall: `led/timer/hall-alexa` (`hall-alexa` device)
- QoS: 1
- Retain: true
- Schema version: 1

Each `upsert` publication is a complete snapshot for that Alexa device. Use a
stable native Alexa timer ID. The board chooses the earliest running timer
across both devices; when none are running, it displays the paused timer with
the least remaining time. When one finishes, it holds `00:00` for five seconds
and then selects the next timer. A `clear` publication removes only that device's
snapshot. The separate Office Alexa is not supported.

Running timers require an offset-bearing `ends_at`. Supply
`duration_seconds` only when Alexa exposes the original duration. Paused timers
require `remaining_seconds`; a stale `ends_at` must not be included. A label is
optional and is limited to 40 characters. The board rejects expired running
timers, malformed fields, snapshots for a different device, and snapshots
whose `published_at` is not newer than the last accepted snapshot.

When a label is present, the LED uses its normalized value to choose a stable
animation theme. Labels exactly matching `caterpillar`, `race`, `rocket`, or
`stars` select that theme directly. Other labels consistently hash to a theme;
unnamed timers always use the racing-car theme, matching the original timer
display behavior regardless of their native Alexa ID. Add an exact lower-case
alias to `TIMER_LABEL_THEME_MAP` in `timer_visuals.py` when a specific named
timer should always use a chosen animation. The simulator follows the same
selection behavior.

Example running snapshot:

```json
{
  "schema_version": 1,
  "event": "upsert",
  "source": "homeassistant",
  "device": "living-room-alexa",
  "published_at": "2026-10-31T16:00:01+00:00",
  "timers": [
    {
      "timer_id": "stable-alexa-timer-id",
      "state": "running",
      "ends_at": "2026-10-31T16:05:00+00:00",
      "duration_seconds": 300,
      "label": "Pasta"
    }
  ]
}
```

Example pause and clear snapshots:

```json
{
  "schema_version": 1,
  "event": "upsert",
  "source": "homeassistant",
  "device": "living-room-alexa",
  "published_at": "2026-10-31T16:01:00+00:00",
  "timers": [
    {
      "timer_id": "stable-alexa-timer-id",
      "state": "paused",
      "remaining_seconds": 240,
      "duration_seconds": 300,
      "label": "Pasta"
    }
  ]
}
```

```json
{
  "schema_version": 1,
  "event": "clear",
  "source": "homeassistant",
  "device": "living-room-alexa",
  "published_at": "2026-10-31T16:05:01+00:00"
}
```

The board derives wall time from the screen API's HTTP `Date` header, then
anchors `ends_at` to its monotonic clock when a timer snapshot arrives. The
merged clock-anchor fix captures the monotonic time at response-header receipt,
before parsing the screen body, so download and parse time do not make the timer
clock lag. The board animates the car at the configured
refresh cadence. If original duration is absent, it uses the first observed
remaining time as the race baseline. A retained snapshot restores the timer
after reconnect; no per-second MQTT messages are needed. Refresh a still-active
retained snapshot at least every ten minutes; the board marks the timer `STALE`
after ten minutes without an accepted snapshot. Reminder flashes may cover the
timer briefly, after which the current timer state is rendered again.

## Deployment and live acceptance

The LED consumer is deployed and was verified on the physical MatrixPortal
with a retained synthetic 60-second timer: the user confirmed the countdown
and racing car appeared and updated; expiry cleared the retained message and
returned the board to normal rotation. This validates the consumer and display
path, but not Alexa-to-Home-Assistant delivery.

The Home Assistant publisher is enabled after the LED deployment gate. Its
package is deployed with the native-mapping payload-guard fix. On 2026-11-01,
a live Alexa timer created at 08:23:53.652 UTC produced a retained `upsert` at
08:24:09.332 UTC. The user confirmed that the physical MatrixPortal showed the
countdown and racing car, and that both updated. This verifies an Alexa
start-to-board path; the first physical frame was not timestamped independently.

Earlier lifecycle trials verified a same-ID pause snapshot with 75 seconds
remaining and a later pause snapshot with 175 seconds remaining. A separate
trial published `clear` while over two minutes remained, so it did not verify a
same-ID resume. Duration edit, concurrent timer handoff, and recovery behavior
remain unverified.

On 2026-11-01, the merged LED #324 firmware was deployed and all 35 staged files
passed SHA-256 readback. A fresh 90-second Alexa timer was published at
11:07:21.115 UTC with `started_at` 11:07:20.619 and `ends_at` 11:08:50.328; the
end matched `started_at + duration_seconds` within 0.3 seconds. The physical
board entered the timer scene at 11:07:23, remained in it for 96.1 seconds, and
returned to the normal `TODAY` screen at 11:09:00. HA published `clear` at
11:09:00.147. No render exception appeared in the serial capture. The user
observed Alexa's alarm while the board still appeared to count down its final
seconds; the exact displayed value at the alarm is not yet known. Since the
scene ended about 9.7 seconds after `ends_at`, the timer's final-second timing
still needs physical confirmation. LED #324 fixed the render crash, but this
run does not by itself prove exact-zero alignment or the visible completion
hold.

After HA PR #63 and LED PR #326 were merged, a live 60-second Living room
Alexa timer named `Stars` produced an `upsert` at 12:11:53.162 UTC with
`label: "Stars"`; the user confirmed that the physical display showed an
updating countdown animation. The deployed label map selects the `stars`
theme for this exact normalized label. HA later published a retained `clear`
and the timer topics read `clear`, but the exact-zero frame and return to
rotation were not observed. The MQTT capture contained a `clear` at 12:12:08,
before the then-current `ends_at`, followed by a fresh `Stars` timer at
12:12:42; the cause of that early clear and second start is unknown. A later
`clear` followed the refreshed timer's `ends_at` by about 20.5 seconds. See
the HA repository's `docs/alexa-timer-led-mqtt.md` for the corresponding
producer timestamps. Pause/resume, duration edit, timer replacement, and a
live Hall Alexa timer remain unverified against current device selection.

## Named timer themes and loading handoff

This branch adds a **backwards-compatible** optional per-timer v1 extension.
Do not change the retained MQTT topics or top-level event fields.

- `theme_status: pending`: show **Timer Started:** with stepped, eight-colour
  cycling on the left and the actual countdown on the right; omit `theme`.
- `theme_status: ready`: require a `theme` from the shared enum
  `bedtime|leaving|timeout|generic|school|hygiene|meal|study|screen_time|cooking|tidying|exercise|playtime|laundry|travel`.
  `theme` without status is also allowed for publisher compatibility. Without theme metadata, named timers
  keep label-based theme selection and unnamed timers use the racing-car
  default.
- New explicit semantic destinations are **bed** (bedtime), **door** (leaving)
  and **tablet/iPad** (timeout), fixed immediately left of the right-edge clock.
  Generic resolves to one of the pre-existing caterpillar/car/rocket/stars
  visual variations. The incoming `theme` is a category, not a text caption.
- The character starts at **current progress** when pending becomes ready;
  neither the timer deadline nor progress is reset by that change.
- A locally timed five-second pending ceiling falls back to generic even when
  the Home Assistant AI task is unavailable. Completion always shows the
  `00:00` finish hold. The scenery animates **only after completion**, not
  during the running countdown.
- All theme actors use reusable indexed 2× sprites and a bounded caption for
  the original timer label. The current panel uses `MATRIX_BIT_DEPTH = 2`,
  with 2 bits per RGB channel and 64 available colour combinations. Loading
  colour changes use eight discrete palette steps; they do not allocate a
  full-screen bitmap per frame. The browser simulator embeds the firmware's
  indexed sprite rows, symbol maps and 2-bit palettes and is parity-tested.
- The shared wire enum contains fifteen values. `generic` chooses the existing
  stable caterpillar/race/rocket/stars variant; `bedtime`, `leaving`,
  `timeout`, `school`, `hygiene`, `meal`, `study`, `screen_time`, `cooking`, `tidying`, `exercise`, `playtime`, `laundry` and `travel`
  select fixed indexed artwork. The five additional themes use full-channel 1-bit RGB colours in both bit-depth modes (broom/toy box, football/goal, blocks, shirt/washing machine and car/train). Deploy this consumer before enabling expanded themes in Home Assistant. Older publishers that omit both theme fields
  continue using their label/ID-based legacy selection.
- `tests/fixtures/alexa_timer_themes_pending.json` and
  `tests/fixtures/alexa_timer_themes_ready.json` are the shared two-timer v1
  producer/consumer fixtures used with Home Assistant #67.

### Concurrent timer display (#409)

Active timer views are projected by `(device, timer_id)` with independent
monotonic countdowns; expiry and completion state advances once per device
store. One timer keeps the full-width scene and two use separate 128×32 panes.
With three or more, the display alternates a six-second compact overview page
and a six-second full-width animation for the first timer on that page. It
advances through every page before repeating, so all timers remain represented
and each page gets a full-width animation. The cycle starts on the first visible
timer frame and advances only while the timer presentation is visible. A new or
removed `(device, timer_id)` resets it to overview page zero; countdown, theme,
caption, and other updates with unchanged identities keep the current phase.
Reminder and football event overlays pause the cycle, which resumes at the same
phase after the overlay ends. Duplicate labels add a room name. A simultaneous
expiry uses the existing full-width five-second finish hold once per timer,
then returns to the active layout. Oven and kitchen rotation and reminder,
assistant, and football display priorities stay in effect. Pane scenes reuse a
single indexed bitmap for their layout shape; progress, page changes, and
pending-to-ready theme updates redraw the existing scene.

For focused physical acceptance, publish three and eight timers, then check
that overview pages alternate with the expected full-width timer, the last
short page clears unused rows, and paused timers do not prevent page changes.
Also check a simultaneous completion, then confirm the board returns to the
active timer layout. The simulator's **Preview concurrent timers** control
shows the matching eight-timer cycle at native 256×32 resolution. The focused
layout is a software preview; the physical check remains separate from tests.

Example pending then ready records in successive **complete** upserts:

```json
{"timer_id":"abc123","state":"running","ends_at":"2026-11-02T20:05:00+00:00",
 "duration_seconds":300,"label":"Brush teeth","theme_status":"pending"}
```

```json
{"timer_id":"abc123","state":"running","ends_at":"2026-11-02T20:05:00+00:00",
 "duration_seconds":300,"label":"Brush teeth","theme_status":"ready",
 "theme":"bedtime"}
```

Deploy this LED firmware **before** enabling
[Home Assistant PR #68](https://github.com/antonio1000homens/homeassistant/pull/68)
and issue [homeassistant#67](https://github.com/antonio1000homens/homeassistant/issues/67).
The Home Assistant switch is disabled by default and should publish the old
contract until explicitly enabled after board deployment.

## Latest firmware deployment (2 November 2026)

LED `master` at `c79db3bb` (including PR #334) was uploaded to the MatrixPortal
S3, UID `86EEF87F7005`. The uploader verified SHA-256 readback for all 36
application files and uploaded `code.py` last. After reload, the same board
identity responded; serial showed successful screen fetches (`FETCH OK
screens=18`) and normal rotation. The user confirmed the physical board looked
normal after reload. This verifies firmware startup and ordinary rotation, not
an Alexa timer scene or the semantic-theme handoff.

This deployment preceded the unnamed race-car default fix in this change. A
fresh timer run after the fix is merged and deployed is still needed to verify
the physical racing-car theme.

