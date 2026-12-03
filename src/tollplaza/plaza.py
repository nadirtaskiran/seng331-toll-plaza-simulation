"""Toll plaza: the whole system plus statistics collection."""

from .booth import TollBooth


class TollPlaza:

    def __init__(self, env, num_manual, num_etc, num_hybrid,
                 service_time_fn, on_event=None, observation_time=None, on_empty=None,
                 rng=None):
        self.env = env
        self.service_time_fn = service_time_fn
        self.on_event = on_event
        self.observation_time = observation_time
        self.on_empty = on_empty
        self.rng = rng                     # used only to break ties between lanes
        self.vehicles_inside_at_cutoff = None

        self.booths = (
            [TollBooth(env, f"Manual_{i + 1}", "MANUAL") for i in range(num_manual)]
            + [TollBooth(env, f"ETC_{i + 1}", "ETC") for i in range(num_etc)]
            + [TollBooth(env, f"Hybrid_{i + 1}", "HYBRID") for i in range(num_hybrid)]
        )

        # System-level statistics
        self.vehicles_inside = 0
        self.total_arrivals = 0
        self.total_served = 0
        self.max_total_queue = 0
        self.system_area = 0.0
        self._last_update = 0.0

        self.waiting_times = {"ETC": [], "MANUAL": []}
        self.waiting_over_120 = {"ETC": 0, "MANUAL": 0}
        self.booth_waits = {b.booth_id: [] for b in self.booths}
        self.system_times = {"ETC": [], "MANUAL": []}

    # ---------- statistics ----------

    def update(self):
        """Integrate the current state over the time since the last change.
        Must be called *before* any state change (and before reading results)."""
        end = self.env.now
        if self.observation_time is not None:
            end = min(end, self.observation_time)
            if self.env.now >= self.observation_time and self.vehicles_inside_at_cutoff is None:
                self.vehicles_inside_at_cutoff = self.vehicles_inside
        dt = end - self._last_update
        if dt > 0:
            self.system_area += self.vehicles_inside * dt
            for b in self.booths:
                b.queue_area += b.queue_length * dt
                b.busy_area += b.server.count * dt
        self._last_update = end

    def total_queue_length(self):
        return sum(b.queue_length for b in self.booths)

    def snapshot(self):
        """Live state of every lane (handy for visualisation)."""
        return [
            {
                "booth_id": b.booth_id,
                "type": b.booth_type,
                "busy": b.busy,
                "queue_length": b.queue_length,
                "in_service": [v.vehicle_id for v in
                               [r.vehicle for r in b.server.users]],
                "queue": [r.vehicle.vehicle_id for r in b.server.queue],
            }
            for b in self.booths
        ]

    # ---------- behaviour ----------

    def select_booth(self, etc_equipped):
        """Shortest queue among compatible lanes; ties prefer an idle lane.

        Lanes that are still exactly tied (same queue length and same busy
        state) are chosen uniformly at random, so equal lanes share the load.
        """
        candidates = [b for b in self.booths if b.accepts(etc_equipped)]
        best = min((b.queue_length, b.busy) for b in candidates)
        tied = [b for b in candidates if (b.queue_length, b.busy) == best]
        if len(tied) == 1 or self.rng is None:
            return tied[0]
        return self.rng.choice(tied)

    def _emit(self, event, vehicle, booth):
        if self.on_event is not None:
            self.on_event(event, self.env.now, vehicle, booth)

    def handle_vehicle(self, vehicle):
        """SimPy process covering one vehicle's life in the plaza."""
        env = self.env

        # --- arrival ---
        self.update()
        self.vehicles_inside += 1
        self.total_arrivals += 1

        booth = self.select_booth(vehicle.etc_equipped)
        vehicle.booth_id = booth.booth_id

        request = booth.server.request()
        request.vehicle = vehicle          # lets snapshot() identify who is where
        booth.max_queue_length = max(booth.max_queue_length, booth.queue_length)
        self.max_total_queue = max(self.max_total_queue, self.total_queue_length())
        self._emit("arrival", vehicle, booth)

        # --- wait for the server (FCFS) ---
        yield request

        # --- service ---
        vehicle.service_start_time = env.now
        waiting = vehicle.waiting_time
        self.waiting_times[vehicle.kind].append(waiting)
        self.booth_waits[booth.booth_id].append(waiting)
        if waiting > 120:
            self.waiting_over_120[vehicle.kind] += 1
        self._emit("start_service", vehicle, booth)

        yield env.timeout(self.service_time_fn(vehicle, booth))
        vehicle.service_end_time = env.now

        # --- departure ---
        self.update()                       # before releasing (queue pops on release)
        booth.server.release(request)
        booth.served += 1
        self.vehicles_inside -= 1
        self.total_served += 1
        self.system_times[vehicle.kind].append(env.now - vehicle.arrival_time)
        self._emit("departure", vehicle, booth)
        if self.vehicles_inside == 0 and self.on_empty is not None:
            self.on_empty()

    # ---------- output ----------

    def results(self):
        self.update()
        T = self._last_update

        def mean(xs):
            return sum(xs) / len(xs) if xs else 0.0

        def frac_over(kind):
            n = len(self.waiting_times[kind])
            return self.waiting_over_120[kind] / n if n else 0.0

        n_all = sum(len(w) for w in self.waiting_times.values())
        over_all = sum(self.waiting_over_120.values())

        return {
            "simulation_time": T,
            "elapsed_time": self.env.now,
            "drain_time": self.env.now - T,
            "vehicles_inside_at_cutoff": self.vehicles_inside_at_cutoff,
            "total_arrivals": self.total_arrivals,
            "total_served": self.total_served,
            "vehicles_inside_at_end": self.vehicles_inside,
            "avg_vehicles_inside": self.system_area / T if T else 0.0,
            "max_total_queue": self.max_total_queue,
            "avg_wait": {k: mean(v) for k, v in self.waiting_times.items()},
            "avg_system_time": {k: mean(v) for k, v in self.system_times.items()},
            "frac_wait_over_120": {
                "ETC": frac_over("ETC"),
                "MANUAL": frac_over("MANUAL"),
                "ALL": over_all / n_all if n_all else 0.0,
            },
            "vehicles_started_service": {
                k: len(v) for k, v in self.waiting_times.items()
            },
            "vehicles_completed": {
                k: len(v) for k, v in self.system_times.items()
            },
            "booths": {
                b.booth_id: {
                    "type": b.booth_type,
                    "avg_wait": mean(self.booth_waits[b.booth_id]),
                    "avg_queue": b.queue_area / T if T else 0.0,
                    "max_queue": b.max_queue_length,
                    "utilization": b.busy_area / T if T else 0.0,
                    "served": b.served,
                }
                for b in self.booths
            },
        }
