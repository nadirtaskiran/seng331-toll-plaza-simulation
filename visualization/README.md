# Visualization

## First 2D animation

From the repository root on Windows, after installing `.[notebook,dev]`:

```powershell
.\.venv\Scripts\python.exe visualization/animation.py
```

The viewer runs the baseline model (3 manual booths, 2 ETC gates, 60% ETC).
By default it admits cars for 600 simulation seconds, within the peak period,
then closes arrivals and finishes every remaining car.
Amber cars use cash/card; blue cars use ETC. Each car displays its vehicle ID.
Queue order, vehicles in service and counters come from actual SimPy state.
Cars ease into queue positions and toward the gate. After departure, a short exit
transition is drawn. Exit cars are already counted as departed, not inside.
These movements are presentation only: physical driving and lane-changing are
not added to the SimPy model, and its service/waiting times are unchanged.

- **Pause / Resume:** stop or continue the simulation clock.
- **Reset:** restart with the same seed, retaining the selected playback speed.
- **Speed:** simulation seconds advanced per nominal second of playback. Rendering
  performance can affect actual playback speed. Default: 5x. Use 1-3x to inspect
  short ETC services and movements; high speeds can skip entire short services.
- Up to eight waiting cars per lane are drawn. `Waiting` always counts the full
  queue; `+N` indicates cars outside the visible area.
- At the cutoff the status becomes **Arrivals closed**. No new cars enter; those
  already waiting/in service finish, followed by the last decorative exit.
  The final counters show `Arrived == Departed` and `Inside 0`.
- Time-average queues and utilization remain measured over the original arrival
  interval. Extra clearing time is reported separately by the engine.
- Pause, resume and reset also work during clearing. `--no-drain` restores the
  earlier demo behaviour, stopping at the cutoff with any remaining cars frozen.

Options and a headless still preview:

```powershell
.\.venv\Scripts\python.exe visualization/animation.py --duration 43200 --speed 60
.\.venv\Scripts\python.exe visualization/animation.py --duration 60 --speed 15
.\.venv\Scripts\python.exe visualization/animation.py --preview ../tmp/animation-preview.png --preview-time 60
.\.venv\Scripts\python.exe -m pytest -q
```

This version supports the baseline lane layout. Hybrid/scenario controls and
notebook embedding can be added separately.

## Engine interface

Owned by the visualization team. Use the engine only through the public API:

```python
from tollplaza import Simulator

sim = Simulator(on_event=my_callback).build()   # callback(event, time, vehicle, booth)
sim.run(until=t)                                # step forward in time
sim.snapshot()                                  # live queue / in-service state per lane
```

The viewer uses `sim.run(until=t, drain=True)` for incremental clearing. The
analysis equivalent is `sim.run(drain=True)` for the entire observed day plus
the remaining work, without altering the observation-time denominators.

Do not import from `tollplaza.plaza` / `tollplaza.booth` internals.
