# SENG-331 Project 14 audit

The original audit and its first fixes describe the audited main branch. For the combined submission and its current results, see [Submission integration](#submission-integration) below.


Audited commit `bc43a2d14188f5577e67dbaf6dbb12b5884f085f`. The primary submission candidate is [experiments.ipynb](notebooks/experiments.ipynb), which contains the baseline analysis, replication study and factor experiments. [basic_simulation.ipynb](notebooks/basic_simulation.ipynb) is a companion demo with stale saved outputs. The largest submission gaps are the missing embedded event graph and SimPy model code, missing lane-level confidence intervals and unchecked precision targets.

## 1. Sync summary

| Item | Result |
| --- | --- |
| Local branch | `main`. It had no upstream, so the comparison used `origin/main`, the default confirmed by `git remote show origin`. |
| Before | `b35c02ae90165da3c415067518467dda3871feec` |
| Incoming comparison | After `git fetch origin --prune`, local `main` was 0 ahead and 4 behind. The diff covered 11 files, with 4,286 insertions and 234 deletions. |
| After | `git pull --ff-only origin main` succeeded. `HEAD` and `origin/main` both resolve to `bc43a2d14188f5577e67dbaf6dbb12b5884f085f`. |
| Pre-sync backup | `stash@{0}` at `1b958e58da840571c1ab721b892d54463a030aa9` with message `pre-sync backup`. The first stash attempt hit a sandbox permission error on `.git/index.lock`. The approved retry succeeded and issued LF-to-CRLF warnings for `pyproject.toml` and `uv.lock`. |
| Stash pop and recovery | The pop conflicted in `pyproject.toml` and `tests/test_animation.py`, and Git retained the backup. After pausing, I followed the instruction to take the remote version. I restored the tracked project files and index from `origin/main` and removed the three pre-sync untracked files from the working tree after verifying their contents against the stash. The backup remains available, and the tracked working tree and index match the audited commit. |

Incoming commits from `git log --oneline HEAD..origin/main` before the pull

- `bc43a2d` Merge pull request #2 from nadirtaskiran/analysis/experiments
- `51517e1` Add experiments notebook: metrics, Q(t)/B(t), replications, scenario comparison
- `5bcef03` Address review: completed counts, separate RNG streams for common random numbers
- `6b3ec71` Add per-booth waits, time in system, random tie-breaking and experiment helpers

## 2. Run summary

The notebooks import the engine from `src/tollplaza/{simulator,plaza,booth,vehicle}.py` and the analysis helpers from `src/tollplaza/experiments.py`. The 2D viewer is `visualization/animation.py`. Dependencies are declared in `pyproject.toml:9–17` and pinned in `uv.lock`. The committed experiment cache is `reports/experiment_rows.csv`.

I used the Jupyter kernel through nbconvert's `ExecutePreprocessor` with Python 3.12.13, SimPy 4.1.2, NumPy 2.5.5, SciPy 1.18.1 and Matplotlib 3.11.2. Windows Application Control blocked the temporary virtualenv launcher and the locked pandas 3.1.2 extension (`pandas_datetime`), including with the base interpreter. I used the installed Python interpreter with lockfile dependencies in a temporary directory and the cached pandas 3.0.5 wheel as the sole version substitution. The temporary execution directories and output notebooks were outside the repository. The no-cache run used a temporary copy of the notebook's expected directory layout so its CSV write stayed outside the repository.

| Run | Result | Total wall time |
| --- | --- | ---: |
| Basic, locked pandas | Failed at cell 2 on pandas import | 14.11 s |
| Experiments, locked pandas | Failed at cell 2 on pandas import in both cache modes | See import error above |
| Basic, pandas 3.0.5 | Passed all 7 code cells | 6.67 s |
| Experiments, pandas 3.0.5, committed cache | Passed all 19 code cells | 19.25 s |
| Experiments, pandas 3.0.5, no cache | Passed all 19 code cells. Recomputed the pilot and all 18 configurations at 85 replications per configuration. | 319.19 s |

The three successful notebook executions took 345.10 s in total.

Successful run warnings were from the Windows Jupyter runtime. IPykernel warned about local TCP without encryption, and pyzmq used a selector thread because the Windows Proactor loop lacks its reader API. The initial attempts also logged permissions warnings for the default IPython profile. The successful retry used a temporary IPython profile. No model cell emitted an error or a stderr warning. A first test run had 25 passes and one Windows DLL-load failure in SciPy (`cython_lapack`). A repeat with the same test dependencies passed all 26 tests in 5.55 s. The headless viewer generated a PNG preview at simulation second 60.

**Saved-output check.** Both Exp reruns matched the saved numerical text results after whitespace normalization and all six figure images pixel for pixel (Exp 4–31). Cell 25 emitted regeneration progress in the no-cache run and produced a CSV byte-identical to the committed 1,530-row file. A separate direct SimPy replay also matched every populated CSV field. Basic's outputs changed across its baseline, comparison and event demo (Basic 4, 6–7, 9, 11, 13). In Basic 4, the old 6,768 arrivals and 6,767 departures became 6,860 and 6,859. The saved manual utilization range of 15.2–50.2% became 32.6–33.6%. The bounded run leaves one vehicle inside at the cutoff.

## 3. Requirements matrix

`Exp` refers to [notebooks/experiments.ipynb](notebooks/experiments.ipynb) and `Basic` to [notebooks/basic_simulation.ipynb](notebooks/basic_simulation.ipynb). Cell numbers are one-based and count Markdown cells. References to `simulator.py`, `plaza.py`, `booth.py`, `vehicle.py` and `experiments.py` are to files in `src/tollplaza/`. The attached PDF is the source of course requirements. General requirements are on PDF pages 1–2 and Project 14 spans PDF pages 3–5, labelled 14–16 in the original document. The request adds verification criteria and specifies five baseline lanes and a 12-hour day. Repo documentation supplies implementation evidence.

| ID | Requirement | Source (General brief / P14 section) | Status | Evidence (file plus cell number or line) | Notes |
| --- | --- | --- | --- | --- | --- |
| A1 | Draw and embed a matching event graph | General brief p. 1 | PARTIAL | `docs/event_graph.md:9–60`, `docs/assets/event_graph_handdrawn.jpg`, Exp 1–33, Basic 1–14 | Two external versions exist. Neither notebook embeds a diagram. The handwritten version lacks closing and finish. The Mermaid version contains both. |
| A1a | Graph covers actual events and state | General brief p. 1, audit detail | PARTIAL | `docs/event_graph.md:9–22,40–60`, `simulator.py:76–101,116–140`, `plaza.py:93–135` | Run initializes free-server (S_i) and waiting (Q_i). The diagram shows class routing, start, end, cutoff and drain completion. Peak starts implicitly at initialization, and there is no event scheduled to switch the rate at its end. Add timing, peak/closed status, number inside and the hybrid path. Lane close/open applies only to an optional timed maintenance policy. |
| A1b | Graph conditions and delays match the implementation | General brief p. 1, audit detail | PARTIAL | `docs/event_graph.md:24–37,49–60`, `plaza.py:76–87,97–135`, `simulator.py:103–140` | Class test, service delays and closing guards correspond. The drawing omits idle preference, random ties, the nonstationary arrival boundary and class-specific service at a hybrid. The arrival-to-request and request-to-start transitions have zero scheduled delay when a lane is idle, and departure hands off to a queued vehicle at the same timestamp. Label these and the draws explicitly. |
| A2 | Implement in Python using SimPy | General brief p. 1 | MET | `simulator.py:31–36,76–101,116–169`, `booth.py:13–17`, `plaza.py:93–135` | Uses a SimPy environment, timeout events, processes and resources. |
| A3a | Include the SimPy code in the delivered notebook | General brief p. 1 | MISSING | Exp 1–4, Basic 1–4, `simulator.py:76–169`, `plaza.py:93–135` | Both notebooks import and call the model. The brief explicitly asks for the SimPy code in the notebook. Include the model in executable cells sourced from the same implementation. |
| A3b | Explain the model, assumptions, inputs and how to run | General brief p. 1 | PARTIAL | Exp 1–4, 9, 16, 18, 22, 24–25, 33, Basic 1, 10–14, `README.md:25–37` | Termination, factors and analysis are explained. Add complete parameter and lane rules in one place, document setup and notebook selection in the notebook, and update the basic-demo README and next-steps text. |
| A4 | Notebook ready to support the class design and implementation demo | General brief pp. 1–2 | PARTIAL | Exp 1, 4–14, 17–33, Basic 4, `README.md:32–37` | Experiments has organized tables and plots. The graph, missing lane CIs, precision gaps and stale demo need attention. The presentation itself is outside the audit. |
| B1 | Average delay per lane queue and per lane type | General brief p. 1 and P14 p. 4 | ADAPTED | Exp 5–6, `vehicle.py:21–25`, `plaza.py:115–120,139–180` | One queue per lane. The baseline reports all five means and vehicle-weighted manual/ETC means. Both views are labelled. The hybrid distinction is in D6a. |
| B2 | Average time in system, including waiting and service | General brief p. 1 | PARTIAL | Exp 5, 7, 17, 20, 26, `plaza.py:123–132,163–175` | Correctly measures departure minus arrival and reports class means. Cell 7 computes the completion-weighted plaza mean for Little's law but omits it as a standalone output. The general requirement applies even though P14's list omits it. |
| B3 | Time-average number waiting in each lane queue | General brief p. 1 and P14 p. 4 | MET | Exp 6, 9–11, `booth.py:25–31`, `plaza.py:40–54,176–183` | Computes event-time area under waiting-only (Q_i(t)) divided by (T). Section 5 reproduces all five areas from event traces. |
| B4 | Time-average number in the whole system | General brief p. 1 and P14 p. 4 | MET | Exp 7, `plaza.py:40–54,97–109,126–132,153–164` | Counts arrivals minus departures, integrates over `[0,T)`, and divides by (T). Includes waiting and service. |
| B5 | Time-weighted utilization per booth or gate, plus manual and ETC group averages | General brief p. 1 and P14 p. 4 | PARTIAL | Exp 6, 13–14, `booth.py:13–17`, `plaza.py:40–54,176–183` | One capacity-one lane is one servicing point. The per-lane busy fractions are correct. Add average busy fraction over the servers in each baseline group and report the hybrid separately. |
| B6 | Step plot of (B_i(t)) for every booth and gate | General brief p. 1 | ADAPTED | Exp 12–14, `experiments.py:24–61` | Cell 13 shows all five raw 0/1 traces with post steps during a documented 10-minute peak window. Cell 14 shows full-day 15-minute means for one booth and one gate. Add full-day per-lane views for clearer coverage and extend the binned step through the final interval. |
| B7 | Step plot of (Q_i(t)) for every lane | General brief p. 1 | MET | Exp 9–11, `experiments.py:24–69` | Event-based, right-continuous post steps for all five queues, with a full-day view and a peak zoom. |
| B8 | Event-time areas and consistently labelled units | General brief p. 1, audit detail | MET | Exp 2, 5–7, 9–14, `simulator.py:41–49`, `plaza.py:40–54,98,127,139–182` | State changes on requests and departures, including same-timestamp grants. Areas accrue before those changes and stop at the cutoff. Waits, service and thresholds use seconds, charts show hours or clock-style ticks and utilization is a fraction or labelled percent. |
| C1 | Pilot replications, independent days and Student-t CIs per queue | General brief p. 2 | PARTIAL | Exp 2, 16–17, `experiments.py:93–127`, `simulator.py:76–96` | Ten pilot runs, fresh model per distinct seed, 95% Student-t intervals over per-day averages. The reporting list contains only class waits even though all lane columns are available. |
| C2a | Define the error margin β and estimate required replications | General brief p. 2 | PARTIAL | Exp 2, 18–19, 24–25, `experiments.py:130–148` | β is the larger of 10% of the absolute pilot mean and a floor in seconds, 1 s for manual and 0.05 s for ETC. Counts start at the pilot size and increase until `t(0.975, n−1) × pilot SD / √n ≤ β`. Targets and sizing omit the individual queues. |
| C2b | Rerun at the required count, report adjusted CIs and verify half-width ≤ β | General brief p. 2, audit detail | PARTIAL | Exp 19–21, 25–26, `reports/experiment_rows.csv:1–1531` | Baseline reruns seeds 1–10, with both class targets met. Scenario regeneration uses the maximum pilot requirement subject to a 200 cap and reuses the pilot seeds. Four scenario class intervals exceed β at 85 replications. No lane target check or adaptive extension is implemented. |
| C3 | Investigate effects on key outcomes | General brief p. 2 and P14 p. 5 | MET | Exp 22–33, `experiments.py:153–225` | Full factorial comparisons show wait, system time, tail fraction, plaza occupancy and congestion. The hybrid contrast is paired. Precision exceptions are in C2b. |
| C4 | Terminating independent days, no warm-up, full vehicle cohort for delay | General brief p. 2, audit detail | ADAPTED | Exp 1, 16, `simulator.py:76–101,116–169`, `plaza.py:115–132,163–175`, `experiments.py:100–106,116–127` | Explicitly documented and implemented in Exp. Arrivals stop at 12 h and clearing completes all pre-close vehicle waits and system times. Time-average states use 12 h. Basic uses the bounded default and its waits omit anyone who has yet to start service at cutoff. |
| D1 | Three manual and two ETC lanes, with their own FCFS queues | P14 p. 4 | MET | Exp 3–4, `simulator.py:46–55`, `plaza.py:19–23,102–123`, `booth.py:9–17` | Five distinct capacity-one SimPy resources, each with its own FCFS waiting list. |
| D2 | Restrict vehicles by payment type and assign 60% ETC at arrival | P14 p. 4 | MET | `simulator.py:46–53,132–140`, `booth.py:33–36`, `plaza.py:76–87` | Baseline uses a per-arrival Bernoulli split. Both classes can use the shared lane when the hybrid factor is enabled. |
| D3 | Choose a compatible shortest queue once and specify ties | P14 p. 4 | ADAPTED | Exp 8–9, 33, `booth.py:25–31`, `plaza.py:76–87,93–123`, `simulator.py:78–95` | Uses waiting count, then idle preference, then uniform random ties in normal Simulator runs. The code documents the full rule. Exp omits idle preference. The vehicle keeps its selected lane. |
| D4a | 12-hour day with one documented 2-hour peak, then off-peak | P14 p. 4 | ADAPTED | Exp 1–2, Basic 1, `simulator.py:41–49,116–130` | Places the peak at opening, `[0,7200)`, and the cutoff at 43,200 s. Timing is documented. |
| D4b | Exponential arrivals with an exact rate change | P14 p. 4, audit detail | PARTIAL | `simulator.py:116–140` | Correct within the peak and off-peak segments. A gap drawn before 7,200 s can land after it, carrying the higher peak intensity past peak end for that gap. With the peak at (t=0), there is no crossing into it from an earlier off-peak stage. |
| D5 | Manual triangular 8/14/25 s and ETC uniform 2–4 s | P14 p. 4 | MET | `simulator.py:41–44,103–114,134–139`, `plaza.py:115–124` | Python's low/high/mode order is correct. Baseline completed service samples average 15.546 s manual and 3.000 s ETC. |
| D6a | Average queue delay per lane type | P14 p. 4 | PARTIAL | Exp 5–6, 26, 31, `plaza.py:115–120,163,176–183` | Baseline payment-class and lane-type means coincide. Hybrid scenarios report payment-class means and a separate `Hybrid_1` mean. Dedicated manual/ETC lane-type aggregates are implicit in the per-lane rows and should be shown separately if describing physical lanes. |
| D6b | Average and maximum queue length per lane | P14 p. 4 | MET | Exp 6, `plaza.py:40–54,97–109,176–183` | Average is time weighted. Maximum is the greatest waiting count found after an arrival request. With arrivals closed, queues can only shrink. |
| D6c | Utilization of each booth or gate | P14 p. 4 | MET | Exp 6, `plaza.py:40–54,176–183` | Each value is busy-time area divided by the observation length. |
| D6d | Fraction waiting longer than two minutes | P14 p. 4 | MET | Exp 5, 7, 17, 26, `vehicle.py:21–25`, `plaza.py:115–120,146–168` | Strict `waiting > 120` seconds, excluding service. With drain the denominator is every admitted vehicle, overall and per class. The label documents the strict comparison. |
| D6e | Time-average number of vehicles in the plaza | P14 p. 4 | MET | Exp 7, 17, 26, `plaza.py:40–54,98–100,126–132,153–164` | Direct integral of the entire population over the operating day. |
| D7a | Vary manual lanes 2/3/4 with five lanes total | P14 p. 5 | MET | Exp 22, 26, `experiments.py:153–173` | ETC gates are 3/2/1 respectively. A hybrid uses one of the manual positions. |
| D7b | Vary ETC adoption 40/60/80% | P14 p. 5 | MET | Exp 22–27, `experiments.py:153–173` | All three values are crossed with the lane-count and hybrid factors. |
| D7c | Convert one identified manual booth to a hybrid and serve both classes | P14 p. 5 | ADAPTED | Exp 22, 31, `experiments.py:153–173`, `plaza.py:19–23,76–87`, `booth.py:33–36`, `simulator.py:103–114` | Reduces the manual count by one and adds `Hybrid_1`. Both classes consider it under the same rule and retain their class service distributions. Exp documents eligibility and service but does not identify the replaced label. Under sequential lane IDs and interchangeable booths, interpret it as replacing `Manual_m`. |
| D7d | Replicated design and CIs on outcomes or comparisons | P14 p. 5 and General brief p. 2 | PARTIAL | Exp 24–30, `experiments.py:100–127,153–225`, `reports/experiment_rows.csv:1–1531` | Full (3×3×2) factorial with 85 distinct seeds per cell, 95% t CIs for outcomes and paired hybrid-minus-standard contrasts. With adoption held fixed, equal seeds give identical traffic inputs across layouts. Changing adoption changes some class assignments and service demands while preserving common arrival times and underlying draws. Several intervals miss the chosen precision. |
| D8 | Temporary lane closure during operation | P14 p. 4, optional | MISSING | Basic 10–11, `README.md:74–80`, `docs/event_graph.md:58–60`, `plaza.py:19–23,76–87` | The example removes a booth for the entire run and changes peak intensity for both arms. No close/reopen event, admission rule or service preemption exists. Relabel as a reduced-capacity scenario if leaving the extension out. |
| D9 | Working 2D or 3D animation | General brief p. 2, 10% bonus | MET | `visualization/README.md:3–46`, `visualization/animation.py:140,290–327`, `tests/test_animation.py:24–154` | The 2D viewer uses live SimPy state. Headless preview rendering and automated playback, pause, reset and drain tests passed. Interactive display and controls were not exercised manually. |
| E1 | Check utilization from offered load, with separate peak and off-peak views | Audit check from P14 p. 4 inputs | PARTIAL | Exp 6, 12–15, 22–23, `plaza.py:40–54` | Existing notebook shows baseline per-lane utilization and a binned illustration. The audit computes expected versus observed group values by period in §5. A peak summary table is optional. |
| E2 | Little's law for each queue and the plaza | Audit check from General brief p. 1 | PARTIAL | Exp 7–8, `plaza.py:40–54,115–132,153–182` | Exp checks plaza-wide only. The audit validates all five queues and the finite-horizon boundary correction in §5. |
| E3 | Vehicle count conservation at closing and after clearing | Audit check from P14 p. 4 horizon | MET | Exp 4, 7, `plaza.py:97–100,126–135,153–160`, `simulator.py:99–101,144–169` | Arrival and departure bookkeeping balances at both boundaries. See §5 for the counts. |
| E4 | Identify peak overload for each factor configuration | Audit check from P14 p. 5 factors | PARTIAL | Exp 22–23, 32–33, `experiments.py:153–173` | Exp calculates standard manual loads and mentions the worst ETC load. It omits ETC across the grid and the hybrid shared-capacity model. See §5 for the 18-configuration check. |
| I1 | Interpret highway spill-back in the scenario | P14 p. 4 scenario | ADAPTED | Exp 33, `plaza.py:19–23,97–109`, `booth.py:13–17` | The model permits unrestricted waiting and documents that it excludes physical spill-back. The brief specifies no capacity, geometry or spill-back outcome. |
| Admin 1 | Group of two or three students | General brief p. 1 | PARTIAL | Attached PDF p. 1, `README.md:1–7` | Team size is outside software verification and could not be established from the submission. |
| Admin 2 | Email group and project title to the research assistants, copying the instructor | General brief p. 2 | PARTIAL | Attached PDF p. 2, `docs/problem_description.md:1` | Project title is available. Group membership and whether registration was sent are unverified. |
| Admin 3 | Delivery and demo dates for the current term | General brief pp. 1–2 | CONFLICT | Attached PDF filename and p. 2 | The title indicates Fall 2026 and the stated dates are in December 2025. See §7. |

## 4. Bugs and correctness issues

1. **High — missing per-queue intervals and unverified precision.** Exp 17, 19–20 and 25 size and display payment-class estimates, despite available per-lane means (`experiments.py:93–105`). In the four borderline-overload scenario-layout combinations in §5, the final manual class half-width remains above its target. Add all active lane waits to the pilot and final CI tables. Define β in seconds for each lane, including the hybrid, and show pilot (n_0), proposed (n^*), actual (n), CI, target and an explicit pass/fail. Size a second stage with a documented rule, check the achieved width and extend the run or report the unmet target and cap. Preserve seed pairing across configurations used in a contrast.
2. **High — notebook delivery misses two explicit brief items.** Exp 1–4 and Basic 1–4 call package APIs, while the model and both graphs live outside the notebooks (`docs/event_graph.md:3–4,11–60`). Embed an updated rendered diagram and include a readable executable SimPy model in the submission notebook. Use the same model definitions for analysis and the repository package so the notebook and code agree during the demo.
3. **Medium — exponential gap can straddle the rate boundary.** `simulator.py:119–130` samples a gap based on the clock at the previous arrival and carries it over peak end. In a controlled replay, a 2 s gap drawn at 7,199 s using the peak rate scheduled an arrival at 7,201 s. This gives the first post-peak arrival too high a short-term hazard. Schedule the rate boundary and redraw at 7,200 s if the candidate crosses it, or use thinning. Update the graph and rerun affected outputs.
4. **Medium — stale and misleading notebook entry points.** Basic 4 has results from earlier model behavior, and Basic 7 labels vehicles *starting* service as `served`. Basic 11 truncates both runs and calls a day-long lane removal a maintenance closure. Both seed-42 examples had started service for every arrival at closing. A backlog at closing could omit those vehicles' waits in other runs. `README.md:25–37` opens Basic and omits Exp. Point setup at Exp, refresh Basic, distinguish starts and departures, use draining for final cohort measures, and label the four-lane example as a capacity scenario. For locked reproducibility, verify a trusted environment can import the pinned pandas wheel and run both notebooks from their documented working directory.
5. **Medium — load, cache and conclusion checks are too limited.** Exp 23 covers standard manual load only. Exp 25 reads a relative CSV without checking the expected grid, seeds, configuration or precision. Exp 24 overstates shared inputs where adoption changes, and Exp 32's description of hybrid use as mostly an idle-lane choice is stronger than the observed metrics support. Record run settings with the cache and validate keys and row counts. Add an all-scenario load table using the method in §5. Describe positive peak queue growth as a tendency and illustrate it with peak queue backlogs. Treat paired intervals as pointwise unless adding a multiple-comparison procedure.
6. **Low — presentation outputs omit or obscure useful totals.** Exp 7 computes the overall time in system but only displays its product with the arrival rate. Exp 6, 13–14 omit group utilization, and the last 15-minute bin in Exp 14 has no right endpoint for the plotted step. Print the completed-vehicle-weighted plaza time, add manual/ETC group busy fractions and draw the last bin through 12 h.

## 5. Sanity-check results

### Baseline utilization and service times

Theoretical values use `ρ = λE[S]/c`, with 7,200 seconds at `λ=1/3` and 36,000 seconds at `λ=1/8` for total arrivals, then the 40/60 payment split. Whole-day expected offered loads are the time-weighted combination of these two rates. Observed utilization in the seed-42 run is the arithmetic mean of booth busy fractions within each type. I evaluated the event-area counters at 7,200 s and 43,200 s and differenced the two areas for the off-peak values (`plaza.py:40–54,176–183`, Exp 4, 6 and 13).

| Group | Off-peak expected / observed | Peak expected / observed | Day expected / observed |
| --- | ---: | ---: | ---: |
| Manual (3) | 0.2611 / 0.2614 | 0.6963 / 0.6716 | 0.3336 / 0.3297 |
| ETC (2) | 0.1125 / 0.1124 | 0.3000 / 0.2946 | 0.1438 / 0.1428 |

The largest difference was 2.47 percentage points at the manual peak. Seed 42 realized 0.12986 manual arrivals/s during the peak versus the expected 0.13333. Over the first 10 baseline seeds the manual peak busy fraction was 0.6962 and ETC was 0.3015. The realized ETC share for seed 42 was 4,111/6,860 (59.93%). Measuring actual start-to-end service on all drained baseline vehicles gave manual **15.5455 s** from 2,749 vehicles (observed 8.071–24.758 s) and ETC **3.0004 s** from 4,111 vehicles (observed 2.0003–3.9992 s), against expected **15.6667 s** and **3.0000 s**. See `simulator.py:103–114,119–140`, `vehicle.py:27–31` and `plaza.py:115–132`.

### Little's law, event areas and conservation

For each lane use its own routed arrivals divided by (T=43,200) and the mean waiting time of those vehicles. For the plaza use total arrivals divided by (T) and mean arrival-to-departure time. Because full waits and stays can extend past the fixed observation window, clipping each vehicle's interval to (T) gives the exact finite-window counterpart. Integration of the emitted (Q(t)) and (B(t)) traces matched all engine lane averages to floating-point precision. Evidence is Exp 6–10 and `experiments.py:24–69`, `plaza.py:40–54,97–135,153–183`.

| Scope | Arrivals | Wait or stay (s) | Observed (L) | Full `λW` | Clipped `λW` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Manual_1 queue | 902 | 1.800942 | 0.037603 | 0.037603 | 0.037603 |
| Manual_2 queue | 911 | 1.918994 | 0.040468 | 0.040468 | 0.040468 |
| Manual_3 queue | 936 | 1.803054 | 0.039066 | 0.039066 | 0.039066 |
| ETC_1 queue | 2,055 | 0.084930 | 0.004040 | 0.004040 | 0.004040 |
| ETC_2 queue | 2,056 | 0.098688 | 0.004697 | 0.004697 | 0.004697 |
| Whole plaza | 6,860 | 8.820259 | 1.400578 | 1.400625 | 1.400578 |

At closing, **6,860 = 6,859 departures + 1 inside**. After a **2.0152 s** drain, **6,860 = 6,860 + 0**. The final vehicle was in service at Manual_1, accounting for the entire plaza gap of about 0.00004665 vehicles. Summing the five queue averages and five busy fractions also gives 1.400578. The baseline maximum waiting counts were 3, 3, 2, 3 and 3 in table order, with 8 as the simultaneous maximum across lanes. Zero baseline vehicles waited over 120 s (Exp 4–7 and `plaza.py:105–120,153–183`). Every one of the 1,530 drained scenario replays ended with departures equal to arrivals. In 1,018 days, clearing extended past the cutoff.

### Peak overload across the factor grid

For `m` original manual positions, `e = 5 − m` dedicated ETC gates and adoption `p`, manual offered work per second is `A = (1 − p) × (47/3)/3` and ETC work is `E = p × 3/3 = p`. Standard loads are `A/m` and `E/e`. For a hybrid layout, `A/m` is a manual-only lower bound because the hybrid shares its time with ETC, and `E/e` is a conservative ETC group bound. To check shortest-queue routing, I replayed seeds 1–10 through the peak, recording each peak arrival's assigned lane and full service demand. I divided the mean ETC work assigned to the hybrid by 7,200 s to estimate its ETC load `H_E` and adjusted the manual load to `A/(m − H_E)`. The maximum-lane column reports the mean across seeds of the busiest lane's offered work divided by 7,200 s, for each layout. It can exceed one when arrivals create a backlog. Evidence is `simulator.py:103–140`, `plaza.py:76–109`, `experiments.py:153–173` and Exp 22–23, 32.

| Manual positions / ETC gates | ETC adoption | Standard ρ manual | Standard ρ ETC | Hybrid adjusted manual ρ | Hybrid lane ρ, empirical | Max lane ρ standard / hybrid, empirical | Overloaded layouts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 2 / 3 | 40% | 1.567 | 0.133 | 1.567 | 1.566 | 1.572 / 1.572 | Both |
| 2 / 3 | 60% | 1.044 | 0.200 | 1.046 | 1.047 | 1.048 / 1.049 | Both |
| 2 / 3 | 80% | 0.522 | 0.267 | 0.550 | 0.613 | 0.541 / 0.613 | None |
| 3 / 2 | 40% | 1.044 | 0.200 | 1.045 | 1.044 | 1.049 / 1.049 | Both |
| 3 / 2 | 60% | 0.696 | 0.300 | 0.714 | 0.742 | 0.710 / 0.742 | None |
| 3 / 2 | 80% | 0.348 | 0.400 | 0.373 | 0.498 | 0.405 / 0.498 | None |
| 4 / 1 | 40% | 0.783 | 0.400 | 0.799 | 0.817 | 0.797 / 0.820 | None |
| 4 / 1 | 60% | 0.522 | 0.600 | 0.552 | 0.641 | 0.603 / 0.641 | None |
| 4 / 1 | 80% | 0.261 | 0.800 | 0.287 | 0.535 | 0.800 / 0.535 | None |

Three factor combinations overload manual capacity in both layouts. In the standard scenarios above, the mean manual-group queue counts at 30, 60, 90 and 120 minutes were **136.1, 256.3, 387.4, 523.6** for 2/40%, **17.2, 26.4, 40.4, 51.9** for 2/60%, and **25.5, 33.8, 52.0, 70.7** for 3/40%. Hybrid peak-end counts were 524.0, 52.0 and 70.9. The pattern is consistent with positive backlog drift during the peak and can fluctuate within an individual day. The overload is legitimate in a finite day. It explains why large delays can coexist with moderate whole-day utilization.

### Replication precision

I reproduced the baseline class results from Exp 19–20 using `experiments.py:100–148`. Both classes met the target with the 10 pilot replications. Manual was 2.06171 ± 0.21855 s against β = 1 s. ETC was 0.10224 ± 0.00399 s against β = 0.05 s. For the five lane means below I applied the same t formula to the same seeds and used the corresponding class floors.

| Baseline lane | Required runs | Mean (s) | 95% half-width (s) | Proposed β (s) | Pass |
| --- | ---: | ---: | ---: | ---: | --- |
| Manual_1 | 10 | 2.03693 | 0.20861 | 1.000 | Yes |
| Manual_2 | 10 | 2.10087 | 0.25292 | 1.000 | Yes |
| Manual_3 | 10 | 2.04717 | 0.23796 | 1.000 | Yes |
| ETC_1 | 10 | 0.10479 | 0.00550 | 0.050 | Yes |
| ETC_2 | 10 | 0.09963 | 0.00571 | 0.050 | Yes |

I recalculated β from the first ten seeds and the final 95% class half-widths from all 85 seeds per configuration in `reports/experiment_rows.csv:1–1531`, following Exp 18–20 and 24–26. Four of 36 class-delay checks failed, all for manual vehicles.

| Configuration | Pilot-based required runs | Actual runs | β (s) | Final half-width (s) |
| --- | ---: | ---: | ---: | ---: |
| M2-ETC60-standard | 65 | 85 | 8.3410 | 10.0088 |
| M2-ETC60-hybrid | 65 | 85 | 8.3321 | 10.0208 |
| M3-ETC40-standard | 85 | 85 | 7.2211 | 8.0450 |
| M3-ETC40-hybrid | 84 | 85 | 7.2319 | 8.0462 |

As an additional lane-level check on the same data, extending β with a proposed 1 s floor for manual and hybrid lanes and a 0.05 s floor for ETC gives ten failing lane intervals in those four configurations. The largest required pilot count for this lane policy is 86, but the class results show why estimated counts still need final checks. The chosen floors and individual CIs are pointwise and can be documented directly in Exp 18–20.

## 6. Undocumented decisions

| Decision | Current coverage and evidence | Suggested notebook text |
| --- | --- | --- |
| Lane selection and tie-breaking | Exp 8–9 and 33 describe random ties, waiting-only (Q) and no jockeying separately. `plaza.py:76–87` adds the idle preference. | “We compare the number waiting in eligible lanes. Among equal queues we prefer an idle server, then choose uniformly among remaining ties. Each vehicle stays in the lane it joins.” |
| Servicing point and aggregation | Exp 5–7 shows per-class and per-lane metrics. `plaza.py:163–183` stores class waits separately from lane waits. Group utilization is absent. | “A servicing point is one booth or gate. Lane delay averages all vehicles assigned to that queue. Group utilization averages the busy fractions of the group's servers. We label waits by payment class and by physical lane type separately when a hybrid is present.” |
| Hybrid identity | Exp 22 and 31 describe a conversion and name `Hybrid_1` in code. `experiments.py:166–171` and `plaza.py:19–23` establish the lane counts and labels. | “In the hybrid layout, the last nominal manual booth, `Manual_m`, is represented as `Hybrid_1`. Both payment classes can choose it, use the same FCFS queue, and keep their class-specific service distributions.” |
| Peak placement and rate boundary | The first two hours are already documented in Exp 1 and Basic 1. The boundary behavior is implicit in `simulator.py:119–130`. | “The peak is at opening, from hour 0 to hour 2. The current scheduler selects the rate when it samples the next gap, and a gap sampled during the peak can cross into the off-peak period.” After fixing D4b, update the second sentence to describe the boundary redraw. |
| Cutoff, wait cohort and peak versus daily measures | Exp 1 and 8 already describe clearing and the interval distinction, and Basic 4 and 11 use the bounded default. | “Arrivals are accepted on `[0,43200)`. We continue service until the admitted cohort leaves, so every pre-close arrival contributes to delay statistics. Occupancy and utilization use the 12-hour observation window. Peak-window figures describe hours 0–2 separately. The basic demo stops at the cutoff when it uses `run()`.” |
| Error margin and replication plan | Exp 2, 18–20 and 24–25 explain the existing class calculation and cap. Missing decisions are the lane-specific threshold, pass/fail and cap handling. | “For each queue, β is a half-width in seconds, the larger of 10% of its pilot mean and the stated floor. We report the pilot, required and actual replication counts and flag any final interval above β. Hybrid queues use the stated hybrid floor.” |
| Common random numbers | Exp 24 says every layout sees the same vehicles. `simulator.py:78–83,103–114,132–139` distinguishes layouts at fixed adoption from different adoption levels. | “We pair layouts at the same ETC adoption rate by seed, holding arrival times, class assignments and service demands fixed. Across adoption levels we reuse the underlying streams, so some vehicle classes and their service demands change.” |
| Spill-back, overload and maintenance | Exp 33 excludes physical spill-back, Exp 22–23 and 32 discuss standard manual overload, and Basic 10–11 calls static lane removal a closure. | “Queues have no physical storage limit. A peak offered load above one creates backlog in the corresponding group. The reduced-lane example uses one fewer booth throughout the day.” |

## 7. Questions for the instructor

There is no modeling conflict that requires instructor input. The decisions about lane queues, servicing points, time in system, terminating replications, peak timing, tie-breaking, hybrid service, β, spill-back and peak overload can be implemented and documented under the supplied requirements.

**Administrative schedule.** The delivery and in-class demo requirements are on PDF pp. 1–2. The attachment is titled Fall2026 and the schedule text specifies a 16 December 2025 submission and December 2025 demos. We propose using the dates confirmed for the current term.

> Could you confirm the Fall 2026 submission deadline and demo dates? The attached project brief lists December 2025.

## 8. Top 5 actions before submission

1. Make Exp the submission entry point and embed an updated event graph plus the executable SimPy model. Include setup and a reproducible run command (A1–A4).
2. Add a 95% CI and documented β for each lane's mean delay. Check and report final half-widths and increase replications for the four class precision misses and affected lane estimates (C1–C2).
3. Redraw exponential gaps at the peak boundary and regenerate both notebooks and the scenario cache. Document the explicit operating horizon and clear-down rules (C4, D4).
4. Show the overall mean time in system, group busy fractions and the peak-load table. Separate payment-class waits from physical lane-type aggregates for hybrids (B2, B5, D6a, E4).
5. Refresh Basic and the README, relabel the static capacity example and verify the presentation and animation in the intended demo environment (A4, D8–D9).

## Fixes applied

The original audit was committed by itself in `82a9a6d`. The findings and measurements above describe the pre-fix model at `bc43a2d`. The table below records the subsequent implementation commits.

| Commit | Requirement | Change |
| --- | --- | --- |
| `923169d` | C1, C2 | Added pilot and final precision reporting for each active lane and both classes. Extend paired layouts using the same new seeds until the targets are met or the 200-day cap is reached. |
| `1a23cd1` | A1 | Embedded a rendered, lane-indexed event graph in the submission notebook and updated the graph documentation. |
| `cf449a5` | A3 | Added the executable SimPy model and run instructions to the notebook, with a script that keeps the embedded source and graph synchronized. |
| `e3e1b8d` | D4, A1 | Redraws exponential gaps at peak end, tests the rate change, updates the graph and regenerates the scenario data and notebook results. |
| `57214f0` | A4, D8 | Points setup at the submission notebook, refreshes the basic demo, distinguishes service starts from departures and labels the reduced-capacity case as a day-long lane reduction. The group chose to skip timed maintenance. |
| `d0e2ce2` | E4, D7c | Reports offered peak load and backlog for the complete factorial, explains which manual position becomes the hybrid and qualifies conclusions using paired comparisons. |
| `42e0380` | D7d | Records the scenario settings, relevant source hashes and CSV checksum. Checks cache completeness, matched seed coverage and achieved precision before reuse. |
| `830710b` | B2, B5, D6a | Displays overall time in system, servicing-point group utilization and physical lane-type waits separately from payment-class waits. |
| `b6d5d3b` | B6 | Adds full-day busy-state steps for every lane and displays the last 15-minute interval through closing. |
| `642689d` | E1, E2, E3, D3 | Adds expected versus observed group utilization, finite-window Little's law checks, conservation at both boundaries and explicit lane-choice tie-breaking documentation. |

### Verification after the fixes

Both notebooks ran top to bottom and reproduced their saved outputs. The final runs took 23.09 s for Experiments with the verified cache and 6.28 s for Basic. The cache-miss run rebuilt 616 scenario days over 18 configurations, with 10–134 independent replications within each configuration and matched seeds within each standard/hybrid pair. All 126 scenario delay intervals met their β targets, and all 616 days conserved vehicles. The cache-hit check also rejected a duplicate seed in a test copy. All 28 tests passed, the 2D animation rendered its headless preview, and a notebook HTML export contained the graph attachment and the executable model.

| Baseline lane type | Off-peak expected / observed | Peak expected / observed | Day expected / observed |
| --- | ---: | ---: | ---: |
| Manual | 0.2611 / 0.2614 | 0.6963 / 0.6716 | 0.3336 / 0.3297 |
| ETC | 0.1125 / 0.1124 | 0.3000 / 0.2946 | 0.1438 / 0.1427 |

The event-trace integrals agreed with the engine areas for all five queues and servers. For Little's law, the observed and clipped plaza population were both 1.402911 vehicles. Using the complete cohort's time in system gave 1.402934 because one service continued for 1.0096 s after closing. At closing, 6,859 arrivals equalled 6,858 departures plus one vehicle inside. After clearing, all 6,859 had departed. The peak analysis continued to flag the same three overloaded manual-capacity combinations in both layouts.

Final verification used Python 3.12.13 and pandas 3.0.5 because Windows Application Control prevented the locked pandas 3.1.2 extension from loading in the audit environment. The Fall 2026 deadline and demo dates still require instructor confirmation. Group membership and registration remain for the team to verify.

### Revised notebook presentation

Following group review, the submission notebook imports the SimPy model from `src/tollplaza/` and links directly to its implementation. This supersedes the earlier A3 choice to duplicate the model definitions. The brief asks for the SimPy code in the notebook, so acceptance of a package import is a grading interpretation. The submission needs the package alongside the notebook.

For A1 the notebook embeds the original hand-drawn baseline graph. Its caption explains the two payment branches, queue and server symbols, peak switch, closing and hybrid routing. The opening section now walks through the baseline day, validation, independent replications, factorial design and paired layout comparisons.

## Submission integration

The submission combines PR #5 (`794a134`) with selected analysis from audited main (`26758fd`). The PR's simulator and its balanced scenario cohorts are the basis for every reported number. Its arrival generator carries exponential hazard across a rate change. The earlier audit used a different implementation and a different replication allocation.

| Commit | Requirement | Changes retained in the submission |
| --- | --- | --- |
| `bb1b715` | D8 | Describes the reduced-capacity example as a day with fewer lanes. |
| `765241a` | C2 | Normalizes line endings for the scenario-data fingerprint and checks the model and data when packaging. |
| `b8ba3ac` | D7, B6, E1–E4 | Adds the 18-row design matrix, full-day busy traces, per-lane and plaza Little’s law, closing and clearance counts, and peak-load comparisons. |
| `9ff77e9` | A1, A3 | Embeds the original hand-drawn graph, uses package imports, and runs the final notebook in isolation with its bundled source and data. |
| `69f1d20` | A4 | Excludes local installation metadata so clean and developer checkouts package the same files. |

The [design matrix](reports/design_matrix.csv) contains 127 independent days per configuration. The [precision checks](reports/precision_checks.csv) cover both classes and all five lanes in every configuration. All 126 met their fixed pilot targets. The [validation summary](reports/validation_summary.json) records the test results and notebook executions. Replications include the entire 12-hour day from an empty start. The cohort clears after closing. No steady-state experiment or warm-up deletion is part of this design.

The local merge `9c3d15b` preserves both branch histories. A fresh Jupyter kernel executed the packaged notebook alone in 20.0 seconds (30 code cells, no cell errors or stderr). The Windows kernel launcher emitted transport and event-loop warnings. All 47 tests passed under Python 3.12 with pandas 3.0.5. Both the working checkout and a fresh LF snapshot produced the same 46 delivery files, with equal content after line-ending normalization.
