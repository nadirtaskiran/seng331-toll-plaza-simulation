"""Traffic-rate boundaries and reproducible continuous peak windows."""

import pytest

from tollplaza import Simulator


@pytest.mark.parametrize(
    "peak_start,peak_duration,first_gap,expected",
    [(8, 8, 14, 9.5), (0, 8, 12, 24)],
)
def test_gap_crossing_rate_boundary_uses_remaining_hazard(
    monkeypatch, peak_start, peak_duration, first_gap, expected
):
    arrivals = []
    def record(event, time, vehicle, booth):
        if event == "arrival":
            arrivals.append(time)
    sim = Simulator(simulation_time=40, peak_start=peak_start,
                    peak_duration=peak_duration, peak_mean=2, on_event=record).build()
    gaps = iter([first_gap, 1000])
    monkeypatch.setattr(sim.arrival_rng, "expovariate", lambda rate: next(gaps))
    sim.run(drain=True)
    assert arrivals == [expected]


def test_delayed_peak_has_two_boundaries_and_preserves_common_inputs():
    streams = []
    for config in ({}, {"num_manual": 2, "num_hybrid": 1}):
        seen = []
        def record(event, time, vehicle, booth):
            if event == "arrival":
                seen.append((time, vehicle.kind, vehicle.service_demand))
        sim = Simulator(simulation_time=3600, peak_start=900, peak_duration=1200,
                        seed=7, on_event=record, **config)
        assert sim.arrival_mean(899) == 8
        assert sim.arrival_mean(900) == 3
        assert sim.arrival_mean(2099) == 3
        assert sim.arrival_mean(2100) == 8
        final = sim.run(drain=True)
        assert final["total_arrivals"] == final["total_served"]
        streams.append(seen)
    assert streams[0] == streams[1]


@pytest.mark.parametrize("start,duration", [(-1, 7200), (float("nan"), 7200), (0, -1)])
def test_invalid_peak_schedule_is_rejected(start, duration):
    with pytest.raises(ValueError):
        Simulator(peak_start=start, peak_duration=duration)
