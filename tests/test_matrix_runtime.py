import unittest

from matrix_runtime import (
    DIAGNOSTIC_COLORS,
    RuntimeMode,
    collect_gc_with_state,
    enter_rail_gc_window,
    football_gc_safe_to_collect,
    christmas_gc_action,
    enter_christmas_gc_window,
    leave_christmas_gc_window,
    prepare_christmas_scene_gc,
    retained_inactive_scene_pins,
)


class FakeRotation:
    def __init__(self):
        self.calls = []

    def next(self, now):
        self.calls.append(now)


class FakeGarbageCollector:
    def __init__(self, fail=False):
        self.enabled = False
        self.fail = fail
        self.collections = 0

    def enable(self):
        self.enabled = True

    def disable(self):
        self.enabled = False

    def collect(self):
        self.collections += 1
        if self.fail:
            raise RuntimeError("collection failed")
        return 12


class RuntimeModeTests(unittest.TestCase):
    def test_unchanged_fresh_rail_cache_is_pinned_when_schedule_inactive(self):
        cached = {"kind": "rail_combined", "services": [{"time": "12:04"}]}

        class Display:
            def rail_scene_ready(self, screen):
                return screen == cached

        self.assertEqual(
            retained_inactive_scene_pins([cached, {"kind": "today"}], Display()),
            ("rail_combined",),
        )

    def test_changed_stale_or_missing_rail_cache_is_not_pinned(self):
        class Display:
            def rail_scene_ready(self, screen):
                return screen.get("services") == [{"time": "12:04"}]

        display = Display()
        changed = {"kind": "rail_combined", "services": [{"time": "12:05"}]}
        stale = {
            "kind": "rail_combined", "services": [{"time": "12:04"}],
            "stale": True,
        }
        self.assertEqual(retained_inactive_scene_pins([changed], display), ())
        self.assertEqual(retained_inactive_scene_pins([stale], display), ())
        self.assertEqual(retained_inactive_scene_pins([{"kind": "today"}], display), ())
        self.assertEqual(retained_inactive_scene_pins([changed], object()), ())

    def test_christmas_animation_keeps_automatic_gc_enabled(self):
        collector = FakeGarbageCollector()
        self.assertEqual(christmas_gc_action("christmas_tracker", False), "enter")
        self.assertEqual(christmas_gc_action("christmas_tracker_intro", False), "enter")
        self.assertEqual(prepare_christmas_scene_gc(collector), 12)
        self.assertTrue(collector.enabled)
        enter_christmas_gc_window(collector)
        self.assertTrue(collector.enabled)
        self.assertEqual(collector.collections, 1)
        self.assertIsNone(christmas_gc_action("christmas_tracker", True))
        self.assertIsNone(christmas_gc_action("christmas_tracker_intro", True))
        self.assertEqual(christmas_gc_action("christmas_tracker", True, True), "exit")
        self.assertEqual(christmas_gc_action("weather_today", True), "exit")
        self.assertEqual(leave_christmas_gc_window(collector), 12)
        self.assertTrue(collector.enabled)
        self.assertEqual(collector.collections, 2)

    def test_football_gc_window_is_only_after_entry_and_not_during_goal_flash(self):
        screen = {"kind": "football_score", "status": "PRE"}
        for phase in (0, 1.6, 3.19, 3.2, 3.69):
            with self.subTest(phase=phase):
                self.assertFalse(football_gc_safe_to_collect(screen, phase))
        self.assertTrue(football_gc_safe_to_collect(screen, 3.7))
        self.assertTrue(football_gc_safe_to_collect(screen, 10))
        self.assertFalse(football_gc_safe_to_collect(screen, 10, animation_active=True))
        self.assertFalse(football_gc_safe_to_collect(
            {"kind": "football_score", "status": "IN"}, 9, animation_active=True
        ))
        self.assertFalse(football_gc_safe_to_collect(
            {"kind": "rail_combined"}, 10
        ))
        for bad in (None, "bad"):
            self.assertFalse(football_gc_safe_to_collect(screen, bad))
        self.assertFalse(football_gc_safe_to_collect(None, 10))

    def test_post_settle_collection_restores_auto_gc_even_if_it_fails(self):
        for fail in (False, True):
            collector = FakeGarbageCollector(fail=fail)
            screen = {"kind": "football_score", "status": "PRE"}
            # Simulate the rail window having left GC disabled.
            self.assertFalse(collector.enabled)
            if football_gc_safe_to_collect(screen, 4.0):
                if fail:
                    with self.assertRaises(RuntimeError):
                        collect_gc_with_state(collector, enabled_after=True)
                else:
                    self.assertEqual(
                        collect_gc_with_state(collector, enabled_after=True), 12
                    )
            self.assertEqual(collector.collections, 1)
            self.assertTrue(collector.enabled)

    def test_football_gc_entry_is_after_render_and_keyed_per_rotation(self):
        from pathlib import Path

        code = (Path(__file__).resolve().parents[1] / "code.py").read_text()
        render = code.index("        display.show(")
        football = code.index("football_gc_safe_to_collect(", render)
        done = code.index("football_gc_last_key = football_gc_key", football)
        self.assertLess(render, football)
        self.assertLess(football, done)
        self.assertIn('football_gc_key = (screen.get("id"), rotation.cycle_number)', code)
        self.assertIn("collect_gc_with_state(gc, enabled_after=True)", code[football:])

    def test_scene_lifecycle_runs_at_maintenance_and_intro_preparation_is_schedule_gated(self):
        from pathlib import Path

        code = (Path(__file__).resolve().parents[1] / "code.py").read_text()
        maintenance_show = code.index("display.show(candidate")
        maintenance_evict = code.index(
            "evicted_scene_names = evict_scenes(", maintenance_show
        )
        maintenance_slot_guard = code.index("if slot_key != last_maintenance_slot:", maintenance_show)
        self.assertLess(maintenance_show, maintenance_evict)
        self.assertLess(maintenance_slot_guard, maintenance_evict)
        heap_before = code.index("scene_heap_before_gc = _memory_free()", maintenance_evict)
        self.assertIn(
            "retained_inactive_scene_pins(rotation.screens, display)",
            code[maintenance_evict:heap_before],
        )
        lifecycle_collect = code.index("gc.collect()", heap_before)
        heap_after = code.index("scene_heap_after_gc = _memory_free()", lifecycle_collect)
        heap_record = code.index("SCENE HEAP eligible_screens=", heap_after)
        memory_inventory = code.index("memory_reporter = getattr(scene_display,", heap_record)
        self.assertLess(maintenance_evict, heap_before)
        self.assertLess(heap_before, lifecycle_collect)
        self.assertLess(lifecycle_collect, heap_after)
        self.assertLess(heap_after, heap_record)
        self.assertIn("free_after_gc={}", code[heap_record:])
        self.assertLess(heap_record, memory_inventory)
        self.assertIn(
            "if MATRIX_SCENE_DIAGNOSTICS_ENABLED and callable(memory_reporter):",
            code[memory_inventory:],
        )
        self.assertIn("SCENE DISPLAY MEMORY objects={} groups={}", code[memory_inventory:])

        fetch_update = code.rindex("rotation.update_sources(")
        fetch_evict = code.index("evict_scenes(scheduled_screens, pinned_scene_kinds)", fetch_update)
        intro_loop = code.index("for intro in scheduled_screens", fetch_update)
        self.assertLess(fetch_update, fetch_evict)
        self.assertLess(fetch_evict, intro_loop)
        self.assertIn("rotation.is_scheduled_active(item)", code[fetch_update:intro_loop])
        self.assertIn(
            "retained_inactive_scene_pins(rotation.screens, display)",
            code[fetch_update:fetch_evict],
        )
        self.assertIn("prepare_intro(intro", code[intro_loop:])

    def test_scene_inventory_is_opt_in_and_runtime_build_identity_is_reported(self):
        from pathlib import Path

        code = (Path(__file__).resolve().parents[1] / "code.py").read_text()
        config = (
            Path(__file__).resolve().parents[1]
            / "hardware"
            / "matrixportal"
            / "firmware"
            / "matrix_config.py"
        ).read_text()
        self.assertIn("MATRIX_SCENE_DIAGNOSTICS_ENABLED = False", config)
        self.assertIn("if MATRIX_SCENE_DIAGNOSTICS_ENABLED and callable(memory_reporter):", code)
        self.assertIn("MATRIX BUILD ID commit={} dirty={} source_manifest_sha256={}", code)
        self.assertIn("doublebuffer=True preset={}", code)
        self.assertIn("scene_diagnostics={}", code)
        self.assertIn("rail_scene_invalidation_reason", code)

    def test_prebuilt_rail_entry_suppresses_gc_without_collecting(self):
        collector = FakeGarbageCollector()
        collected = enter_rail_gc_window(
            collector, allow_during_build=False, collect_at_entry=False
        )
        self.assertFalse(collected)
        self.assertEqual(collector.collections, 0)
        self.assertFalse(collector.enabled)

    def test_cold_and_post_build_experiment_entry_gc_modes(self):
        cold_collector = FakeGarbageCollector()
        self.assertTrue(enter_rail_gc_window(cold_collector))
        self.assertEqual(cold_collector.collections, 1)
        self.assertFalse(cold_collector.enabled)

        experiment_collector = FakeGarbageCollector()
        self.assertFalse(enter_rail_gc_window(
            experiment_collector, allow_during_build=True
        ))
        self.assertEqual(experiment_collector.collections, 0)
        self.assertTrue(experiment_collector.enabled)

    def test_manual_gc_restores_requested_state_after_success_or_failure(self):
        for fail in (False, True):
            for enabled_after in (False, True):
                collector = FakeGarbageCollector(fail=fail)
                with self.subTest(fail=fail, enabled_after=enabled_after):
                    if fail:
                        with self.assertRaises(RuntimeError):
                            collect_gc_with_state(collector, enabled_after)
                    else:
                        self.assertEqual(collect_gc_with_state(collector, enabled_after), 12)
                    self.assertEqual(collector.enabled, enabled_after)
                    self.assertEqual(collector.collections, 1)

    def test_long_up_enters_and_exits_diagnostic_mode(self):
        runtime = RuntimeMode()
        self.assertEqual(runtime.mode, "normal")
        self.assertFalse(runtime.handle("up"))
        self.assertTrue(runtime.handle("up_long"))
        self.assertEqual(runtime.mode, "diagnostic")
        self.assertEqual(runtime.diagnostic(), DIAGNOSTIC_COLORS[0])
        self.assertTrue(runtime.handle("up_long"))
        self.assertEqual(runtime.mode, "normal")

    def test_down_cycles_diagnostic_colours(self):
        runtime = RuntimeMode()
        runtime.handle("up_long")
        for index in range(1, len(DIAGNOSTIC_COLORS)):
            self.assertTrue(runtime.handle("down"))
            self.assertEqual(runtime.diagnostic(), DIAGNOSTIC_COLORS[index])
        runtime.handle("down")
        self.assertEqual(runtime.diagnostic(), DIAGNOSTIC_COLORS[0])

    def test_long_down_advances_rotation_only_in_normal_mode(self):
        runtime = RuntimeMode()
        rotation = FakeRotation()
        self.assertFalse(runtime.handle("down", rotation, 11))
        self.assertEqual(rotation.calls, [])
        self.assertFalse(runtime.handle("down_long", rotation, 12))
        self.assertEqual(rotation.calls, [12])
        runtime.handle("up_long")
        runtime.handle("down_long", rotation, 13)
        self.assertEqual(rotation.calls, [12])


if __name__ == "__main__":
    unittest.main()
