r"""First 2D viewer: advance the public Simulator API and draw its snapshots.

Run from the repository root:
    .venv\Scripts\python.exe visualization/animation.py
"""

import argparse
import math
import random
from dataclasses import dataclass
from pathlib import Path

from tollplaza import Simulator


class AnimationState:
    """Keep simulation time and payment colours outside the drawing code."""

    def __init__(self, duration=600, seed=42, drain=True, hybrid=False,
                 peak_start=0, random_peak=False, peak_duration=2 * 3600):
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Duration must be a positive, finite number of seconds.")
        self.duration = duration
        self.seed = seed
        self.drain = drain
        self.hybrid = hybrid
        self.fixed_peak_start = peak_start
        self.random_peak = random_peak
        self.peak_duration = peak_duration
        if random_peak and (not math.isfinite(peak_duration) or peak_duration <= 0
                            or duration < peak_duration):
            raise ValueError("A random peak must fit entirely inside the arrival period (at least 7200 s for a two-hour peak).")
        if random_peak and peak_start != 0:
            raise ValueError("Choose either a fixed peak start or a random peak.")
        self.reset()

    def _on_event(self, event, time, vehicle, booth):
        # Copy only the value needed by the viewer, not mutable model objects.
        self.events.append((event, time, vehicle.vehicle_id, vehicle.kind, booth.booth_id))
        if event == "arrival":
            self.payment_types[vehicle.vehicle_id] = vehicle.kind
        elif event == "departure":
            self.payment_types.pop(vehicle.vehicle_id, None)

    def reset(self):
        self.time = 0.0
        self.payment_types = {}
        self.events = []
        # A separate presentation stream preserves the engine's common inputs.
        peak_rng = random.Random(f"peak-window:{self.seed}")
        self.peak_start = (peak_rng.uniform(0, self.duration - self.peak_duration)
                           if self.random_peak else self.fixed_peak_start)
        self.sim = Simulator(
            simulation_time=self.duration, seed=self.seed, on_event=self._on_event,
            num_manual=2 if self.hybrid else 3, num_etc=2,
            num_hybrid=1 if self.hybrid else 0,
            peak_start=self.peak_start, peak_duration=self.peak_duration,
        ).build()

    @property
    def peak_end(self):
        return self.peak_start + self.peak_duration

    def is_peak(self):
        return self.peak_start <= self.time < self.peak_end

    def advance(self, seconds):
        """Close arrivals at duration, then optionally finish admitted cars."""
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Time increments must be finite and non-negative.")
        if self.finished:
            return
        target = self.time + seconds
        if not self.drain:
            target = min(self.duration, target)
        if target > self.time:
            results = self.sim.run(until=target, drain=self.drain)
            self.time = results["elapsed_time"]

    @property
    def finished(self):
        if self.drain:
            return self.results()["drain_complete"]
        return self.time >= self.duration

    def snapshot(self):
        return self.sim.snapshot()

    def results(self):
        return self.sim.results()


@dataclass
class CarMotion:
    """Presentation-only interpolation; never feeds back into SimPy."""

    kind: str
    booth_id: str
    start_x: float
    target_x: float
    started_at: float
    duration: float = 1.0
    exiting: bool = False

    def position(self, time):
        progress = min(1.0, max(0.0, (time - self.started_at) / self.duration))
        eased = progress * progress * (3 - 2 * progress)
        return self.start_x + (self.target_x - self.start_x) * eased

    def retarget(self, target, time):
        if target != self.target_x:
            self.start_x = self.position(time)
            self.target_x = target
            self.started_at = time


class MotionLayout:
    """Track visible cars and short exit transitions using copied events."""

    SERVICE_X = 18.1
    EXIT_X = 25.1

    def __init__(self, visible_queue=8):
        self.visible_queue = visible_queue
        self.cars = {}
        self.event_cursor = 0

    def update(self, state, lanes, display_time=None):
        display_time = state.time if display_time is None else display_time
        latest = {}
        for event, time, vid, kind, booth_id in state.events[self.event_cursor:]:
            latest[vid] = time
            if event == "departure":
                # The vehicle has already left the simulation. Only its short
                # exit drawing remains, with colour copied before deletion.
                self.cars[vid] = CarMotion(kind, booth_id, self.SERVICE_X,
                                          self.EXIT_X, time, exiting=True)
        self.event_cursor = len(state.events)

        targets = {}
        for lane in lanes:
            for vid in lane["in_service"]:
                targets[vid] = (self.SERVICE_X, lane["booth_id"])
            for position, vid in enumerate(lane["queue"][:self.visible_queue]):
                targets[vid] = (15.7 - 1.8 * position, lane["booth_id"])

        for vid in list(self.cars):
            car = self.cars[vid]
            exit_finished = car.exiting and display_time >= car.started_at + car.duration
            outside_visible_queue = not car.exiting and vid not in targets
            if exit_finished or outside_visible_queue:
                del self.cars[vid]

        for vid, (target, booth_id) in targets.items():
            if vid not in self.cars:
                # A car with no queue approaches the gate from the front queue
                # position. A new waiting car enters from the left of its lane.
                origin = 15.7 if target == self.SERVICE_X else 0.8
                self.cars[vid] = CarMotion(state.payment_types[vid], booth_id,
                                          origin, target, latest.get(vid, state.time))
            else:
                self.cars[vid].retarget(target, state.time)


class TollPlazaViewer:
    """A schematic of actual queue positions, not a physical traffic model."""

    INTERVAL_MS = 33
    VISIBLE_QUEUE = 8
    COLOURS = {"MANUAL": "#f3ad42", "ETC": "#51b5f5"}

    def __init__(self, state, speed=5):
        import matplotlib.pyplot as plt
        from matplotlib.widgets import Button, Slider

        if not math.isfinite(speed) or not 1 <= speed <= 60:
            raise ValueError("Playback speed must be between 1 and 60.")
        self.state = state
        self.speed = speed
        self.running = True
        self.animation = None
        self.motion = MotionLayout(self.VISIBLE_QUEUE)
        self.visual_time = 0.0
        self._lane_signature = None
        self._lane_artists = {}
        self._car_artists = {}
        self._blitting = False
        self._background = None
        self.fig = plt.figure(figsize=(13, 7), facecolor="#f4f7fb")
        self.canvas = self.fig.canvas
        self._closed = False
        self.ax = self.fig.add_axes([0.06, 0.24, 0.88, 0.535])
        self.fig.suptitle("TOLL PLAZA", x=0.06, y=0.97, ha="left",
                          fontsize=24, fontweight="bold", color="#17263b")
        self.config_text = self.fig.text(0.06, 0.905, "", fontsize=11, color="#46576d")
        self.peak_text = self.fig.text(0.06, 0.875, "", fontsize=10, color="#46576d")
        self.stats_text = self.fig.text(0.06, 0.84, "", fontsize=12, color="#17263b")
        self.phase_text = self.fig.text(0.06, 0.80, "", fontsize=10, color="#46576d")
        self.fig.text(0.06, 0.18,
                      "Amber = cash/card    Blue = ETC    Numbers on cars = vehicle IDs",
                      fontsize=10, color="#46576d")
        self.fig.text(0.06, 0.145,
                      "Motion is schematic; counters follow SimPy. Cars exiting the toll are already counted as departed.",
                      fontsize=9, color="#62738a")

        self.pause_button = Button(self.fig.add_axes([0.06, 0.055, 0.09, 0.055]), "Pause")
        self.reset_button = Button(self.fig.add_axes([0.17, 0.055, 0.09, 0.055]), "Reset")
        self.new_day_button = Button(self.fig.add_axes([0.28, 0.055, 0.11, 0.055]), "New day")
        self.peak_button = Button(self.fig.add_axes([0.41, 0.055, 0.12, 0.055]), "Go to peak")
        self.speed_slider = Slider(self.fig.add_axes([0.67, 0.07, 0.23, 0.025]),
                                   "Speed", 1, 60, valinit=speed, valfmt="%0.0fx", valstep=1)
        self.pause_button.on_clicked(self.toggle_pause)
        self.reset_button.on_clicked(self.reset)
        self.new_day_button.on_clicked(self.new_day)
        self.peak_button.on_clicked(self.go_to_peak)
        self.speed_slider.on_changed(self.set_speed)
        self.render()

    def set_speed(self, value):
        self.speed = value

    def toggle_pause(self, event=None):
        if self.state.finished and not self.motion.cars:
            return
        self.running = not self.running
        self.pause_button.label.set_text("Pause" if self.running else "Resume")
        self.fig.canvas.draw_idle()

    def reset(self, event=None):
        self.state.reset()
        self.motion = MotionLayout(self.VISIBLE_QUEUE)
        self.visual_time = 0.0
        self._lane_signature = None
        self.running = True
        self.pause_button.label.set_text("Pause")
        self.render()
        self.fig.canvas.draw_idle()

    def new_day(self, event=None):
        self.state.seed = random.SystemRandom().randrange(2 ** 32)
        self.reset()

    def go_to_peak(self, event=None):
        if self.state.time < self.state.peak_start and not self.state.finished:
            self.state.advance(self.state.peak_start - self.state.time)
            self.visual_time = self.state.time
            self.render()
            self.fig.canvas.draw_idle()

    @staticmethod
    def clock(seconds):
        seconds = int(seconds)
        return f"{seconds // 3600:02}:{seconds % 3600 // 60:02}:{seconds % 60:02}"

    def _draw_car(self, x, y, vehicle_id, kind):
        from matplotlib.patches import FancyBboxPatch, Rectangle
        from matplotlib.transforms import Affine2D

        colour = self.COLOURS[kind]
        # Keep a car's artists, moving their shared transform on later frames.
        offset = Affine2D().translate(x, y)
        transform = offset + self.ax.transData
        body = FancyBboxPatch(
            (-0.62, -0.20), 1.24, 0.40,
            boxstyle="round,pad=0.02,rounding_size=0.10",
            facecolor=colour, edgecolor="#17263b", linewidth=1.1, zorder=3,
            transform=transform)
        self.ax.add_patch(body)
        artists = [body]
        for wheel_x in (-0.43, 0.30):
            for wheel_y in (-0.25, 0.19):
                wheel = Rectangle((wheel_x, wheel_y), 0.18, 0.06,
                                  facecolor="#17263b", zorder=4, transform=transform)
                self.ax.add_patch(wheel)
                artists.append(wheel)
        artists.append(self.ax.text(0, 0, str(vehicle_id), ha="center", va="center",
                                   fontsize=8, color="#17263b", zorder=5,
                                   transform=transform))
        for artist in artists:
            artist.set_animated(self._blitting)
        return offset, artists

    def _build_lanes(self, lanes):
        """Create road furniture once, rather than clearing the axes each frame."""
        from matplotlib.patches import Rectangle

        self.ax.clear()
        self._lane_artists.clear()
        self._car_artists.clear()
        self.ax.set_xlim(-3.8, 29.2)
        self.ax.set_ylim(-0.65, len(lanes) - 0.35)
        self.ax.set_axis_off()
        for row, lane in enumerate(lanes):
            y = len(lanes) - row - 1
            self.ax.add_patch(Rectangle((0, y - 0.43), 25.8, 0.86,
                                        facecolor="#e9e3f4" if lane["type"] == "HYBRID" else "#e1e8f0",
                                        edgecolor="none"))
            self.ax.plot([0, 25.8], [y - 0.43, y - 0.43], "--",
                         color="#a9b8c9", linewidth=1)
            self.ax.text(-0.4, y + 0.08, lane["booth_id"].replace("_", " "),
                         ha="right", fontsize=11, fontweight="bold", color="#17263b")
            label = {"MANUAL": "CASH / CARD", "ETC": "ETC TAG", "HYBRID": "CASH/CARD + ETC"}[lane["type"]]
            self.ax.text(-0.4, y - 0.20, label,
                         ha="right", fontsize=8, color="#62738a")
            gate = Rectangle((19.1, y - 0.37), 1.2, 0.74,
                             facecolor="#8dceb5", edgecolor="#62738a")
            self.ax.add_patch(gate)
            self.ax.text(19.7, y, "HYBRID" if lane["type"] == "HYBRID" else "TOLL",
                         ha="center", va="center", fontsize=7)
            status = self.ax.text(26.1, y + 0.08, "",
                                  fontsize=9, fontweight="bold", color="#17263b")
            waiting = self.ax.text(26.1, y - 0.20, "", fontsize=9, color="#46576d")
            self.ax.annotate("", xy=(25.4, y), xytext=(22, y),
                             arrowprops={"arrowstyle": "->", "color": "#a9b8c9"})
            hidden = self.ax.text(0.25, y, "", fontsize=9, color="#17263b")
            self._lane_artists[lane["booth_id"]] = (gate, status, waiting, hidden)
            for artist in (gate, status, waiting, hidden):
                artist.set_animated(self._blitting)

    def render(self):
        lanes = self.state.snapshot()
        self.visual_time = max(self.visual_time, self.state.time)
        self.motion.update(self.state, lanes, self.visual_time)
        results = self.state.results()
        signature = tuple((lane["booth_id"], lane["type"]) for lane in lanes)
        if signature != self._lane_signature:
            self._build_lanes(lanes)
            self._lane_signature = signature

        for lane in lanes:
            gate, status, waiting, hidden_text = self._lane_artists[lane["booth_id"]]
            gate.set_facecolor("#df7d79" if lane["busy"] else "#8dceb5")
            status.set_text("BUSY" if lane["busy"] else "IDLE")
            waiting.set_text(f"Waiting: {lane['queue_length']}")
            hidden = lane["queue_length"] - self.VISIBLE_QUEUE
            hidden_text.set_text(f"+{hidden}" if hidden > 0 else "")

        for vid in self._car_artists.keys() - self.motion.cars.keys():
            _, artists = self._car_artists.pop(vid)
            for artist in artists:
                artist.remove()

        lane_y = {lane["booth_id"]: len(lanes) - row - 1 for row, lane in enumerate(lanes)}
        for vid, car in self.motion.cars.items():
            x, y = car.position(self.visual_time), lane_y[car.booth_id]
            if vid not in self._car_artists:
                self._car_artists[vid] = self._draw_car(x, y, vid, car.kind)
            else:
                offset, _ = self._car_artists[vid]
                offset.clear().translate(x, y)

        config = "2 manual + 2 ETC + 1 hybrid" if self.state.hybrid else "3 manual + 2 ETC"
        self.config_text.set_text(f"Live SimPy state  |  {config}  |  Seed {self.state.seed}")
        mode = "random start" if self.state.random_peak else "fixed start"
        self.peak_text.set_text(
            f"Peak {self.clock(self.state.peak_start)} - {self.clock(self.state.peak_end)} ({mode})"
            f"  |  Arrivals close {self.clock(self.state.duration)}")
        clock = self.clock(self.state.time)
        phase = "PEAK" if self.state.is_peak() else "OFF-PEAK"
        if self.state.finished:
            status = "Finished - all admitted cars served" if self.state.drain else "Stopped at cutoff"
        elif results["arrivals_closed"]:
            status = "Arrivals closed - finishing remaining cars"
        else:
            status = f"{phase} - accepting arrivals until {self.state.duration:g} s"
        self.phase_text.set_text(status)
        self.stats_text.set_text(
            f"Time {clock}  |  Arrived {results['total_arrivals']}"
            f"  |  Departed {results['total_served']}"
            f"  |  Inside {results['vehicles_inside_at_end']}")
        return []

    def frame(self, frame_number):
        if self.running:
            step = self.speed * self.INTERVAL_MS / 1000
            if not self.state.finished:
                self.state.advance(step)
                self.visual_time = self.state.time
            else:
                # Let the last decorative exit finish without advancing SimPy
                # or adding overtime to the observation statistics.
                self.visual_time += step
            self.render()
            if self.state.finished and (not self.state.drain or not self.motion.cars):
                self.running = False
                self.pause_button.label.set_text("Finished")
        return []

    def _dynamic_artists(self):
        artists = [self.config_text, self.peak_text, self.stats_text, self.phase_text,
                   self.pause_button.label]
        for lane in self._lane_artists.values():
            artists.extend(lane)
        for _, car in self._car_artists.values():
            artists.extend(car)
        return sorted(artists, key=lambda artist: artist.get_zorder())

    def _draw_dynamic(self):
        for artist in self._dynamic_artists():
            self.fig.draw_artist(artist)

    def _cache_background(self, event):
        # Draw events also occur after resize, zoom and widget redraws. Recapture
        # the entire figure because the changing counters sit outside the lanes.
        if event.canvas.is_saving():
            self._background = None
            # Axes include animated artists when saving; figure-level texts need
            # drawing explicitly into the export renderer.
            for artist in (self.config_text, self.peak_text, self.stats_text, self.phase_text):
                artist.draw(event.renderer)
            return
        if self._closed or event.canvas is not self.canvas:
            return
        self._background = self.canvas.copy_from_bbox(self.fig.bbox)
        self._draw_dynamic()

    def _enable_blitting(self):
        self._blitting = True
        for artist in self._dynamic_artists():
            artist.set_animated(True)
        self.fig.canvas.mpl_connect("draw_event", self._cache_background)
        self.fig.canvas.draw()

    def _paint(self):
        # Exporting temporarily replaces Figure.canvas; a queued GUI timer must
        # never blit into that temporary canvas, or into a closed window.
        if self._closed or self.fig.canvas is not self.canvas or self.canvas.is_saving():
            return
        if self._background is None:
            self.canvas.draw_idle()
            return
        self.canvas.restore_region(self._background)
        self._draw_dynamic()
        self.canvas.blit(self.fig.bbox)

    def _tick(self):
        if (self.running and not self._closed and self.fig.canvas is self.canvas
                and not self.canvas.is_saving()):
            self.frame(0)
            self._paint()

    def _on_close(self, event):
        self._closed = True
        self.running = False
        self._background = None
        if self.animation is not None:
            self.animation.stop()

    def show(self):
        import matplotlib.pyplot as plt

        if self.fig.canvas.supports_blit:
            self._enable_blitting()
            self.animation = self.fig.canvas.new_timer(interval=self.INTERVAL_MS)
            self.animation.add_callback(self._tick)
            self.fig.canvas.mpl_connect("close_event", self._on_close)
            self.animation.start()
        else:
            from matplotlib.animation import FuncAnimation
            self.animation = FuncAnimation(self.fig, self.frame, init_func=self.render,
                                           interval=self.INTERVAL_MS, blit=False,
                                           cache_frame_data=False)
        plt.show()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=None, help="Arrival cutoff in seconds; default 600, or 43200 with --random-peak")
    parser.add_argument("--no-drain", action="store_true", help="Stop at the cutoff with remaining cars still inside")
    parser.add_argument("--speed", type=float, default=None, help="Playback speed, 1-60; default 5, or 60 with --random-peak")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--hybrid", action="store_true", help="Convert one manual booth to a hybrid (five lanes total)")
    peak_group = parser.add_mutually_exclusive_group()
    peak_group.add_argument("--random-peak", action="store_true", help="Choose a continuous two-hour peak within the day, reproducible by seed")
    peak_group.add_argument("--peak-start", type=float, default=0, help="Fixed peak start in simulation seconds (default 0)")
    parser.add_argument("--preview", type=Path, help="Save a still PNG instead of opening a window")
    parser.add_argument("--preview-time", type=float, default=60, help="Simulation time for a still preview")
    args = parser.parse_args()
    if args.preview is not None:
        import matplotlib
        matplotlib.use("Agg")
    try:
        duration = args.duration if args.duration is not None else (43200 if args.random_peak else 600)
        speed = args.speed if args.speed is not None else (60 if args.random_peak else 5)
        state = AnimationState(duration, args.seed, drain=not args.no_drain,
                               hybrid=args.hybrid, peak_start=args.peak_start,
                               random_peak=args.random_peak)
        viewer = TollPlazaViewer(state, speed)
        if args.preview is not None:
            state.advance(args.preview_time)
            viewer.render()
            args.preview.parent.mkdir(parents=True, exist_ok=True)
            viewer.fig.savefig(args.preview, dpi=150)
            print(f"Saved preview: {args.preview.resolve()}")
        else:
            viewer.show()
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
