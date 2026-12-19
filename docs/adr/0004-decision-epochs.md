# ADR-0004: Decide at fixed epochs, scored by the incumbent at the deadline

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

The controller could act every LNS iteration or less often. Labels from rollouts cost one
rollout per action per decision, and a Python call per iteration costs several per cent of the
budget at small group sizes.

## Options considered

1.  **Every iteration.** Finest control; labels are unaffordable.
2.  **Every *n* iterations.** Iteration cost differs by group size, so decision times drift.
3.  **Fixed epochs of the budget**: *K* = 8 decisions at absolute times *e·B/K*.

## Decision

Option 3. The budget clock starts before delay propagation builds the safe plan. Epoch
boundaries are absolute, so an epoch that overruns shortens the next one instead of shifting
all later ones. Every method, including fixed settings and rollouts, is scored by the
incumbent whose improvement time is at most *B*. The bandit may use more epochs (16–64), set by
its own `epochs` field.

## Consequences

*   Eight decisions per run keep controller overhead far below 1 % of the budget.
*   Changes of mind faster than one epoch are impossible; per-iteration control remains possible
    with the same session API if later work needs it.
