# Budget-conditioned search controller

*   **Author:** Sanjit
*   **Status:** Approved for staged implementation after Goldfish review ([reviews](reviews/README.md))
*   **Date:** 2026-12-19 (revision 2)
*   **Implementation plan:** [budget-controller-implementation.md](budget-controller-implementation.md)

--------------------------------------------------------------------------------

## Overview

When a train breaks down, the repair tool first builds a safe plan by **delay propagation**:
every train keeps its route and the order in which trains pass each cell, so trains simply wait
their turn. It then improves the plan with **MAPF-LNS** (large neighbourhood search for
multi-agent path finding). Each **iteration** picks a **repair group** (also called the
*neighbourhood*) of *g* trains, removes their plans, replans them one at a time in a
**replanning order** with space-time A*, and keeps the new plans if total delay did not grow.
The group comes from the `delay_based` rule: a delayed **seed train** is drawn with probability
proportional to its delay, and trains whose plans use cells on its shortest route fill the
rest. The dispatcher gives the tool a fixed computation time, the **budget** *B*.

Today *g* and the order are fixed for the whole run. This document designs a **controller** that
chooses them during the run from how much budget is left and how the search is going. It is
trained offline from simulated rollouts and runs as a small model evaluated in NumPy.

**Glossary.** *Train-step*: one train delayed by one simulation step; delay is summed in
train-steps. *Active train*: not yet at its target when replanning starts. *Free-flow arrival*:
earliest arrival of a train alone on the network. *Attempted iteration*: one remove-and-replan
round. *Failed*: some train in the group found no path within the A* expansion limit, so the
round was undone. *Accepted*: the round succeeded and total delay did not grow. Scenarios come
from [Flatland 3](https://flatland.aicrowd.com/), an open-source railway simulator, as described
in the [test bench](../explanation/test-bench.md).

## The Problem

The development sweep (`configs/sweeps/baseline.yaml`: 50 scenarios, 40 trains on a 40 × 40
map, one breakdown, `delay_based` groups, random order, initial delay 872 train-steps on
average) shows that the best fixed size depends on the budget:

| Budget | Best fixed size (mean delay) | Runner-up | SD of paired diff. 8 vs 16 | Hindsight oracle gain |
|---|---|---|---|---|
| 1 s | 8 (328.6) | 4 (358.5) | 102 | 7.3 % |
| 5 s | 16 (308.1) | 8 (310.3) | 70 | 9.2 % |
| 10 s | 16 (289.5) | 8 (295.7) | 62 | 6.8 % |
| 30 s | 16 (271.4) | 8 (281.1) | 37 | 3.4 % |
| 60 s | 16 (264.3) | 8 (277.9) | 32 | 2.3 % |

The *hindsight oracle* picks the best of the five sizes for each scenario after the fact. Its
gain over the best fixed size is an optimistic single-seed bound on what choosing one setting
per run can achieve. Headroom is real at short budgets and small at 30–60 s, and per-scenario
noise is large, so the evaluation must use paired, multi-seed comparisons.

The anytime curves cross (small groups drop fast then stall; large groups start slowly and
keep improving), which suggests that *switching during a run* may beat any single setting.
Whether it does is tested at Gate 2 below before the full pipeline is built.

**Prior work and the gap.** BALANCE (Phan et al., AAAI 2024) adapts the destroy heuristic and
group size online with a two-level bandit, with no notion of remaining time. ADDRESS (Phan et
al., AAAI 2025) and TACKLE (Phan, Chan and Koenig, AAAI 2026) learn which delayed train seeds
the neighbourhood, not the size or order. Huang et al. (AAAI 2022) use imitation learning to
rank candidate neighbourhoods for MAPF-LNS. DR-ALNS (Reijnen et al., ICAPS 2024) trains a PPO
policy offline that controls a generic ALNS online, including destroy severity and a
search-progress feature, on routing problems with iteration budgets. Dynamic algorithm
configuration (Biedenkapp et al., ECAI 2020) and anytime metareasoning (Hansen and Zilberstein,
2001) frame per-step control and the value of remaining time in general. Tan et al. (SoCS 2025)
list optimising "replan order and neighborhood size" with learning as an open direction for
MAPF-LNS. **The gap this project fills is wall-clock-budget-conditioned control of group size
(and, if it matters, order) for MAPF-LNS, applied to railway disruption repair.**

## Goals

1.  **G1 – Primary endpoint (pre-registered).** On 50 held-out scenarios × 3 solver seeds, the
    mean per-scenario relative gain of the learned controller over the *best fixed setting per
    budget* (chosen on training scenarios), pooled over budgets {1, 5, 10} s, has a one-sided
    bootstrap 95 % lower bound above 0.
2.  **G2 – Secondary.** Per budget {1, 5, 10, 30, 60} s: mean relative gain with bootstrap 95 %
    interval and Wilcoxon signed-rank p-values (Holm-corrected) against the best fixed setting,
    the best open-loop schedule and the bandit. Non-inferiority at 30 and 60 s: the upper 95 %
    bound of relative loss against best fixed is at most 1 %.
3.  **G3 – Attribution.** The learned controller is only claimed useful beyond budget awareness
    if it also beats the **best open-loop schedule** (same epochs, no state feedback).
4.  **G4 – Cheap to run.** Controller time under 1 % of the budget at 1 s, measured.
5.  **G5 – Reproducible.** Configs, seeds, git commit, label-file hash and model hash are
    recorded next to every result.
6.  **G6 – Clean engineering.** Layered code, files under 300 lines, ruff and mypy clean,
    every file documented, MkDocs site built in CI.

## Non-Goals

*   Choosing which trains form the group (seed learning, as in TACKLE).
*   Online learning in deployment; the model is frozen after training.
*   Transfer to other hardware. Budgets are wall-clock seconds on the training machine; results
    hold for that machine (see Risks).
*   Several breakdowns per scenario, other train speeds, larger maps; GPU training.
*   Changing single-train A* or delay propagation.

## Critical User Journeys (CUJs)

### CUJ 1: Repair a disruption within a budget

*   **Given**: a trained model in `models/controller-v1/` and a scenario config.
*   **When**: the researcher runs `rail-recovery-evaluate --config configs/evaluation/test.yaml`.
*   **Then**: each scenario, seed and budget is solved by every method; `results.csv`,
    `table.md`, `figure.png` and `run_info.json` (commit, configs, model hash) are written.

### CUJ 2: Rebuild the controller from scratch

*   **Given**: a clean checkout and the pinned environment.
*   **When**: the researcher runs the gate, sweep, label and training commands from the how-to
    guides.
*   **Then**: stored label files and a model card are produced; training from the same stored
    labels gives the same model.

### CUJ 3: Fall back safely

*   **Given**: a budget outside the trained budget range [1 s, 10 s], or a feature outside its
    training range by more than 25 % of that range, or a model whose feature schema differs.
*   **When**: the controller is asked for an action.
*   **Then**: it returns the best fixed action for the actual budget from the training sweep's
    budget table ({1, 5, 10, 30, 60} s, nearest on a log scale) and counts the fallback.

## Technical Plan (Architecture)

### Clock and decision points

The budget clock starts **before** delay propagation, so the safe plan's build time counts.
The run is split into *K* = 8 decision epochs with **absolute** boundaries at *e·B/K*. At each
boundary the controller reads an observation and returns an action; the `LnsSession` (the
step-wise C++ solver, see Layered architecture) then runs LNS with that action until the next
boundary. Each method is scored by the **incumbent at time ≤ B** read from the improvement
log, so an iteration that overruns the deadline never counts ([ADR-0004](../adr/0004-decision-epochs.md)).

### Action space

Group size {2, 4, 8, 16, 32} with random order (5 actions). Order joins the action space only if
the order check at Gate 1 shows a spread across orders larger than the noise floor; the
candidates are random, most-delayed-first, shortest-route-first (shortest free-flow travel time
first) and longest-route-first (its mirror). `agent_id` is a debugging order and is excluded.

### Observation features

| # | Feature | First-epoch value |
|---|---|---|
| 1 | fraction of budget left | 1 − setup time / *B* |
| 2 | log10 total budget | – |
| 3 | current delay / initial delay | 1 |
| 4 | log(1 + current delay) | – |
| 5 | share of active trains that are delayed | – |
| 6 | largest single-train delay / total delay | – |
| 7 | relative delay drop in the last epoch | 0 |
| 8 | accepted / attempted iterations in the last epoch | 0 |
| 9 | failed / attempted iterations in the last epoch | 0 |
| 10 | log10(1 + attempted iterations in the last epoch) | 0 |
| 11 | log2 of the last group size | log2 of the base action's size |
| 12 | epochs since the last improvement | 0 |

Logs use `max(x, 1e-3)`. Features 10 and 11 make the policy machine-specific (see Risks).

### Training method (details in [ADR-0005](../adr/0005-rollout-labels.md))

1.  **Splits.** Development seeds 1000–1049 (design and gates only), training 2000–2059, test
    3000–3049.
2.  **Training sweep.** All candidate actions as fixed settings on training scenarios give the
    budget table and the **base policy** (best fixed action per budget).
3.  **Labels.** For budgets {1, 5, 10} s, walk the 8 epochs of each training scenario. At each
    state, clone the session and, for every action *a*, run *a* for one epoch and then the base
    policy to the deadline, with *M* = 3 continuation seeds; *c(a)* is the mean incumbent at *B*.
    The next state follows the teacher's action (lowest mean cost; ties within one standard
    error go to the base action) with probability 0.7, otherwise a random action.
4.  **Targets.** Regret *r(a) = (c(a) − min c) / c(base)*, the loss relative to the base
    policy's own outcome, which matches the relative-gain endpoint.
5.  **Model.** A linear model is the default; an MLP (two hidden layers of 32) replaces it only
    if it lowers grouped 5-fold cross-validated *offline policy regret* (mean true regret of the
    chosen action) by 10 % or more. Trained with scikit-learn, exported to `.npz`, evaluated in
    NumPy ([ADR-0006](../adr/0006-model-and-inference.md)).
6.  **One DAgger round.** Relabel states visited by the first learned controller on 20 training
    scenarios at {1, 5} s, retrain on the union, and report offline regret on teacher-visited and
    learner-visited states separately.

A rollout teacher with exact cost estimates does no worse than its base policy (Bertsekas
2019). Our estimates are noisy and the learner only approximates the teacher, so any gain is
shown empirically (Gate 2 and G1), not assumed.

### Stage gates (run on development scenarios)

| Gate | Check | Go criterion |
|---|---|---|
| 0 | Noise floor: g8 and g16, 3 seeds, 20 scenarios | per-scenario seed SD recorded; sets *M* and test seeds |
| 1 | Session parity and order check (4 orders × g8, g16) | session reproduces `solve`; order kept only if its spread beats the noise floor |
| 2 | Teacher vs best fixed vs open-loop schedule, 15 scenarios, {1, 5, 10} s | teacher beats the schedule by more than the noise floor at ≥ 1 budget; else stop at the schedule result |

### Baselines ([ADR-0007](../adr/0007-evaluation-protocol.md))

All methods run through the same episode loop, once per budget and seed, with the same workers.

| Method | Description |
|---|---|
| Best fixed per budget | budget-table action for the whole run |
| Best open-loop schedule | one action per epoch, fitted per budget on training scenarios by coordinate descent |
| Epoch-level Thompson bandit (BALANCE-inspired) | same action set; decision interval in {16, 32, 64} epochs and priors tuned on training scenarios; a warm-started variant uses sweep priors |
| Hindsight oracle | best fixed action per test scenario and budget (single-seed, optimistic) |
| Rollout teacher | label policy on 10 test scenarios at {1, 5, 10} s |

### Compute (6 workers pinned to the 6 performance cores, 5 actions)

| Stage | CPU-h | Wall time |
|---|---|---|
| Gates 0–2 | 6 | 1 h |
| Training sweep (5 actions × 60 scenarios × 60 s) | 5 | 0.8 h |
| Labels + DAgger (*M* = 3) | 21 | 3.5 h |
| Test evaluation (4 per-budget methods + oracle grid + teacher, 3 seeds) | 33 | 5.5 h |
| **Total** | **≈ 65** | **≈ 11 h** |

Label cost per state-walk is Σₑ (K − e)/K · B = 4.5 *B* per action and seed. Workers are pinned
because the CPU mixes fast and slow cores; slow-core timing would leak into labels.

### Layered architecture ([ADR-0002](../adr/0002-layered-architecture.md), [ADR-0003](../adr/0003-stepwise-lns-session.md))

`core/` holds pure logic and the `SearchSession` port; `adapters/` implements it on the C++
`LnsSession` and wraps Flatland; `experiments/` wires sweeps, gates, labels, training and
evaluation. `LnsSession` copies paths, reservations, delays, horizon, random state and clock on
clone and shares the immutable rail graph; clone time is excluded from rollout clocks. The
existing `RepairSolver::solve` becomes a loop over the session. See the
[C4 diagrams](../explanation/architecture.md).

## Alternatives Considered

*   **Online bandit only.** No training, but ignores remaining time. Kept as a baseline.
*   **Deep RL (PPO, as in DR-ALNS).** Optimises whole runs, but needs far more episodes than
    the CPU budget and has a sparse, noisy reward. Rollout imitation reuses the base policy
    and has a known cost.
*   **Iteration clock for labels.** Deterministic, but the dispatcher's unit is seconds. A
    calibrated virtual clock (each iteration charged the measured mean time for its group size)
    is the fallback if Gate 0 noise is too high.
*   **Per-iteration decisions.** Finest control, but labels per iteration are unaffordable.
*   **One fixed setting per budget** and **open-loop schedule.** Both are baselines; the
    schedule separates budget awareness from state feedback.
*   **Tabular or tree policy over (budget, epoch, progress bucket).** Simple, but its cells
    split the 1,440 labelled states thinly; the linear model shares strength across them.

## Risks

| Risk | Detection | Mitigation |
|---|---|---|
| Too little headroom | Gate 2 | Report the schedule/budget-table result as the finding |
| Timing noise in labels | Gate 0; label-flip rate on 10 % of states with 4 repeats | Virtual clock if flip rate > 20 % |
| Hardware dependence | Non-goal | Pinned cores; record CPU in `run_info.json` |
| Distribution shift | Learner-visited vs teacher-visited regret | DAgger round |
| Model/schema drift | Schema check on load | Fallback and a load error in tests |

--------------------------------------------------------------------------------

### Additional Resources

*   Phan et al., AAAI 2024, doi:10.1609/aaai.v38i16.29701 · Phan et al., AAAI 2025 (ADDRESS) ·
    Phan, Chan and Koenig, AAAI 2026, doi:10.1609/aaai.v40i35.40207 · Reijnen et al., ICAPS
    2024, doi:10.1609/icaps.v34i1.31507 · Tan et al., SoCS 2025, doi:10.1609/socs.v18i1.35996 ·
    Huang et al., AAAI 2022 · Biedenkapp et al., ECAI 2020 · Hansen and Zilberstein, AIJ 2001 ·
    Bertsekas, *Reinforcement Learning and Optimal Control*, 2019 · Ross et al., AISTATS 2011.
