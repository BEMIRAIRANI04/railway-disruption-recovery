# Configs

YAML configuration files for scenarios and experiments. Keeping settings here, rather than in code, makes every run reproducible from its config file alone. Unknown keys are rejected, so a typo fails loudly.

| File | Purpose |
|---|---|
| `scenarios/baseline.yaml` | 40 trains on a 40 x 40 network with random breakdowns; used by the baseline sweep |
| `scenarios/smoke.yaml` | 8 trains on a 25 x 25 network; small and fast, for smoke runs and CI |
| `sweeps/baseline.yaml` | Group sizes 2 to 32, budgets 1 to 60 s, 50 scenarios |
| `sweeps/smoke.yaml` | Two group sizes, short budgets, 3 scenarios |

A **scenario config** says how scenarios are generated (network, timetable, breakdowns, which breakdown is the disruption, how the initial plan is made). It has no seed: the sweep supplies one per scenario.

A **sweep config** names a scenario config (path relative to the sweep file), how many scenarios and from which seed, the fixed policy (group sizes, neighbourhood rule, replanning order) and the time budgets.

See [`docs/test_bench.md`](../docs/test_bench.md) for what each setting does.
