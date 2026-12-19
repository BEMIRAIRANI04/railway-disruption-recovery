# ADR-0005: Labels from multi-seed rollouts against a base policy

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

The controller needs to know, in a given search state, which action leads to the lowest final
delay. Learning that from whole-run rewards (reinforcement learning) needs many more episodes
than one CPU machine can run.

## Options considered

1.  **Deep RL (PPO).** Optimises whole runs; sample-hungry and noisy.
2.  **Greedy labels** (best delay drop within one epoch). Cheap, but favours small groups that
    improve fast and stall, which is exactly the trade-off under study.
3.  **Rollout labels**: from a cloned state, run each action for one epoch, then a base policy
    to the deadline; the action with the lowest final delay is the teacher's choice.

## Decision

Option 3, with the safeguards the reviews asked for:

*   **Base policy** = best fixed action for the run's budget, from the training sweep. The base
    action is always in the action set, so the teacher can always copy it.
*   **Three continuation seeds** per action; the cost is the mean incumbent at the deadline.
    Ties within one standard error go to the base action, which limits the optimiser's curse.
*   **State walk**: follow the teacher with probability 0.7, otherwise a random action, then one
    DAgger round on states the learned controller visits.
*   **Noise check**: on 10 % of states, 4 repeats; if the teacher's choice flips in more than
    20 % of them, labels move to a calibrated virtual clock.
*   **Workers** are pinned to the six performance cores of the CPU.

## Consequences

*   With exact costs, a rollout policy does no worse than its base (Bertsekas 2019); with noisy
    costs and a learned approximation this is checked empirically at Gate 2 and in evaluation.
*   Cost: about 4.5 *B* seconds per action and seed per walked scenario; budgets are limited to
    {1, 5, 10} s for labels.
