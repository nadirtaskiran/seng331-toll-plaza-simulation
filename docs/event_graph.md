# Event graph

![Toll plaza event graph](assets/event_graph.svg)

At opening the plaza is empty and the peak rate applies. Arrivals are scheduled before the cutoff and assigned a payment class by a Bernoulli draw. Each arrival requests one eligible lane, minimizing its waiting count. Equal waiting counts favor an idle server, and remaining ties are random. A hybrid is eligible for both classes.

When a request is granted, service starts immediately. It ends after a class-specific service time and releases the server. If that lane has a queued vehicle, the next request is granted at the same simulation time in FCFS order. Arrival, service start and departure are implemented in `TollPlaza.handle_vehicle()`.

The peak ends at 7,200 s. When a proposed gap reaches or crosses that time, the arrival process advances to peak end and draws a new exponential gap with the off-peak mean. When a gap reaches or crosses `T`, the model stops admitting vehicles and freezes the time-average areas at `T`. With draining enabled, the run finishes when all admitted vehicles have departed.

The [original hand-drawn graph](assets/event_graph_handdrawn.jpg) shows the initial two-class design.
