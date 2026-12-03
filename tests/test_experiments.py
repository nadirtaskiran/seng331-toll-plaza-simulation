import pytest

from tollplaza import Simulator
from tollplaza import experiments
from tollplaza.experiments import (LaneTrace, confidence_interval, delay_precision,
                                   paired_difference, required_replications, run_experiment,
                                   run_precision_experiment, run_replications, run_trace,
                                   scenario_grid, summarize)

pytest.importorskip("scipy")


def test_trace_reproduces_engine_time_averages():
    trace, results, booths = run_trace(simulation_time=3600, seed=4)
    T = results["simulation_time"]
    for bid in booths:
        times, q, b = trace.series(bid)
        assert all(x >= 0 for x in q) and set(b) <= {0, 1}
        assert LaneTrace.time_average(times, q, T) == pytest.approx(
            results["booths"][bid]["avg_queue"])
        assert LaneTrace.time_average(times, b, T) == pytest.approx(
            results["booths"][bid]["utilization"])
        assert max(q) == results["booths"][bid]["max_queue"]


def test_trace_ends_empty_after_draining():
    trace, _, booths = run_trace(simulation_time=600, seed=1)
    for bid in booths:
        _, q, b = trace.series(bid)
        assert q[-1] == 0 and b[-1] == 0


def test_confidence_interval_known_values():
    ci = confidence_interval([1, 2, 3, 4, 5])
    assert ci["mean"] == 3
    assert ci["sd"] == pytest.approx(1.5811, abs=1e-4)
    assert ci["half_width"] == pytest.approx(2.7764 * 1.5811 / 5 ** 0.5, abs=1e-3)


def test_required_replications_meets_target():
    pilot = [10, 12, 9, 14, 11, 13, 8, 12, 10, 11]
    n = required_replications(pilot, epsilon=0.5)
    sd = confidence_interval(pilot)["sd"]
    from scipy import stats
    assert stats.t.ppf(0.975, n - 1) * sd / n ** 0.5 <= 0.5
    assert stats.t.ppf(0.975, n - 2) * sd / (n - 1) ** 0.5 > 0.5
    assert required_replications(pilot, relative=10) == len(pilot)


def test_replications_use_consecutive_seeds_and_are_reproducible():
    rows = run_replications(3, seed0=5, simulation_time=1800)
    assert [r["seed"] for r in rows] == [5, 6, 7]
    assert rows[0] == run_replications(1, seed0=5, simulation_time=1800)[0]
    assert rows[0]["avg_wait_manual"] != rows[1]["avg_wait_manual"]


def test_scenario_grid_keeps_five_lanes():
    grid = scenario_grid()
    assert len(grid) == 18
    assert len({s["scenario"] for s in grid}) == 18
    for s in grid:
        assert s["num_manual"] + s["num_hybrid"] + s["num_etc"] == 5
    hyb = next(s for s in grid if s["scenario"] == "M2-ETC60-hybrid")
    assert (hyb["num_manual"], hyb["num_hybrid"], hyb["num_etc"]) == (1, 1, 3)


def test_experiment_uses_common_seeds_and_summarizes():
    grid = scenario_grid(manual=(3,), etc_rates=(0.6,))
    rows = run_experiment(grid, n=3, simulation_time=1800)
    assert len(rows) == 6
    assert {r["seed"] for r in rows if r["config"] == "standard"} == {1, 2, 3}
    assert {r["seed"] for r in rows if r["config"] == "hybrid"} == {1, 2, 3}
    table = summarize(rows, ["avg_wait_manual"])
    assert {t["scenario"] for t in table} == {s["scenario"] for s in grid}
    diff = paired_difference(rows, "M3-ETC60-standard", "M3-ETC60-hybrid", "avg_wait_manual")
    assert diff["n"] == 3


def test_precision_run_extends_matched_layouts_and_reports_unmet_lane_at_cap(monkeypatch):
    grid = scenario_grid(manual=(3,), etc_rates=(0.6,))

    def simulate(scenarios, n, seed0=1, **kwargs):
        return [
            {"scenario": scenario["scenario"], "seed": seed, "avg_wait_manual": 3.0,
             "avg_wait_etc": 0.1, "ETC_1_avg_wait": 0.1,
             **({"Hybrid_1_avg_wait": 20.0 * (seed % 2)} if scenario["num_hybrid"] else {})}
            for scenario in scenarios
            for seed in range(seed0, seed0 + n)
        ]

    monkeypatch.setattr(experiments, "run_experiment", simulate)
    rows = run_precision_experiment(grid, pilot_n=4, max_n=6)
    for scenario in grid:
        assert [r["seed"] for r in rows if r["scenario"] == scenario["scenario"]] == list(range(1, 7))
    missed = [check for check in delay_precision(rows, pilot_n=4) if not check["met"]]
    assert [(check["metric"], check["n"], check["beta"]) for check in missed] == [
        ("Hybrid_1_avg_wait", 6, 1.0)
    ]
