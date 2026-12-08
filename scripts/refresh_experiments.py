"""Verify/reuse cached days, then extend every scenario to achieved precision.

Run from the repository root:
    python scripts/refresh_experiments.py --verify-all

Only standard-library modules are imported by worker processes. The model and
SciPy precision helpers are imported lazily, so workers do not load Jupyter.
"""

import argparse
import csv
import hashlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DATA = ROOT / "reports/experiment_rows.csv"


def data_digest(path):
    """Hash CSV content consistently on LF and CRLF checkouts."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def fingerprint():
    digest = hashlib.sha256()
    for name in ("vehicle.py", "booth.py", "plaza.py", "simulator.py"):
        digest.update(name.encode())
        digest.update((ROOT / "src/tollplaza" / name).read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def one_day(job):
    from tollplaza import Simulator
    from tollplaza.experiments import flatten
    scenario, seed = job
    keys = ("num_manual", "num_etc", "num_hybrid", "etc_adoption_rate")
    params = {key: scenario[key] for key in keys}
    labels = {key: value for key, value in scenario.items() if key not in keys}
    return {**labels, "seed": seed, **flatten(Simulator(seed=seed, **params).run(drain=True))}


def read_rows():
    with DATA.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows = []
        for row in reader:
            rows.append({key: (value if key in ("scenario", "config") else
                               None if value == "" else
                               int(value) if key == "seed" else float(value))
                         for key, value in row.items()})
    return rows, fields


def write_rows(rows, fields, grid):
    order = {sc["scenario"]: index for index, sc in enumerate(grid)}
    rows.sort(key=lambda row: (order[row["scenario"]], row["seed"]))
    all_fields = list(fields or [])
    for row in rows:
        all_fields.extend(key for key in row if key not in all_fields)
    with DATA.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=all_fields)
        writer.writeheader()
        writer.writerows(rows)


def produce(jobs, workers):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(one_day, jobs, chunksize=5))


def main():
    from tollplaza.experiments import scenario_grid, wait_precision

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-all", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-reps", type=int, default=500)
    args = parser.parse_args()
    grid = scenario_grid()
    mapping = {sc["scenario"]: sc for sc in grid}
    fields = []
    cached_count = 0
    if DATA.exists() and not args.rebuild:
        rows, fields = read_rows()
        cached_count = len(rows)
        groups = {name: sorted(r["seed"] for r in rows if r["scenario"] == name) for name in mapping}
        sizes = {len(seeds) for seeds in groups.values()}
        if len(sizes) != 1 or any(seeds != list(range(1, len(seeds) + 1)) for seeds in groups.values()):
            raise ValueError("Cached scenarios must contain equal cohorts with seeds 1..n.")
        n = next(iter(sizes))
        to_check = rows if args.verify_all else [r for r in rows if r["seed"] in (1, n)]
        print(f"Verifying {len(to_check)} cached days against the model...", flush=True)
        rerun = produce([(mapping[r["scenario"]], r["seed"]) for r in to_check], args.workers)
        for old, new in zip(to_check, rerun):
            for key, value in new.items():
                if isinstance(value, (int, float)):
                    equal = old.get(key) is not None and math.isclose(old[key], value, rel_tol=1e-12, abs_tol=1e-10)
                else:
                    equal = old.get(key) == value
                if not equal:
                    raise ValueError(f"Stale cache: {old['scenario']} seed {old['seed']} {key}; use --rebuild.")
    else:
        n = 10
        print("Generating the ten-day pilot for all scenarios...", flush=True)
        rows = produce([(sc, seed) for sc in grid for seed in range(1, n + 1)], args.workers)

    while True:
        checks = wait_precision(rows)
        unmet = [check for check in checks if not check["meets_target"]]
        print(f"n={n}: {len(checks) - len(unmet)}/{len(checks)} wait targets met", flush=True)
        if not unmet:
            break
        if n >= args.max_reps:
            raise ValueError("Reached max-reps before meeting all targets; no success claimed.")
        target = min(args.max_reps, max(n + 1, max(c["estimated_required_n"] for c in unmet)))
        print(f"Extending every scenario from {n} to {target} replications...", flush=True)
        rows.extend(produce([(sc, seed) for sc in grid for seed in range(n + 1, target + 1)], args.workers))
        n = target

    if len(rows) != cached_count:
        write_rows(rows, fields, grid)
    precision_path = ROOT / "reports/precision_checks.csv"
    with precision_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(checks[0]))
        writer.writeheader()
        writer.writerows(checks)
    metadata = {
        "model_sha256": fingerprint(),
        "data_sha256": data_digest(DATA),
        "scenarios": len(grid), "replications_per_scenario": n, "rows": len(rows),
        "pilot_n": 10, "confidence": .95, "relative_target": .10,
        "manual_and_hybrid_floor_seconds": 1.0, "etc_floor_seconds": .05,
        "targets_fixed_from_pilot": True, "all_wait_targets_met": True,
        "cache_verification": "all existing days" if args.verify_all else "first and last seed per scenario",
        "analysis": "12-hour day; fixed peak 0-2h; drain=True; nominal individual t intervals",
    }
    (ROOT / "reports/experiment_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(rows)} rows, precision checks and model provenance.", flush=True)


if __name__ == "__main__":
    main()
