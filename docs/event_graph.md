# Event graph

The original hand-drawn graph is kept at `docs/assets/event_graph_handdrawn.jpg`.
The diagram below is the same model redrawn so it renders on GitHub and can be edited as text.

The final notebook additionally embeds the unified event graph below. Its generic
compatible lane i covers manual, ETC and hybrid lanes, including closing and
completion. N counts all vehicles waiting or in service.

![Complete event graph](assets/event_graph_complete.png)

- Solid arrow: always scheduled. Arrow labelled with a time: scheduled after that delay.
- `[cond]` on an arrow: edge is only followed if the condition holds.
- `{ ... }` under an event: state changes executed when the event fires.
- `S` = free servers in a lane (0/1), `Q` = vehicles waiting in a lane. `i*` = chosen lane.

```mermaid
flowchart LR
    RUN(["<b>Run</b><br/>S_etc(i)=1, Q_etc(i)=0 for i=1..m<br/>S_man(i)=1, Q_man(i)=0 for i=1..n"])
    ARR(["<b>Vehicle Arrival</b>"])
    ETCA(["<b>ETC Lane Arrival</b><br/>{ Q_etc(i*)++ }"])
    MANA(["<b>Manual Lane Arrival</b><br/>{ Q_man(i*)++ }"])
    ETCS(["<b>Start Service (ETC)</b><br/>{ S_etc(i)--, Q_etc(i)-- }"])
    ETCE(["<b>End Service (ETC)</b><br/>{ S_etc(i)++ }"])
    MANS(["<b>Start Service (Manual)</b><br/>{ S_man(i)--, Q_man(i)-- }"])
    MANE(["<b>End Service (Manual)</b><br/>{ S_man(i)++ }"])
    CLOSE(["<b>Close Arrivals</b><br/>No new vehicles admitted"])
    DONE(["<b>Finish</b><br/>All admitted vehicles have departed"])

    RUN -- "t_A, if first arrival is before T" --> ARR
    RUN -- "T (arrival cutoff)" --> CLOSE
    ARR -- "t_A, if next arrival is before T" --> ARR
    ARR -- "P < ETC adoption rate<br/>i* = argmin Q_etc(i)" --> ETCA
    ARR -- "P >= ETC adoption rate<br/>i* = argmin Q_man(i)" --> MANA
    ETCA -- "[S_etc(i*) > 0]" --> ETCS
    ETCS -- "t_etc" --> ETCE
    ETCE -- "[Q_etc(i) > 0]" --> ETCS
    MANA -- "[S_man(i*) > 0]" --> MANS
    MANS -- "t_man" --> MANE
    MANE -- "[Q_man(i) > 0]" --> MANS
    CLOSE -- "[all lanes empty and idle]" --> DONE
    ETCE -- "[arrivals closed and all lanes empty and idle]" --> DONE
    MANE -- "[arrivals closed and all lanes empty and idle]" --> DONE
```

With `run(drain=True)`, closing at T stops arrivals but lets every queued/in-service
vehicle finish. The termination guards inspect all lanes, including hybrids if
configured. Time-average Q(t), B(t) and system population use [0,T), while final
waiting-time samples include all vehicles admitted before T.

## Mapping to the code (`src/tollplaza`)

| Event graph | Implementation |
|---|---|
| Run (initial state) | `Simulator.build()` creates every booth as an idle `simpy.Resource(capacity=1)` |
| Vehicle Arrival, `t_A` | `Simulator._arrivals()`; exponential gaps, mean `peak_mean` during the peak, else `OFF_PEAK_MEAN` |
| `P < 0.6` split | `etc_adoption_rate` (Bernoulli draw per vehicle) |
| `i* = argmin Q` | `TollPlaza.select_booth()`; shortest queue among compatible lanes |
| Lane Arrival, `Q++` | `booth.server.request()` in `TollPlaza.handle_vehicle()` |
| Start Service, `S--, Q--` | the request is granted (`yield request`) |
| End Service, `S++` | `booth.server.release(request)`; SimPy then starts the next queued vehicle (the `Q > 0` edge) |
| `t_etc`, `t_man` | `Simulator._service_time()`; Uniform(2, 4) and Triangular(8, 25, mode 14) |

The graph has no hybrid lane. With `num_hybrid > 0` a hybrid lane is a lane that accepts both
vehicle classes, so the arrival edges for both classes can target it. Each vehicle keeps its own
service-time distribution. Reducing the available lane count is a daily capacity
comparison; a timed maintenance closure process is not implemented.
