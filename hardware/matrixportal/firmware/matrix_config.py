"""Non-user-tunable timing limits for the four-panel MatrixPortal S3."""

# Issue #70 hardware experiment.
#
# The local board agent only needs to change this ONE value between runs,
# upload the branch to CIRCUITPY, and capture serial output:
#
#   A7 / A8 / A10 = current target-FPS refresh control
#   B7 / B8 / B10 / B12 = immediate refresh + application-owned pacing
#   C7 / C8 / C10 / C15 = CircuitPython auto-refresh + application cadence
# C15 isolates auto-refresh at the live departures calling-at cadence.
MATRIX_EXPERIMENT_PRESET = "B8"
# Keep rail presentation on the known-stable application-owned refresh path.
# The asynchronous experiment caused visible calling-at frame stalls when the
# animation mutated the scene while CircuitPython refreshed independently.
MATRIX_RAIL_AUTO_REFRESH_EXPERIMENT = False
MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT = False
# The retained hidden rail scene reduced transition build time but left roughly
# 400 KB less free heap on the next departures pass, causing extra collections
# while the calling-at text was moving. Build at handoff with GC already at the
# boundary so the animation has more headroom.
MATRIX_RAIL_PREBUILD_EXPERIMENT = False
# The compact static-row bitmap is the accepted renderer for the measured
# ten-service feed; set False in settings_local.py to restore legacy labels.
MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT = True
MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES = 1024 * 1024
MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES = 512 * 1024
try:
    import settings_local as _rail_gc_settings_local
    MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT = bool(
        getattr(
            _rail_gc_settings_local,
            "MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT",
            MATRIX_RAIL_POST_BUILD_GC_EXPERIMENT,
        )
    )
    MATRIX_RAIL_PREBUILD_EXPERIMENT = bool(
        getattr(
            _rail_gc_settings_local,
            "MATRIX_RAIL_PREBUILD_EXPERIMENT",
            MATRIX_RAIL_PREBUILD_EXPERIMENT,
        )
    )
    MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT = bool(
        getattr(
            _rail_gc_settings_local,
            "MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT",
            MATRIX_RAIL_STATIC_ROW_BITMAP_EXPERIMENT,
        )
    )
    MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES = int(
        getattr(
            _rail_gc_settings_local,
            "MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES",
            MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES,
        )
    )
    MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES = int(
        getattr(
            _rail_gc_settings_local,
            "MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES",
            MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES,
        )
    )
except ImportError:
    pass
if MATRIX_RAIL_PREBUILD_MIN_FREE_BYTES < 0 or MATRIX_RAIL_PREBUILD_MAX_SCENE_BYTES < 0:
    raise ValueError("Rail prebuild memory limits must not be negative")
try:
    import settings_local as _preset_settings_local
    MATRIX_EXPERIMENT_PRESET = getattr(
        _preset_settings_local,
        "MATRIX_EXPERIMENT_PRESET",
        MATRIX_EXPERIMENT_PRESET,
    )
except ImportError:
    pass

_MATRIX_EXPERIMENT_PRESETS = {
    "A7": ("target_fps", 7, 7.0),
    "A8": ("target_fps", 8, 8.0),
    "A10": ("target_fps", 10, 10.0),
    "B7": ("immediate", 7, 7.0),
    "B8": ("immediate", 8, 8.0),
    "B10": ("immediate", 10, 10.0),
    # B12 intentionally increases animation cadence without increasing text
    # travel speed, isolating smoothness from readability/speed changes.
    "B12": ("immediate", 12, 8.0),
    "C7": ("auto_refresh", 7, 7.0),
    "C8": ("auto_refresh", 8, 8.0),
    "C10": ("auto_refresh", 10, 10.0),
    "C15": ("auto_refresh", 15, 8.0),
}

try:
    (
        MATRIX_PRESENTATION_MODE,
        MATRIX_REFRESH_FPS,
        TODOIST_MARQUEE_SPEED,
    ) = _MATRIX_EXPERIMENT_PRESETS[MATRIX_EXPERIMENT_PRESET]
except KeyError:
    raise ValueError("Unknown MATRIX_EXPERIMENT_PRESET: {}".format(MATRIX_EXPERIMENT_PRESET))

# Two bits per RGB channel are the default for enhanced imagery. This remains
# one board-level Protomatter setting; settings_local.py can select 1 to retain
# the original palette and lower-depth fallback across the full panel chain.
MATRIX_BIT_DEPTH = 2
try:
    import settings_local as _bit_depth_settings_local
    MATRIX_BIT_DEPTH = int(getattr(
        _bit_depth_settings_local, "MATRIX_BIT_DEPTH", MATRIX_BIT_DEPTH
    ))
except ImportError:
    pass
if MATRIX_BIT_DEPTH not in (1, 2):
    raise ValueError("MATRIX_BIT_DEPTH must be 1 or 2")
# Temporary diagnostic: show a numbered counter on darker two-bit RGB colours.
MATRIX_DIAGNOSTIC_COLOR_COUNTER = False
# Expensive retained-scene owner and display-object inventories are opt-in.
# Lightweight scene heap and rail timing/GC counters remain enabled for matched
# production comparisons.
MATRIX_SCENE_DIAGNOSTICS_ENABLED = False
try:
    import settings_local as _scene_diagnostics_settings_local
    MATRIX_SCENE_DIAGNOSTICS_ENABLED = bool(getattr(
        _scene_diagnostics_settings_local,
        "MATRIX_SCENE_DIAGNOSTICS_ENABLED",
        MATRIX_SCENE_DIAGNOSTICS_ENABLED,
    ))
except ImportError:
    pass
# Keep MQTT active during this comparison run on normal screens.
MATRIX_MQTT_TEMPORARILY_DISABLED = False
TODOIST_MARQUEE_PAUSE_SECONDS = 1.5
# Use the speed delivered in the screen payload. A board-local override here
# would silently defeat the Departures configuration and make long station
# lists appear extremely sluggish.
CALLING_SCROLL_SPEED_OVERRIDE = None

# Issue #91/#94 adaptive partial-scene cadence. These are animation update
# cadences, not framebuffer refresh modes; Mode B remains the presentation
# strategy and only changed persistent-scene state is presented.
TODOIST_MARQUEE_FPS = 8
TODOIST_PAGE_SLIDE_FPS = 12
HEADER_SLIDE_FPS = 12
DEPARTURES_CALLING_FPS = 12
WEATHER_SUN_SLIDE_FPS = MATRIX_REFRESH_FPS

# Keep the experiment profiles in one table so cadence comparisons cannot
# accidentally change animation speed or the lower-level presentation mode.
# ``baseline`` is the production control. The other profiles are opt-in board
# experiments for issue #94.
MATRIX_ANIMATION_PROFILES = {
    "baseline": {
        "todoist_marquee": MATRIX_REFRESH_FPS,
        "todoist_page_slide": MATRIX_REFRESH_FPS,
        "header_slide": MATRIX_REFRESH_FPS,
        "departures_calling": MATRIX_REFRESH_FPS,
        "steam_train": MATRIX_REFRESH_FPS,
        "queue_rows": MATRIX_REFRESH_FPS,
        "weather_sun_slide": WEATHER_SUN_SLIDE_FPS,
        "christmas_tracker": MATRIX_REFRESH_FPS,
        "football_goal": 4,
        "football_entry": MATRIX_REFRESH_FPS,
    },
    "adaptive": {
        "todoist_marquee": TODOIST_MARQUEE_FPS,
        "todoist_page_slide": TODOIST_PAGE_SLIDE_FPS,
        "header_slide": HEADER_SLIDE_FPS,
        "departures_calling": DEPARTURES_CALLING_FPS,
        "steam_train": DEPARTURES_CALLING_FPS,
        "queue_rows": MATRIX_REFRESH_FPS,
        "weather_sun_slide": WEATHER_SUN_SLIDE_FPS,
        "christmas_tracker": MATRIX_REFRESH_FPS,
        "football_goal": 4,
        "football_entry": DEPARTURES_CALLING_FPS,
    },
    "departures_12": {
        "todoist_marquee": MATRIX_REFRESH_FPS,
        "todoist_page_slide": MATRIX_REFRESH_FPS,
        "header_slide": MATRIX_REFRESH_FPS,
        "departures_calling": DEPARTURES_CALLING_FPS,
        "steam_train": MATRIX_REFRESH_FPS,
        "queue_rows": MATRIX_REFRESH_FPS,
        "weather_sun_slide": WEATHER_SUN_SLIDE_FPS,
        "christmas_tracker": MATRIX_REFRESH_FPS,
        "football_goal": 4,
        "football_entry": MATRIX_REFRESH_FPS,
    },
    "departures_15": {
        "todoist_marquee": MATRIX_REFRESH_FPS,
        "todoist_page_slide": MATRIX_REFRESH_FPS,
        "header_slide": MATRIX_REFRESH_FPS,
        "departures_calling": 15,
        "steam_train": MATRIX_REFRESH_FPS,
        "queue_rows": MATRIX_REFRESH_FPS,
        "weather_sun_slide": WEATHER_SUN_SLIDE_FPS,
        "christmas_tracker": MATRIX_REFRESH_FPS,
        "football_goal": 4,
        "football_entry": MATRIX_REFRESH_FPS,
    },
    "transition_15": {
        "todoist_marquee": TODOIST_MARQUEE_FPS,
        "todoist_page_slide": 15,
        "header_slide": 15,
        "departures_calling": DEPARTURES_CALLING_FPS,
        "steam_train": MATRIX_REFRESH_FPS,
        "queue_rows": MATRIX_REFRESH_FPS,
        "weather_sun_slide": WEATHER_SUN_SLIDE_FPS,
        "christmas_tracker": MATRIX_REFRESH_FPS,
        "football_goal": 4,
        "football_entry": MATRIX_REFRESH_FPS,
    },
    "transition_20": {
        "todoist_marquee": TODOIST_MARQUEE_FPS,
        "todoist_page_slide": 20,
        "header_slide": 20,
        "departures_calling": DEPARTURES_CALLING_FPS,
        "steam_train": MATRIX_REFRESH_FPS,
        "queue_rows": MATRIX_REFRESH_FPS,
        "weather_sun_slide": WEATHER_SUN_SLIDE_FPS,
        "christmas_tracker": MATRIX_REFRESH_FPS,
        "football_goal": 4,
        "football_entry": MATRIX_REFRESH_FPS,
    },
}

# Use the historically stable 8 Hz Departures cadence as the default control.
MATRIX_ANIMATION_PROFILE = "baseline"
# Keep the lower train rows in the normal scrolling mode after the isolated
# calling-marquee A/B capture.
MATRIX_RAIL_ROWS_SCROLL = True
try:
    import settings_local as _animation_settings_local
    MATRIX_RAIL_ROWS_SCROLL = bool(getattr(
        _animation_settings_local,
        "MATRIX_RAIL_ROWS_SCROLL",
        MATRIX_RAIL_ROWS_SCROLL,
    ))
    MATRIX_ANIMATION_PROFILE = getattr(
        _animation_settings_local,
        "MATRIX_ANIMATION_PROFILE",
        MATRIX_ANIMATION_PROFILE,
    )
except ImportError:
    pass
if MATRIX_ANIMATION_PROFILE not in MATRIX_ANIMATION_PROFILES:
    raise ValueError(
        "MATRIX_ANIMATION_PROFILE must be one of {}".format(
            ", ".join(sorted(MATRIX_ANIMATION_PROFILES))
        )
    )

# Aggregate serial summaries are deliberately infrequent so measurement does
# not materially change MatrixPortal timing.
MATRIX_STATS_INTERVAL_SECONDS = 20.0
MATRIX_TELEMETRY_ENABLED = True
try:
    import settings_local as _telemetry_settings_local
    MATRIX_TELEMETRY_ENABLED = bool(
        getattr(
            _telemetry_settings_local,
            "MATRIX_TELEMETRY_ENABLED",
            MATRIX_TELEMETRY_ENABLED,
        )
    )
except ImportError:
    pass

# The train-only hardware test can vary animation cadence independently of
# presentation mode and bit depth. Its speed is configured in settings.py.
STEAM_TRAIN_TEST_FPS = 8
try:
    import settings_local as _test_settings_local
    STEAM_TRAIN_TEST_FPS = int(
        getattr(_test_settings_local, "STEAM_TRAIN_TEST_FPS", STEAM_TRAIN_TEST_FPS)
    )
except ImportError:
    pass
if not 1 <= STEAM_TRAIN_TEST_FPS <= 30:
    raise ValueError("STEAM_TRAIN_TEST_FPS must be between 1 and 30")
