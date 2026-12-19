# ADR-0003: Step-wise C++ LNS session that can be cloned

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

`RepairSolver::solve` ran the whole search in one call with one fixed group size and order. A
controller must change the action during a run, and the rollout teacher must try every action
from the same search state.

## Options considered

1.  **Python callback every iteration** from the C++ loop. Needs the GIL each iteration
    (about 0.6 ms per iteration at group size 2) and cannot copy the state for rollouts.
2.  **Controller written in C++.** Fastest, but every policy, feature and model change needs
    a rebuild, and the learned model would need a C++ inference path.
3.  **Step-wise session**: `initialize` once, `run(segment)` for a chosen action and time or
    iteration limit, and copy the whole session to clone it.

## Decision

Option 3 (`LnsSession`, see the [contracts](../design/budget-controller-contracts.md)). The
session owns its random generator and its own clock (safe-plan time plus segment time), so a
clone continues exactly like the original. The rail graph and the distance tables are shared
and immutable, so cloning copies only the plans, reservations and counters. `RepairSolver::solve`
becomes a single `run` over a copied prototype session, so the existing sweep and its golden
tests are unchanged.

## Consequences

*   Policies stay in Python and are cheap to change; one pybind11 call per segment.
*   Clone cost grows with the number of reservations; it is excluded from rollout clocks.
*   The time limit is checked before each iteration, so a segment can overrun slightly; scoring
    uses the incumbent at time ≤ budget ([ADR-0004](0004-decision-epochs.md)).
