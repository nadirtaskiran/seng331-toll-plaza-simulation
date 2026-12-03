from tollplaza import Simulator
import pytest


def test_runs_and_conserves_vehicles():
    r = Simulator(simulation_time=3600, seed=1).run()
    assert r["total_arrivals"] == r["total_served"] + r["vehicles_inside_at_end"]
    assert all(0 <= b["utilization"] <= 1 for b in r["booths"].values())


def test_reproducible():
    assert Simulator(seed=5, simulation_time=3600).run() == Simulator(seed=5, simulation_time=3600).run()


def test_hybrid_and_closure_configs():
    r = Simulator(simulation_time=3600, num_manual=2, num_hybrid=1).run()
    assert "Hybrid_1" in r["booths"]
    r = Simulator(simulation_time=3600, num_manual=2).run()
    assert len([b for b in r["booths"].values() if b["type"] == "MANUAL"]) == 2


def test_event_callback_and_stepping():
    events = []
    sim = Simulator(simulation_time=3600, on_event=lambda e, t, v, b: events.append(e)).build()
    sim.run(until=600)
    snap = sim.snapshot()
    sim.run()
    assert {"arrival", "start_service", "departure"} <= set(events)
    assert len(snap) == 5


def fixed_day(monkeypatch, duration=4):
    """Three manual arrivals at 1, 2, 3; each service takes ten seconds."""
    class FixedServiceSimulator(Simulator):
        def _service_time(self, vehicle, booth):
            return 10

    sim = FixedServiceSimulator(simulation_time=duration, num_manual=1,
                                num_etc=0, etc_adoption_rate=0).build()
    gaps = iter([1, 1, 1, 100])
    monkeypatch.setattr(sim.arrival_rng, "expovariate", lambda rate: next(gaps))
    return sim


def test_drain_completes_cohort_but_freezes_observation_statistics(monkeypatch):
    sim = fixed_day(monkeypatch)
    closing = sim.run()
    assert closing["total_arrivals"] == closing["vehicles_inside_at_end"] == 3
    result = sim.run(drain=True)
    assert result["simulation_time"] == 4
    assert result["elapsed_time"] == 31
    assert result["drain_time"] == 27
    assert result["vehicles_inside_at_cutoff"] == 3
    assert result["total_arrivals"] == result["total_served"] == 3
    assert result["vehicles_inside_at_end"] == 0
    assert result["avg_wait"]["MANUAL"] == 9
    assert result["avg_system_time"]["MANUAL"] == 19   # 10, 19, 28
    assert result["booths"]["Manual_1"]["avg_wait"] == 9
    assert result["avg_vehicles_inside"] == 1.5
    booth = result["booths"]["Manual_1"]
    assert booth["avg_queue"] == .75
    assert booth["utilization"] == .75
    assert booth["avg_queue"] == closing["booths"]["Manual_1"]["avg_queue"]
    assert all(not lane["busy"] and lane["queue_length"] == 0 for lane in sim.snapshot())


def test_stepped_draining_stops_at_last_departure_and_is_repeatable(monkeypatch):
    sim = fixed_day(monkeypatch)
    sim.run(until=4, drain=True)
    result = sim.run(until=20, drain=True)
    assert result["elapsed_time"] == 20
    assert result["total_arrivals"] == 3
    assert result["total_served"] == 1
    assert not result["drain_complete"]
    result = sim.run(until=100, drain=True)
    assert result["elapsed_time"] == 31
    assert result["drain_complete"]
    assert sim.run(drain=True) == result


@pytest.mark.parametrize("first_gap", [4, 10])
def test_arrival_at_or_after_cutoff_is_not_admitted(monkeypatch, first_gap):
    sim = Simulator(simulation_time=4).build()
    monkeypatch.setattr(sim.arrival_rng, "expovariate", lambda rate: first_gap)
    result = sim.run(drain=True)
    assert result["total_arrivals"] == result["total_served"] == 0
    assert result["elapsed_time"] == 4
    assert result["drain_time"] == 0
    assert result["drain_complete"]


def test_peak_gap_is_redrawn_at_off_peak_rate(monkeypatch):
    arrivals = []
    rates = []
    gaps = iter([4, 2, 3, 100])

    def record(event, time, vehicle, booth):
        if event == "arrival":
            arrivals.append(time)

    def draw_gap(rate):
        rates.append(rate)
        return next(gaps)

    sim = Simulator(simulation_time=12, peak_duration=5, on_event=record).build()
    monkeypatch.setattr(sim.arrival_rng, "expovariate", draw_gap)
    result = sim.run(drain=True)
    assert arrivals == [4, 8]
    assert rates == [1 / 3, 1 / 3, 1 / 8, 1 / 8]
    assert result["total_arrivals"] == result["total_served"] == 2


def test_booth_waits_are_consistent_with_class_averages():
    r = Simulator(simulation_time=3600, seed=3).run(drain=True)
    for kind in ("MANUAL", "ETC"):
        lanes = [b for b in r["booths"].values() if b["type"] == kind]
        weighted = sum(b["avg_wait"] * b["served"] for b in lanes) / sum(b["served"] for b in lanes)
        assert weighted == pytest.approx(r["avg_wait"][kind])
        # Time in system is at least the wait plus the shortest possible service.
        assert r["avg_system_time"][kind] >= r["avg_wait"][kind] + 2


def test_random_tie_breaking_spreads_load_over_equal_lanes():
    r = Simulator(seed=42).run(drain=True)
    util = [b["utilization"] for b in r["booths"].values() if b["type"] == "MANUAL"]
    assert max(util) - min(util) < 0.05


def test_completed_counts_exclude_vehicles_still_in_service():
    r = Simulator(simulation_time=60, seed=42).run()
    assert sum(r["vehicles_completed"].values()) == r["total_served"]
    assert sum(r["vehicles_started_service"].values()) >= r["total_served"]


def arrivals_seen(**params):
    seen = []

    def record(event, time, vehicle, booth):
        if event == "arrival":
            seen.append((vehicle.vehicle_id, time, vehicle.kind, vehicle.service_demand))

    Simulator(simulation_time=3600, seed=1, on_event=record, **params).run(drain=True)
    return seen


def test_same_seed_gives_identical_traffic_in_every_layout():
    standard = arrivals_seen()
    assert standard == arrivals_seen(num_manual=2, num_hybrid=1)
    assert standard == arrivals_seen(num_manual=4, num_etc=1)
    # Payment types are drawn from their own stream, so only the share changes
    # with the adoption rate; arrival times stay identical.
    assert [a[1] for a in standard] == [a[1] for a in arrivals_seen(etc_adoption_rate=0.8)]
