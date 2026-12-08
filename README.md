# Toll Plaza Simulation

SimPy discrete-event simulation of a highway toll plaza with mixed manual / ETC lanes
(Modelling & Simulation course project).

## Final submission

Open **[`notebooks/term_project.ipynb`](notebooks/term_project.ipynb)** for the
submission. It imports the bundled project package and includes the verified scenario
days, so the notebook also runs on its own. The editable analysis in
[`notebooks/experiments.ipynb`](notebooks/experiments.ipynb) imports from `src/tollplaza`.

Start with the experiment walkthrough and the team's hand-drawn graph. Baseline
validation checks Little's law for each lane and the plaza, vehicle conservation,
and utilization. Section 4's **design matrix** shows all 18 configurations, their
actual lane counts and the measured outcomes with 95% intervals.
[`reports/design_matrix.csv`](reports/design_matrix.csv) contains the unrounded means
and interval half-widths (`_hw`). Wait and residence times use seconds. The CSV
stores the share waiting over 120 seconds as a fraction, and the notebook displays
a percentage. Each day starts empty, includes the two-hour peak and closes after
12 hours. Cohort delays include clearance after closing.

Windows setup and opening the final notebook:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[notebook,dev]"
.\.venv\Scripts\python.exe -m jupyterlab notebooks/term_project.ipynb
```

See `docs/SUBMISSION.md` for delivery/reproduction steps and `docs/DEMO_GUIDE.md`
for the group demo. `reports/precision_checks.csv` reports the achieved target
for both payment classes and every individual booth; the pilot estimate alone
is not treated as proof that the final interval is narrow enough.

- Problem statement: [`docs/problem_description.md`](docs/problem_description.md)
- Event graph: [`docs/event_graph.md`](docs/event_graph.md) (original hand-drawn: `docs/assets/event_graph_handdrawn.jpg`)

## Structure

```
toll-plaza-sim/
├── README.md
├── pyproject.toml            # package metadata + dependencies
├── docs/
│   ├── problem_description.md
│   ├── event_graph.md        # Mermaid event graph + mapping to code
│   └── assets/event_graph_handdrawn.jpg
├── src/tollplaza/            # the simulation engine (no analysis, no plotting)
│   ├── __init__.py           # public API: Simulator
│   ├── simulator.py          # Simulator: parameters, arrival process, run control, summary
│   ├── plaza.py              # TollPlaza: whole system + statistics collection
│   ├── booth.py              # TollBooth: one server (capacity 1) + FCFS queue
│   └── vehicle.py            # Vehicle
├── notebooks/
│   └── basic_simulation.ipynb      # one run through the public API
├── tests/test_simulator.py
├── reports/                  # figures, tables, final report (analysis team)
└── visualization/            # 2D/3D animation (visualization team)
```

## Setup

```bash
uv sync --python 3.12 --extra notebook --extra dev
uv run --extra notebook jupyter lab notebooks/basic_simulation.ipynb
uv run --extra dev pytest
```

## Contract between engine and everything else

Notebooks, reports and visualizations use only the public API:

```python
from tollplaza import Simulator

sim = Simulator(etc_adoption_rate=0.8, peak_mean=2, num_manual=2)
results = sim.run(drain=True) # finish all vehicles admitted before closing
print(sim.summary())
```

## Animation scenarios

The animation supports a hybrid lane, random continuous two-hour peak windows,
and controls to jump to the peak or restart with a new seed:

```powershell
.\.venv\Scripts\python.exe visualization/animation.py --hybrid --random-peak
```

See `visualization/README.md` for the short demo and full-day options. Analytical
experiments remain deterministic for a selected seed and fixed `peak_start`
(seconds, default 0). For example, `Simulator(peak_start=14400)` moves the peak
to hours 4-6 of the default 12-hour day.

## Closing and finishing the day

New arrivals stop at `simulation_time` (vehicles exactly at the cutoff are not
admitted). For final experiments, use `sim.run(drain=True)`: every vehicle
admitted before closing finishes, including any remaining queue.
For incremental playback use `sim.run(until=t, drain=True)`; once empty after
closing, the model stops at the actual last departure, even if `t` is later.
`sim.run()` retains the bounded-run interface for inspecting the closing state.

- `simulation_time`: observed time, capped at the arrival cutoff. All time-average
  queue/system lengths and booth utilizations use this original interval.
- `elapsed_time`: model clock, including any work after closing.
- `drain_time`: extra model time after the observation interval.
- `vehicles_inside_at_cutoff`: cars remaining at closing (`None` before closing).
- `vehicles_inside_at_end`: cars remaining at the current model time.
- `arrivals_closed` / `drain_complete`: closing and completion status.
- Waiting-time samples and served counts include post-closing completions when
  draining, so final waiting statistics describe the full admitted cohort.

For the standard day the observation interval remains 12 hours. The animation's
default 600 seconds is a short demonstration; use `--duration 43200` for a full day.

| Experimental factor | Argument |
|---|---|
| Number of manual booths | `num_manual` |
| ETC adoption rate | `etc_adoption_rate` |
| Lane configuration (hybrid lane) | `num_hybrid` (reduce `num_manual` by one to keep total lanes fixed) |
| Peak-hour intensity | `peak_mean` (mean interarrival seconds; lower means heavier traffic) |
| Reduced daily capacity | one fewer booth, e.g. `num_manual - 1`; timed maintenance is not implemented |

Visualization hooks: `Simulator(on_event=callback)` with `callback(event, time, vehicle, booth)`,
`sim.build()` then `sim.run(until=t)` to step, and `sim.snapshot()` for live lane state.
