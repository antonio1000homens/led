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
  totals, and the reason at eviction or at most once per minute.

The retained owner inventory is explicit in `MatrixDisplay.evict_inactive_scenes`:

| Owner | Eviction condition |
| --- | --- |
| Todoist/calendar scene and row, clock, weather references | No scheduled Todoist or Cubs calendar screen |
| Rail scenes and presentation fields | No scheduled rail screen; existing discard guard protects a visible root |
| Weather scene dictionary | Per weather kind is no longer schedule eligible |
| Football slots and ball poses | No scheduled or pinned live football screen; both slots stay together while active |
| Football event scene | No scheduled or pinned football event |
| Timer scene, countdown bitmap, markers, and actors | No scheduled or pinned Alexa timer |
| Steam train/bus intro groups | Neither the intro nor its paired departures screen is eligible |
| Christmas tracker and intro | Neither paired kind is eligible |
| Scouts intro and events | Neither paired kind is eligible |
| Sun, bin, novelty, and flash groups | Their screen kind is no longer active at maintenance |
| Brightness overlay parent | Moves with the newly presented root; it does not retain the prior root |

Single-root static scenes and the currently displayed root remain owned until a
later presentation replaces them. Display snapshots and external payloads are
not expired by this renderer lifecycle.

## Physical board observation

A read-only 30-second serial capture was made on 2026-12-28. Remote SHA-256
readback matched the current master files:

| File | SHA-256 |
| --- | --- |
| `code.py` | `6128d3f244df2d9bb287ee9c77cc82a5fdf1c45cc7e76b97aa52dae23f9408bc` |
| `display.py` | `7aa9914adeb274b4a656fadcacba65df891212707b2c95d9deb8ba2b4ed75854` |
| `matrix_config.py` | `03fcbaa97c5a17004a7977a70fe8a0c9a9068ac8cd363e8f1bb14d10bd67a03d` |

The board-local configuration reports `MATRIX_BIT_DEPTH=1`, `B8`, and the
`baseline` animation profile. The issue's target is 2-bit, so these observations
are not a matched target baseline and cannot establish improvement. The capture
included football and Today screens, an HTTP fetch, and a settled football GC;
it did not exercise every candidate screen or a controlled identical payload.
No board settings or firmware were changed.

## Verification state

- Deterministic renderer tests cover exact icon pixels, palette and position,
  shared object identity, cache bounds, lifecycle pins/pairs, and football
  clock/score updates.
- Full repository tests, CircuitPython compilation, and firmware staging are
  recorded in the candidate's verification output (888 tests passed in the
  latest full run).
- Matched physical 2-bit before/after heap, latency, frame-gap, refresh,
  MQTT/HTTP, visual, mixed-screen soak, and 24-hour soak evidence remain
  pending. The board must be in the issue's 2-bit configuration before such a
  comparison; this candidate does not change board-local settings.
