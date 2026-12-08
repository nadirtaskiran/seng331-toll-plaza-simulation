# Toll Plaza Simulation

SimPy discrete-event simulation of a highway toll plaza with mixed manual / ETC lanes
(Modelling & Simulation course project).

**Team 29 · Project P14**

- Nadir Efe Taşkıran — **230201049** — Animation and validation
- Emre Alay — **230201007** — Experiments and output analysis
- Emmanuel Alabi — **230204904** — Simulation engine and event graph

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

## How one vehicle moves through the model

1. `Simulator` creates the SimPy clock and a plaza with one resource per lane. Its arrival process schedules a vehicle, draws its payment class and samples its service demand. The mean arrival gap is 3 seconds in the peak and 8 seconds outside it. A gap crossing a rate change uses the remaining exponential hazard at the new rate. [simulator.py](src/tollplaza/simulator.py)
2. A `Vehicle` carries its arrival time, payment class and demand. Cash/card service is triangular with minimum 8, mode 14 and maximum 25 seconds. ETC service is uniform from 2 to 4 seconds. A vehicle keeps that demand even if it uses a hybrid booth. [vehicle.py](src/tollplaza/vehicle.py) · [simulator.py](src/tollplaza/simulator.py)
3. `TollPlaza.select_booth` compares compatible lanes by the number **waiting**. Ties favor an idle booth, then a random tied booth. The vehicle requests that lane’s capacity-one FCFS resource and stays there until service. [plaza.py](src/tollplaza/plaza.py) · [booth.py](src/tollplaza/booth.py)
4. Service start records the wait. Departure records the time in the plaza and releases the booth. At changes of state, the plaza accumulates the previous queue length, busy state and vehicle count multiplied by elapsed time. Dividing each area by the 12-hour observation window gives mean queue length, utilization and mean plaza population. A callback exposes arrivals, service starts and departures to the plots and animation. [plaza.py](src/tollplaza/plaza.py)

## How one day becomes a design-matrix row

The section numbers below match both the editable and submission notebooks. Open the notebooks to see the plots and tables in order. [Editable analysis](notebooks/experiments.ipynb) · [Submission notebook](notebooks/term_project.ipynb)

| Section | What runs | What to read |
|---|---|---|
| 1. Baseline | One seeded day with three manual booths, two ETC gates and 60% ETC adoption. The first two hours are peak. The day starts empty and the remaining vehicles finish after closing. | Class and booth tables show who waited, how long they waited and how busy each lane was. This is one example day. |
| 2. Check that day | Replay the same seed. Record each lane’s queue length Q(t) and busy indicator B(t). Compare observed utilization with expected load for peak, off-peak and the whole day. | The Little’s law table uses time spent **waiting** for each lane and time spent **in the system** for the whole plaza. Clipping individual stays at closing makes them comparable with the 12-hour areas. The counts also reconcile at closing and after clearing. |
| 3. Quantify uncertainty | Start with 10 independent days. Each lane contributes one mean wait per day. Use the variation across days to form individual 95% Student-t intervals. | The pilot fixes a target half-width of 10% of the pilot mean, with a floor of 1 s for manual/hybrid waits and 0.05 s for ETC. The notebook checks the achieved widths and adds days as needed. |
| 4. Compare configurations | Cross 2, 3 or 4 nominal manual positions with 40%, 60% or 80% ETC adoption and two layouts. In the hybrid layout, convert one manual position. All 18 configurations have five lanes. The delivered study uses 127 days per configuration. | Read the **design matrix** for absolute outcomes. Read **Standard vs. hybrid: paired differences** for the effect of conversion. Each difference uses the same seed and traffic mix on both layouts. A negative hybrid-minus-standard wait means waiting fell. |
| 5. Interpret | Relate the whole-day results to peak demand and the queues seen during the peak. | A growing queue during the two-hour peak can clear once traffic slows. The experiment measures a terminating operating day and retains the opening period. |

**Follow one comparison.** In the matrix, `M4-ETC80-standard` means four manual booths and one ETC gate at 80% ETC adoption. Its mean ETC wait is 2.61 s. The matched hybrid layout has three manual booths, one ETC gate and one hybrid. Mean ETC wait falls to 0.41 s, while mean cash/card wait rises from 0.063 s to 0.100 s. Those waits describe payment classes across all compatible lanes. The separate physical-lane table shows what happened at the booths themselves. [Unrounded design matrix](reports/design_matrix.csv)

## Where to read, edit or rebuild

| File or directory | Role |
|---|---|
| [basic_simulation.ipynb](notebooks/basic_simulation.ipynb) | Short introduction to the public `Simulator` API. Run a day, inspect its results and try reduced daily capacity. |
| [experiments.ipynb](notebooks/experiments.ipynb) | Edit the experiment narrative, plots and tables here. A normal Run All executes the baseline, validation and replication analysis, reads the verified factorial data, and writes the design matrix CSV. |
| [term_project.ipynb](notebooks/term_project.ipynb) | Generated notebook for grading. With the numerical dependencies installed, it runs on its own using the bundled Python sources and scenario days. Rebuild it after editing the working notebook. |
| [src/tollplaza/experiments.py](src/tollplaza/experiments.py) | Shared experiment functions. `run_trace` records a day, `scenario_grid` defines the treatments, `flatten` turns one day into one results row, and the interval and pairing helpers compare days. [Package exports](src/tollplaza/__init__.py) provide `from tollplaza import Simulator`. |
| [experiment_rows.csv](reports/experiment_rows.csv) | Detailed experiment data. One row per configuration and seed, giving 2,286 daily observations. This is the input used to compute the 18-row design matrix. |
| [experiment_metadata.json](reports/experiment_metadata.json) and [precision_checks.csv](reports/precision_checks.csv) | The metadata records model and data fingerprints and run settings. The precision table records target and achieved half-widths for two classes and five lanes in each configuration. |
| [design_matrix.csv](reports/design_matrix.csv) and [figures/](reports/figures) | Results for readers. The CSV contains one summary row per configuration. The figures are saved exports of queue traces, busy traces, scenario waits and paired comparisons. |
| [visualization/animation.py](visualization/animation.py) | The interactive demo advances the same simulator in time steps and draws its events and snapshots. Its optional random peak is a demo setting. [Viewer controls](visualization/README.md) |
| [tests/](tests) | `test_simulator.py` covers the vehicle lifecycle and counts. `test_peak_schedule.py` checks arrival timing. `test_experiments.py` checks traces, statistics and scenarios. `test_precision.py` checks replication sizing. `test_animation.py` checks playback. [test_submission.py](tests/test_submission.py) checks the delivered data, notebook package, graph attachments, executed outputs and design-matrix numbers. |
| [docs/](docs) | The [problem description](docs/problem_description.md) and [event graph](docs/event_graph.md) explain the model. [assets/](docs/assets) holds the original drawing, rendered graph and demo screenshot. [SUBMISSION.md](docs/SUBMISSION.md) covers delivery and [DEMO_GUIDE.md](docs/DEMO_GUIDE.md) covers the presentation. |
| [pyproject.toml](pyproject.toml) and [uv.lock](uv.lock) | The project file declares the package and its model, notebook and test dependencies. The lock file records versions for `uv` to install. |

The repository also keeps the historical audit in `AUDIT_REPORT.md`. The [validation summary](reports/validation_summary.json) records the environment and results of the verified submission run. Raw test logs, the local environment, notebook checkpoints and the generated ZIP belong outside version control. For an optional machine-readable test log, use `python -m pytest --junitxml=output/tests.xml` from the project root.

## From an edit to the submission ZIP

Reading the saved notebook or opening it in Jupyter requires no build scripts. When publishing an updated version, run these steps from the repository root using the project environment.

| Step | Command | What it produces |
|---|---|---|
| 1. Refresh the data after a model or design change | `python scripts/refresh_experiments.py --rebuild` | Runs the pilot and extends the scenario cohorts until the wait targets pass. Writes the daily CSV, precision table and metadata. Use `--verify-all` to replay and compare existing days. A narrative-only edit can reuse verified data. [Source](scripts/refresh_experiments.py) |
| 2. Build the portable notebook | `python scripts/prepare_submission.py` | Checks the data and model fingerprints, reads the editable notebook, bundles the package and CSV, and writes `term_project.ipynb` with cleared outputs. This is why the builder is tracked. [Source](scripts/prepare_submission.py) |
| 3. Execute the notebooks | `python scripts/execute_notebooks.py` | Runs all three notebooks in fresh IPython processes and saves their outputs. The editable notebook exports the design matrix. The final notebook executes in isolation and must import its bundled model. [Source](scripts/execute_notebooks.py) |
| 4. Test the build | `python -m pytest -q` | Checks the simulator, experiments, animation and submission artifacts. |
| 5. Create the delivery ZIP | `python scripts/package_submission.py` | Checks the model and data fingerprints and the final notebook’s execution record, then writes and verifies `output/submission/seng331_p14_submission.zip`. [Source](scripts/package_submission.py) |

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
