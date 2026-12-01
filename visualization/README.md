# Visualization

Owned by the visualization team. Use the engine only through the public API:

```python
from tollplaza import Simulator

sim = Simulator(on_event=my_callback).build()   # callback(event, time, vehicle, booth)
sim.run(until=t)                                # step forward in time
sim.snapshot()                                  # live queue / in-service state per lane
```

Do not import from `tollplaza.plaza` / `tollplaza.booth` internals.
