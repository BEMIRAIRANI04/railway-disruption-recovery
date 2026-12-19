# ADR-0002: Ports-and-adapters layering (core / adapters / experiments)

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

The first version mixed concerns: the solver bridge held domain types, compiled-module calls
and conversion code together, and the sweep module held configuration, execution, statistics
and the command line. The controller adds policies, features, models, labelling and training.
Without clear boundaries the policies would depend on Flatland and the C++ module, and could
only be tested end to end.

## Options considered

1.  **Keep feature folders** (`env/`, `solver/`, `controller/`, ...). Simple, but nothing stops
    pure logic from importing heavy dependencies.
2.  **Ports and adapters (hexagonal)**: a pure `core/` that defines interfaces (ports), an
    `adapters/` layer that implements them on external systems, and an `experiments/` layer
    that wires everything together.
3.  **Separate packages per layer.** Strongest isolation, but three packages to build and
    version for a single-author project.

## Decision

Option 2, inside one package:

| Layer | May import | Contains |
|---|---|---|
| `rail_recovery.core` | standard library, NumPy | domain types, actions, features, policies, episode loop, model inference, the `SearchSession` port |
| `rail_recovery.adapters` | `core`, `_lns_core`, Flatland | C++ session and solver, Flatland scenarios and plan execution |
| `rail_recovery.experiments` | everything | configs, sweeps, labels, training, evaluation, command lines |

A test (`tests/test_architecture.py`) fails if `core` imports `adapters`, `experiments`,
`_lns_core` or `flatland`, or if `adapters` imports `experiments`.

## Consequences

*   Policies and the episode loop are unit tested with a fake session in milliseconds.
*   Swapping the solver (for example a different LNS implementation) only touches `adapters/`.
*   Imports are longer (`rail_recovery.core.policies.fixed`), and moving the old modules is a
    one-time cost.
