"""
Toll plaza discrete-event simulation engine (SimPy).

Public API (everything a notebook or visualiser needs):

    sim = Simulator(etc_adoption_rate=0.8, peak_mean=2, num_manual=2, num_etc=2)
    results = sim.run(drain=True)  # close arrivals, then finish all admitted cars
    print(sim.summary())           # human-readable report

Experimental factors map to constructor arguments:
    * number of manual booths      -> num_manual
    * ETC adoption rate            -> etc_adoption_rate
    * lane configuration           -> num_hybrid (lanes serving both classes)
    * peak-hour traffic intensity  -> peak_mean
    * maintenance closure          -> simply one fewer booth/gate
                                      (num_manual - 1 or num_etc - 1)

Random numbers come from four independent streams derived from `seed`:
arrivals, payment types, service times and lane tie-breaking. Each vehicle's
service time is drawn when it arrives. With the same seed and traffic parameters,
different lane layouts therefore see exactly the same vehicles (arrival times,
payment types and service demands). The peak starts at peak_start (default 0)
and lasts peak_duration seconds.

For visualisation, pass `on_event=callback`. The callback is invoked as
    callback(event, time, vehicle, booth)
with event in {"arrival", "start_service", "departure"}. The simulation can
also be advanced in steps: sim.run(until=t) may be called repeatedly with an
increasing t, and sim.snapshot() returns the live state of every lane.
"""

import math
import random

import simpy

from .plaza import TollPlaza
from .vehicle import Vehicle


class Simulator:

    # Fixed (non-experimental) model constants
    OFF_PEAK_MEAN = 8                 # mean interarrival time, seconds
    ETC_SERVICE = (2, 4)              # uniform(low, high)
    MANUAL_SERVICE = (8, 25, 14)      # triangular(low, high, mode)

    def __init__(self,
                 simulation_time=12 * 3600,
                 peak_duration=2 * 3600,
                 peak_mean=3,
                 etc_adoption_rate=0.60,
                 num_manual=3,
                 num_etc=2,
                 num_hybrid=0,
                 seed=42,
                 on_event=None,
                 peak_start=0):

        if not math.isfinite(peak_start) or peak_start < 0:
            raise ValueError("peak_start must be finite and non-negative.")
        if not math.isfinite(peak_duration) or peak_duration < 0:
            raise ValueError("peak_duration must be finite and non-negative.")
        if not math.isfinite(peak_mean) or peak_mean <= 0:
            raise ValueError("peak_mean must be finite and positive.")

        self.simulation_time = simulation_time
        self.peak_duration = peak_duration
        self.peak_start = peak_start
        self.peak_mean = peak_mean
        self.etc_adoption_rate = etc_adoption_rate
        self.num_manual = num_manual
        self.num_etc = num_etc
        self.num_hybrid = num_hybrid
        self.seed = seed
        self.on_event = on_event

        self.env = None
        self.plaza = None
        self.arrival_rng = None
        self.payment_rng = None
        self.service_rng = None
        self.tie_rng = None

    # ---------- setup ----------

    def build(self):
        """(Re)create the environment, plaza and arrival process."""
        # One master generator derives a separate, reproducible stream for each
        # source of randomness, so changing the lane layout cannot shift the
        # traffic inputs (common random numbers across scenarios).
        master = random.Random(self.seed)
        self.arrival_rng, self.payment_rng, self.service_rng, self.tie_rng = (
            random.Random(master.getrandbits(64)) for _ in range(4))
        self.env = simpy.Environment()
        self._arrivals_closed = False
        self._completed = self.env.event()
        self.plaza = TollPlaza(
            self.env,
            self.num_manual, self.num_etc, self.num_hybrid,
            service_time_fn=self._service_time,
            on_event=self.on_event,
            observation_time=self.simulation_time,
            on_empty=self._check_completion,
            rng=self.tie_rng,
        )
        self.env.process(self._arrivals())
        return self

    def _check_completion(self):
        if self._arrivals_closed and self.plaza.vehicles_inside == 0 and not self._completed.triggered:
            self._completed.succeed()

    def _draw_service_demand(self, etc_equipped):
        # Service time depends on the vehicle's payment type, so a hybrid
        # lane serves each class at that class's own speed. It is drawn at
        # arrival (one draw per vehicle) so the stream does not depend on the
        # order in which lanes happen to start services.
        if etc_equipped:
            return self.service_rng.uniform(*self.ETC_SERVICE)
        low, high, mode = self.MANUAL_SERVICE
        return self.service_rng.triangular(low, high, mode)

    def _service_time(self, vehicle, booth):
        return vehicle.service_demand

    def arrival_mean(self, time):
        """Mean interarrival seconds at a given time in the observed day."""
        in_peak = self.peak_start <= time < self.peak_start + self.peak_duration
        return self.peak_mean if in_peak else self.OFF_PEAK_MEAN

    def _next_arrival_time(self):
        """Carry the sampled exponential hazard across traffic-rate boundaries.

        A gap sampled before a rate change must not keep the old rate through
        that boundary. Reuse its remaining hazard with the new mean instead.
        Exactly one exponential draw is consumed per prospective arrival.
        """
        time = self.env.now
        mean = self.arrival_mean(time)
        remaining = self.arrival_rng.expovariate(1 / mean)
        boundaries = sorted({self.peak_start,
                             self.peak_start + self.peak_duration,
                             self.simulation_time})
        for boundary in boundaries:
            if boundary <= time:
                continue
            if boundary > self.simulation_time:
                break
            segment = boundary - time
            if remaining < segment:
                return time + remaining
            remaining -= segment
            time = boundary
            if time >= self.simulation_time:
                return None
            next_mean = self.arrival_mean(time)
            remaining *= next_mean / mean
            mean = next_mean
        return None

    def _arrivals(self):
        vehicle_id = 0
        while True:
            arrival_time = self._next_arrival_time()
            if arrival_time is None:
                # Admit vehicles only in [0, simulation_time). Keep a closing
                # event even if the last vehicle leaves before the cutoff.
                yield self.env.timeout(self.simulation_time - self.env.now)
                self.plaza.update()
                self._arrivals_closed = True
                self._check_completion()
                return
            yield self.env.timeout(arrival_time - self.env.now)

            vehicle_id += 1
            etc_equipped = self.payment_rng.random() < self.etc_adoption_rate
            vehicle = Vehicle(
                vehicle_id=vehicle_id,
                etc_equipped=etc_equipped,
                arrival_time=self.env.now,
                service_demand=self._draw_service_demand(etc_equipped),
            )
            self.env.process(self.plaza.handle_vehicle(vehicle))

    # ---------- run control ----------

    def run(self, until=None, drain=False):
        """Advance the model; arrivals always stop at simulation_time.

        Without drain, stop at `until` (default: simulation_time), as before.
        With drain=True and no `until`, finish every vehicle admitted before
        closing. With both arguments, step at most to `until`, stopping early
        if closing and all services are complete. Time averages always cover
        the original observation interval, excluding overtime.
        """
        if self.env is None:
            self.build()
        if drain and self._completed.triggered:
            return self.results()
        if drain and until is None:
            self.env.run(until=self._completed)
        else:
            target = self.simulation_time if until is None else until
            if target > self.env.now:
                if drain and target > self.simulation_time:
                    limit = self.env.timeout(target - self.env.now)
                    self.env.run(until=self.env.any_of([limit, self._completed]))
                else:
                    self.env.run(until=target)
            elif target < self.env.now:
                raise ValueError("Cannot run backwards in time.")
        return self.results()

    def results(self):
        results = self.plaza.results()
        results["arrival_cutoff"] = self.simulation_time
        results["arrivals_closed"] = self.env.now >= self.simulation_time
        results["drain_complete"] = self._completed.triggered
        return results

    def snapshot(self):
        return self.plaza.snapshot()

    # ---------- reporting ----------

    def summary(self):
        r = self.results()
        lines = [
            "=" * 80,
            "TOLL PLAZA SIMULATION RESULTS".center(80),
            "=" * 80,
            f"Observation time:         {r['simulation_time']:.0f} s",
            f"Elapsed incl. draining:   {r['elapsed_time']:.2f} s",
            f"Extra draining time:      {r['drain_time']:.2f} s",
            f"Vehicles arrived / served: {r['total_arrivals']} / {r['total_served']}",
            f"Still inside at end:       {r['vehicles_inside_at_end']}",
            f"Avg vehicles inside:       {r['avg_vehicles_inside']:.2f}",
            f"Max total queue:           {r['max_total_queue']}",
            "",
        ]
        for kind in ("MANUAL", "ETC"):
            lines.append(
                f"{kind:<7} avg wait {r['avg_wait'][kind]:7.2f} s | "
                f"in system {r['avg_system_time'][kind]:7.2f} s | "
                f"wait > 120 s: {100 * r['frac_wait_over_120'][kind]:5.2f}% | "
                f"started service: {r['vehicles_started_service'][kind]}"
            )
        lines.append(f"ALL     wait > 120 s: {100 * r['frac_wait_over_120']['ALL']:.2f}%")
        lines += ["", f"{'Booth':<12}{'Avg W':>9}{'Avg Q':>10}{'Max Q':>8}{'Util':>10}{'Served':>9}"]
        for bid, b in r["booths"].items():
            lines.append(
                f"{bid:<12}{b['avg_wait']:>9.2f}{b['avg_queue']:>10.2f}{b['max_queue']:>8}"
                f"{100 * b['utilization']:>9.1f}%{b['served']:>9}"
            )
        lines.append("=" * 80)
        return "\n".join(lines)


if __name__ == "__main__":
    sim = Simulator()
    sim.run(drain=True)
    print(sim.summary())
