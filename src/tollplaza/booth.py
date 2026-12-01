"""Toll booth: a single server (capacity 1) with its own FCFS queue."""

import simpy

class TollBooth:
    """
    booth_type: "MANUAL" (cash/card only), "ETC" (tag only),
                "HYBRID" (accepts both classes).
    The simpy.Resource provides the FCFS queue (`server.queue`) and the
    single service slot (`server.users`).
    """

    def __init__(self, env, booth_id, booth_type):
        self.env = env
        self.booth_id = booth_id
        self.booth_type = booth_type
        self.server = simpy.Resource(env, capacity=1)

        # Statistics (time-integrals are updated by TollPlaza.update())
        self.queue_area = 0.0
        self.busy_area = 0.0
        self.max_queue_length = 0
        self.served = 0

    @property
    def queue_length(self):
        return len(self.server.queue)

    @property
    def busy(self):
        return self.server.count > 0

    def accepts(self, etc_equipped):
        if self.booth_type == "HYBRID":
            return True
        return (self.booth_type == "ETC") == etc_equipped