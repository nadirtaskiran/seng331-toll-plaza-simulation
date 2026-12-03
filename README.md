# Toll Plaza Simulation

SimPy discrete-event simulation of a highway toll plaza with mixed manual / ETC lanes
(Modelling & Simulation course project).

- Problem statement: [`docs/problem_description.md`](docs/problem_description.md)
- Event graph: [`docs/event_graph.md`](docs/event_graph.md)
- Submission notebook: [`notebooks/experiments.ipynb`](notebooks/experiments.ipynb)

## Structure

```
toll-plaza-sim/
├── README.md
├── pyproject.toml            # package metadata + dependencies
├── docs/
│   ├── problem_description.md
│   ├── event_graph.md        # event graph + mapping to code
│   └── assets/               # rendered and original event graphs
├── src/tollplaza/            # the simulation engine (no analysis, no plotting)
│   ├── __init__.py           # public API: Simulator
│   ├── simulator.py          # Simulator: parameters, arrival process, run control, summary
│   ├── plaza.py              # TollPlaza: whole system + statistics collection
│   ├── booth.py              # TollBooth: one server (capacity 1) + FCFS queue
│   └── vehicle.py            # Vehicle
├── notebooks/
│   ├── experiments.ipynb         # submission notebook with model and analysis
│   └── basic_simulation.ipynb     # short demo of the public API
├── tests/test_simulator.py
├── reports/                  # figures, tables, final report (analysis team)
└── visualization/            # 2D/3D animation (visualization team)
```

## Setup

```bash
uv sync --python 3.12 --extra notebook --extra dev
uv run --extra notebook jupyter lab notebooks/experiments.ipynb
uv run --extra dev pytest
```

Restart the notebook kernel and run all cells to reproduce the results. After editing the
engine or event graph, run `python scripts/sync_submission_model.py` from the repository root
to refresh the notebook's executable model and diagram before rerunning it.

## Contract between engine and everything else

Notebooks, reports and visualizations use only the public API:

```python
from tollplaza import Simulator

sim = Simulator(etc_adoption_rate=0.8, peak_mean=2, num_manual=2)
results = sim.run(drain=True) # finish all vehicles admitted before closing
print(sim.summary())
```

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
| Day-long capacity reduction example | start with one fewer booth, e.g. `num_manual=2` |

Visualization hooks: `Simulator(on_event=callback)` with `callback(event, time, vehicle, booth)`,
`sim.build()` then `sim.run(until=t)` to step, and `sim.snapshot()` for live lane state.
