# Performance phase 2/4: retained scene and indexed asset work

This candidate is based on the issue's audit commit `7341d17`, which is still
the repository's current `master` baseline. Phase 1 (#403) is not merged, so
transient allocation changes remain separate from this candidate.

## Implemented candidate

- Electricity icons use two cached 20x20 indexed bitmaps at their original
  positions and colours instead of one sparse 256x20 bitmap.
- Common weather icons and the Christmas sleigh use shared immutable bitmap
  and palette assets. Timer sprite art is shared through a 32-entry cache.
- Opaque black masks share assets through a 16-entry geometry cache. Both
  caches stop admitting new variants when full.
- Matrix scene owners for weather, Todoist, rail, novelty, football, timers,
  Christmas, Scouts, and bus/train intros are released at scheduler maintenance
  boundaries when their screens are no longer schedule eligible. Visible roots,
  timer/football pins, and paired transitions are preserved. Intro preparation
  now occurs after schedule eligibility is known.
- Football live name geometry has a separate key from its clock, score, and
  goal colour updates, so those updates keep the existing name pixels.
- Scene lifecycle diagnostics report retained scene owners, builds, eviction
  totals, and the reason at eviction or at most once per minute. At the
  maintenance boundary, the existing collection reports eligible screen
  count, evicted scene names, free heap before and after collection, reclaimed
  bytes, and collection duration. The candidate also reports unique retained
  Group, Label, TileGrid, Bitmap, and Palette counts, plus row-aligned Bitmap
  payload bytes across scene roots and bounded shared-asset caches. This is
  object-count and bitmap-payload evidence; CircuitPython's before/after GC
  heap values remain the total retained-memory measure.

The retained owner inventory is explicit in `MatrixDisplay.evict_inactive_scenes`:

| Owner | Eviction condition |
| --- | --- |
| Todoist/calendar scene and row, clock, weather references | No scheduled Todoist or Cubs calendar screen |
| Rail scenes and presentation fields | No scheduled rail screen; existing discard guard protects a visible root |
| Weather scene dictionary | Per weather kind is no longer schedule eligible |
| Football slots and ball poses | No scheduled or pinned live football screen; both slots stay together while active |
| Football event scene | No scheduled or pinned football event |
| Timer scene, countdown bitmap, markers, actors, and oven preheat label/state | No scheduled or pinned Alexa timer |
| Steam train/bus intro groups | Neither the intro nor its paired departures screen is eligible |
| New Malden bus root and reusable row groups | No scheduled `bus_departures_combined` screen with `bus_layout="new_malden_j_l"`; preserve while it is the current visible root |
| Hardware diagnostic group, palette, and counter label | Preserve while it is the visible root; release at the first normal maintenance boundary after it is replaced |
| Christmas tracker and intro | Neither paired kind is eligible |
| Scouts intro and events | Neither paired kind is eligible |
| Sun, bin, novelty, flash, and HP printer groups | Their screen kind is no longer active at maintenance; the two HP printer kinds share one owner |
| Brightness overlay parent | Moves with the newly presented root; it does not retain the prior root |

### Fixed divider and group audit

The source has one fixed divider bitmap: the Scouts events scene creates a
1x32, two-value bitmap and a palette when its content key changes. With
32-bit row alignment, its bitmap payload is 128 bytes (four bytes for each of
32 rows); it separates the Beavers and Cubs columns at x=127. The single root
contains both columns' labels and preserves the existing composition. There
is no second divider bitmap or duplicate wrapper group to remove from this
scene without changing its layout. The palette, TileGrid, labels, and group
object overhead are not included in the 128-byte payload. Their total live
cost still needs to be measured on the board with the same screen mix as the
control.

Single-root static scenes and the currently displayed root remain owned until a
later presentation replaces them. Display snapshots and external payloads are
not expired by this renderer lifecycle.

On the board's CircuitPython 10.3 runtime, the electricity bitmap payload can
be calculated from `displayio.Bitmap`'s 32-bit row stride. The previous 256x20
bitmap had three possible values and therefore uses 2 bits per pixel: 16
32-bit words per row, or 1,280 bytes. Each cropped 20x20 bitmap has two
possible values and uses 1 bit per pixel: one 32-bit word per row, or 80
bytes each. The two new bitmap buffers total 160 bytes, reducing bitmap
payload by 1,120 bytes (87.5%). The new design adds one bitmap, palette, and
TileGrid object compared with the previous single shared icon bitmap. Their
CircuitPython object overhead is not included in this arithmetic; compare
post-GC board heap under an identical workload before claiming a net
retained-heap reduction.

The HP printer dashboard was added to the retained-owner inventory after a
final field audit found its group, content, bitmap, palette, labels, and key
were not yet released by the first candidate. Both `hp_printer` and
`hp_printer_flash` pin the shared owner while eligible; when neither is
eligible, the owner fields are cleared together. A deterministic test covers
active pinning and inactive release. The diagnostic colour group is an
explicitly invoked hardware diagnostic scene rather than a scheduled screen;
it is counted during the session and protected while it is the visible root.

The hardware diagnostic scene is likewise counted. Diagnostic mode does not
run normal maintenance eviction, so the scene remains reusable for the full
diagnostic session. After returning to normal mode, the maintenance root is
presented first; the following safe eviction boundary then releases the
diagnostic group, palette, and counter label. A test covers visible pinning
and release after replacement.

The New Malden bus departure cache is a tuple rather than a `_group` field, so
the initial owner scan missed it. The scan now counts its root, and maintenance
clears the tuple when no matching layout is schedule eligible while preserving
it if it is the visible root. Tests cover eligible pinning, owner accounting,
inactive release, and visible-root protection.

## Physical board observation

A read-only 30-second serial capture was made on 2026-12-28. Remote SHA-256
readback matched the current master files:

| File | SHA-256 |
| --- | --- |
| `code.py` | `6128d3f244df2d9bb287ee9c77cc82a5fdf1c45cc7e76b97aa52dae23f9408bc` |
| `display.py` | `7aa9914adeb274b4a656fadcacba65df891212707b2c95d9deb8ba2b4ed75854` |
| `matrix_config.py` | `03fcbaa97c5a17004a7977a70fe8a0c9a9068ac8cd363e8f1bb14d10bd67a03d` |

The initial board-local configuration reported `MATRIX_BIT_DEPTH=1`, `B8`, and
the `baseline` animation profile. That read-only capture was not a matched
2-bit baseline. After owner approval on 2026-12-28, only the board-local
`MATRIX_BIT_DEPTH` assignment was changed from 1 to 2. The Web Workflow file
readback matched the edited bytes, and the board soft rebooted into `code.py`.
Startup reported `B8`, immediate manual refresh, the baseline animation
profile, successful Wi-Fi, MQTT subscriptions, and an HTTP screen fetch. No
firmware files were uploaded for the control run.

### 2-bit current-master control capture

On 2026-12-28 at 21:39–21:44 UTC, a five-minute serial capture was made before
deploying this candidate. The board was still running the current-master
firmware whose readback hashes are listed above, with board-local bit depth 2,
B8 presentation, baseline animation profile, four-panel 256x32 chain, and
immediate manual refresh. The workload had 16 HTTP screens and two MQTT
screens; it included the Today, train intro, rail departures, calendar,
football, and maintenance screens, plus four HTTP fetch completions and
repeated MQTT polls. The capture is summarized here by SHA-256
`c19cd91537c005b111943ec25568bc396a2c0ab1eda0d46702aa932efc3839bc`.

- Screen renders reported `refresh=True` and brightness 100. No `ERROR`,
  `FAIL`, or traceback appeared in the capture.
- The sampled heap low-water reached 171,472 bytes. Heap trace samples varied
  from about 408 KB to 1.43 MB free, so those samples are not a retained-heap
  measurement after a controlled collection.
- Twelve reported rail frame gaps exceeded 200 ms, ranging from 202 to 803 ms.
- The MQTT intervals were 5 seconds; observed poll maxima were 74–123 ms, with
  zero connection failures in the reported poll summaries.
- HTTP fetches completed in 0.77–0.96 seconds. The serial capture did not
  provide a matched per-screen post-GC retained-heap table, image recording, or
  timing for every cold first-present path.

This is a physical current-master control observation at 2-bit, not evidence
that the candidate improves performance. A matched corrected-candidate capture
and visual review remain necessary.

### Candidate observation (not a matched A/B)

After candidate `1a4ea33` was uploaded, all 38 staged application files passed
the uploader's SHA-256 readback. Direct remote reads of `code.py`, `display.py`,
`screen_client.py`, and `matrix_config.py` matched the staged candidate; the
board-local setting remained 2. At the REPL, `matrix_config.MATRIX_BIT_DEPTH`
returned `2`. The board restarted into the candidate and remained on
CircuitPython `10.3.0-dirty`, UID `86EEF87F7005`.

This first candidate upload did not exercise the lifecycle work: `code.py`
accesses the display through `QueueAwareDisplay`, and that adapter did not
forward `evict_inactive_scenes` or `prepare_intro` to its underlying
MatrixDisplay. The physical log contained no `SCENE LIFECYCLE` record. Adapter
forwarding and a direct unit test were added after this capture. The
measurements below are a pre-fix diagnostic, not evidence for the corrected
candidate, and must be superseded by another capture.

The next capture, after adding adapter forwarding, exposed a second problem:
`evict_inactive_scenes` raised `TypeError` 307 times from the maintenance loop
and five times after fetches, and still emitted no lifecycle record. The
maintenance call was running every loop iteration. It was then guarded by the
maintenance-slot identity, and a further capture showed seven maintenance and
six post-fetch `TypeError: function takes 1 positional arguments but 2 were
given` failures. The cause was `next(iterator, None)`, which CircuitPython
doesn't accept. The code now uses an explicit loop and has a visible-root
regression test. Neither pre-fix capture evaluates working lifecycle eviction.

A five-minute candidate serial capture on the same board was summarized with
SHA-256 `a4a18b16b942d1883650306074ba3539b66d978938682aedc69c12582ea9024f`.
It covered electricity, dad joke, HP, Today, train intro, rail, and calendar
screens. Its screen set and timing differed from the control, so the following
figures are observations, not a matched comparison:

- All captured `SCREEN OK` records reported `refresh=True`; no `ERROR`,
  `FAIL`, or traceback appeared. MQTT summaries had zero connection failures;
  HTTP fetches completed in 0.729–1.099 seconds.
- The sampled heap low-water reached 196,032 bytes. Free heap samples ranged
  from 427,664 bytes to 1,120,192 bytes. These values are not post-GC retained
  heap measurements.
- Sixteen rail frame gaps exceeded 200 ms, with a maximum of 1,207 ms. Two
  critical-heap GCs ran during rail motion, each taking about 111 ms.
- The cold rail build took 0.853 seconds, allocated 231,632 bytes net, and
  reached its first refresh at 888 ms. The control capture observed 0.477
  seconds, 159,040 bytes net, and 512 ms to first refresh. Because the inputs
  were not identical, this difference needs a controlled repeat before it can
  be treated as a regression or improvement.

No measured-improvement claim is made. A matched cold and warm A/B with an
identical captured screen payload, retained-heap measurement after collection,
frame-gap comparison, and visual record are still required. The initial
candidate observation makes cold-build latency and rail motion heap pressure
priority checks for that repeat.

### Corrected candidate observation (not a matched A/B)

Candidate `e9fc094` was subsequently uploaded with all 38 files verified by
readback. Its five-minute capture has SHA-256
`03de93a12d99b98f719368286899343bde513fa1fe3ba8e992ae04e4387d4690`. The
candidate emitted four `SCENE LIFECYCLE` summaries, prepared the steam train,
Scouts, and bus intros, and had no lifecycle or intro-deferred errors. Eleven
screen presentations reported `refresh=True`, with no traceback or screen
error. The mixed set included rail, Today, calendar, football, Scouts, Cubs,
weather, and maintenance. This differs from the control's payload and active
screen set, so these are candidate observations only:

- Sampled free heap ranged from 566,768 bytes to 1,453,296 bytes; reported
  low-water reached 125,520 bytes. These aren't post-GC retained-heap figures.
- The rail build took 1.672 seconds and reported a 35,504-byte heap drop. First
  refresh took 27 ms. The capture recorded four rail frame gaps over 200 ms,
  with a 2,704 ms maximum, and no rail-motion GC.
- Six HTTP fetches completed in 1.647–2.115 seconds. One initial MQTT connect
  failure was reported; the following four poll summaries reported zero.

The 2.704-second rail gap and the fetch/connect observations need a controlled
repeat and review. They cannot be attributed to the candidate because the
input payload and active screen mix differ from the control. The successful
lifecycle logs verify that the corrected hooks ran, but don't establish a
memory or pacing improvement.
The maximum gap appeared immediately after an MQTT reconnect override during
the initial connection outage; that correlation is suggestive, not proof of
cause.

At 2026-12-28 22:39 UTC, the owner visually checked the board running the
corrected 2-bit candidate and reported that colours and brightness looked
correct with no flicker. This is the visual observation for this run; it does
not replace the long mixed-screen soak.

### Follow-up candidate observation (not a matched A/B)

A later five-minute read-only capture on 2026-12-28, while the corrected
candidate was still using the production API, has SHA-256
`38f2305f212fb6fd9ba9c341d34b755b7cb8895e1318cd3809d1926d16eefcd5`.
It recorded four lifecycle summaries, nine successful screen presentations,
eight fetch completions, and no traceback, `ERROR`, or `FAIL` line. The
presentations included Today, calendar, bus intro/departures, steam train, and
rail. Five MQTT poll summaries reported zero connection failures.

- The cold rail scene build took 1.730 seconds and reported a 123,216-byte
  free-heap drop. Its first refresh took 30 ms at 1,784 ms after scene build
  start.
- Fourteen rail frame gaps exceeded 200 ms, ranging from 201 to 2,280 ms.
  The 2,280 ms gap reported 2,149 ms outside preframe, update, and refresh
  work. During motion, a critical-heap collection began at 194,064 bytes free,
  took 1.152 seconds, and reclaimed to 1,420,144 bytes. A 1,367 ms frame gap
  was recorded in that collection interval.
- HTTP fetches completed in 1.840–1.961 seconds. The capture does not provide
  a post-GC retained-heap measurement.

This later observation shows rail-motion collection and longer frame gaps on
the candidate. It does not establish a candidate regression because the
current-master run below could not fetch its fixture payload, and the earlier
production control had a different payload and timing. The motion collection
and cold-build latency remain priority items for a valid matched comparison.

A second five-minute candidate-only capture on 2026-12-28 has SHA-256
`c3d6439f1a78e315fd2715c7eca8c5aa6a9cc5cce5dd9f725728820aef9f402e`. It
recorded three lifecycle summaries, ten successful screen presentations, six
HTTP fetch completions, and no traceback, `ERROR`, or `FAIL` line. Screens
included weather, Today, electricity, HP printer, steam train, bus, and rail.
The reported sampled low-water was 124,384 bytes. Fetches completed in
0.761–0.942 seconds, and five MQTT poll summaries showed no connection
failures.

- The cold rail build took 0.569 seconds with a 250,048-byte free-heap drop;
  first refresh took 30 ms at 622 ms after scene-build start.
- Six rail frame gaps exceeded 200 ms, with a maximum of 1,112 ms. One
  critical-heap collection began during motion at 193,840 bytes free and took
  118 ms, reclaiming to 1,368,368 bytes.

Compared with the prior candidate-only capture, this run had shorter fetch and
cold-build times and a shorter motion collection, but it still had a motion
collection and a frame gap over one second. The payload and timing differ, so
these observations do not establish a performance change.

### Post-GC heap telemetry capture

After adding byte-level reporting around the existing maintenance collection,
candidate `b88158a` was uploaded with all 38 application files verified. A
five-minute serial capture on the 2-bit board has SHA-256
`87084df9e074606144b5cd4b1129d6039e17fc0863556f734169bc8b41d5f8ea`.
The API returned 16 screens; ten presentations reported `refresh=True`, seven
fetches completed, and no traceback, `ERROR`, or `FAIL` appeared. Seven
lifecycle summaries and eight `SCENE HEAP` records were captured.

- At a boundary with 15 eligible screens and no scene eviction, free heap
  changed from 577,040 bytes before collection to 1,505,984 bytes after it;
  the collector reclaimed 928,944 bytes in 426 ms.
- At a boundary evicting Todoist and rail scenes with two eligible screens,
  free heap changed from 1,368,784 to 1,488,896 bytes; collection reclaimed
  120,112 bytes in 85 ms.
- Across eight collections, reclaimed bytes ranged from 8,160 to 928,944,
  collection time ranged from 75 to 431 ms, and sampled low-water was 196,544
  bytes.
- The cold rail build took 572 ms. First refresh took 29 ms at 607 ms after
  build start. Seven rail gaps exceeded 200 ms, with a 920 ms maximum. A
  critical-heap collection during rail motion took 398 ms at 192,608 bytes
  free and reclaimed to 1,506,112 bytes.

These measurements distinguish free heap before collection from free heap
after collection at maintenance boundaries. They are candidate-only
observations and do not replace the matched baseline or mixed-screen soak.

### Attempted matched fixture comparison (invalid run)

To create the same-payload control/candidate pair, the owner authorized a
temporary board-local `SCREEN_API_URL` change. A frozen 3,335-byte fixture
response with SHA-256
`9714db69f79f2d69f84e9cabdb3da9f3f0f19653e3d861b423e5a5ba20e34a71` was served
from the workstation. The board remained `SCREEN_SOURCE="api"` and
`MATRIX_BIT_DEPTH=2`; the pinned baseline `7341d17` was uploaded, and the
uploader verified all 38 application files.

The baseline printed `SCREEN FETCH REQUEST` but no response. No request reached
the workstation fixture listener, and the Web Workflow serial capture later
disconnected. That run has no valid workload or performance measurements and
is not an A/B result. The original board URL, `http://led.alf-broadcast.co.uk`,
was restored and read back. The corrected candidate was then re-uploaded with
all 38 files verified; it fetched the production API successfully with HTTP
200 and 16 screens. The deployed firmware was `1f9d75b` at 2-bit. Its
read-only soak capture ran from 00:33:10 to 01:36:21 UTC, when it was stopped
to deploy the current #407 candidate. It therefore did not complete 24 hours.
The saved partial log has SHA-256
`3b5ab9bdbe2aca9841288271405c50e589bad97bfebecc39f91c402e01904df3`. It
recorded 137 successful presentations and 98 post-GC records, with sampled
low-water 120,224 bytes and no error markers. All post-GC records had 15
eligible screens and no evictions; reclaimed bytes ranged from 5,824 to
1,228,464, and collection duration ranged from 142 to 154 ms. The capture
recorded 51 rail frame gaps over 200 ms, with an 811 ms maximum. These timing
observations include screen transitions and rebuilds; they do not isolate
animation-only cadence. This is scheduled production rotation, not a matched
comparison.

### Latest candidate capture (`370f844`, candidate-only)

After the HP printer scene lifecycle fix, commit `370f844` was staged and
uploaded to the same board. The uploader verified all 38 application files by
SHA-256 readback, resumed `code.py`, and a 30-second startup/runtime serial
check showed an HTTP 200 response with 16 screens, lifecycle eviction, a
post-GC heap record, and successful Today and Electricity presentations. The
board-local bit-depth setting was not part of the upload and remained at the
previously verified 2-bit value.

A subsequent five-minute candidate-only serial capture has SHA-256
`d915fdfaf4346e4bcbede0f21c496f1329a4d2af7e9b302e3a86d03a2c642ff3`. It
recorded eleven successful presentations, including HP printer, Today, train,
rail, calendar, football, Scouts, and maintenance; seven HTTP 200 fetches in
0.779–0.927 seconds; and four MQTT poll summaries with zero connection
failures. No traceback, `ERROR`, or `FAIL` line appeared.

- Nine `SCENE HEAP` records each reported 15 eligible screens and no evictions.
  Reclaimed bytes ranged from 18,080 to 1,203,024, with collections lasting
  96–142 ms.
- Sampled heap low-water was 153,824 bytes. The cold rail build took 438 ms,
  dropped free heap by 136,480 bytes, and reached first refresh 473 ms after
  build start; that refresh took 31 ms.
- Eight rail frame gaps exceeded 200 ms; the maximum was 767 ms.

This checks that the latest code starts, presents the sampled production
screens, and emits lifecycle telemetry. It is a candidate-only observation,
not a matched A/B or proof of improvement. The capture did not exercise an
inactive HP printer eviction because the HP screen remained among the eligible
screens. The HP release path is covered by the deterministic lifecycle test.

### Visible Today state follow-up (`68372d7`)

A field audit found that evicting an inactive Today scene could clear the date
palette and column sweep state while the same Today root remained visible as
the maintenance screen. Commit `68372d7` preserves those references while the
Today group is the display root, and clears them after another root replaces
it. A deterministic regression test covers both transitions.

The updated head was uploaded to the board after CI passed. All 38 application
files passed SHA-256 readback, and the uploader resumed `code.py`. A 30-second
serial capture has SHA-256
`45ebb26358f2ca6e367716157acd37ff1de2c2d6812867a1c4c18c25b60d9a87`. It
recorded a visible Today maintenance presentation, an `SCENE HEAP` collection
that evicted Todoist and rail, followed by a successful Electricity
presentation. No error marker appeared. This confirms normal screen
presentations after the update; it does not prove that the visible Today date
animation continues correctly. A fresh owner visual check is pending.

The board-local bit-depth setting was not part of the upload and remained at
the previously verified 2-bit value. A read-only Web Workflow fetch of
`settings_local.py` on 2026-12-29 returned `MATRIX_BIT_DEPTH=2`; no other
settings were printed. The matched A/B, mixed-screen soak, and 24-hour soak
remain pending.

A five-minute candidate-only capture of `68372d7` has SHA-256
`6b5fe2b51b71d3fb554f578f8ab6c66195c538e223cc89a9429fa0710db40e10`. It
recorded fourteen successful presentations, six HTTP 200 fetches in
1.118–1.303 seconds, five MQTT poll summaries with zero connection failures,
and no traceback, `ERROR`, or `FAIL` line. Three lifecycle summaries were
recorded, with 14–15 eligible screens and 15 retained scene owners at the
later summaries.

- Eight `SCENE HEAP` records reported no evictions. Collections reclaimed
  62,400–467,184 bytes and lasted 452–518 ms. Sampled heap low-water was
  123,296 bytes.
- Two rail frame gaps exceeded 200 ms; the maximum was 424 ms. The capture did
  not include a cold rail build.

This workload differed from the earlier `370f844` candidate capture, which
showed nine distinct presentation IDs, a maximum of 11 retained scene owners,
and 96–142 ms maintenance collections. The new capture showed twelve distinct
presentation IDs and 15 retained scene owners. Its greater retained-owner
count is a plausible contributor to the longer collections, but the screen
mix and timing differ, so this is not a matched comparison and does not
establish a cause, regression, or improvement. The matched A/B remains pending
per owner instruction.

### New Malden owner follow-up (`1c9813d`)

After CI passed, commit `1c9813d` was uploaded to the board. All 38 application
files passed SHA-256 readback, and the uploader resumed `code.py`. A 30-second
serial capture has SHA-256
`ab0f6d24d6eea580479106bf233cb7687543a207a3372de157880c37c38301df`. The board
fetched 16 screens, reported two active MQTT screens, emitted a lifecycle
summary, and logged one maintenance collection evicting `rail_combined`; no
error marker appeared. The capture did not show a New Malden render or
eviction record, so this physical check covers startup and ordinary lifecycle
work but not the new layout-specific branch. The schedule-aware release and
visible-root protection are covered by deterministic tests.

### Diagnostic scene follow-up (`1f9d75b`)

After CI passed, commit `1f9d75b` was uploaded; all 38 application files
passed SHA-256 readback. A 30-second serial capture has SHA-256
`1a1832508ad2aa7ff0b488a21078952eb0bbf580ab67e4e14639f5745624a16b`. It
reported a successful 16-screen fetch, two active MQTT screens, lifecycle
summaries, and a maintenance collection evicting Todoist and rail. Today and
Electricity presented with `refresh=True`, and no traceback or error marker
appeared. Hardware diagnostic mode was not active during this capture, so the
diagnostic release transition is covered by its deterministic test rather
than this physical run.

### Oven preheat owner audit (`5df70a2`)

A field-level owner audit found that timer eviction cleared the timer group,
countdown, and actors but retained the oven preheat label and its comparison
state (`_oven_preheat_current`, `_oven_preheat_target`, `_oven_preheat_stale`,
and `_oven_preheat_text`). Commit `5df70a2` adds all five fields to the timer
release set, and the timer-completion lifecycle test verifies they clear after
the timer becomes inactive. The display suite and full repository suite pass;
CI passes on code head `4c312fb`. This code is not in the deployed `1f9d75b` firmware,
which was under the partial soak recorded above.

### Current candidate inventory capture (`16fa2b2`)

The owner-authorized upload of PR #407 head `16fa2b2` completed after CI passed.
The uploader staged the application, paused the board, uploaded and SHA-256
verified all 38 application files, then resumed `code.py`. The board-local
bit-depth setting was not included in the upload and remained at the previously
verified 2-bit value.

A six-minute read-only capture has SHA-256
`0ab287e092ff9d8de438d56f3652507807171727b9c8e00acc82aab1108cdce6`. It
recorded 16 successful presentations across 13 screen IDs, eight HTTP 200
fetches, and five MQTT poll summaries with zero connection failures. No
traceback, `ERROR`, or `FAIL` line appeared. Eleven maintenance GC records
reported 83–111 ms collection duration and 8,576–359,728 reclaimed bytes. The
first records included schedule-inactive evictions; later records had all 15
eligible screens and `evicted=none`.

The new inventory emitted 11 records. After the candidate had built its full
eligible scene set, the last three records were stable at 854 unique display
objects (86 Groups, 50 Labels, 553 TileGrids, 94 Bitmaps, 71 Palettes) and
35,056 row-aligned Bitmap payload bytes. The first full-set GC reclaimed
359,728 bytes in 104 ms; the next GC reclaimed 19,728 bytes in 104 ms. These
are candidate observations, not a matched baseline comparison or an object
overhead measurement.

A new read-only 24-hour capture of the current candidate began at 01:45:46
UTC in `/tmp/led-404-candidate-24h-serial.log` and is still running. The prior
`1f9d75b` capture remains a 63-minute partial run, not the current candidate's
soak. Matched A/B and owner visual confirmation remain pending.

At the 02:58:52 UTC inventory checkpoint, the current-candidate soak had run
for about seventy-three minutes and remained active. Maintenance records
reported 15 eligible screens and `evicted=none`. Fetches continued to return
HTTP 200 and MQTT poll summaries reported zero connection failures. Of 99
post-GC inventories from 01:54:14 through 02:58:52 UTC, 77 reported 1,149
objects, 20 reported 1,125, one reported 1,175 at 02:07:06, and one reported
1,151 at 02:16:07. The latest five comprised three inventories at 1,125 and two
at 1,149. The 1,125 state had 109 Groups, 69 Labels, 683 TileGrids, 135
Bitmaps, 129 Palettes, and 38,132 Bitmap payload bytes. The 1,149 state
appeared with two component mixes: 110 Groups, 70 Labels, 703 TileGrids, 136
Bitmaps, 130 Palettes, and 38,160 bytes; or 109 Groups, 69 Labels, 709
TileGrids, 133 Bitmaps, 129 Palettes, and 38,076 bytes. Periodic lifecycle
reports from 02:28:00
through 02:58:17 UTC recorded 14 retained scene owners and a cumulative 12
evictions in all 22 reports. The inventory shifts among multiple states during
mixed rotation, while retained owner count stayed level over this interval.
Across these post-GC records, collection took 142–151 ms and free heap ranged
from 1,170,704 to 1,198,352 bytes. Heap traces briefly reported 269,456 and
252,048 free bytes during screen activity. Maintenance collections reclaimed
103,296 and 730,976 bytes, returning free heap to 1,192,224 and 1,191,888
bytes respectively; a football collection recovered from 164,800 to 1,192,064
free bytes. By 02:59:00 UTC, the capture had 169 successful screen
presentations and 99 successful fetches; MQTT still reported zero connection
failures. No `Traceback`, `ERROR`, or `FAIL` marker had appeared. This is still
not evidence of 24-hour stability or matched heap improvement; the run
continues.


At the 03:03:38 UTC checkpoint, the candidate soak had run for about seventy-eight minutes. The 03:00:03 HP flash rendered successfully and ended after 21.2 seconds. Inventory rose to 1,154 objects during the flash, then reported 1,175 twice during subsequent scene rotation before returning to 1,149 in three consecutive inventories from 03:03:04 through 03:03:38. This confirms return to a previously observed count after that transition; it does not establish a general leak-free bound. Across 26 lifecycle reports from 02:28 through 03:03 UTC, retained owners remained at 14 and cumulative evictions at 12. At this checkpoint the capture had 181 successful screen presentations and 106 successful fetches. No `Traceback`, `ERROR`, or `FAIL` marker had appeared.


At 03:15:52 UTC, the current-candidate run had passed 90 minutes. Across 125 post-GC inventories from 01:54:14 through 03:15:52 UTC, counts were 1,149 objects in 85 samples, 1,125 in 20, 1,154 in six, 1,175 in three, 1,185 in two, 1,151 in one, and 1,204 in eight. The final five were all 1,204, with 121 Groups, 72 Labels, 740 TileGrids, 136 Bitmaps, 135 Palettes, and 39,824 Bitmap payload bytes. At 03:11 the rotation reported 16 active screens and inventory moved through 1,185; later inventories settled at 1,204. Periodic lifecycle reports from 02:28:44 through 03:15:18 recorded 14 retained owners in 32 reports and 15 in three reports; cumulative evictions remained 12 in all 35 reports. This is a schedule-dependent change in observed state, not evidence of a leak or proof of bounded long-term growth. Across 139 post-GC scene collections, free heap after collection ranged from 1,051,504 to 1,198,352 bytes, reclaimed bytes from 6,272 to 940,448, and collection time from 117 to 151 ms. At 03:16:01 UTC, the capture had 207 successful screen presentations, 123 successful fetches, and 90 MQTT poll summaries with zero connection failures. The run remained active with no `Traceback`, `ERROR`, or `FAIL` marker. It has not completed the 24-hour requirement and does not replace the matched A/B.


At 03:26:09 UTC, the candidate soak had run for about 100 minutes. The latest post-GC inventory was 1,182 objects at 03:25:08, after nine samples at 1,211; it had 121 Groups, 72 Labels, 714 TileGrids, 139 Bitmaps, 136 Palettes, and 40,144 Bitmap payload bytes. Across 138 inventories from 01:54:14 through 03:25:08 UTC, counts were 1,149 in 85 samples, 1,125 in 20, 1,154 in six, 1,204 in ten, 1,211 in nine, 1,175 in three, 1,185 in two, and 1,151, 1,182, and 1,209 once each. The recent rise and subsequent drop confirm that the object inventory varies with scene state; this does not establish either a leak or long-term bounded growth. Of 41 lifecycle reports from 02:28 through 03:24 UTC, 32 reported 14 retained owners and nine reported 15, with cumulative evictions at 12 in every report. Across 152 post-GC collections, post-GC free heap ranged from 1,051,504 to 1,198,352 bytes, reclaimed bytes from 6,272 to 940,448, and collection duration from 117 to 152 ms. At 03:26:09 UTC, the soak had 229 successful presentations across 16 screen kinds, 135 successful fetches, and 100 MQTT poll summaries with zero connection failures; no presentation reported a failed refresh/root assignment and no `Traceback`, `ERROR`, or `FAIL` marker appeared. The 24-hour run remains in progress and the matched A/B remains pending.


At 03:46:09 UTC, the current-candidate soak had passed two hours. Across 168 post-GC inventories from 01:54:14 through 03:45:58 UTC, counts were 1,149 in 85 samples, 1,125 in 20, 1,184 in 14, 1,204 in ten, 1,211 in nine, 1,213 and 1,154 in six each, 1,188 in four, 1,175 and 1,217 in three each, 1,185 and 1,256 in two each, and 1,151, 1,182, 1,209, and 1,242 once each. The latest four were 1,188 (122 Groups, 72 Labels, 715 TileGrids, 141 Bitmaps, 138 Palettes, 40,452 Bitmap payload bytes). Periodic lifecycle reports from 02:28 through 03:45:54 recorded 14 owners in 32 reports and 15 in 25, with cumulative evictions fixed at 12 in all 57 reports. Across 182 post-GC collections, free heap after collection ranged from 1,051,504 to 1,198,352 bytes, reclaimed bytes from 6,272 to 987,520, and collection duration from 117 to 152 ms. At 03:46:09 UTC, the capture had 268 successful presentations across 16 screen kinds, 162 successful fetches, and 120 MQTT poll summaries with zero connection failures. Every recorded presentation reported successful refresh and root assignment; no `Traceback`, `ERROR`, or `FAIL` marker appeared. This remains a candidate-only soak, not a matched baseline comparison or proof of 24-hour stability; matched A/B is still pending per owner instruction.

## Verification state

- Deterministic renderer tests cover exact icon pixels, palette and position,
  shared object identity, cache bounds, lifecycle pins/pairs, football
  clock/score updates and consecutive fixture pushes, brightness-overlay root
  moves, and release of expired flashes after root replacement across 20
  repeated cycles without retained-owner growth. Every paired intro is tested
  with only its partner screen active.
- Full repository tests passed (904 tests), including 69 display-layout tests
  and 11 matrix-runtime tests. CircuitPython compilation and staging passed;
  CI passed on inventory code `c7be3a5` (run 52425230229), total-count code
  `9951782` (run 52425675309), and docs head `973a311` (run 52441073478).
- 2-bit current-master control and corrected-candidate observations are
  recorded above. The current candidate emits post-GC object counts and bitmap
  payload bytes, but matched baseline values and object-overhead bytes remain
  pending. Matched identical-payload A/B and fresh owner visual confirmation
  remain pending. The current candidate's 24-hour mixed-screen soak began at
  01:45:46 UTC and is in progress. The earlier `1f9d75b` run ended after about
  63 minutes and is not a completed 24-hour soak.

At 04:07:41 UTC, the candidate capture showed a roughly three-minute gap in
serial telemetry after the 04:04:39 heap trace, followed by
`MQTT disconnected type=MMQTTException`. The next visible screen transition
was Weather Weekly at 04:07:42; subsequent `SCREEN OK` records and fetches
continued, and MQTT resubscribed at 04:07:44. A read-only HTTP GET to the
board root returned 200 during the interval, while the authenticated serial
WebSocket connection remained established. By 04:09:43, the capture had 312
successful presentations across all 16 screen kinds, 187 successful fetches,
and 141 MQTT poll summaries. There were no traceback, `ERROR`, or `FAIL`
markers and no failed presentation refresh/root assignment. This is a real
telemetry gap and MQTT disconnect in the candidate-only run, but the evidence
does not establish whether the cause was MQTT, the application loop, or the
capture path; the 192.3-second Today screen lifetime alone is not a frame
stall measurement. Continue the soak and investigate if the symptom recurs.
Matched A/B remains pending per owner instruction.

At 04:15:15 UTC, the current-candidate capture had run for about 2 hours 29
minutes. It recorded 324 successful screen presentations across all 16 screen
kinds, 193 successful HTTP fetches, and 146 MQTT poll summaries. The only
serial telemetry gap remains 04:04:39–04:07:41 UTC; MQTT subsequently
resubscribed and has not logged another disconnect. All 103 lifecycle reports
through 04:14:20 reported 12 cumulative evictions; retained owners were 14 in
62 reports and 15 in 41. Across 218 post-GC inventories, object counts ranged
from 1,125 to 1,256; free heap after GC ranged from 1,051,504 to 1,198,352
bytes, reclaimed bytes from 6,272 to 987,520, and GC duration from 117 to 154
ms. These remain candidate-only values, not a matched retained-heap result.

The capture also recorded 45 rail frame gaps above 200 ms, including six above
500 ms and one 1,023 ms gap. The largest occurred immediately after a cold
rail scene build: build duration was 501 ms, scene-ready-to-first-refresh was
550 ms, and first refresh took 27 ms; the frame-gap breakdown attributed 873
ms to `other_ms`, so the available instrumentation does not identify that
portion's cause. This pacing evidence needs matched control data and further
review before attributing it to the candidate. No additional serial timestamp
gap, traceback, `ERROR`, or `FAIL` marker appeared through 04:15:15 UTC. The
24-hour run continues; matched A/B remains pending per owner instruction.

### Review note on the MQTT-correlated telemetry gap

The 182-second gap is close to the firmware's configured 180-second
`MQTT_KEEP_ALIVE_SECONDS`. The final serial marker is
`MQTT disconnected type=MMQTTException`, followed by a successful MQTT
reconnect and normal rotation. This timing makes a keepalive/PINGRESP timeout a
plausible explanation for the long pause, but it is not proven: the logger
records only the exception class, the installed MiniMQTT library version and
exception message were not captured, and the normal `max_poll_ms` summary
excludes a poll that exits through the exception path. Do not treat the
post-gap `max_poll_ms=79` as evidence that the failing poll was short. The
current run has not repeated the gap through 04:15 UTC. A future reproduction
needs exception text and elapsed time on the failing MQTT poll to distinguish
broker/network timeout from other application or serial-capture causes.

At 04:23:46 UTC, the live capture had advanced to 340 successful
presentations across all 16 screen kinds, 203 successful fetches, and 155 MQTT
summaries. The MQTT exception at 04:07:41 remains the only disconnect; there
has been no second serial timestamp gap through this checkpoint. Rail-gap
review now shows that all six of the 51 recorded gaps above 500 ms coincide
with the first rail frame after a cold scene build. Those builds took
308–501 ms, scene-ready-to-first-refresh took 356–550 ms, and the associated
first refreshes took 24–29 ms. This ties the six largest gaps to cold rail
transitions; the timing breakdown still does not account for every millisecond,
and without a matched control it does not establish whether transition pacing
regressed. The 24-hour soak remains in progress.

At 04:32:13 UTC, the candidate capture had run about 2 hours 46 minutes. It
recorded 358 successful presentations across all 16 screen kinds, 214
successful fetches, and 163 MQTT summaries, with no second MQTT disconnect or
serial timestamp gap. One additional long rail transition occurred at 04:31:10:
a 1,035 ms frame gap immediately after a cold build that took 544 ms and
reached first refresh in 593 ms; refresh itself took 28 ms. The cumulative
rail log now contains 60 gaps above 200 ms, seven above 500 ms, and two above
1,000 ms. All seven gaps above 500 ms coincide with first rail frames after
cold builds. Across these seven builds, build duration was 308–544 ms and
scene-ready-to-first-refresh was 356–593 ms. This is a transition-time pattern,
but matched control remains necessary to assess regression. The 24-hour run is
still in progress.

### Three-hour current-candidate checkpoint (04:45:47 UTC)

The owner-authorized current-candidate soak passed three hours at 04:45:46 UTC.
The live serial capture remains active. Through 04:45:47 UTC it recorded 388
successful presentations across all 16 screen kinds, 231 successful HTTP
fetches, and 177 MQTT poll summaries. Every recorded `SCREEN OK` reported
`refresh=True` and `root_set=True`. The only serial timestamp gap remains
04:04:39–04:07:41 UTC, which contained one `MMQTTException` disconnect;
rotation resumed and MQTT resubscribed. No further disconnect, traceback,
`ERROR`, or `FAIL` marker appeared by this checkpoint. The cause of that
single 182-second gap remains unconfirmed; the configured 180-second MQTT
keepalive is a plausible correlation, not proof.

Across 123 lifecycle reports, retained owners were 14 in 62 reports and 15
in 61; cumulative evictions remained 12 in all 123. The 260 post-GC inventory
records ranged from 1,125 to 1,256 display objects, with the latest at 1,233
(126 Groups, 72 Labels, 747 TileGrids, 146 Bitmaps, 142 Palettes, and 41,264
row-aligned Bitmap payload bytes). Across those 260 collections, free heap
after GC ranged from 1,051,504 to 1,198,352 bytes, reclaimed bytes from
6,272 to 987,520, and duration from 117 to 158 ms. These are candidate-only
observations and do not establish the required matched retained-heap change.

The capture has 70 rail frame-gap records above 200 ms, seven above 500 ms,
and two above 1,000 ms; the maximum is 1,035 ms. All seven above 500 ms
coincided with first rail frames after cold builds (308–544 ms build duration,
356–593 ms scene-ready-to-first-refresh, 24–29 ms refresh). Matched control
is still needed to decide whether cold-transition or active-rail pacing
regressed. The three-hour candidate soak does not replace the 24-hour gate;
matched physical A/B remains pending per owner instruction.

At 04:50:59 UTC, the live candidate capture remained active at about 3 hours
5 minutes. It had 397 successful presentations across all 16 screen kinds,
238 successful fetches, and 182 MQTT poll summaries. The lone MQTT disconnect
and 182-second telemetry gap have not recurred. A further 1,053 ms rail frame
gap occurred at 04:50:39 immediately after a cold rail build (546 ms build,
595 ms scene-ready-to-first-refresh, 27 ms refresh). Cumulative rail pacing is
now 72 gaps above 200 ms, eight above 500 ms, and three above 1,000 ms. This
new long gap also aligns with a cold rail transition; matched control data is
still required to determine whether that behavior regressed.

At 04:54:11 UTC, the capture remained live at about 3 hours 8 minutes. It had
403 successful presentations across all 16 screen kinds, 243 successful
fetches, and 185 MQTT poll summaries. The original MQTT disconnect remains the
only one; no traceback, `ERROR`, or `FAIL` marker appeared. Rail pacing now
contains 77 gaps above 200 ms, eight above 500 ms, and three above 1,000 ms.
Six additional gaps above 200 ms followed the 04:50:39 cold-build gap during
the ensuing active rail sequence (217–321 ms). This separates the observed
cold-build long gap from the following active-frame gaps; matched control is
still required to assess regression. The 24-hour soak remains in progress.

At 05:00:50 UTC, the live capture had 419 successful presentations across all
16 screen kinds, 250 successful fetches, and 192 MQTT poll summaries. A second
1,033 ms rail gap occurred at 05:00:27 after a cold build (543 ms build,
592 ms scene-ready-to-first-refresh, 28 ms refresh). Two active-frame gaps of
295 and 319 ms followed. Cumulative rail pacing is now 80 gaps above 200 ms,
nine above 500 ms, and four above 1,000 ms. These two observed long gaps
coincide with cold builds, while smaller active-frame gaps also occur; without
matched control this does not establish candidate regression. The capture
still has only the single MQTT disconnect from 04:07:41, with no traceback,
`ERROR`, or `FAIL` marker. The 24-hour soak remains in progress.

At 05:04:51 UTC, the live capture had 428 successful presentations across all
16 screen kinds, 256 successful fetches, and 196 MQTT poll summaries. Rail
pacing had advanced to 84 gaps above 200 ms, nine above 500 ms, and four above
1,000 ms (maximum 1,053 ms). Six 238–319 ms active-frame gaps followed the
05:00:27 cold-build gap; the latest four were at 05:01:06–05:01:13. Their
recorded refresh times were 8–20 ms, with 2–3 ms update times, so most of
those intervals are outside refresh/update work. The run still has only one
MQTT disconnect and no traceback, `ERROR`, or `FAIL` marker. A matched control
is necessary to determine whether these pacing observations are a regression.

At 05:11:01 UTC, the candidate capture remained live with 441 successful
presentations across all 16 screen kinds, 264 successful fetches, and 202 MQTT
poll summaries. A third rail gap above one second was recorded at 05:11:01
(1,035 ms), after a cold build at 05:11:00 that took 540 ms and reached first
refresh in 589 ms; refresh itself took 31 ms. Cumulative rail pacing is 85
gaps above 200 ms, ten above 500 ms, and five above 1,000 ms. All five
one-second-plus gaps recorded so far coincide with cold rail builds. This
recurring transition pattern remains a candidate-only observation; matched
control is needed to decide whether the cold path regressed.

At 05:14:16 UTC, the capture remained live with 447 successful presentations
across all 16 screen kinds, 269 successful fetches, and 205 MQTT poll
summaries. Rail pacing had 91 gaps above 200 ms, ten above 500 ms, and five
above 1,000 ms. Six further 232–316 ms active-frame gaps followed the
05:11:01 cold-build gap; none exceeded 500 ms. The latest rail build therefore
adds the same pattern of a one-second cold transition followed by several
shorter active-frame gaps. This remains candidate-only evidence pending a
matched control comparison.

At 05:16:58 UTC, the 2-bit soak was still live. Across 302 post-GC inventory
records from 01:46:05 through 05:15:05, display-object counts ranged from
1,125 to 1,256 and bitmap payload bytes from 33,568 to 41,264; the variation
tracks scene state and is not by itself a retained-byte measurement. The 302
post-GC heap records ranged from 1,051,504 to 1,198,352 free bytes, 6,272 to
987,520 reclaimed bytes, and 117–158 ms collection time. Across 145 lifecycle
reports from 01:46:53 through 05:15:19, retained-owner count was 14 in 62 and
15 in 83; cumulative evictions remained 12 in every report. This shows no
increase in the reported eviction total or inventory range so far, but the
candidate-only run is not a matched retained-heap comparison and is not yet a
24-hour repeated-cycle result.

At 05:23:08 UTC, the live capture had 463 successful presentations across all
16 screen kinds, 279 successful fetches, and 214 MQTT poll summaries. A sixth
rail gap above one second occurred at 05:22:08 (1,099 ms) after a 603 ms cold
build with a 278,464-byte heap drop; scene-ready-to-first-refresh was 652 ms
and refresh itself was 29 ms. Six active-frame gaps of 217–320 ms followed.
Rail pacing now totals 98 gaps above 200 ms, eleven above 500 ms, and six
above 1,000 ms. All six one-second-plus gaps so far follow cold builds. The
latest build's larger heap drop and longer first-present path strengthen the
need for matched control data; this candidate-only capture does not prove
regression. The 24-hour soak remains in progress.

At 05:32:09 UTC, the live capture had 484 successful presentations across all
16 screen kinds, 292 successful fetches, and 223 MQTT poll summaries. A seventh
one-second-plus rail gap set a new maximum of 1,286 ms. It followed a 795 ms
cold build (173,344-byte heap drop); scene-ready-to-first-refresh was 843 ms
and refresh took 31 ms. Rail pacing now contains 100 gaps above 200 ms, twelve
above 500 ms, and seven above 1,000 ms. The gap again coincided with a cold
build; matched control is still required to determine whether the cold-path
latency regressed. The 24-hour candidate soak continues.

### Four-hour current-candidate checkpoint (05:45:58 UTC)

The live 2-bit candidate soak crossed four hours at 05:45:46 UTC and was still
running at 05:45:58. It had 510 successful presentations across all 16 screen
kinds, 309 successful fetches, and 237 MQTT poll summaries. The owner-confirmed
visual check remains colours and brightness correct with no flicker. The one
MQTT disconnect / telemetry gap at 04:04:39–04:07:41 remains the only one; no
traceback, `ERROR`, or `FAIL` marker appeared.

Across 346 post-GC inventories from 01:46:05 through 05:45:38, display-object
counts ranged from 1,125 to 1,256 and bitmap payload bytes from 33,568 to
43,168. Across 346 post-GC heap records, free heap ranged from 1,051,504 to
1,198,352 bytes, reclaimed bytes from 6,272 to 987,520, and collection time
from 117 to 160 ms. The 166 lifecycle reports from 01:46:53 through 05:45:02
reported 14 retained owners 62 times and 15 owners 104 times; cumulative
evictions remained 12 in all reports. These are candidate-only observations,
not a matched retained-heap comparison or proof of 24-hour stability.

Rail pacing totals 113 gaps above 200 ms, 13 above 500 ms, and eight above
1,000 ms; the maximum is 1,400 ms. The newest maximum at 05:42:21 followed a
908 ms cold build with a 252,976-byte heap drop; scene-ready-to-first-refresh
was 956 ms and refresh took 30 ms. All eight one-second-plus gaps recorded so
far followed cold rail builds. This is a recurring candidate-only transition
pattern; matched control is required to determine regression. The 24-hour
soak remains in progress and matched physical A/B remains pending per owner
instruction.

At 05:53:53 UTC, the candidate capture remained live at 4h08m, with 525
successful presentations, 318 successful fetches, and 245 MQTT poll summaries.
A ninth one-second-plus rail gap was recorded at 05:52:59: 1,214 ms after a
721 ms cold build with a 367,024-byte heap drop; scene-ready-to-first-refresh
was 770 ms and refresh took 28 ms. Rail pacing now totals 118 gaps above
200 ms, fourteen above 500 ms, and nine above 1,000 ms. All nine
one-second-plus gaps so far followed cold builds. This additional cold-path
stall and large allocation drop strengthen the need for matched control; the
candidate-only evidence does not establish regression. The 24-hour soak
continues.

At 06:04:10 UTC, the capture remained live at 4h18m with 547 successful
presentations across all 16 screen kinds, 330 successful fetches, and 255 MQTT
poll summaries. A tenth one-second-plus rail gap occurred at 06:03:18
(1,034 ms) after a 541 ms cold build; scene-ready-to-first-refresh was 590 ms
and refresh took 30 ms. Rail pacing now contains 128 gaps above 200 ms,
fifteen above 500 ms, and ten above 1,000 ms; the maximum remains 1,400 ms.
All ten one-second-plus gaps recorded so far followed cold builds. Matched
control is needed to determine whether this repeated cold-transition latency
regressed. The 24-hour soak remains in progress.

At 06:14:21 UTC, the candidate capture remained live at 4h28m with 567
successful presentations across all 16 screen kinds, 344 successful fetches,
and 265 MQTT poll summaries. An eleventh one-second-plus rail gap occurred at
06:13:50 (1,122 ms) after a 628 ms cold build with a 294,848-byte heap drop;
scene-ready-to-first-refresh was 677 ms and refresh took 30 ms. Rail pacing
now totals 132 gaps above 200 ms, sixteen above 500 ms, and eleven above
1,000 ms; the maximum remains 1,400 ms. The latest long gap again followed a
cold build. Matched control remains necessary to determine regression; the
soak continues.

At 06:24:58 UTC, the capture remained live at 4h39m with 589 successful
presentations, 358 successful fetches, and 276 MQTT poll summaries. Rail pacing
had advanced to 144 gaps above 200 ms, seventeen above 500 ms, and twelve above
1,000 ms; the maximum remained 1,400 ms. No new gap above 500 ms appeared
after 06:23:22, but active rail intervals continued to add gaps above 200 ms.
The 24-hour soak remains in progress, and matched control is still needed to
assess whether the repeated cold-transition stalls regressed.

At 06:34:43 UTC, the capture remained live at 4h49m with 609 successful
presentations across all 16 screen kinds, 370 successful fetches, and 285 MQTT
poll summaries. A thirteenth one-second-plus rail gap occurred at 06:32:50
(1,146 ms) after a 651 ms cold build with a 316,768-byte heap drop;
scene-ready-to-first-refresh was 700 ms and refresh took 29 ms. The remaining
gap time was reported as other work (1,023 ms). Rail pacing now totals 151
gaps above 200 ms, eighteen above 500 ms, and thirteen above 1,000 ms; the
maximum remains 1,400 ms. The 24-hour candidate soak continues. The matched
physical A/B remains pending as requested, so this candidate-only observation
does not establish regression.

At 06:36:43 UTC, the capture remained live in rotation cycle 18 with all 16
screen kinds active. Totals had reached 615 successful presentations, 373
successful fetches, and 287 MQTT poll summaries. Since the 06:34:43 checkpoint,
there were no additional rail gaps above 200 ms; totals remain 151 above 200
ms, eighteen above 500 ms, and thirteen above 1,000 ms. No `Traceback`,
`ERROR`, or `FAIL` marker was present in the capture. This remains candidate-only
evidence during the 24-hour soak; matched physical A/B remains pending.

At 06:39:11 UTC, a further live maintenance sample reported 15 eligible
screens, no evictions, 1,194 retained display objects, and 42,216 bytes of
row-aligned bitmap payload. The prior sample at 06:36:35 had the same object
and payload counts. Free heap rose from 1,055,872 to 1,140,896 bytes across
collection (85,024 reclaimed; 153 ms). The capture had 621 successful
presentations, 376 successful fetches, and 290 MQTT poll summaries; rail-gap
totals were unchanged from the previous checkpoint. Matching object/payload
counts are only a short-window observation, not a matched retained-heap
comparison or proof of 24-hour stability.

At 06:43:58 UTC (4h58m into the candidate soak), totals were 628 successful
presentations, 382 successful fetches, and 295 MQTT poll summaries. Rail
pacing had reached 159 gaps above 200 ms, nineteen above 500 ms, and fourteen
above 1,000 ms; the maximum remained 1,400 ms. A fourteenth one-second-plus
gap occurred at 06:43:03 (1,143 ms), following a 650 ms cold build with a
312,784-byte heap drop; scene-ready-to-first-refresh was 699 ms and refresh
took 28 ms. At 06:43:20 and 06:43:46, critical-heap collections during active
rail motion each took 128 ms and coincided with 321 ms frame gaps. The
collections raised free heap from 194,704 to 1,163,776 bytes and from 191,248
to 1,163,776 bytes, respectively. These candidate-only cold-build and
active-motion observations warrant matched control evidence before attributing
regression; the matched physical A/B remains pending. No `Traceback`, `ERROR`,
or `FAIL` marker had appeared in the capture through this checkpoint.

### Five-hour current-candidate checkpoint (06:45:58 UTC)

The 2-bit candidate soak crossed five hours at 06:45:46 UTC and remained live
at 06:45:58. It had 630 successful presentations across all 16 screen kinds,
385 successful fetches, and 297 MQTT poll summaries. Across 430 post-GC
inventory and heap samples, display-object counts ranged from 1,125 to 1,256
and bitmap payload from 33,568 to 43,168 bytes; free heap after GC ranged from
1,051,504 to 1,198,352 bytes, with 3,488–998,176 bytes reclaimed in 117–160
ms. Of 206 lifecycle reports, 14 retained owners appeared 62 times and 15
appeared 144 times; cumulative evictions remained 12. These candidate-only
ranges do not constitute a matched retained-heap comparison.

Rail pacing now totals 159 gaps above 200 ms, nineteen above 500 ms, and
fourteen above 1,000 ms; the maximum remains 1,400 ms. The latest one-second-
plus gap and two active-motion critical-heap collections are described above.
No `Traceback`, `ERROR`, or `FAIL` marker appeared through this checkpoint.
The 24-hour soak continues; matched physical A/B remains pending per owner
instruction.

Follow-up at 06:47:51 UTC: the capture remained live with 636 successful
presentations, 388 successful fetches, and 299 MQTT poll summaries. A third
critical-heap collection during rail motion occurred at 06:44:10; it took
128 ms, raised free heap from 194,512 to 1,163,632 bytes, and coincided with a
316 ms frame gap. Rail-gap totals remained 159 above 200 ms, nineteen above
500 ms, and fourteen above 1,000 ms since the five-hour checkpoint. No error
markers were present. This remains candidate-only evidence pending matched
control and completion of the 24-hour soak.

At 06:54:37 UTC, the capture remained live with 647 successful presentations,
395 successful fetches, and 305 MQTT poll summaries. A fourth critical-heap
collection during rail motion occurred at 06:54:28; it took 128 ms, raised
free heap from 196,176 to 1,160,176 bytes, and coincided with a 309 ms frame
gap. Cumulative rail pacing is now 166 gaps above 200 ms, twenty above
500 ms, and fifteen above 1,000 ms; the maximum remains 1,400 ms. No error
markers were present. Matched control remains pending, so this candidate-only
event does not establish regression.

Follow-up at 06:56:11 UTC: the capture remained live with 650 successful
presentations, 398 successful fetches, and 307 MQTT poll summaries. A fifth
critical-heap collection during rail motion occurred at 06:54:54, 26 seconds
after the prior collection; it took 128 ms, raised free heap from 193,408 to
1,160,176 bytes, and was followed by a 271 ms frame gap at 06:54:57. Rail
pacing now totals 167 gaps above 200 ms, twenty above 500 ms, and fifteen
above 1,000 ms; maximum remains 1,400 ms. No error markers were present. The
matched physical A/B remains pending, so this is candidate-only evidence.

At 07:02:07 UTC, a maintenance-boundary sample had 15 eligible screens and
no evictions. Free heap rose from 263,072 to 1,144,736 bytes across GC
(881,664 reclaimed in 155 ms). The inventory contained 1,232 display objects
and 42,468 bytes of bitmap payload, within the ranges observed since soak
start. The capture had 665 successful presentations, 405 successful fetches,
and 313 MQTT poll summaries; rail-gap totals remained 167 >200 ms, twenty
>500 ms, and fifteen >1,000 ms. This is a candidate-only sample, not a matched
retained-heap comparison.

At 07:04:41 UTC, the live capture had 670 successful presentations, 408
successful fetches, and 315 MQTT poll summaries. A sixteenth one-second-plus
gap occurred at 07:04:24 (1,194 ms) after a 675 ms cold rail build with a
334,272-byte heap drop; scene-ready-to-first-refresh was 724 ms and refresh
took 30 ms. At 07:04:39, a sixth critical-heap collection during rail motion
took 126 ms, raised free heap from 194,432 to 1,158,064 bytes, and coincided
with a 317 ms gap. Rail pacing totals 169 gaps above 200 ms, twenty-one above
500 ms, and sixteen above 1,000 ms; maximum remains 1,400 ms. No error markers
were present. These candidate-only events reinforce that matched control is
needed to attribute regressions; the physical A/B remains pending.

Follow-up at 07:06:14 UTC: the capture remained live with 672 successful
presentations, 410 successful fetches, and 317 MQTT poll summaries. A seventh
critical-heap collection during rail motion occurred at 07:05:31; it took
127 ms, raised free heap from 196,208 to 1,156,096 bytes, and was followed by
a 256 ms frame gap at 07:05:38. The 07:06:03 maintenance collection had 15
eligible screens and no evictions; free heap rose from 403,408 to 1,150,032
bytes (746,624 reclaimed in 153 ms). Rail pacing totals 175 gaps above
200 ms, twenty-one above 500 ms, and sixteen above 1,000 ms; maximum remains
1,400 ms. No error markers were present; this is candidate-only evidence.

At 07:10:20 UTC, another maintenance-boundary sample reported 15 eligible
screens and no evictions. Free heap rose from 1,003,488 to 1,158,032 bytes
(154,544 reclaimed in 153 ms); the inventory had 1,193 display objects and
42,496 bytes of bitmap payload. The capture had 682 successful presentations,
415 successful fetches, and 321 MQTT poll summaries. No additional rail gap
above 200 ms had appeared since 07:05:38. This sample remains candidate-only
and does not replace the matched retained-heap comparison.

At 07:15:09 UTC, the capture remained live with 691 successful presentations,
421 successful fetches, and 326 MQTT poll summaries. A seventeenth
one-second-plus gap occurred at 07:14:41 (1,141 ms) after a 646 ms cold rail
build with a 309,328-byte heap drop; scene-ready-to-first-refresh was 695 ms
and refresh took 31 ms. At 07:14:59, an eighth critical-heap collection
during rail motion took 127 ms, raised free heap from 194,960 to 1,169,952
bytes, and coincided with a 322 ms gap. Rail pacing totals 179 gaps above
200 ms, twenty-two above 500 ms, and seventeen above 1,000 ms; the maximum
remains 1,400 ms. No error markers appeared. These candidate-only events do
not establish regression without the pending matched physical A/B.

Follow-up at 07:17:13 UTC: the live capture had 694 successful presentations,
424 successful fetches, and 328 MQTT poll summaries. A ninth critical-heap
collection during rail motion occurred at 07:15:25; it took 128 ms, raised
free heap from 190,960 to 1,168,128 bytes, and coincided with a 318 ms frame
gap. Three additional rail gaps of 202, 233, and 328 ms were recorded from
07:15:08 to 07:15:32; no new gap exceeded 500 ms. The 07:16:58 maintenance
sample had 15 eligible screens, no evictions, and reclaimed 69,808 bytes in
152 ms. Rail pacing totals 183 gaps above 200 ms, twenty-two above 500 ms,
and seventeen above 1,000 ms (1,400 ms maximum). This remains candidate-only
evidence pending matched physical A/B.

At 07:26:10 UTC, the candidate capture remained live with 711 successful
presentations, 435 successful fetches, and 337 MQTT poll summaries. An
eighteenth one-second-plus gap occurred at 07:25:26 (1,140 ms) after a 647 ms
cold rail build with a 309,392-byte heap drop; scene-ready-to-first-refresh
was 697 ms and refresh took 28 ms. Critical-heap collections during rail
motion at 07:25:42 and 07:26:09 took 127 and 126 ms and coincided with 321
and 315 ms gaps. Rail pacing totals 189 gaps above 200 ms, twenty-three above
500 ms, and eighteen above 1,000 ms; maximum remains 1,400 ms. No error
markers appeared. These candidate-only stalls do not establish regression;
matched physical A/B remains pending.

At 07:36:27 UTC, the candidate capture remained live with 732 successful
presentations, 449 successful fetches, and 347 MQTT poll summaries. Another
one-second-plus gap occurred at 07:36:08 (1,029 ms) immediately after a cold
rail build that took 535 ms and dropped free heap by 230,368 bytes; the first
refresh began 584 ms after build start and took 29 ms. Two subsequent rail
gaps were 285 and 222 ms. A critical-heap collection during rail motion at
07:36:26 took 127 ms, raised free heap from 191,952 to 1,162,592 bytes, and
coincided with a 335 ms frame gap. Rail pacing totals 195 gaps above 200 ms,
twenty-four above 500 ms, and nineteen above 1,000 ms; maximum remains
1,400 ms. No `Traceback`, `ERROR`, or `FAIL` markers appeared. This is
candidate-only evidence and does not establish regression without matched
physical control; the owner-directed A/B remains pending.

Follow-up at 07:38:39 UTC: the live candidate capture had 736 successful
presentations, 451 successful fetches, and 349 MQTT poll summaries. A
critical-heap collection during rail motion at 07:36:52 took 127 ms, raising
free heap from 195,312 to 1,162,592 bytes, and coincided with a 313 ms frame
gap. No `Traceback`, `ERROR`, or `FAIL` markers appeared. Rail pacing now
totals 197 gaps above 200 ms, twenty-four above 500 ms, and nineteen above
1,000 ms (1,400 ms maximum). This remains candidate-only evidence pending
matched physical control.

At 07:39:45 UTC, the capture had 740 successful presentations, 453
successful fetches, and 350 MQTT poll summaries. Two consecutive maintenance
collections at 07:38:45 and 07:39:04 reclaimed 878,848 and 682,528 bytes in
153 ms each, with no scene evictions. Free heap after collection was 1,158,336
and 1,158,448 bytes; both values remain within the full soak's observed
post-GC range of 1,051,504–1,198,352 bytes across 504 records. The latest
inventory returned to 1,196 display objects and 41,292 bytes of bitmap
payload, consistent with earlier candidate inventories. This distinguishes
large transient allocations from retained heap for these samples; it is still
candidate-only evidence and does not provide the matched baseline comparison.

At 07:47:17 UTC, the live candidate capture had 753 successful presentations,
462 successful fetches, and 358 MQTT poll summaries. A twentieth
one-second-plus rail gap occurred at 07:46:07 (1,099 ms) after a 590 ms cold
rail build with a 263,568-byte heap drop; scene-ready-to-first-refresh was
639 ms and refresh took 31 ms. Critical-heap collections during rail motion
at 07:46:26 and 07:46:52 took 128 and 127 ms and coincided with 316 and 317
ms gaps. Rail pacing totals 203 gaps above 200 ms, twenty-five above 500 ms,
and twenty above 1,000 ms; maximum remains 1,400 ms. No error markers
appeared. These are candidate-only observations and do not establish
regression; matched physical A/B remains pending.

Follow-up at 07:56:40 UTC: the candidate capture had 772 successful
presentations, 473 successful fetches, and 367 MQTT poll summaries. A cold
rail build at 07:56:06 took 501 ms with a 203,056-byte heap drop; first refresh
began 549 ms after build start and took 28 ms. The next frame gap was 991 ms,
followed by 222 ms. A critical-heap collection during rail motion at 07:56:28
took 129 ms, raised free heap from 191,200 to 1,160,656 bytes, and coincided
with a 319 ms gap; another 274 ms gap followed at 07:56:37. Rail pacing totals
207 gaps above 200 ms, twenty-six above 500 ms, and twenty above 1,000 ms;
maximum remains 1,400 ms. No error markers appeared. These candidate-only
events do not establish regression without matched physical control.

At 07:58:00 UTC, the candidate capture had 774 successful presentations,
475 successful fetches, and 368 MQTT poll summaries. A critical-heap
collection during rail motion at 07:56:53 took 130 ms, raised free heap from
194,832 to 1,160,512 bytes, and coincided with a 320 ms frame gap. Rail
pacing now totals 208 gaps above 200 ms, twenty-six above 500 ms, and twenty
above 1,000 ms; maximum remains 1,400 ms. No error markers appeared. This
candidate-only event does not establish regression without matched physical
control.

At 08:08:15 UTC, the capture had 796 successful screen presentations, 488
successful fetches, and 379 MQTT poll summaries. Across 542 maintenance
collections since 01:46:04, post-GC free heap ranged from 1,051,504 to
1,198,352 bytes (median 1,161,256). This candidate-only repeated-cycle sample
does not replace an identical-workload baseline. Rail pacing totals 214 gaps above 200 ms, 27
above 500 ms, and 21 above 1,000 ms, with a 1,400 ms maximum. The latest
one-second-plus gap was 1,077 ms at 08:07:04 after a cold rail rebuild; the
rebuild took 585 ms and dropped free heap by 265,392 bytes, scene-ready-to-first
refresh was 634 ms, and first refresh took 28 ms. Critical motion collections
at 08:07:22 and 08:07:48 each took 128 ms and coincided with 321 ms and 318 ms
gaps. The latest display inventory was 1,232 objects
and 41,740 bitmap payload bytes. No error markers appeared. These candidate
measurements do not establish a regression or improvement without matched
physical control.

Follow-up at 08:18:48 UTC: the capture had 817 successful screen
presentations, 502 successful fetches, and 389 MQTT poll summaries. Two
critical-heap collections during rail motion occurred 26 seconds apart:
08:17:26 (126 ms, 192,784 to 1,168,032 bytes free; 319 ms frame gap) and
08:17:52 (124 ms, 195,712 to 1,167,872 bytes free; 316 ms frame gap). Rail
totals are 220 gaps above 200 ms, 28 above 500 ms, and 22 above 1,000 ms
(1,400 ms maximum). Across 559 maintenance collections, post-GC free heap
ranged from 1,051,504 to 1,198,352 bytes (median 1,160,928); the latest
sample was 1,144,432 bytes. The latest display inventory was 1,228 objects
and 42,396 bitmap payload bytes. No error markers appeared. The recurring
motion-GC stalls remain candidate-only observations pending matched control.

At 08:21:45 UTC, the capture had 824 successful screen presentations, 507
successful fetches, and 392 MQTT poll summaries. The display inventory had
565 snapshots with 1,125–1,275 unique objects (median 1,192); hourly median
object counts rose from 1,149 in the first hour to 1,226 in the latest
partial hour. Median bitmap payload by hour was 38,132, 39,824, 41,040,
41,236, 41,936, 42,272, and 41,628 bytes. Lifecycle diagnostics currently
report 15 retained owners, 12 cumulative evictions, and one or two builds per
report interval. Object count and bitmap payload vary with screen mix and do
not measure total heap; the upward object-count trend merits continued
observation and is not enough to establish a leak. No error markers appeared.

The inventory count varies with the active screen independently of bitmap
payload: while Today was ending at 08:25:43, inventory was 1,195 objects and
42,312 bitmap payload bytes; after the rotation into Electricity, the 08:27:06
inventory was 1,263 objects and 37,888 payload bytes. The 08:27:05 maintenance
collection reclaimed 741,616 bytes and returned free heap to 1,156,208 bytes.
This paired candidate observation confirms that display-object count alone
cannot be treated as retained memory in bytes.

At 08:29:05 UTC, the capture had 837 successful screen presentations, 515
successful fetches, and 399 MQTT poll summaries. A further cold rail build at
08:27:47 took 530 ms and dropped free heap by 226,832 bytes; first refresh
began after 578 ms and took 29 ms. The following frame gap was 1,045 ms at
08:27:48. Rail totals rose to 228 gaps above 200 ms, 29 above 500 ms, and 23
above 1,000 ms (1,400 ms maximum). Across 573 maintenance collections,
post-GC free heap ranged 1,051,504–1,198,352 bytes (median 1,160,416; latest
1,159,728). No error markers appeared. This repeated cold-path stall is
candidate-only evidence; the matched control is still required to determine
whether it is a regression.

At 08:11:12 UTC, the same capture had 801 successful screen presentations,
493 successful fetches, and 382 MQTT poll summaries. The post-GC heap sample
grew to 549 collections; its overall median was 1,161,072 bytes. Hourly
medians since capture start were 1,188,672, 1,177,144, 1,162,568, 1,157,600,
1,157,376, 1,153,040, and 1,152,104 bytes (the last is a partial hour). The
linear trend across all samples is about -6,003 bytes/hour. This is a modest
candidate-only decline that needs continued observation; screen mix and
warm-up variation prevent attributing it to retained-scene growth. The
matched workload comparison remains pending. Rail totals and maximum were
unchanged since 08:08:15, and no error markers appeared.

At 08:17:30 UTC, the candidate capture had 815 successful screen
presentations, 500 successful fetches, and 388 MQTT poll summaries. The
post-GC sample had 556 collections, a median of 1,160,936 bytes free, and a
latest value of 1,159,504 bytes. A cold rail rebuild at 08:17:06 took 638 ms
and dropped free heap by 300,400 bytes; the first refresh began 687 ms after
build start and took 29 ms. The next rail gap was 1,132 ms at 08:17:08.
Critical-heap GC during motion at 08:17:26 took 126 ms (192,784 to 1,168,032
bytes free) and coincided with a 319 ms frame gap; a 286 ms gap followed at
08:17:30. Rail totals are 218 gaps above 200 ms, 28 above 500 ms, and 22
above 1,000 ms (1,400 ms maximum). No error markers appeared. These are
candidate-only events and cannot establish regression without matched
physical control.

Follow-up at 08:31:57 UTC: the capture had 843 successful screen
presentations, 520 successful fetches, and 402 MQTT poll summaries. Two more
critical-heap collections during rail motion occurred 26 seconds apart:
08:28:08 (127 ms, 192,144 to 1,166,752 bytes free; 317 ms frame gap) and
08:28:34 (127 ms, 196,464 to 1,165,504 bytes free; 313 ms frame gap). Across
579 maintenance collections, post-GC free heap ranged 1,051,504–1,198,352
bytes (median 1,160,256; latest 1,157,824). Rail totals remain 228 gaps above
200 ms, 29 above 500 ms, and 23 above 1,000 ms (1,400 ms maximum). No error
markers appeared. These repeat the candidate's motion-GC pauses and do not
establish regression without matched control.

Across the 29 rail cold builds observed by 08:33 UTC, build duration ranged
from 308 to 908 ms (median 546 ms; mean 569 ms), and the median
scene-ready-to-first-refresh latency was 595 ms. For the latest twelve cold
builds, each was followed within about two seconds by a 991–1,149 ms frame
gap; eleven of those twelve gaps exceeded 1,000 ms. This repeated candidate
cold-path behavior leaves the no-significant-transition-penalty acceptance
gate unresolved. Without a matched baseline it is not yet evidence of a
regression, but it requires comparison before approval.

At 08:39:05 UTC, the capture had 857 successful screen presentations, 529
successful fetches, and 409 MQTT poll summaries. A cold rail build at
08:38:56 took 531 ms and dropped free heap by 221,776 bytes; first refresh
began after 580 ms and took 30 ms. The following frame gap was 1,024 ms at
08:38:57. Across 30 cold builds, duration ranged 308–908 ms (median 545 ms,
mean 568 ms); median scene-ready-to-first-refresh latency was 594 ms. The
latest nine builds were followed by 991–1,141 ms gaps, eight above 1,000 ms.
Rail totals are 229 gaps above 200 ms, 30 above 500 ms, and 24 above 1,000 ms
(1,400 ms maximum). Across 587 maintenance collections, post-GC free heap
ranged 1,051,504–1,198,352 bytes (median 1,160,128; latest 1,145,392). No
error markers appeared. These remain candidate-only observations pending
matched control.

At 08:47:22 UTC, the capture had 872 successful screen presentations, 540
successful fetches, and 418 MQTT poll summaries, with 600 maintenance
collections recorded. Overall post-GC free heap ranged 1,051,504–1,198,352
bytes (median 1,159,824; latest 1,144,288). The last two complete hourly
post-GC medians were 1,153,040 and 1,154,432 bytes, a small rebound after the
earlier decline. Over the same hours, median object count rose from 1,196 to
1,232 while median bitmap payload fell from 42,272 to 41,584 bytes; this
variation is consistent with screen-mix effects and is not byte-retention
proof. Rail totals remain 235 gaps above 200 ms, 30 above 500 ms, and 24 above
1,000 ms (1,400 ms maximum); latest >500 ms gap remains 1,024 ms at 08:38:57.
No error markers appeared.

Follow-up at 08:41:42 UTC: the capture had 862 successful screen
presentations, 533 successful fetches, and 412 MQTT poll summaries. Two more
critical-heap collections during rail motion occurred 26 seconds apart at
08:39:17 and 08:39:43; each took 129 ms and coincided with 323 ms and 318 ms
frame gaps. Across 592 maintenance collections, post-GC free heap ranged
1,051,504–1,198,352 bytes (median 1,160,080; latest 1,158,960). Rail totals
remain 235 gaps above 200 ms, 30 above 500 ms, and 24 above 1,000 ms (1,400
ms maximum). No error markers appeared. This repeats the candidate's motion
GC pauses; matched control remains necessary to determine regression.

At 08:51:13 UTC, the capture had 879 successful screen presentations, 546
successful fetches, and 422 MQTT poll summaries. A cold rail build at
08:50:37 took 656 ms and dropped free heap by 314,832 bytes; first refresh
began after 705 ms and took 28 ms. The next frame gap was 1,149 ms at 08:50:37.
Across 31 cold builds, duration ranged 308–908 ms (median 546 ms, mean 570
ms); median scene-ready-to-first-refresh latency was 595 ms. The latest ten
builds were followed by 991–1,149 ms gaps, nine above 1,000 ms. Rail totals
are 241 gaps above 200 ms, 31 above 500 ms, and 25 above 1,000 ms (1,400 ms
maximum). Across 606 maintenance collections, post-GC free heap ranged
1,051,504–1,198,352 bytes (median 1,159,752; latest 1,162,800). No error
markers appeared. Candidate-only evidence; matched control remains pending.

Follow-up at 08:54:05 UTC: the capture had 884 successful screen
presentations, 550 successful fetches, and 424 MQTT poll summaries. Further
critical-heap collections during rail motion occurred 25 seconds apart at
08:50:55 (129 ms, 193,136 to 1,157,520 bytes free; 321 ms frame gap) and
08:51:20 (128 ms, 196,032 to 1,156,240 bytes free; 328 ms frame gap). Across
611 maintenance collections, post-GC free heap ranged 1,051,504–1,198,352
bytes (median 1,159,712; latest 1,153,776). Rail totals remain 241 gaps above
200 ms, 31 above 500 ms, and 25 above 1,000 ms (1,400 ms maximum). No error
markers appeared. Candidate-only; matched control remains pending.

At 09:11:23 UTC, the capture had 921 successful screen presentations, 572
successful fetches, and 442 MQTT poll summaries. A cold rail build at
09:11:09 took 594 ms and dropped free heap by 269,824 bytes; first refresh
began after 643 ms and took 27 ms. The following frame gap was 1,085 ms at
09:11:10. Across 33 cold builds, duration ranged 308–908 ms (median 546 ms,
mean 570 ms); median scene-ready-to-first-refresh latency was 595 ms. The
latest twelve builds were followed by 991–1,149 ms gaps, eleven above 1,000
ms. Rail totals are 250 gaps above 200 ms, 33 above 500 ms, and 27 above
1,000 ms (1,400 ms maximum). Across 634 maintenance collections, post-GC
free heap ranged 1,051,504–1,198,352 bytes (median 1,159,464; latest
1,147,360). No errors appeared. Candidate-only; matched control remains
pending.

Follow-up at 09:14:10 UTC: the capture had 926 successful screen
presentations, 576 successful fetches, and 444 MQTT poll summaries. Critical-
heap collections during rail motion at 09:11:28 (130 ms, 194,112 to 1,156,624
bytes free) and 09:11:54 (129 ms, 192,496 to 1,156,624 bytes free) occurred
26 seconds apart and coincided with 314 ms and 320 ms frame gaps. Across 640
maintenance collections, post-GC free heap ranged 1,051,504–1,198,352 bytes
(median 1,159,304; latest 1,148,688). Rail totals remain 253 gaps above
200 ms, 33 above 500 ms, and 27 above 1,000 ms (1,400 ms maximum). No errors.
Candidate-only; matched control remains pending.

At 09:02:21 UTC, the capture had 901 successful screen presentations, 560
successful fetches, and 433 MQTT poll summaries. A cold rail build at
09:01:42 took 541 ms and dropped free heap by 233,200 bytes; first refresh
began after 588 ms and took 31 ms. The following frame gap was 1,060 ms at
09:01:43. A critical-heap collection during rail motion at 09:02:02 took
125 ms (193,856 to 1,161,776 bytes free) and coincided with a 316 ms frame
gap. Across 32 cold builds, duration ranged 308–908 ms (median 545 ms, mean
569 ms); median scene-ready-to-first-refresh latency was 594 ms. The latest
11 builds were followed by 991–1,149 ms gaps, ten above 1,000 ms. Rail totals
are 247 gaps above 200 ms, 32 above 500 ms, and 26 above 1,000 ms (1,400 ms
maximum). Across 622 maintenance collections, post-GC free heap ranged
1,051,504–1,198,352 bytes (median 1,159,632; latest 1,135,184). No errors.
Candidate-only; matched control remains pending.

Follow-up at 09:04:41 UTC: the capture had 906 successful screen
presentations, 564 successful fetches, and 435 MQTT poll summaries. A
critical-heap collection during rail motion at 09:02:26 took 126 ms (195,024
to 1,160,384 bytes free); the following frame gap was 314 ms at 09:02:27.
This was 24 seconds after the 09:02:02 motion collection. Across 627
maintenance collections, post-GC free heap ranged 1,051,504–1,198,352 bytes
(median 1,159,520; latest 1,151,008). Rail totals remain 247 gaps above
200 ms, 32 above 500 ms, and 26 above 1,000 ms (1,400 ms maximum). No error
markers appeared. Candidate-only; matched control remains pending.

At 09:21:43 UTC, the 2-bit candidate-only capture had 942 successful screen
presentations across all 16 configured screen kinds, 585 successful HTTP
fetches, and 452 MQTT poll summaries. The sample includes the paired rail,
bus, Scouts, and HP printer flash paths. One MQTT disconnect was logged at
04:07:41 (`MMQTTException`); the board resubscribed at 04:07:44. MQTT poll
summaries report zero connection failures. This establishes recovery in this
capture, not the cause or whether messages were missed. Two timer snapshots
were rejected as out of order at 04:07:42; no causal relationship is assumed.

A cold rail build at 09:20:39 took 600 ms and reduced free heap by 275,632
bytes (1,175,504 to 899,872). The first refresh began 649 ms after build
start and took 30 ms; the frame gap at 09:20:40 was 1,095 ms. Across 34 cold
rail builds, duration ranged 308–908 ms (median 565.5 ms, mean 571 ms); the
first-refresh latency ranged 356–956 ms (median 614.5 ms). A critical-heap
collection during rail motion at 09:20:59 took 127 ms (194,048 to 1,166,384
bytes free) and coincided with a 322 ms frame gap. Another at 09:21:24 took
127 ms (191,872 to 1,164,992 bytes free) and coincided with a 317 ms gap, 25
seconds later. Across 649 maintenance collections, post-GC free heap ranged
1,051,504–1,198,352 bytes (median 1,159,184; latest 1,158,864). Display
object counts ranged 1,125–1,277 and Bitmap payload ranged 33,568–43,168
bytes; the latest sample was 1,232 objects and 42,408 payload bytes. Rail
totals are 259 gaps above 200 ms, 34 above 500 ms, and 28 above 1,000 ms
(1,400 ms maximum). No traceback, ERROR, or FAIL markers appeared. This is
candidate-only soak evidence: it verifies mixed-screen runtime coverage and
records the recurring cold-build and motion-GC pauses, but does not establish
improvement or regression without the matched control. Matched A/B remains
pending per owner instruction.

Follow-up at 09:23:53 UTC: the live capture had 948 successful presentations,
588 successful HTTP fetches, and 454 MQTT poll summaries, with no additional
rail frame-gap records since 09:21:34. During this interval, a maintenance
collection at 09:23:18 started with 243,184 bytes free and reclaimed 915,360
bytes in 153 ms, ending at 1,158,544 bytes free. A later inventory at
09:23:19 reported 1,232 display objects and 42,408 Bitmap payload bytes.
Across 653 maintenance collections, post-GC free heap ranged 1,051,504–
1,198,352 bytes (median 1,159,008; latest 1,158,048). This records a large
transient allocation interval in the candidate soak; it does not identify a
cause or substitute for the matched retained-heap comparison. No Traceback,
ERROR, or FAIL markers appeared. Candidate-only; matched A/B remains pending.

At 09:38:34 UTC, the capture had 978 successful presentations, 605
successful fetches, and 469 MQTT poll summaries. The heap trace at 09:37:23,
while Electricity was active, recorded 194,064 bytes free. The fetch GC at
09:37:58 then reported 1,149,744 bytes free; the next maintenance collection
at 09:38:00 returned 1,157,728 bytes, and the 09:38:31 collection returned
1,142,336 bytes. Across 672 maintenance collections, post-GC heap ranged
1,051,504–1,198,352 bytes (median 1,158,872; latest 1,142,336). Inventory
counts ranged 1,125–1,277 objects and 33,568–43,168 Bitmap payload bytes;
the latest was 1,228 objects and 41,820 payload bytes. Rail totals remain
266 gaps above 200 ms, 35 above 500 ms, and 29 above 1,000 ms (1,400 ms
maximum); no new rail gap after 09:31:02. No Traceback, ERROR, or FAIL
markers appeared. Candidate-only; this does not establish matched retained
heap or a cause for the transient low-water observation.

At 09:30:01 UTC, the capture had 960 successful presentations, 595
successful fetches, and 460 MQTT poll summaries. A maintenance collection at
09:29:26, while the HP printer screen was active, started at 330,656 bytes
free and reclaimed 828,432 bytes in 153 ms (1,159,088 bytes free afterward).
The following inventory was 1,232 display objects and 42,408 Bitmap payload
bytes. Across 661 maintenance collections, post-GC free heap ranged
1,051,504–1,198,352 bytes (median 1,158,960; latest 1,157,232). Rail totals
remain 259 gaps above 200 ms, 34 above 500 ms, and 28 above 1,000 ms; no new
rail gap was recorded after 09:21:34. No Traceback, ERROR, or FAIL markers
appeared. This is another candidate-only transient-memory observation, not
the matched retained-heap comparison; matched A/B remains pending.

Follow-up at 09:31:46 UTC: the capture had 963 successful presentations,
597 successful fetches, and 462 MQTT poll summaries. Another cold rail build
at 09:30:09 took 534 ms and dropped free heap by 229,312 bytes; first refresh
began after 583 ms and took 30 ms. The following frame gap was 1,079 ms.
Critical-heap collections during rail motion at 09:30:29 (128 ms, 192,832 to
1,165,504 bytes free) and 09:30:55 (127 ms, 196,192 to 1,165,504 bytes free)
were 26 seconds apart and coincided with 321 ms and 316 ms frame gaps.
Across 35 cold builds, duration ranged 308–908 ms (median 546 ms, mean 570
ms); first-refresh latency ranged 356–956 ms (median 595 ms). Across 664
maintenance collections, post-GC free heap ranged 1,051,504–1,198,352 bytes
(median 1,158,960; latest 1,157,280). Rail totals are 266 gaps above 200 ms,
35 above 500 ms, and 29 above 1,000 ms (1,400 ms maximum). No Traceback,
ERROR, or FAIL markers appeared. Candidate-only; matched A/B remains pending.

At 09:40:07 UTC, the capture had 981 successful presentations, 606
successful fetches, and 470 MQTT poll summaries. A cold rail build at
09:39:02 took 530 ms and reduced free heap by 224,768 bytes; first refresh
began after 578 ms and took 30 ms. The following frame gap was 1,021 ms.
Critical-heap collections during rail motion at 09:39:23 and 09:39:48 each
took 125 ms (195,056 to 1,165,616 bytes free; 192,656 to 1,165,472 bytes
free) and coincided with 316 ms and 315 ms frame gaps. Across 36 cold builds,
duration ranged 308–908 ms (median 545 ms, mean 569 ms); first-refresh
latency ranged 356–956 ms (median 594 ms). Across 674 maintenance
collections, post-GC heap ranged 1,051,504–1,198,352 bytes (median
1,158,872; latest 1,158,592). Rail totals are 273 gaps above 200 ms, 36
above 500 ms, and 30 above 1,000 ms (1,400 ms maximum). No Traceback, ERROR,
or FAIL markers appeared. Candidate-only; matched A/B remains pending.

Eight-hour soak checkpoint at 09:46:05 UTC: the candidate had 995 successful
presentations, 614 successful fetches, and 476 MQTT poll summaries. Across
683 maintenance collections, post-GC free heap ranged 1,051,504–1,198,352
bytes (median 1,158,736; latest 1,154,416). Display inventory ranged
1,125–1,277 objects and 33,568–43,168 Bitmap payload bytes; the latest was
1,232 objects and 41,764 payload bytes. Rail totals were 273 gaps above
200 ms, 36 above 500 ms, and 30 above 1,000 ms (1,400 ms maximum); the most
recent >500 ms gap remained the 1,021 ms cold-build gap at 09:39:03. No
Traceback, ERROR, or FAIL markers appeared. Candidate-only; matched physical
A/B remains pending per owner instruction.

At 09:48:36 UTC, the capture reached 1,000 successful presentations across
the mixed rotation, with 617 successful fetches and 479 MQTT poll summaries.
A cold rail build at 09:48:34–35 took 592 ms and reduced free heap by 266,480
bytes; first refresh began 643 ms after build start and took 27 ms. The
following rail frame gap was 1,099 ms. Across 37 cold builds, duration ranged
308–908 ms (median 546 ms, mean 570 ms); first-refresh latency ranged
356–956 ms (median 595 ms). Rail totals are 274 gaps above 200 ms, 37 above
500 ms, and 31 above 1,000 ms (1,400 ms maximum). Across 686 maintenance
collections, post-GC free heap ranged 1,051,504–1,198,352 bytes (median
1,158,696; latest 1,139,616). No Traceback, ERROR, or FAIL markers appeared.
Candidate-only; matched A/B remains pending per owner instruction.

## Owner-waived overnight capture conclusion and board handover

The owner waived the 24-hour duration requirement in the PR #407 review
comment and requested a safe board handover for #408. The read-only serial
capture started at 01:45:46 UTC and ended at the final maintenance checkpoint
at 09:57:08 UTC on 2026-12-29 (8 h 11 min 22 s). Only the serial-follow
process was interrupted; no firmware upload, reset, or board-local setting
change was performed when handing the board over.

The final log had 1,017 successful presentations across all 16 configured
screen kinds: Today 180, dad joke 137, football 96, electricity 52, bus
departures 51, weekly weather 51, bus intro 50, steam-train intro 50, sunrise
and sunset 50, HP printer 49, rail 49, weather today 49, Scouts next events
49, calendar 48, Scouts intro 48, and HP printer flash 8. There were 628
successful fetches and 487 MQTT poll summaries. One MQTT disconnect was
logged at 04:07:41 and subscriptions were restored at 04:07:44; summary
records had zero connection failures. Two timer snapshots were rejected as
out of order. No Traceback, ERROR, or FAIL markers occurred.

Across 699 maintenance collections, post-GC free heap ranged 1,051,504–
1,198,352 bytes (median 1,158,480; latest 1,152,704). Full-hour post-GC
medians declined from 1,188,464 bytes in hour 1 to 1,152,024 in hour 8; the
partial ninth-hour median was 1,153,128. The capture's display inventory
ranged 1,125–1,277 objects and 33,568–43,168 Bitmap payload bytes (latest
1,260 objects / 37,760 payload bytes). These candidate-only observations
show the transient and post-GC ranges; without matched master data they do
not establish a memory improvement, leak, or regression.

Rail pacing recorded 281 gaps above 200 ms, 37 above 500 ms, and 31 above
1,000 ms (1,400 ms maximum). Thirty-seven cold builds took 308–908 ms
(median 546 ms, mean 570 ms); first-refresh latency was 356–956 ms (median
595 ms). The final >500 ms gap was 1,099 ms at 09:48:35 after a 592 ms cold
build. These recurring candidate-only cold-build and motion-GC stalls remain
unresolved against matched master because the owner has kept the matched A/B
pending.

The deployed #407 candidate was code commit `16fa2b2`; its deployment
verified all 38 application files by SHA-256, without uploading the
board-local `settings_local.py`. Board-local configuration was read as
`MATRIX_BIT_DEPTH=2` and preset B8; the MatrixPortal source retains
`doublebuffer=True` and native 256×32 configuration. There is, however, a
file/runtime discrepancy to resolve before using the board for matched
measurements: a PR #408 read-only comment at 09:47 reports that on-board
`display.py`, `queue_display.py`, and `code.py` match `b88158a`, while the
captured serial log continued to emit `SCENE DISPLAY MEMORY` instrumentation
after that check; this marker is absent from `b88158a` and present in the
#407 candidate. The capture stop did not reset or rewrite the board. Re-upload
and SHA-256 verify #408
before its matched run; do not infer its baseline from this #407 capture.

After #408 validation, restore #407 from this worktree's branch
`codex/issue-404-performance-phase2` (current docs head `0b5bb50`, firmware code
`16fa2b2`) using the upload script's staged-file SHA-256 verification:

```sh
cd /home/windsor/github/.worktrees/led-issue-404
python3 scripts/upload-firmware-wifi.py \
  --host "$BOARD_HOST" \
  --password-stdin \
  --pause-before-upload \
  --resume-after-upload
```

Set `BOARD_HOST` to the assigned board LAN host and supply the Web Workflow
password through stdin. The staging allowlist does not include
`settings_local.py`, so the verified board-local 2-bit/B8 setting is
preserved. PR #407 remains draft; matched 2-bit memory/performance,
visual-parity, and combined #408/#407 regression gates remain open.
