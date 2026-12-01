# Toll Plaza Simulation

SimPy discrete-event simulation of a highway toll plaza with mixed manual / ETC lanes
(Modelling & Simulation course project).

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
results = sim.run()           # dict of output statistics
print(sim.summary())
```

| Experimental factor | Argument |
|---|---|
| Number of manual booths | `num_manual` |
| ETC adoption rate | `etc_adoption_rate` |
| Lane configuration (hybrid lane) | `num_hybrid` (reduce `num_manual` by one to keep total lanes fixed) |
| Peak-hour intensity | `peak_mean` (mean interarrival seconds; lower means heavier traffic) |
| Maintenance closure | one fewer booth, e.g. `num_manual - 1` or `num_etc - 1` |

Visualization hooks: `Simulator(on_event=callback)` with `callback(event, time, vehicle, booth)`,
`sim.build()` then `sim.run(until=t)` to step, and `sim.snapshot()` for live lane state.
