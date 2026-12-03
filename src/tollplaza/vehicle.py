"""Vehicle entity."""

from dataclasses import dataclass


@dataclass
class Vehicle:
    vehicle_id: int
    etc_equipped: bool
    arrival_time: float
    service_demand: float = None      # service time, drawn at arrival

    booth_id: str = None
    service_start_time: float = None
    service_end_time: float = None

    @property
    def kind(self):
        return "ETC" if self.etc_equipped else "MANUAL"

    @property
    def waiting_time(self):
        if self.service_start_time is None:
            return None
        return self.service_start_time - self.arrival_time

    @property
    def service_time(self):
        if self.service_end_time is None:
            return None
        return self.service_end_time - self.service_start_time
