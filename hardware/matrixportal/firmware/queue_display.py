"""Display adapter for combined Queue-Times park cycling and splash transitions.

The existing display backend remains responsible for drawing ordinary screens.
This adapter selects the active park, translates configurable queue timing into
the legacy queue renderer's phase model, and owns the optional full-page splash.
"""

from queue_cycle import (
    QUEUE_ROW_HEIGHT,
    QUEUE_VISIBLE_ROWS,
    queue_cycle_state,
    queue_scroll_state,
)

DISPLAY_WIDTH = 256
DISPLAY_HEIGHT = 32
FONT_WIDTH = 5
LEGACY_QUEUE_HOLD_SECONDS = 1.0
LEGACY_QUEUE_SLIDE_SECONDS = 0.3
LEGACY_QUEUE_STEP_SECONDS = LEGACY_QUEUE_HOLD_SECONDS + LEGACY_QUEUE_SLIDE_SECONDS
SPLASH_TARGET_X = 12
SPLASH_BASELINE_Y = 17
SPLASH_TOP_Y = -6


def _parks(screen):
    parks = screen.get("parks")
    if isinstance(parks, list) and parks:
        return [park for park in parks if isinstance(park, dict)]
    # Backward compatibility for pre-combined Queue-Times payloads.
    return [{
        "id": screen.get("id") or "queue-times",
        "title": screen.get("title") or "QUEUE TIMES",
        "source": screen.get("source") or "queue_times",
        "stale": bool(screen.get("stale")),
        "rides": screen.get("rides") or [],
    }]


def _legacy_phase(start, progress):
    start = max(0, int(start or 0))
    progress = max(0.0, min(1.0, float(progress or 0.0)))
    if progress <= 0:
        return start * LEGACY_QUEUE_STEP_SECONDS
    return (
        start * LEGACY_QUEUE_STEP_SECONDS
        + LEGACY_QUEUE_HOLD_SECONDS
        + progress * LEGACY_QUEUE_SLIDE_SECONDS
    )


def queue_render_state(screen, phase):
    """Return the active park and render phase for the existing queue drawer."""
    parks = _parks(screen)
    counts = [len(park.get("rides") or []) for park in parks]
    park_index, data_phase, mode, transition_progress = queue_cycle_state(
        phase,
        counts,
        screen.get("queue_scroll_pause_seconds"),
        screen.get("queue_scroll_speed"),
        bool(screen.get("splash_enabled")),
    )
    park = parks[min(park_index, len(parks) - 1)]
    rides = park.get("rides") or []
    start, progress = queue_scroll_state(
        data_phase,
        len(rides),
        screen.get("queue_scroll_pause_seconds"),
        screen.get("queue_scroll_speed"),
        visible_rows=QUEUE_VISIBLE_ROWS,
        row_height=QUEUE_ROW_HEIGHT,
    )
    rendered = dict(screen)
    rendered.pop("parks", None)
    rendered["id"] = park.get("id") or park.get("feed_id") or screen.get("id")
    rendered["title"] = park.get("title") or "QUEUE TIMES"
    rendered["source"] = park.get("source") or screen.get("source") or "queue_times"
    rendered["stale"] = bool(park.get("stale")) or bool(screen.get("stale"))
    rendered["rides"] = rides
    rendered["active_park_index"] = park_index
    rendered["active_park_count"] = len(parks)
    rendered["active_park_mode"] = mode
    return rendered, _legacy_phase(start, progress), mode, transition_progress


def _flash_visible(progress):
    # Three quick pulses across the transition period, ending visible.
    return int(max(0.0, min(0.999, float(progress or 0.0))) * 6) % 2 == 0


def _title_width(title):
    return len(str(title or "")) * FONT_WIDTH


class QueueAwareDisplay:
    def __init__(self, base):
        self.base = base
        self._matrix_splash_group = None
        self._matrix_splash_label = None
        self._matrix_splash_underlay = None
        self._matrix_splash_underlay_group = None
        self._matrix_splash_underlay_label = None
        self._matrix_splash_cover = None
        self._matrix_splash_cover_height = 0

    def animation_cadence(self, screen, phase):
        """Expose the base Matrix animation contract through the queue adapter."""
        if hasattr(self.base, "animation_cadence"):
            return self.base.animation_cadence(screen, phase)
        return 0

    def animation_sleep_seconds(self, screen, phase):
        if hasattr(self.base, "animation_sleep_seconds"):
            return self.base.animation_sleep_seconds(screen, phase)
        return None

    def animation_active(self, screen, phase):
        """Expose the base display's moving-pixel check through the adapter."""
        if hasattr(self.base, "animation_active"):
            return self.base.animation_active(screen, phase)
        return False

    def note_fetch_on_animation_capable_screen(self):
        if hasattr(self.base, "note_fetch_on_animation_capable_screen"):
            self.base.note_fetch_on_animation_capable_screen()

    def note_fetch_overlap(self):
        """Keep old code.py compatible during ordered firmware deployment."""
        if hasattr(self.base, "note_fetch_overlap"):
            self.base.note_fetch_overlap()

    def note_cadence_switch(self):
        if hasattr(self.base, "note_cadence_switch"):
            self.base.note_cadence_switch()

    def _matrix_splash(self, screen, clock_time, mode, progress):
        import displayio

        title = str(screen.get("title") or "QUEUE TIMES")
        if mode == "splash_up":
            # Draw real data first, then cover/reveal it from top to bottom as the
            # splash title exits upward.
            self.base.show(screen, clock_time, phase=0)
            group = self.base.display.root_group
            y = int(SPLASH_BASELINE_Y + (SPLASH_TOP_Y - SPLASH_BASELINE_Y) * progress)
            cover_height = max(0, min(DISPLAY_HEIGHT, y + 5))
            if self._matrix_splash_underlay is not group:
                self._hide_matrix_splash_underlay(detach=True)
                overlay = self._matrix_splash_underlay_group
                if overlay is None:
                    overlay = displayio.Group()
                    overlay.hidden = True
                    bitmap = displayio.Bitmap(DISPLAY_WIDTH, DISPLAY_HEIGHT, 2)
                    palette = displayio.Palette(2)
                    palette[0] = 0x000000
                    palette.make_transparent(0)
                    palette[1] = 0x000000
                    overlay.append(displayio.TileGrid(bitmap, pixel_shader=palette))
                    self._matrix_splash_underlay_label = self.base._label(
                        overlay, title, 0xFFAA00, SPLASH_TARGET_X, y
                    )
                    self._matrix_splash_underlay_group = overlay
                    self._matrix_splash_cover = bitmap
                group.append(overlay)
                self._matrix_splash_underlay = group
                self._matrix_splash_cover_height = 0
                changed = True
            else:
                changed = False
            overlay = self._matrix_splash_underlay_group
            if overlay.hidden:
                overlay.hidden = False
                changed = True
            changed = self._set_matrix_splash_cover(cover_height) or changed
            label = self._matrix_splash_underlay_label
            if label.text != title:
                label.text = title
                changed = True
            if label.x != SPLASH_TARGET_X:
                label.x = SPLASH_TARGET_X
                changed = True
            if label.y != y:
                label.y = y
                changed = True
            self.base._attach_brightness_overlay(group, bring_to_front=True)
            if changed:
                self.base._refresh(animation_class="queue_rows")
            return

        self._hide_matrix_splash_underlay(detach=True)
        if self._matrix_splash_group is None:
            self._matrix_splash_group = displayio.Group()
            self._matrix_splash_label = self.base._label(
                self._matrix_splash_group, title, 0xFFAA00,
                SPLASH_TARGET_X, SPLASH_BASELINE_Y,
            )
        group = self._matrix_splash_group
        label = self._matrix_splash_label
        label.text = title
        label.color = 0xFFFFFF if mode == "splash_flash" else 0xFFAA00
        if mode == "splash_in":
            label.x = int(-_title_width(title) + (SPLASH_TARGET_X + _title_width(title)) * progress)
            label.y = SPLASH_BASELINE_Y
        elif _flash_visible(progress):
            label.x = SPLASH_TARGET_X
            label.y = SPLASH_BASELINE_Y
        else:
            label.x = DISPLAY_WIDTH
            label.y = SPLASH_BASELINE_Y
        self.base._present(group)

    def _hide_matrix_splash_underlay(self, detach=False):
        """Clear the splash cover and hide or detach its reusable queue overlay."""
        changed = self._set_matrix_splash_cover(0)
        overlay = self._matrix_splash_underlay_group
        if overlay is not None and not overlay.hidden:
            overlay.hidden = True
            changed = True
        root = self._matrix_splash_underlay
        if detach:
            if root is not None and overlay is not None:
                try:
                    root.remove(overlay)
                except ValueError:
                    pass
            self._matrix_splash_underlay = None
        return changed

    def _set_matrix_splash_cover(self, height):
        """Update only changed rows of the reusable splash cover bitmap."""
        bitmap = self._matrix_splash_cover
        if bitmap is None:
            return False
        height = max(0, min(DISPLAY_HEIGHT, int(height)))
        previous = self._matrix_splash_cover_height
        if height == previous:
            return False
        start, stop = min(height, previous), max(height, previous)
        value = 1 if height > previous else 0
        for y in range(start, stop):
            for x in range(DISPLAY_WIDTH):
                bitmap[x, y] = value
        self._matrix_splash_cover_height = height
        return True

    def _fixture_splash(self, screen, clock_time, mode, progress):
        title = str(screen.get("title") or "QUEUE TIMES")
        if self.base.pixels is None:
            print("\n[{}] {}".format(clock_time, title))
            return
        if mode == "splash_up":
            self.base.show(screen, clock_time, phase=0)
            y = int(SPLASH_BASELINE_Y + (SPLASH_TOP_Y - SPLASH_BASELINE_Y) * progress)
            cover_height = max(0, min(DISPLAY_HEIGHT, y + 5))
            self.base._clear_rows(0, cover_height)
            self.base._text(title, SPLASH_TARGET_X, y, (255, 100, 0))
            self.base.pixels.show()
            return
        self.base.pixels.fill((0, 0, 0))
        if mode == "splash_in":
            x = int(-_title_width(title) + (SPLASH_TARGET_X + _title_width(title)) * progress)
            self.base._text(title, x, SPLASH_BASELINE_Y, (255, 100, 0))
        elif _flash_visible(progress):
            self.base._text(title, SPLASH_TARGET_X, SPLASH_BASELINE_Y, (255, 255, 255))
        self.base.pixels.show()

    def show(self, screen, clock_time="--:--", clock_date="", phase=2, now_epoch=None):
        if screen.get("kind") != "theme_park_queues" or not screen.get("parks"):
            self._hide_matrix_splash_underlay(detach=True)
            options = {"clock_date": clock_date, "phase": phase}
            if now_epoch is not None:
                options["now_epoch"] = now_epoch
            return self.base.show(screen, clock_time, **options)

        rendered, render_phase, mode, progress = queue_render_state(screen, phase)
        if mode == "data":
            underlay_root = self._matrix_splash_underlay
            cleared_cover = self._hide_matrix_splash_underlay(detach=False)
            result = self.base.show(rendered, clock_time, clock_date=clock_date, phase=render_phase)
            if cleared_cover and self.base.display.root_group is underlay_root:
                self.base._attach_brightness_overlay(underlay_root, bring_to_front=True)
                self.base._refresh(animation_class="queue_rows")
            return result
        if mode == "flash":
            self._hide_matrix_splash_underlay(detach=False)
            flashed = dict(rendered)
            if not _flash_visible(progress):
                flashed["title"] = " "
            return self.base.show(flashed, clock_time, clock_date=clock_date, phase=0)

        # Full-page splash intentionally suppresses clock/weather/stale overlays
        # until the data is revealed.
        if hasattr(self.base, "display") and hasattr(self.base, "_label"):
            return self._matrix_splash(rendered, clock_time, mode, progress)
        if hasattr(self.base, "pixels") and hasattr(self.base, "_text"):
            return self._fixture_splash(rendered, clock_time, mode, progress)
        return self.base.show(rendered, clock_time, clock_date=clock_date, phase=render_phase)

    def adjust_brightness(self, direction):
        if hasattr(self.base, "adjust_brightness"):
            return self.base.adjust_brightness(direction)
        return None

    def set_brightness_percent(self, percent):
        if hasattr(self.base, "set_brightness_percent"):
            return self.base.set_brightness_percent(percent)
        return None

    def show_diagnostic(self, color, counter=None, color_index=None):
        return self.base.show_diagnostic(color, counter, color_index)

    def show_loading(self, title="UPCOMING", message="Loading...", clock_time="--:--"):
        if hasattr(self.base, "show_loading"):
            return self.base.show_loading(title, message, clock_time)
        return None

    def tasks_ready(self, screen, clock_date=""):
        return not hasattr(self.base, "tasks_ready") or self.base.tasks_ready(screen, clock_date)

    def prepare_tasks(self, screen, clock_time="--:--", clock_date=""):
        if hasattr(self.base, "prepare_tasks"):
            return self.base.prepare_tasks(screen, clock_time, clock_date)

    def prepare_intro(self, screen, clock_date=""):
        """Forward eligible intro preparation to the underlying scene owner."""
        if hasattr(self.base, "prepare_intro"):
            return self.base.prepare_intro(screen, clock_date)
        return False

    def evict_inactive_scenes(self, active_screens, pinned_kinds=()):
        """Forward scheduler lifecycle work to the underlying MatrixDisplay."""
        if hasattr(self.base, "evict_inactive_scenes"):
            return self.base.evict_inactive_scenes(active_screens, pinned_kinds)
        return ()

    def prepare_rail_scene(
        self,
        screen,
        clock_time="--:--",
        minimum_free_bytes=None,
        maximum_scene_bytes=None,
    ):
        if hasattr(self.base, "prepare_rail_scene"):
            if minimum_free_bytes is None and maximum_scene_bytes is None:
                return self.base.prepare_rail_scene(screen, clock_time)
            if minimum_free_bytes is None:
                return self.base.prepare_rail_scene(
                    screen, clock_time, maximum_scene_bytes=maximum_scene_bytes
                )
            if maximum_scene_bytes is None:
                return self.base.prepare_rail_scene(
                    screen, clock_time, minimum_free_bytes=minimum_free_bytes
                )
            return self.base.prepare_rail_scene(
                screen,
                clock_time,
                minimum_free_bytes,
                maximum_scene_bytes,
            )
        return False

    def rail_scene_ready(self, screen):
        if hasattr(self.base, "rail_scene_ready"):
            return self.base.rail_scene_ready(screen)
        return False

    def rail_scene_prebuilt(self, screen):
        if hasattr(self.base, "rail_scene_prebuilt"):
            return self.base.rail_scene_prebuilt(screen)
        return False

    def discard_prepared_rail_scene(self, reason="obsolete", collect=False):
        if hasattr(self.base, "discard_prepared_rail_scene"):
            return self.base.discard_prepared_rail_scene(reason, collect)
        return False


def create(settings):
    from display import create as create_base

    return QueueAwareDisplay(create_base(settings))
