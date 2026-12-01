# Highway Toll Plaza with Mixed Payment Lanes

## Scenario

Vehicles traveling on an intercity highway must pass through a toll plaza before continuing their journey. The plaza consists of several parallel toll lanes, including manual lanes that accept cash/card payments and automatic lanes reserved for Electronic Toll Collection (ETC) tags. Manual lanes have longer service times, while ETC lanes process vehicles much faster.

As vehicles arrive at the toll plaza, they choose a lane based on their payment type and the current queue lengths. Each lane operates independently using a First-Come, First-Served (FCFS) queue. During rush hours, vehicle arrivals increase significantly, potentially causing long queues that may spill back onto the highway.

## System Description

- **Toll plaza:** Several parallel toll lanes.
- **Manual booths:** E.g. 3 booths accepting cash/card payments.
- **ETC gates:** E.g. 2 automatic gates accepting ETC-equipped vehicles.
- **Vehicle classes:**
  - ETC-equipped vehicles can use only ETC lanes.
  - Cash/card vehicles can use only manual lanes.
- Each lane has its own FCFS queue.
- Upon arrival, drivers select the shortest queue among the lanes available to their payment type.
- Once a vehicle joins a lane, it remains there until service is completed (no jockeying between lanes).

### Toll Plaza Operation

1. Vehicles arrive at the toll plaza according to an exponential interarrival-time distribution.
2. Each arriving vehicle is randomly assigned a payment type (ETC or cash/card) based on the ETC adoption rate.
3. The vehicle selects the shortest queue among the lanes available for its payment type.
4. The vehicle waits until the selected booth or gate becomes available.
5. The booth or gate processes the vehicle according to its service-time distribution.
6. After payment processing, the vehicle leaves the toll plaza and continues its journey.
7. During peak hours, increased arrivals may result in longer queues and higher waiting times.

## Input Parameters

- **Vehicle arrivals:** Exponential interarrival times:
  - Off-peak: Mean 8 seconds.
  - Peak: Mean 3 seconds during a 2-hour rush period.
- **Simulation duration:** 12-hour operating day containing one 2-hour peak period.
- **Vehicle payment type:** Bernoulli split at arrival:
  - ETC-equipped vehicles: 60%.
  - Cash/card vehicles: 40%.
- **Manual booth service time:** Triangular distribution (8, 14, 25) seconds.
- **ETC gate service time:** Uniform distribution (2, 4) seconds.
- **Initial number of lanes:**
  - Manual booths: 3.
  - ETC gates: 2.
- **Queue discipline:** First-Come, First-Served (FCFS).
- **Lane selection:** Shortest available queue within the vehicle's payment-type group.

## Outputs to Collect

- Average waiting time in queue for manual-lane and ETC-lane vehicles.
- Average and maximum queue length for each individual lane.
- Utilization of each manual booth and ETC gate (fraction of time busy).
- Fraction of vehicles experiencing a queue waiting time longer than 2 minutes.
- Time-average number of vehicles inside the toll plaza (including waiting and vehicles in service).
- Total number of vehicles served during the simulation period.
- Maximum total queue length across all toll lanes.

## Factors to Experiment

- **Number of manual booths:** 2, 3, 4 (with the total number of lanes fixed).
- **ETC adoption rate:** 40%, 60%, 80%.
- **Lane configuration:** Standard separate manual and ETC lanes vs. converting one manual lane into a hybrid lane that serves both vehicle classes.
- **Peak-hour traffic intensity:** Compare different arrival rates during rush hours.
- **Maintenance closures (optional extension):** Temporarily close one toll booth or gate and investigate the impact on queue lengths, waiting times, and overall system performance.