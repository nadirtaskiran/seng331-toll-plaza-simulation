"""A pilot estimate must not be mistaken for achieved final precision."""

import pytest

pytest.importorskip("scipy")

from tollplaza.experiments import run_precision_experiment, wait_precision


def underestimated_pilot():
    return [{"scenario": "test", "seed": seed,
             "avg_wait_manual": 10 + (.1 if seed % 2 else -.1) if seed <= 10 else
                                (0 if seed % 2 else 20),
             "avg_wait_etc": 0,
             "Manual_1_avg_wait": 10 + (.1 if seed % 2 else -.1) if seed <= 10 else
                                  (0 if seed % 2 else 20)}
            for seed in range(1, 86)]


def test_checks_final_width_against_fixed_pilot_targets():
    checks = wait_precision(underestimated_pilot())
    manual = next(c for c in checks if c["metric"] == "Manual_1_avg_wait")
    assert manual["pilot_required_n"] == 10
    assert manual["target_half_width"] == 1
    assert not manual["meets_target"]
    assert manual["estimated_required_n"] > 85
    assert next(c for c in checks if c["metric"] == "avg_wait_etc")["meets_target"]


def test_cap_cannot_silently_claim_target_achieved():
    with pytest.raises(ValueError, match="remain unmet"):
        run_precision_experiment([{"scenario": "test"}], max_n=85,
                                 existing_rows=underestimated_pilot())


def test_extension_keeps_existing_days_and_matching_seed_ranges(monkeypatch):
    import tollplaza.experiments as experiments

    calls = []
    def extra_days(scenarios, n, seed0=1, **kwargs):
        calls.append((seed0, n))
        return [{"scenario": "test", "seed": seed, "avg_wait_manual": 10,
                 "avg_wait_etc": 0, "Manual_1_avg_wait": 10}
                for seed in range(seed0, seed0 + n)]
    monkeypatch.setattr(experiments, "run_experiment", extra_days)
    pilot = underestimated_pilot()
    rows = run_precision_experiment([{"scenario": "test"}], existing_rows=pilot)
    assert calls[0][0] == 86
    assert rows[:85] == pilot
    assert [r["seed"] for r in rows] == list(range(1, len(rows) + 1))
    assert all(c["meets_target"] for c in wait_precision(rows))
