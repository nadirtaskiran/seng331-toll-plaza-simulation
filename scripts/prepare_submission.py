"""Refresh notebook sources and build the self-contained final notebook.

Run refresh_experiments.py first, then this script, then execute_notebooks.py.
All model cells are copied from src; do not maintain a second handwritten model.
"""

import ast
import base64
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))


def generated(cell):
    cell.metadata["submission_generated"] = True
    return cell


def standalone_source(source):
    """Remove package imports/main entry points; preserve the actual definitions."""
    source = re.sub(r"# BEGIN PROJECT ROOT.*?# END PROJECT ROOT\n", "", source, flags=re.S)
    lines = source.splitlines(keepends=True)
    omit = set()
    for node in ast.parse(source).body:
        local_import = isinstance(node, ast.ImportFrom) and (
            node.level or (node.module or "").startswith("tollplaza"))
        main_guard = isinstance(node, ast.If) and "__name__" in ast.unparse(node.test)
        if local_import or main_guard:
            omit.update(range(node.lineno - 1, node.end_lineno))
    return "".join(line for i, line in enumerate(lines) if i not in omit).strip() + "\n"


def event_graph():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

    fig, ax = plt.subplots(figsize=(16, 9), facecolor="white")
    ax.set_xlim(-.2, 16.4)
    ax.set_ylim(-.5, 10)
    ax.axis("off")
    ink, blue = "#17263b", "#2766a4"
    nodes = {
        "run": (1.5, 7.2, "Run\nAll queues empty\nAll booths idle; N = 0"),
        "arrival": (5.0, 7.2, "Vehicle arrival\nDraw class and demand\nChoose compatible lane"),
        "join": (8.8, 7.2, "Join lane i\nQ_i += 1\nN += 1"),
        "start": (13.0, 7.2, "Start service in lane i\nQ_i -= 1\nS_i = 0 (busy)"),
        "end": (13.0, 3.5, "End service in lane i\nS_i = 1 (idle)\nN -= 1; record departure"),
        "close": (1.5, 2.0, "Close arrivals\nNo more vehicles admitted\nExisting vehicles continue"),
        "finish": (7.2, 2.0, "Finish\nAll admitted cars served\nN = 0; all servers idle"),
    }
    for key, (x, y, text) in nodes.items():
        face = "#e7f3ed" if key == "finish" else "#eef4fb"
        ax.add_patch(FancyBboxPatch((x-1.4, y-.7), 2.8, 1.4,
                                    boxstyle="round,pad=0.05,rounding_size=.12",
                                    facecolor=face, edgecolor=blue, linewidth=1.4))
        ax.text(x, y, text, ha="center", va="center", fontsize=10, color=ink, linespacing=1.5)

    def arrow(start, end, text, label, rad=0):
        ax.add_patch(FancyArrowPatch(start, end, connectionstyle=f"arc3,rad={rad}",
                                     arrowstyle="-|>", mutation_scale=15,
                                     color=blue, linewidth=1.4))
        ax.text(*label, text, ha="center", va="center", fontsize=9, color=ink,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 2})

    arrow((2.95,7.2),(3.55,7.2),"first G(t), t < T",(3.25,8.18))
    arrow((6.45,7.2),(7.35,7.2),"0",(6.9,7.65))
    arrow((10.25,7.2),(11.55,7.2),"[S_i = 1], 0",(10.9,8.18))
    arrow((13,6.45),(13,4.25),"service demand s_v",(13,5.4))
    arrow((14.45,3.7),(14.45,6.9),"[Q_i > 0], 0",(15.5,5.35),rad=.48)
    arrow((1.5,6.45),(1.5,2.75),"T: arrival cutoff",(1.5,4.6))
    arrow((2.95,2),(5.75,2),"[N = 0], 0",(4.35,2.55))
    arrow((11.55,3.3),(8.65,2.2),"[closed AND N = 0], 0",(10.1,3.15))
    arrow((5.8,7.95),(4.2,7.95),"next G(t), only if t < T",(5,9.2),rad=1.25)
    ax.text(8, .25,
            "Compatible lanes: cash/card -> manual or hybrid; ETC -> ETC or hybrid.\n"
            "Choose the shortest compatible waiting queue; ties prefer idle, then random choice. FCFS within each lane.",
            ha="center", fontsize=10, color=ink)
    ax.text(8, -.40,
            "G(t): piecewise arrival rate (mean gaps 3 s in the peak, 8 s otherwise). "
            "s_v: triangular(8, 14, 25) s for manual; uniform(2, 4) s for ETC.",
            ha="center", fontsize=10, color=ink)
    fig.suptitle("Event graph: baseline and hybrid toll plaza", x=.06, ha="left",
                 fontsize=19, fontweight="bold", color=ink)
    fig.text(.06,.935,"Conditional scheduling, one server per lane, finite-day closing and clearing",
             fontsize=11, color="#52677e")
    assets = ROOT / "docs/assets"
    fig.savefig(assets / "event_graph_complete.png", dpi=150, bbox_inches="tight")
    fig.savefig(assets / "event_graph_complete.svg", bbox_inches="tight")
    plt.close(fig)


def update_analysis():
    path = ROOT / "notebooks/experiments.ipynb"
    nb = nbf.read(path, as_version=4)
    cells = []
    for cell in nb.cells:
        if cell.metadata.get("submission_generated"):
            continue
        source = cell.source
        if cell.cell_type == "code":
            if "pd.set_option" in source and "MAX_REPS" in source:
                source = source.replace("MAX_REPS = 200", "MAX_REPS = 500")
                if "paired_difference, wait_precision, run_precision_experiment," not in source:
                    source = source.replace("LaneTrace, confidence_interval, paired_difference,",
                                            "LaneTrace, confidence_interval, paired_difference, wait_precision, run_precision_experiment,")
                if "# BEGIN PROJECT ROOT" not in source:
                    bootstrap = '''# BEGIN PROJECT ROOT
import sys
ROOT = next((p for p in (Path.cwd(), *Path.cwd().parents)
             if (p / "src/tollplaza").is_dir()), None)
if ROOT is None:
    raise FileNotFoundError("Open this notebook from the extracted project directory.")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
# END PROJECT ROOT

'''
                    source = source.replace("from tollplaza import Simulator", bootstrap + "from tollplaza import Simulator")
            elif source.startswith("sim = Simulator(seed=SEED)"):
                source = '''window_residence = []
def record_residence(event, time, vehicle, booth):
    if event == "departure":
        window_residence.append(min(time, DAY_END) - vehicle.arrival_time)

sim = Simulator(seed=SEED, on_event=record_residence)
base = sim.run(drain=True)
print(sim.summary())'''
            elif source.startswith('T = base["simulation_time"]'):
                source = '''T = base["simulation_time"]
completed = sum(base["vehicles_completed"].values())
mean_system_time = sum(base["avg_system_time"][k] * base["vehicles_completed"][k]
                       for k in ("MANUAL", "ETC")) / completed
little = base["total_arrivals"] / T * mean_system_time
window_identity = sum(window_residence) / T
assert math.isclose(window_identity, base["avg_vehicles_inside"], abs_tol=1e-9)

pd.Series({
    "vehicles arrived": base["total_arrivals"],
    "vehicles served": base["total_served"],
    "mean time in system, all completed vehicles (s)": mean_system_time,
    "time-average vehicles in plaza, L over [0,T)": base["avg_vehicles_inside"],
    "arrival rate * full-cohort mean residence": little,
    "exact window identity: sum clipped residence / T": window_identity,
    "max total queue (all lanes)": base["max_total_queue"],
    "share of all vehicles waiting > 120 s": base["frac_wait_over_120"]["ALL"],
    "extra clearing time after closing (s)": base["drain_time"],
}).to_frame("value")'''
            elif source.startswith("final = pd.DataFrame(run_replications(N_BASE))"):
                source = '''final_records = run_replications(N_BASE)
while True:
    BASE_PRECISION = pd.DataFrame(wait_precision(final_records, pilot_n=PILOT, conf=CONF))
    unmet = BASE_PRECISION[~BASE_PRECISION["meets_target"]]
    if unmet.empty:
        break
    if len(final_records) >= MAX_REPS:
        raise RuntimeError("Baseline error targets not met at the replication cap.")
    target_n = min(MAX_REPS, int(unmet["estimated_required_n"].max()))
    final_records.extend(run_replications(target_n - len(final_records), seed0=len(final_records) + 1))
final = pd.DataFrame(final_records)
ci_table(final)'''
            elif source.startswith("RERUN = False"):
                source = '''RERUN = False
CACHE = ROOT / "reports/experiment_rows.csv"
grid = scenario_grid()

def progress(i, total, sc):
    print(f"{i + 1}/{total}: {sc['scenario']}")

if RERUN or not CACHE.exists():
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "scripts/refresh_experiments.py"),
                    "--rebuild", "--max-reps", str(MAX_REPS)], check=True)

import hashlib, json
from scripts.refresh_experiments import fingerprint
metadata = json.loads((ROOT / "reports/experiment_metadata.json").read_text())
assert metadata["model_sha256"] == fingerprint(), "Model changed: rerun the experiments."
assert metadata["data_sha256"] == hashlib.sha256(CACHE.read_bytes()).hexdigest(), "Data hash mismatch."
rows = pd.read_csv(CACHE)
SCENARIO_PRECISION = pd.DataFrame(wait_precision(rows.to_dict("records"), pilot_n=PILOT, conf=CONF))
assert SCENARIO_PRECISION["meets_target"].all(), "Some final CI widths exceed their fixed pilot targets."
print(f"Loaded {len(rows)} verified rows; every scenario/queue wait target is met.")'''
            cell.source = source
        else:
            cell.source = source.replace(
                "*Validation:* Little's law (L = λW) holds almost exactly. The small gap comes from the vehicles that\nare still served after closing: their time in system counts in W but falls outside the 12-hour\nwindow used for L.",
                "*Validation:* the exact finite-window identity is L = sum of each vehicle's residence clipped at T, divided by T. "
                "The assertion above checks this identity. The full-cohort mean residence includes clearing after closing, "
                "so arrival rate times that mean need not equal the [0,T) population average exactly.")
            if source.startswith("**Replications needed.**"):
                cell.source += "\n\nThe pilot n* is an initial estimate. After collecting the final days we check each achieved CI half-width against its fixed pilot target and add days if necessary. Reaching the cap raises an error; it is never reported as success."
            if source.startswith("**Common random numbers.**"):
                cell.source = '''**Common random numbers.** With the same traffic parameters and seed, standard and hybrid layouts receive the same vehicles and service demands. Changing ETC adoption intentionally changes payment classes, using shared underlying random variates.

**Replications and cache.** The first 10 seeds fix each class/booth target at max(10% of its pilot mean, the floor). Final achieved widths are rechecked; the equal-size cohorts are extended until every target passes. A cap is an error, not proof of sufficient precision. The CSV is verified against a model fingerprint and its own hash. Set `RERUN = True` to regenerate it in parallel.

These are nominal individual 95% t intervals. They are not joint 95% coverage over all queues; pilot-based sizing with a final precision check is an operational simulation procedure, not an exact sequential-coverage guarantee.'''
            if source.startswith("**Reading the scenarios.**"):
                cell.source = '''**Reading the scenarios.**

- More manual capacity or greater ETC adoption reduces pressure on manual lanes.
- If peak manual load exceeds one, queues grow during the peak; this finite-day overload is not a claim of permanent instability after the peak ends.
- A hybrid converts capacity rather than adding a sixth lane. Its effect depends on the class mix; use the paired-difference intervals above to assess both statistical and practical size.
- ETC can benefit from a hybrid when only one dedicated ETC lane remains. Avoid inferring equal lane means merely from overlapping confidence intervals.'''
            if source.startswith("## 5. Conclusions"):
                cell.source = '''## 5. Conclusions and limits

- The baseline separates slow manual payments and fast ETC processing. Time averages use the 12-hour observation period; all admitted vehicles complete for cohort waiting-time measures.
- The factorial study compares 18 layouts/adoption configurations while holding total lane count at five. Peak-load calculations explain why some manual queues grow during rush hour.
- The effect of converting a manual booth to a hybrid is reported with paired comparisons, not assumed to improve every class in every layout.
- Final precision checks cover both class means and every existing individual booth. The achieved target table is part of the result, not just the pilot n* estimate.

**Limitations:** independent terminating days start empty; there is no jockeying, physical spill-back, finite road storage or temporary maintenance process. The animated driving movements are schematic. Student-t intervals are nominal and individual; the replication procedure uses estimated variances and a finite cap.'''
        cells.append(cell)
        if cell.cell_type == "code" and cell.source == "booth_ci_table(final)":
            cells.append(generated(nbf.v4.new_markdown_cell("### Achieved baseline precision\nThe targets below remain fixed at their pilot values.")))
            cells.append(generated(nbf.v4.new_code_cell('BASE_PRECISION[["metric", "n", "target_half_width", "half_width", "meets_target"]]')))
        if cell.cell_type == "code" and cell.source.startswith("RERUN = False"):
            cells.append(generated(nbf.v4.new_code_cell('''SCENARIO_PRECISION["width_to_target"] = SCENARIO_PRECISION["half_width"] / SCENARIO_PRECISION["target_half_width"]
SCENARIO_PRECISION.groupby("scenario").agg(
    replications=("n", "first"), wait_measures=("metric", "count"),
    largest_width_to_target=("width_to_target", "max"), all_targets_met=("meets_target", "all"))''')))
    nb.cells = cells
    nbf.write(nb, path)
    return nb


def make_final(analysis):
    cells = [nbf.v4.new_markdown_cell('''# SENG 331 Term Project — P14
## Highway Toll Plaza with Mixed Payment Lanes

**Group:** Nadir Efe Taşkıran (animation and validation), Emre Alay (experiments and output analysis), Emmanuel Alabi (simulation engine and event graph).

This notebook contains the event graph, the actual SimPy implementation, experiments, confidence intervals and interpretation. It also bundles the checked scenario data, so it runs without the Python package or external CSV. Install `simpy`, `numpy`, `pandas`, `matplotlib` and `scipy`, then use Restart Kernel and Run All.

The repository additionally contains the interactive 2D animation, tests and reproducible build scripts. Confirm the course's current delivery date with the teaching staff; the supplied description contains older dates.'''),
        nbf.v4.new_markdown_cell('''# A. Model and event graph

**Entities:** vehicles, classified as cash/card or ETC. **Resources:** one capacity-one FCFS resource per lane. **State:** queue length Q_i, free-server indicator S_i, and total vehicles N.

- Baseline: 3 manual + 2 ETC lanes; 60% ETC adoption.
- Arrivals: a piecewise Poisson process, mean gaps 3 s during one continuous 2-hour peak and 8 s outside it. Main experiments fix the peak at hours 0–2 in a 12-hour day.
- Manual service: triangular(min 8, mode 14, max 25) seconds. ETC service: uniform(2,4) seconds. A hybrid accepts both classes and retains each vehicle's class-dependent service demand.
- Lane choice: shortest compatible waiting queue, idle lane preferred on ties, then uniform random selection. No jockeying.
- At T=12 hours arrivals close. All admitted vehicles finish; Q(t), B(t) and N(t) time averages remain over [0,T), while cohort waits and residence times include post-closing completion.
- Independent arrival, payment, service and tie-breaking streams support reproducible comparisons. Service demands are drawn at arrival. A sampled arrival hazard is carried across rate boundaries.

The graph uses a generic lane i and therefore covers both standard and hybrid configurations. Every arrow names its scheduling delay and, where required, its condition.''')]
    picture = ROOT / "docs/assets/event_graph_complete.png"
    diagram = nbf.v4.new_markdown_cell("![Event graph](attachment:event_graph_complete.png)")
    diagram.attachments = {"event_graph_complete.png": {"image/png": base64.b64encode(picture.read_bytes()).decode()}}
    cells.append(diagram)
    explanations = {
        "vehicle.py": "Vehicle identity, payment class, pre-drawn service demand and event times.",
        "booth.py": "A single-server FCFS lane and its time-integral statistics.",
        "plaza.py": "Compatible shortest-queue routing, service lifecycle and observed outputs.",
        "simulator.py": "Random streams, piecewise arrival process, closing and clearing controls.",
        "experiments.py": "Independent days, trace recording, t intervals, precision checks and factorial comparisons.",
    }
    for filename, description in explanations.items():
        cells.append(nbf.v4.new_markdown_cell(f"### Implementation: `{filename}`\n{description}\n\nThis cell is copied from the corresponding repository source; only package imports and script entry points are removed."))
        cell = nbf.v4.new_code_cell(standalone_source((ROOT / "src/tollplaza" / filename).read_text(encoding="utf-8")))
        cell.metadata["source_module"] = filename
        cells.append(cell)

    payload = base64.b64encode(gzip.compress((ROOT / "reports/experiment_rows.csv").read_bytes(), mtime=0)).decode()
    for original in analysis.cells:
        cell = nbf.from_dict(json.loads(json.dumps(original)))
        if cell.cell_type == "markdown" and cell.source.startswith("# Toll plaza:"):
            cell.source = cell.source.replace("# Toll plaza: experiments and output analysis", "# B. Experiments and output analysis")
            cell.source = cell.source.replace("using only the public API (`Simulator`, `tollplaza.experiments`).", "using the model and helpers defined above. The results below are generated by executing this notebook.")
        elif cell.cell_type == "code" and cell.source.startswith("RERUN = False"):
            cell.source = f'''import base64, gzip, io
RERUN = False  # True recomputes all days with the inline implementation.
grid = scenario_grid()
if RERUN:
    rows = pd.DataFrame(run_precision_experiment(grid, pilot_n=PILOT, max_n=MAX_REPS, conf=CONF))
else:
    encoded_data = "{payload}"
    rows = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(encoded_data))))
SCENARIO_PRECISION = pd.DataFrame(wait_precision(rows.to_dict("records"), pilot_n=PILOT, conf=CONF))
assert SCENARIO_PRECISION["meets_target"].all(), "Some wait targets are unmet."
print(f"Loaded {{len(rows)}} bundled scenario/day results; all wait targets met.")'''
            cell.metadata["jupyter"] = {"source_hidden": True}
        elif cell.cell_type == "code":
            cell.source = standalone_source(cell.source)
        cells.append(cell)

    cells.append(nbf.v4.new_markdown_cell('''# C. Animation and validation

The live viewer uses the same Simulator API and immutable event values. Amber cars pay cash/card; blue cars use ETC. A purple hybrid lane accepts both. Pause freezes model and visual time; Reset replays the same seed; New day chooses a new seed; Go to peak processes the preceding traffic before showing the peak.

From the extracted repository root on Windows:

```powershell
.\\.venv\\Scripts\\python.exe visualization/animation.py --hybrid --random-peak
```

This optional demonstration uses one random, continuous two-hour peak within a 12-hour day. The analysis above keeps the peak fixed for comparable experiments. A short demo is `--hybrid --duration 60 --speed 5`.

**Validation:** automated checks cover vehicle conservation, deterministic service examples, per-booth/class mean consistency, draining, reproducibility across layouts, arrival-rate boundaries, trace/time-integral agreement, animation state and controls, and achieved CI precision. Run `python -m pytest -q` in the repository. Decorative exit movements are already counted as departures and do not alter simulation metrics.'''))
    from visualization.animation import AnimationState, TollPlazaViewer
    import matplotlib.pyplot as plt
    state = AnimationState(duration=43200, seed=7, hybrid=True, random_peak=True)
    viewer = TollPlazaViewer(state, speed=60)
    viewer.go_to_peak()
    state.advance(60)
    viewer.render()
    image_path = ROOT / "docs/assets/animation_demo.png"
    viewer.fig.savefig(image_path, dpi=120)
    plt.close(viewer.fig)
    animation = nbf.v4.new_markdown_cell("![Interactive 2D animation example](attachment:animation_demo.png)")
    animation.attachments = {"animation_demo.png": {"image/png": base64.b64encode(image_path.read_bytes()).decode()}}
    cells.append(animation)
    cells.append(nbf.v4.new_markdown_cell('''# D. Demo outline

1. Explain vehicle classes, compatible lanes, shortest-queue routing and the event graph.
2. Show the source cells, one baseline day, Q(t), B(t), and the finite-window population identity.
3. Explain independent replications, the fixed pilot error targets, achieved per-booth confidence intervals and the 18-scenario paired comparisons.
4. Demonstrate the hybrid lane and random peak, Pause/Resume, Reset, New day and Go to peak.
5. Discuss the fixed lane budget, rush-hour overload, nominal individual intervals and the modelling limits.

Each group member should be able to explain the complete model and the assumptions behind their own section.'''))
    result = nbf.v4.new_notebook(cells=cells)
    result.metadata.kernelspec = {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"}
    result.metadata["submission"] = {
        "model_sha256": __import__("scripts.refresh_experiments", fromlist=["fingerprint"]).fingerprint(),
        "data_sha256": hashlib.sha256((ROOT / "reports/experiment_rows.csv").read_bytes()).hexdigest(),
        "source": "repository source cells plus checked cached data",
    }
    nbf.write(result, ROOT / "notebooks/term_project.ipynb")


def main():
    basic_path = ROOT / "notebooks/basic_simulation.ipynb"
    basic = nbf.read(basic_path, as_version=4)
    for cell in basic.cells:
        if cell.cell_type == "code":
            cell.source = cell.source.replace("results = sim.run()", "results = sim.run(drain=True)")
            cell.source = cell.source.replace("'served': results['vehicles_started_service']", "'served': results['vehicles_completed']")
            cell.source = cell.source.replace("peak_mean=2, seed=42).run()", "peak_mean=2, seed=42).run(drain=True)")
        elif cell.cell_type == "markdown":
            cell.source = cell.source.replace("## 4. Scenario example: a maintenance closure", "## 4. Scenario example: reduced daily capacity")
            cell.source = cell.source.replace("Same model with one manual booth fewer, under heavier peak traffic.",
                                            "Same model with one manual booth fewer for the entire day, under heavier peak traffic. This is a capacity comparison; a timed maintenance process is not implemented.")
    nbf.write(basic, basic_path)
    event_graph()
    analysis = update_analysis()
    make_final(analysis)
    print("Prepared updated experiments notebook, complete event graph and term_project.ipynb.")


if __name__ == "__main__":
    main()
