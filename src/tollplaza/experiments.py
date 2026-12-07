"""Experiment helpers built only on the public Simulator API.

    from tollplaza.experiments import (run_trace, run_replications, confidence_interval,
                                       required_replications, scenario_grid, run_experiment,
                                       summarize, paired_difference)

Every function returns plain lists/dicts, so pandas is optional (pd.DataFrame(rows)).
Confidence intervals need scipy (the `notebook` extra).

Replications follow the team convention: within one configuration each replication
uses a different seed (seed0, seed0 + 1, ...); across configurations the same seed
sequence is reused. Separate streams give identical vehicles across lane layouts
with the same traffic parameters. Changing ETC adoption intentionally changes
payment types while retaining the same underlying arrival/payment variates.
"""

import math

from .simulator import Simulator


# ---------- Q(t) / B(t) for a sample run ----------

class LaneTrace:
    """on_event callback that records Q(t) (waiting vehicles) and B(t) (0/1 busy)
    for every lane. Meant for one sample run, not for every replication.

    SimPy starts the next queued vehicle in a separate step at the same time as
    a departure, so several states can share one timestamp. Only the last state
    per (lane, time) is kept, which removes those zero-length intermediate states.
    """

    def __init__(self):
        self._points = {}

    def __call__(self, event, time, vehicle, booth):
        self._points.setdefault(booth.booth_id, {})[time] = (
            booth.queue_length, int(booth.busy))

    def series(self, booth_id):
        """(times, Q, B) as step functions starting at t = 0; plot with where='post'."""
        points = self._points.get(booth_id, {})
        times, q, b = [0.0], [0], [0]
        for t in sorted(points):
            if t == 0:
                times, q, b = [], [], []
            times.append(t)
            q.append(points[t][0])
            b.append(points[t][1])
        return times, q, b

    @staticmethod
    def time_average(times, values, end):
        """Time average of a step function over [0, end)."""
        area = 0.0
        for i, (t, v) in enumerate(zip(times, values)):
            if t >= end:
                break
            nxt = times[i + 1] if i + 1 < len(times) else end
            area += v * (min(nxt, end) - t)
        return area / end if end else 0.0


def run_trace(drain=True, **params):
    """One run with a LaneTrace attached. Returns (trace, results, booth_ids)."""
    trace = LaneTrace()
    sim = Simulator(on_event=trace, **params)
    results = sim.run(drain=drain)
    return trace, results, list(results["booths"])


# ---------- replications ----------

def flatten(results):
    """Turn one run's nested results into a flat row of output measures."""
    row = {
        "total_arrivals": results["total_arrivals"],
        "total_served": results["total_served"],
        "avg_vehicles_inside": results["avg_vehicles_inside"],
        "max_total_queue": results["max_total_queue"],
        "drain_time": results["drain_time"],
        "frac_wait_over_120_all": results["frac_wait_over_120"]["ALL"],
    }
    for kind in ("MANUAL", "ETC"):
        k = kind.lower()
        row[f"avg_wait_{k}"] = results["avg_wait"][kind]
        row[f"frac_wait_over_120_{k}"] = results["frac_wait_over_120"][kind]
        # Started vs completed differ in runs without drain=True.
        row[f"started_service_{k}"] = results["vehicles_started_service"][kind]
        row[f"completed_{k}"] = results["vehicles_completed"][kind]
        if "avg_system_time" in results:
            row[f"avg_system_time_{k}"] = results["avg_system_time"][kind]
    for bid, b in results["booths"].items():
        for key in ("avg_wait", "avg_queue", "max_queue", "utilization", "served"):
            if key in b:
                row[f"{bid}_{key}"] = b[key]
    return row


def run_replications(n, seed0=1, drain=True, **params):
    """n independent replications of one configuration (seeds seed0 .. seed0+n-1)."""
    rows = []
    for seed in range(seed0, seed0 + n):
        results = Simulator(seed=seed, **params).run(drain=drain)
        rows.append({"seed": seed, **flatten(results)})
    return rows


# ---------- confidence intervals ----------

def _t_quantile(conf, df):
    from scipy import stats
    return stats.t.ppf((1 + conf) / 2, df)


def confidence_interval(values, conf=0.95):
    """Student-t interval for the mean of independent replication outputs."""
    values = [float(v) for v in values]
    n = len(values)
    if n < 2:
        raise ValueError("At least two replications are needed.")
    mean = sum(values) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))
    half = _t_quantile(conf, n - 1) * sd / math.sqrt(n)
    return {"n": n, "mean": mean, "sd": sd, "half_width": half,
            "low": mean - half, "high": mean + half,
            "rel_half_width": half / abs(mean) if mean else math.inf}


def required_replications(pilot_values, epsilon=None, relative=None, conf=0.95, max_n=10000):
    """Smallest n whose t-interval half-width, using the pilot standard deviation,
    is at most the target error.

    Give either `epsilon` (absolute, e.g. 0.05 s) or `relative` (e.g. 0.10 for
    10 % of the pilot mean). Never returns less than the pilot size.
    """
    if (epsilon is None) == (relative is None):
        raise ValueError("Give exactly one of epsilon or relative.")
    pilot = confidence_interval(pilot_values, conf)
    target = epsilon if epsilon is not None else relative * abs(pilot["mean"])
    if target <= 0:
        raise ValueError("The target error must be positive.")
    n = pilot["n"]
    while _t_quantile(conf, n - 1) * pilot["sd"] / math.sqrt(n) > target:
        n += 1
        if n > max_n:
            raise ValueError(f"More than {max_n} replications would be needed.")
    return n


def wait_precision(rows, pilot_n=10, conf=0.95, relative=0.10,
                   manual_floor=1.0, etc_floor=0.05):
    """Check achieved CI widths for both classes and every existing booth.

    Targets are fixed from the first pilot_n seeds, not loosened after observing
    the final sample. Each row is one independent day's output. The pilot's n*
    is an estimate: the achieved interval must still be checked after extension.
    Intervals are nominal individual Student-t intervals, not simultaneous ones.
    """
    if pilot_n < 2:
        raise ValueError("pilot_n must be at least two.")
    if relative < 0 or manual_floor <= 0 or etc_floor <= 0:
        raise ValueError("Precision settings require non-negative relative error and positive floors.")
    groups = {}
    for row in rows:
        groups.setdefault(row.get("scenario", "baseline"), []).append(row)
    checks = []
    for name, members in groups.items():
        members = sorted(members, key=lambda r: r["seed"])
        if len(members) < pilot_n or len({r["seed"] for r in members}) != len(members):
            raise ValueError("Each scenario needs distinct seeds and at least pilot_n replications.")
        metrics = ["avg_wait_manual", "avg_wait_etc"] + sorted({
            key for row in members for key in row if key.endswith("_avg_wait")})
        for metric in metrics:
            values = [row.get(metric) for row in members]
            if any(value is None or not math.isfinite(float(value)) for value in values):
                continue  # A booth absent from this layout has no observations.
            values = [float(value) for value in values]
            pilot = values[:pilot_n]
            floor = etc_floor if metric == "avg_wait_etc" or metric.startswith("ETC_") else manual_floor
            beta = max(relative * abs(sum(pilot) / pilot_n), floor)
            ci = confidence_interval(values, conf)
            checks.append({
                "scenario": name, "metric": metric, "n": len(values),
                "pilot_n": pilot_n, "target_half_width": beta,
                "mean": ci["mean"], "half_width": ci["half_width"],
                "low": ci["low"], "high": ci["high"],
                "meets_target": ci["half_width"] <= beta * (1 + 1e-12),
                "pilot_required_n": required_replications(pilot, epsilon=beta, conf=conf),
                "estimated_required_n": required_replications(values, epsilon=beta, conf=conf),
            })
    return checks


def run_precision_experiment(scenarios, pilot_n=10, max_n=500, seed0=1,
                             existing_rows=(), progress=None, conf=0.95, **common):
    """Extend equally sized scenario cohorts until every wait target is met.

    Existing rows must use the requested model parameters and consecutive seeds.
    Callers loading a file should verify its provenance before passing it here.
    Raising at max_n prevents silently claiming an unmet target was reached.
    """
    rows = list(existing_rows)
    if not rows:
        rows = run_experiment(scenarios, pilot_n, seed0=seed0, progress=progress, **common)
    expected = {sc["scenario"] for sc in scenarios}
    groups = {name: sorted(r["seed"] for r in rows if r["scenario"] == name) for name in expected}
    sizes = {len(seeds) for seeds in groups.values()}
    if {r["scenario"] for r in rows} != expected or len(sizes) != 1:
        raise ValueError("Existing rows must cover every scenario equally.")
    n = next(iter(sizes))
    if any(seeds != list(range(seed0, seed0 + n)) for seeds in groups.values()):
        raise ValueError("Existing seeds must be distinct and consecutive.")
    while True:
        checks = wait_precision(rows, pilot_n=pilot_n, conf=conf)
        unmet = [check for check in checks if not check["meets_target"]]
        if not unmet:
            return rows
        target = max(check["estimated_required_n"] for check in unmet)
        if n >= max_n:
            raise ValueError(f"Precision targets remain unmet at max_n={max_n}.")
        target = min(max_n, max(n + 1, target))
        rows.extend(run_experiment(scenarios, target - n, seed0=seed0 + n,
                                   progress=progress, **common))
        n = target


# ---------- scenario grid ----------

def scenario_grid(manual=(2, 3, 4), etc_rates=(0.4, 0.6, 0.8),
                  hybrid=(False, True), total_lanes=5):
    """Full factorial design with the total number of lanes fixed.

    Hybrid configuration: one of the m manual booths becomes a hybrid lane,
    i.e. m - 1 manual + 1 hybrid + (total - m) ETC.
    """
    scenarios = []
    for m in manual:
        for p in etc_rates:
            for h in hybrid:
                config = "hybrid" if h else "standard"
                scenarios.append({
                    "scenario": f"M{m}-ETC{round(p * 100)}-{config}",
                    "manual_lanes": m, "etc_rate": p, "config": config,
                    "num_manual": m - 1 if h else m,
                    "num_hybrid": 1 if h else 0,
                    "num_etc": total_lanes - m,
                    "etc_adoption_rate": p,
                })
    return scenarios


_MODEL_KEYS = ("num_manual", "num_hybrid", "num_etc", "etc_adoption_rate")


def run_experiment(scenarios, n, seed0=1, drain=True, progress=None, **common):
    """Run every scenario with the same seed sequence (common random numbers).

    `common` holds parameters shared by all scenarios, e.g. peak_mean=3.
    `progress`, if given, is called as progress(i, total, scenario).
    """
    rows = []
    for i, sc in enumerate(scenarios):
        if progress is not None:
            progress(i, len(scenarios), sc)
        params = {**common, **{k: sc[k] for k in _MODEL_KEYS}}
        labels = {k: v for k, v in sc.items() if k not in _MODEL_KEYS}
        for row in run_replications(n, seed0, drain, **params):
            rows.append({**labels, **row})
    return rows


def summarize(rows, metrics, by="scenario", conf=0.95):
    """One row per group with mean and CI half-width of each metric."""
    groups = {}
    for row in rows:
        groups.setdefault(row[by], []).append(row)
    out = []
    for key, members in groups.items():
        line = {by: key, "n": len(members)}
        for col in ("manual_lanes", "etc_rate", "config"):
            if col in members[0]:
                line[col] = members[0][col]
        for metric in metrics:
            ci = confidence_interval([r[metric] for r in members], conf)
            line[metric] = ci["mean"]
            line[f"{metric}_hw"] = ci["half_width"]
        out.append(line)
    return out


def paired_difference(rows, scenario_a, scenario_b, metric, conf=0.95):
    """CI for metric(a) - metric(b), pairing replications by seed.

    If the interval excludes 0, the two scenarios differ significantly.
    """
    a = {r["seed"]: r[metric] for r in rows if r["scenario"] == scenario_a}
    b = {r["seed"]: r[metric] for r in rows if r["scenario"] == scenario_b}
    seeds = sorted(a.keys() & b.keys())
    result = confidence_interval([a[s] - b[s] for s in seeds], conf)
    result["significant"] = not (result["low"] <= 0 <= result["high"])
    return result
