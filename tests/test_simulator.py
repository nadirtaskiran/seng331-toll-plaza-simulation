from tollplaza import Simulator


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
