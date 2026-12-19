# Budget-conditioned search controller

*   **Author:** Sanjit
*   **Status:** In Review (Goldfish protocol, see [reviews](reviews/README.md))
*   **Date:** 2026-12-19
*   **Implementation plan:** [budget-controller-implementation.md](budget-controller-implementation.md)

--------------------------------------------------------------------------------

## Overview

When a train breaks down, the repair tool first builds a safe plan in which trains wait their
turn (delay propagation), then improves it with MAPF-LNS: it repeatedly picks a *repair group*
of trains, replans them one by one in a *replanning order*, and keeps the new plan if total
delay does not grow. The dispatcher gives the tool a fixed amount of computation time, the
*budget*.

Today the group size and the order are fixed by hand for the whole run. This document designs
a **controller** that chooses the group size and the order during the run, using how much of
the budget is left and how the search is going. The controller is trained offline from
simulated rollouts and runs online as a small neural network evaluated in pure NumPy.

## The Problem

The 50-scenario baseline (40 trains, one breakdown, initial delay 872 train-steps on average)
shows that no fixed setting is best at every budget:

| Budget | Best fixed group size | Mean delay | Group size 32 |
|---|---|---|---|
| 1 s | 8 | 329 | 440 |
| 5 s | 16 | 308 | 380 |
| 60 s | 16 | 264 | 321 |

Small groups improve fast but stall (size 2 levels off at about 338); large groups are slow at
first but keep improving. The best choice therefore depends on the time left, and it may change
*during* one run: small groups early, larger groups later, or the reverse when the budget is
nearly spent. Existing adaptive methods do not use the budget:

*   **BALANCE** (Phan, Huang, Dilkina and Koenig, AAAI 2024) adapts the destroy heuristic and
    the group size online with a two-level bandit, but its reward ignores how much time is
    left.
*   **TACKLE** (Phan, Chan and Koenig, AAAI 2026) learns which delayed train seeds the
    neighbourhood; it does not control the group size or the order.
*   **DR-ALNS** (Reijnen, Zhang, Lau and Bukhsh, ICAPS 2024) controls a generic ALNS with deep
    reinforcement learning and a search-progress feature, but on routing problems with an
    iteration budget and an online-trained agent.
*   **Tan, Luo, Li and Ma** (SoCS 2025) re-evaluate MAPF-LNS and name learned control of the
    group size and replanning order as an open direction.

The proposed solution is a controller that maps (remaining budget, search state) to a
(group size, order) action at fixed decision points, trained to imitate a one-step-lookahead
*rollout* teacher.

## Goals

1.  **G1 – Gain over the best fixed setting.** On 50 held-out scenarios, the learned controller
    has a lower mean final delay than the best fixed setting *chosen per budget on the training
    scenarios*, by at least 3 % at three or more of the five budgets {1, 5, 10, 30, 60} s, with
    a paired Wilcoxon test p < 0.05 after Holm correction, and is never more than 1 % worse.
2.  **G2 – Honest comparison.** Report the same table for the BALANCE-style bandit, the
    per-scenario best fixed setting in hindsight (oracle), and the rollout teacher on a subset.
3.  **G3 – Cheap to run.** Controller time (features plus model) is under 1 % of the budget at
    1 s, measured and reported.
4.  **G4 – Reproducible.** Every number comes from a config file, a seed range and a git commit
    recorded next to the results; the model file carries a model card with its training data
    hash.
5.  **G5 – Clean engineering.** Layered code (core / adapters / experiments), no source file
    over 300 lines, ruff and mypy clean, every module documented, MkDocs site built in CI.

## Non-Goals

*   Choosing *which* trains form the group (the seed train). The existing `delay_based`
    neighbourhood stays; TACKLE-style seed learning is future work.
*   Online reinforcement learning during deployment. The model is frozen after training.
*   Several breakdowns per scenario, other train speeds, or maps larger than the 40 × 40,
    40-train family. Transfer to larger maps is reported only if time allows.
*   GPU training. Everything runs on one CPU machine.
*   Changing the single-train A* or delay propagation.

## Open Questions

*   **Wall-clock noise in rollout labels.** Rollouts run in parallel workers, so timing varies.
    Mitigation: at most 12 workers on a 22-thread machine, common random numbers, and a
    repeat-measurement check on 5 % of states (two rollouts of the same action; report the
    spread). If the spread exceeds the gap between the best two actions on most states, labels
    move to an iteration-based clock (see Alternative C).
*   **Action screening outcome.** Which of the 20 candidate actions survive screening (see
    Technical Plan, step 3) is decided by data, not in advance.
*   **Budget 60 s is not in training.** Results at 60 s test extrapolation in budget. If the
    controller fails there, the fallback rule (below) is the mitigation.

## Critical User Journeys (CUJs)

### CUJ 1: Repair a disruption within a budget

*   **Given**: a trained model file in `models/controller-v1/` and a scenario config.
*   **When**: the researcher runs `rail-recovery-evaluate --config configs/evaluation/test.yaml`.
*   **Then**: each scenario is solved once per budget by every method, the results table and
    figure are written to `results/<name>/`, and `run_info.json` records the git commit, configs
    and model hash.

### CUJ 2: Rebuild the controller from scratch

*   **Given**: a clean checkout and the pinned environment.
*   **When**: the researcher runs, in order, the training sweep, action screening, label
    generation and training commands from the how-to guides.
*   **Then**: a new model file and model card are produced; re-running with the same seeds
    gives the same labels up to timing noise and the same model given the same labels.

### CUJ 3: Fall back safely

*   **Given**: a search state whose features lie outside the range seen in training (for
    example a 60 s budget or an unusual delay pattern).
*   **When**: the controller is asked for an action.
*   **Then**: it returns the best fixed action for that budget and counts the fallback, which
    is reported with the results.

## Technical Plan (Architecture)

### Decision points

A run with budget *B* is split into *K* = 8 equal **decision epochs**. At the start of each
epoch the controller reads an observation and returns an action; the C++ session then runs LNS
with that action until the epoch's time is used. The final epoch absorbs any controller
overhead. Eight epochs give the controller room to change its mind while keeping label
generation affordable (see [ADR-0004](../adr/0004-decision-epochs.md)).

### Action space

Candidate actions are group size {2, 4, 8, 16, 32} × order {random, most-delayed-first,
shortest-route-first, longest-route-first} = 20 actions. *Longest-route-first* is new: it
replans the trains with the longest free-flow travel time first. The neighbourhood stays
`delay_based`. Screening keeps at most 12 actions.

### Observation features

All features are computed from the session in O(number of trains):

| # | Feature | Why it matters |
|---|---|---|
| 1 | fraction of budget left | where we are in the run |
| 2 | log10 seconds left | the baseline shows absolute time drives the best size |
| 3 | log10 total budget | separates "early in a short run" from "early in a long run" |
| 4 | current delay / initial delay | progress so far |
| 5 | log(1 + current delay) | scale of what is left to fix |
| 6 | share of active trains that are delayed | how spread out the delay is |
| 7 | largest single-train delay / total delay | how concentrated the delay is |
| 8 | relative delay drop in the last epoch | recent improvement rate |
| 9 | accepted / attempted iterations in the last epoch | how often repairs succeed |
| 10 | failed / attempted iterations in the last epoch | how often the search gets stuck |
| 11 | log10 iterations per second in the last epoch | machine speed and group cost |
| 12 | log2 of the last group size | what was just tried |
| 13 | epochs since the last improvement | stagnation |
| 14 | log2 number of active trains | instance size |
| 15 | is-first-epoch flag | features 8 to 13 have no history yet |

### Training method: imitation of a rollout teacher

1.  **Splits.** Training scenarios use seeds 2000–2059, test scenarios 3000–3049. The existing
    1000–1049 sweep is the development set used to design this document and is never used to
    report results.
2.  **Training sweep.** Run all 20 actions as fixed settings on the training scenarios. This
    gives the *best fixed setting per budget* (baseline and rollout base policy).
3.  **Screening.** On 10 training scenarios at budgets {1, 5, 10} s, compute rollout costs for
    all 20 actions. Keep an action if it is among the three best at 5 % or more of the states;
    cap the set at 12 by that frequency.
4.  **Labels.** For each training scenario and each budget in {1, 5, 10, 30} s, walk through the
    8 epochs. At epoch *e* clone the session; for every kept action *a*, run *a* for one epoch
    and then the base policy (best fixed setting for budget *B*) until the budget ends. The
    final delay is the cost *c(a)*. All actions at one state share the continuation seed
    (common random numbers). The next state is the clone of the teacher's choice
    (argmin *c*) with probability 0.7, or of a uniformly random action with probability 0.3,
    so the data covers states a good policy reaches and nearby states. Rollout policies of
    this kind are guaranteed in expectation to do no worse than their base policy
    (Bertsekas 2019), which is why the teacher is worth imitating.
5.  **Targets.** Regret *r(a) = (c(a) − min c) / max(1, current delay)*.
6.  **Model.** A multi-output MLP (15 inputs, two hidden layers of 64 ReLU units, one output
    per action) predicts *r(a)*; the controller picks the argmin. A linear model is the
    simpler candidate. Model selection uses 5-fold cross-validation grouped by scenario and
    scores **offline policy regret**: the mean true regret of the action the model picks.
    Trained with scikit-learn; weights are exported to an `.npz` file and evaluated in NumPy,
    so running the controller needs no scikit-learn.
7.  **Guardrail.** If any feature lies outside the training range widened by 25 %, or the model
    file's feature schema does not match the code, the controller uses the best fixed action
    for the nearest training budget and records a fallback.

### Baselines and evaluation

| Method | Description |
|---|---|
| Best fixed per budget | the 20-action sweep winner on training scenarios, per budget |
| BALANCE-style bandit | Thompson sampling, level 1 over orders, level 2 over sizes, reward = relative delay drop per second, decision every epoch of 1/32 of the budget |
| Oracle (hindsight) | best fixed action for each test scenario and budget, read from the test sweep |
| Rollout teacher | the label-generating policy, on 10 test scenarios at {1, 5, 10} s |
| Learned controller | this design |

Each method runs once per scenario and budget on the 50 test scenarios (fixed settings use
one 60 s run read at every budget, as now). Reported per budget: mean and median final delay,
gain over best fixed with a bootstrap 95 % interval, paired Wilcoxon p-value with Holm
correction, mean anytime curve, fallback count, and controller overhead.

### Compute budget (CPU only, 12 workers)

| Stage | CPU-hours | Wall time |
|---|---|---|
| Training sweep (20 actions × 60 scenarios × 60 s) | 20 | 1.7 h |
| Screening (10 scenarios, 20 actions, budgets 1–10 s) | 4 | 0.3 h |
| Labels (60 scenarios, ≤ 12 actions, budgets 1–30 s) | 41 | 3.4 h |
| Test evaluation (sweep, bandit, learned, teacher subset) | 22 | 1.9 h |
| **Total** | **≈ 87** | **≈ 7.3 h** |

### Layered architecture

The code follows ports and adapters ([ADR-0002](../adr/0002-layered-architecture.md)):
`core/` holds pure logic (domain types, actions, features, policies, the episode loop, model
inference) and defines a `SearchSession` protocol; `adapters/` implements that protocol on the
C++ LNS session and wraps Flatland; `experiments/` wires them into sweeps, label generation,
training and evaluation. `core/` never imports Flatland or the compiled module, so it is unit
tested with a fake session.

```text
 experiments/  (CLI, sweeps, labels, training, evaluation)
      │ uses                     │ uses
      ▼                          ▼
 core/ (policies, features, episode loop, SearchSession port)
      ▲ implements
 adapters/ (lns: C++ LnsSession via pybind11, flatland: scenarios + plan execution)
```

The C++ side gains an `LnsSession` class: initialise once, `run(segment)` for a given action
and time or iteration limit, copy (clone) cheaply for rollouts, and report per-train delays.
The existing one-shot `RepairSolver::solve` becomes a thin loop over the session, so the
baseline sweep and its tests keep working ([ADR-0003](../adr/0003-stepwise-lns-session.md)).

## Alternatives Considered

### Alternative A: Online bandit only (BALANCE-style)

*   **Pros**: no training; adapts per scenario.
*   **Cons**: ignores the remaining budget; spends part of every short run exploring.
*   **Reason for Rejection**: kept as a baseline, not as the method, because budget awareness is
    the research question.

### Alternative B: Deep reinforcement learning (PPO, as in DR-ALNS)

*   **Pros**: optimises the whole run, not one step ahead.
*   **Cons**: needs far more episodes than the CPU budget allows; reward is sparse and noisy;
    harder to debug.
*   **Reason for Rejection**: rollout imitation gives a policy-improvement guarantee over the
    base policy at a known cost. A DAgger round with the learned policy as the new base is
    listed as future work.

### Alternative C: Iteration-based clock for labels

*   **Pros**: labels are deterministic and immune to timing noise.
*   **Cons**: iterations of different group sizes cost different time, so the budget the
    dispatcher sets (seconds) no longer matches what the controller learns.
*   **Reason for Rejection**: kept as the fallback if the noise check in Open Questions fails.

### Alternative D: Per-iteration decisions

*   **Pros**: finest control.
*   **Cons**: rollout labels per iteration are unaffordable; a Python call every 0.6 ms
    iteration costs 5–10 % of the budget.
*   **Reason for Rejection**: epochs keep overhead below 1 %. The session API still allows any
    epoch length, so this can be revisited.

### Alternative E: Pick one fixed setting per run from the budget

*   **Pros**: trivial; one lookup.
*   **Cons**: cannot change size during a run, which the anytime curves suggest helps.
*   **Reason for Rejection**: this is exactly the "best fixed per budget" baseline to beat.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Performance**: controller call under 50 µs; under 1 % of the budget at 1 s.
*   **Reproducibility**: seeds, configs, git commit and model hash in every results folder.
*   **Rollback**: the fixed policy path is unchanged; the controller is opt-in per config.

--------------------------------------------------------------------------------

### Additional Resources

*   [Test bench](../explanation/test-bench.md), [architecture (C4)](../explanation/architecture.md),
    [ADRs](../adr/README.md).
*   Phan et al., AAAI 2024 (BALANCE), doi:10.1609/aaai.v38i16.29701.
*   Phan, Chan and Koenig, AAAI 2026 (TACKLE), doi:10.1609/aaai.v40i35.40207.
*   Reijnen et al., ICAPS 2024 (DR-ALNS), doi:10.1609/icaps.v34i1.31507.
*   Tan et al., SoCS 2025, doi:10.1609/socs.v18i1.35996.
*   D. Bertsekas, *Reinforcement Learning and Optimal Control*, 2019 (rollout).
*   S. Ross, G. Gordon and D. Bagnell, *DAgger*, AISTATS 2011.

### Future Improvements

*   **DAgger round**: relabel states visited by the learned controller with it as the base.
*   **Seed-train learning**: combine with TACKLE-style seed choice.
*   **Transfer**: larger maps and more trains without retraining.
