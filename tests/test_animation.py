"""Check that playback preserves the model and controls do not skip time."""

import pytest

matplotlib = pytest.importorskip("matplotlib")
matplotlib.use("Agg")

from tollplaza import Simulator
from visualization.animation import AnimationState, CarMotion, MotionLayout, TollPlazaViewer


def assert_same_results(actual, expected):
    # Stepping subdivides time integrals; allow only floating-point roundoff.
    assert actual.keys() == expected.keys()
    for key, value in expected.items():
        if isinstance(value, dict):
            assert_same_results(actual[key], value)
        elif isinstance(value, float):
            assert actual[key] == pytest.approx(value, rel=1e-12, abs=1e-12)
        else:
            assert actual[key] == value


def test_playback_matches_model_and_preserves_visible_vehicle_identities():
    state = AnimationState(duration=120, seed=7, drain=False)
    for _ in range(24):
        state.advance(5)
        lanes = state.snapshot()
        ids = [vid for lane in lanes for vid in lane["queue"] + lane["in_service"]]
        assert len(ids) == len(set(ids))
        assert set(ids) == set(state.payment_types)
        assert len(ids) == state.results()["vehicles_inside_at_end"]
    expected = Simulator(simulation_time=120, seed=7).run()
    assert_same_results(state.results(), expected)
    state.advance(10)  # A completed playback must not call SimPy with equal times.
    assert state.time == 120
    assert_same_results(state.results(), expected)


def test_pause_reset_and_resume_keep_a_reproducible_clock():
    import matplotlib.pyplot as plt

    state = AnimationState(duration=60)
    viewer = TollPlazaViewer(state, speed=10)
    try:
        viewer.toggle_pause()
        viewer.frame(0)
        assert state.time == 0
        viewer.toggle_pause()
        viewer.frame(1)
        frame_step = 10 * viewer.INTERVAL_MS / 1000
        assert state.time == pytest.approx(frame_step)
        state.advance(30)
        before = state.results()
        viewer.reset()
        assert state.time == 0
        assert state.snapshot() == Simulator(simulation_time=60).build().snapshot()
        assert not viewer.motion.cars
        state.advance(30 + frame_step)
        assert state.results() == before
        viewer.render()
    finally:
        plt.close(viewer.fig)


def test_car_motion_is_continuous_when_queue_target_changes():
    car = CarMotion("MANUAL", "Manual_1", 1, 10, 0)
    assert car.position(0) == 1
    assert 1 < car.position(0.5) < 10
    halfway = car.position(0.5)
    car.retarget(18.1, 0.5)
    assert car.position(0.5) == halfway
    assert halfway < car.position(1) < 18.1
    assert car.position(2) == 18.1


def test_motion_tracks_departures_without_changing_simulation_counts():
    state = AnimationState(duration=60)
    motion = MotionLayout()
    # With this seed, a departure occurs between seconds 5 and 6.
    for step in range(1, 25):
        state.advance(0.25)
        motion.update(state, state.snapshot())
    departing = {vid for vid, car in motion.cars.items() if car.exiting}
    assert departing
    assert departing.isdisjoint(state.payment_types)
    assert len(state.payment_types) == state.results()["vehicles_inside_at_end"]
    # Repainting at the same time must not restart or duplicate transitions.
    positions = {vid: car.position(state.time) for vid, car in motion.cars.items()}
    motion.update(state, state.snapshot())
    assert positions == {vid: car.position(state.time) for vid, car in motion.cars.items()}
    state.advance(2)
    motion.update(state, state.snapshot())
    assert departing.isdisjoint(motion.cars)


def test_finished_view_can_reset_and_replay():
    import matplotlib.pyplot as plt

    # Seed 2 admits no vehicle in the first second, so the view finishes at t = 1.
    state = AnimationState(duration=1, seed=2)
    viewer = TollPlazaViewer(state, speed=60)
    try:
        viewer.frame(0)
        assert state.time == 1
        assert not viewer.running
        viewer.frame(1)
        assert state.time == 1
        viewer.reset()
        viewer.frame(2)
        assert state.time == 1
    finally:
        plt.close(viewer.fig)


def test_drain_playback_stops_arrivals_and_ends_with_an_empty_plaza():
    state = AnimationState(duration=600)
    state.advance(600)
    closing = state.results()
    assert closing["vehicles_inside_at_end"] > 0
    while not state.finished:
        state.advance(7)
        assert state.results()["total_arrivals"] == closing["total_arrivals"]
    final = state.results()
    assert final["total_arrivals"] == final["total_served"]
    assert final["vehicles_inside_at_end"] == 0
    assert final["simulation_time"] == 600
    assert final["elapsed_time"] > 600
    assert final["avg_vehicles_inside"] == closing["avg_vehicles_inside"]
    expected = Simulator(simulation_time=600).run(drain=True)
    assert_same_results(final, expected)


def test_view_finishes_last_exit_and_resets_after_draining():
    import matplotlib.pyplot as plt

    state = AnimationState(duration=12)
    viewer = TollPlazaViewer(state, speed=60)
    try:
        state.advance(12)
        viewer.render()
        assert state.results()["arrivals_closed"]
        assert not state.finished
        viewer.toggle_pause()
        before = state.time
        viewer.frame(0)
        assert state.time == before
        viewer.toggle_pause()
        for frame in range(100):
            viewer.frame(frame)
            if not viewer.running:
                break
        assert not viewer.running
        assert state.finished
        assert state.results()["vehicles_inside_at_end"] == 0
        assert not viewer.motion.cars
        assert "all admitted cars served" in viewer.phase_text.get_text()
        viewer.reset()
        assert state.time == viewer.visual_time == 0
        assert not state.finished
        assert not state.events
    finally:
        plt.close(viewer.fig)


def test_random_peak_fits_day_is_repeatable_and_independent_of_lane_layout():
    state = AnimationState(duration=43200, seed=7, random_peak=True)
    peak = state.peak_start
    assert 0 <= peak <= 36000
    assert state.peak_end - peak == pytest.approx(7200)
    state.advance(30)
    before = list(state.events)
    state.reset()
    assert state.peak_start == peak
    state.advance(30)
    assert state.events == before
    hybrid = AnimationState(duration=43200, seed=7, random_peak=True, hybrid=True)
    assert hybrid.peak_start == peak
    other_day = AnimationState(duration=43200, seed=8, random_peak=True)
    assert other_day.peak_start != peak


def test_random_peak_must_fit_but_short_fixed_demo_still_works():
    with pytest.raises(ValueError, match="fit entirely"):
        AnimationState(duration=600, random_peak=True)
    assert AnimationState(duration=600).peak_start == 0


def test_hybrid_view_shows_both_vehicle_types_in_the_same_lane():
    import matplotlib.pyplot as plt

    state = AnimationState(duration=600, hybrid=True)
    state.advance(600)
    hybrid_kinds = {kind for event, time, vid, kind, bid in state.events
                    if event == "arrival" and bid == "Hybrid_1"}
    assert hybrid_kinds == {"MANUAL", "ETC"}
    viewer = TollPlazaViewer(state)
    try:
        lanes = state.snapshot()
        assert len(lanes) == 5
        assert [lane["type"] for lane in lanes].count("HYBRID") == 1
        assert "1 hybrid" in viewer.config_text.get_text()
        assert any(text.get_text() == "CASH/CARD + ETC" for text in viewer.ax.texts)
        state.advance(1000)
        assert state.results()["vehicles_inside_at_end"] == 0
    finally:
        plt.close(viewer.fig)


def test_go_to_peak_and_new_day_controls(monkeypatch):
    import matplotlib.pyplot as plt
    import visualization.animation as animation_module

    state = AnimationState(duration=43200, seed=7, random_peak=True, hybrid=True)
    viewer = TollPlazaViewer(state)
    try:
        peak = state.peak_start
        viewer.go_to_peak()
        assert state.time == peak
        assert state.is_peak()
        assert "PEAK - accepting" in viewer.phase_text.get_text()
        viewer.reset()
        assert state.time == 0 and state.peak_start == peak
        class ChosenSeed:
            def randrange(self, stop):
                return 1234
        monkeypatch.setattr(animation_module.random, "SystemRandom", ChosenSeed)
        viewer.new_day()
        assert state.seed == 1234 and state.time == 0
        assert state.peak_start != peak
        assert state.hybrid
        assert not state.events
        assert "Seed 1234" in viewer.config_text.get_text()
    finally:
        plt.close(viewer.fig)


def test_buffered_frames_match_full_redraw_after_reset_and_resize():
    """Cached roads must not leave ghosts or stale counters after controls."""
    import numpy as np
    import matplotlib.pyplot as plt

    state = AnimationState(duration=60, hybrid=True)
    viewer = TollPlazaViewer(state)
    try:
        viewer._enable_blitting()
        for time in (10, 25, 60, 100):
            state.advance(time - state.time)
            viewer.render()
            viewer._paint()
            buffered = np.asarray(viewer.fig.canvas.buffer_rgba()).copy()
            viewer.fig.canvas.draw()
            np.testing.assert_array_equal(buffered, np.asarray(viewer.fig.canvas.buffer_rgba()))
        viewer.reset()
        viewer.fig.set_size_inches(10, 6)
        viewer.fig.canvas.draw()
        viewer.frame(0)
        viewer._paint()
        buffered = np.asarray(viewer.fig.canvas.buffer_rgba()).copy()
        viewer.fig.canvas.draw()
        np.testing.assert_array_equal(buffered, np.asarray(viewer.fig.canvas.buffer_rgba()))
        assert "Arrived 0" in viewer.stats_text.get_text()
    finally:
        plt.close(viewer.fig)


def test_queued_timer_skips_temporary_export_canvas_and_resumes():
    import matplotlib.pyplot as plt
    from matplotlib.backend_bases import FigureCanvasBase

    viewer = TollPlazaViewer(AnimationState(duration=60))
    try:
        viewer._enable_blitting()
        original = viewer.fig.canvas
        # Match the reported failure: an export canvas has no restore_region.
        FigureCanvasBase(viewer.fig)
        viewer._tick()
        viewer._paint()
        assert viewer.state.time == 0
        viewer.fig.set_canvas(original)
        viewer._tick()
        assert viewer.state.time > 0
    finally:
        viewer.fig.set_canvas(viewer.canvas)
        plt.close(viewer.fig)


def test_queued_timer_is_harmless_after_window_closes():
    import matplotlib.pyplot as plt
    from unittest.mock import Mock

    viewer = TollPlazaViewer(AnimationState(duration=60))
    try:
        viewer._enable_blitting()
        viewer.animation = Mock()
        viewer._on_close(None)
        viewer._tick()
        viewer._paint()
        viewer.animation.stop.assert_called_once()
        assert viewer.state.time == 0
        assert not viewer.running
    finally:
        plt.close(viewer.fig)
