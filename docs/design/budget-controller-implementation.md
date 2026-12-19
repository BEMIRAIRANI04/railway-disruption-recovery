# Budget-conditioned controller: implementation plan

Companion to the [design document](budget-controller.md). Interfaces, file formats and
constants live in [budget-controller-contracts.md](budget-controller-contracts.md). Work is
split into phases; every phase leaves the build green and ends with an exit check. Every file
touched gets the standard header (Purpose, Inputs, Outputs, Example) and stays under 300 lines.

## Detailed Implementation Plan

### Phase 0 – Golden tests (no behaviour change)

1.  `tests/test_golden.py` (Create) – iteration-limited `solve` (seed 0 and 7, 50 iterations,
    each replanning order) on the corridor problems from `tests/test_solver.py` must give the
    stored `(iteration, total_delay)` curve and a stored SHA-256 of the paths;
    `generate_disruption_scenario` on `configs/scenarios/smoke.yaml` seeds 1–3 must give stored
    SHA-256 digests of the train snapshots. Expected values are generated from the current
    code and stored in `tests/data/golden.json` (Create) by `tests/data/make_golden.py`.
2.  **Exit:** 34 existing tests + golden tests pass.

### Phase 1 – C++ step-wise session

3.  `cpp/include/rail_recovery/types.hpp` (Modify) – `ReplanOrder::kLongestRouteFirst = 4`;
    `SegmentRequest`, `SegmentResult` as in the contracts.
4.  `cpp/include/rail_recovery/lns_session.hpp` (Create) – `LnsSession` with the members and
    methods listed in the contracts.
5.  `cpp/src/lns_session.cpp` (Create) – constructor, `distances`, `start_state`,
    `plan_single`, `delay_of`, `total_delay`, `initialize`, `run`, accessors.
6.  `cpp/src/initial_solution.cpp` (Create) – `build_prioritized`, `build_delay_propagation`
    (moved verbatim).
7.  `cpp/src/neighbourhood.cpp` (Create) – `select_neighbourhood`, `order_group` (moved) and
    longest-route-first: sort by `free_flow_[a] - agents_[a].earliest_move_time` descending,
    ties by index.
8.  `cpp/include/rail_recovery/repair_solver.hpp`, `cpp/src/repair_solver.cpp` (Modify) –
    `RepairSolver` holds a prototype `LnsSession` built in its constructor (so bad inputs still
    throw at construction); `solve` copies it, calls `reseed(settings.seed)`, `initialize`,
    then one `run` with `max_seconds = budget − initial_solution_seconds` (infinite when
    `time_budget_seconds <= 0`) and fills `SolveResult` from the session. The `horizon`
    property returns the prototype's horizon (unchanged by `solve`).
9.  `cpp/src/bindings.cpp` (Modify) – bind the new types, `LnsSession` (`clone`, `__copy__`,
    `initialize` raising `RuntimeError` on failure), the new order; release the GIL in
    `initialize` and `run`. Sessions are not picklable; workers create their own.
10. `cpp/CMakeLists.txt` (Modify) – add the three sources.
11. Headers added to every existing C++ file (`rail_graph`, `reservation_table`,
    `space_time_astar`, `delay_propagation`, `random`, `types`).
12. `tests/test_session.py` (Create) – session vs `solve` parity under an iteration limit; a
    clone run with the same seed and an iteration-limited request gives identical paths and
    delays to the original; `max_seconds <= 0` runs zero iterations; `run` before
    `initialize` raises; longest-route-first is accepted.
13. **Exit:** all tests pass, golden digests unchanged; `test_solver.py` grows from 8 to 10
    parametrised order cases.

### Phase 2 – Python restructure (behaviour preserving)

14. Moves, with imports updated (old → new):

    | Old | New |
    |---|---|
    | `solver/lns_bridge.py` (types, enums, state encoding) | `core/domain.py`, `core/settings.py` |
    | `solver/lns_bridge.py` (conversion, `solve`) | `adapters/lns/conversion.py`, `adapters/lns/solver.py` |
    | `env/flatland_env.py` | `adapters/flatland/rail_env.py` |
    | `env/scenarios.py`, `env/plan_execution.py` | `adapters/flatland/` (same names) |
    | `evaluation/metrics.py` | `core/metrics.py` |
    | `evaluation/sweep.py` | `experiments/sweep/{config,runner,summary,cli}.py` |
    | `evaluation/plotting.py` | `experiments/reporting/plotting.py` |
    | `baselines/fixed_policy.py` | `core/policies/fixed.py` |
    | `controller/*`, `baselines/adaptive_policy.py` | deleted (one-line placeholders) |

    `adapters/flatland/scenarios.py` may import `adapters/lns` (adapter-to-adapter is allowed;
    `core` stays pure). `__init__.py` files (Create) for `core`, `core/policies`, `core/model`,
    `adapters`, `adapters/lns`, `adapters/flatland`, `experiments` and each experiments
    subpackage re-export the public names.
15. Sweep config gains optional `replan_orders` (default `[<replan_order>]`); `results.csv`
    and `summary.csv` gain a `replan_order` column; `summary.csv` groups by
    `(group_size, replan_order, time_budget_seconds)`; `budget_table.json` is new.
16. `scripts/run_baseline_sweep.py` (Modify) – import `rail_recovery.experiments.sweep.cli`.
17. `pyproject.toml` (Modify) – entry points: `rail-recovery-sweep =
    rail_recovery.experiments.sweep.cli:main`, `-gates`, `-labels`, `-train`, `-evaluate` to
    the matching `cli:main`; `sdist.exclude` uses `/experiments`; ruff `src` adds `tools`.
18. Test migration: `tests/core/test_metrics.py` (from `test_metrics.py`),
    `tests/adapters/test_solver.py`, `tests/adapters/test_flatland_integration.py`;
    `tests/paths.py` (Create) replaces `from .conftest import CONFIGS`;
    `test_smoke.py::SUBPACKAGES` becomes `core, core.policies, core.model, adapters.lns,
    adapters.flatland, experiments.sweep`.
19. **Exit:** all tests pass; golden digests unchanged; the smoke sweep CI step runs.

### Phase 3 – Controller core (pure Python, fake-session tests)

20. `core/actions.py`, `core/session.py`, `core/observation.py`, `core/features.py`,
    `core/episode.py` (Create) – per the contracts.
21. `core/policies/{base,budget_table,schedule,bandit,learned}.py` (Create); `fixed.py`
    gains `FixedController`.
22. `core/model/{mlp,artifact}.py` (Create).
23. `adapters/lns/session.py` (Create) – `CppLnsSession` over `_lns_core.LnsSession`.
24. `src/rail_recovery/_lns_core.pyi` (Create) – stub of the compiled module.
25. `tests/fakes.py` (Create) – `FakeSession` per the contracts.
26. `tests/core/test_{actions,features,episode,policies,bandit,learned,mlp,artifact}.py`,
    `tests/adapters/test_cpp_session.py`, `tests/test_architecture.py` (Create) – the last
    parses imports with `ast` and fails if `core` imports `adapters`, `experiments`,
    `_lns_core` or `flatland`, or `adapters` imports `experiments`.
27. **Exit:** all tests pass.

### Phase 4 – Experiments

28. `experiments/common/{run_info,parallel,splits}.py` (Create) – `run_info.json` (git commit
    or `"unknown"`, CPU name, configs, hashes); a process pool whose workers pin themselves to
    one performance-core thread each (Windows `SetProcessAffinityMask`, Linux
    `os.sched_setaffinity`, no-op elsewhere); seed ranges.
29. `experiments/gates/{noise,order_check,headroom,cli}.py` (Create) – Gates 0–2.
30. `experiments/labels/{config,rollout,walk,cli}.py` (Create) – rollout costs, state walk,
    `labels.csv` and `actions.json`.
31. `experiments/training/{dataset,fit,cli}.py` (Create) – grouped CV, model export.
32. `experiments/evaluation/{config,methods,runner,stats,report,cli}.py` (Create).
33. `experiments/reporting/plotting.py` (Modify) – evaluation figure.
34. Configs (Create): `configs/sweeps/{train,test}.yaml`, `configs/gates/dev.yaml`,
    `configs/labels/{train,dagger}.yaml`, `configs/training/controller.yaml`,
    `configs/evaluation/{test,smoke}.yaml`, `configs/pipeline/smoke/*.yaml`; `configs/README.md`
    (Modify).
35. `tests/experiments/test_{stats,rollout,training,pipeline_smoke}.py` (Create);
    `pipeline_smoke` is marked `sim` and runs sweep → labels → train → evaluate on 2 smoke
    scenarios with 0.2 s budgets.
36. **Exit:** all tests pass, including the smoke pipeline.

### Phase 5 – Guardrails and documentation

37. `tools/check_file_length.py`, `tools/check_headers.py` (Create) – scope: all git-tracked
    files (filesystem walk if git is unavailable); headers required in every `.py`, `.pyi`,
    `.cpp`, `.hpp` except `__init__.py` and `conftest.py`.
38. `tests/tools/test_checks.py` (Create).
39. `pyproject.toml` (Modify) – `[tool.mypy] packages = ["rail_recovery"]`, `mypy_path =
    "src"`, `strict = true`, `ignore_missing_imports` for `flatland.*`, `sklearn.*`,
    `scipy.*`, `matplotlib.*`; dev extra adds `mypy`, `pandas-stubs`, `types-PyYAML`.
40. `requirements/requirements.in`, `requirements.txt` (Modify) – add `scikit-learn`, `scipy`,
    `mypy`, `pandas-stubs`, `types-PyYAML`; `requirements/docs.in`, `requirements/docs.txt`
    (Create, `uv pip compile requirements/docs.in --universal --python-version 3.11`).
41. `.github/workflows/ci.yml` (Modify) – lint job runs both tools; test job (3.11) runs `mypy`;
    new docs job runs `mkdocs build --strict`. `.pre-commit-config.yaml` (Modify) – `repo:
    local` hooks with `language: system` for both tools.
42. Docs (Create unless noted): `mkdocs.yml`; `docs/index.md`; `docs/tutorials/first-repair.md`;
    `docs/how-to/{run-a-sweep,run-the-gates,generate-labels,train-the-controller,evaluate-methods,add-a-controller}.md`;
    `docs/reference/{python-core,python-adapters,python-experiments,configs,outputs}.md`;
    `docs/explanation/{architecture,controller,test-bench}.md` (`test-bench.md` moved from
    `docs/test_bench.md`); `docs/adr/0001…0009` and `README.md`; `docs/design/reviews/README.md`;
    `docs/README.md` (Modify, points to the site).
43. **Exit:** both tools, ruff, mypy and `mkdocs build --strict` pass locally and in CI.

### Phase 6 – Experiments at scale (after Sanjit approves the design)

44. Gates 0–2 on development scenarios; stop or continue per the design's go criteria.
45. Training sweep → labels → training → DAgger → evaluation; results in
    `experiments/<date>_controller-v1/` (summary only) and `models/controller-v1/`.

### Verification Plan

*   **Build**: `pip install --no-deps -r requirements.txt` (compiles the C++ core).
*   **Tests**: `pytest` after every phase; golden digests unchanged through Phases 1–2.
*   **Static checks**: `ruff check .`, `ruff format --check .`, `mypy`,
    `python tools/check_file_length.py`, `python tools/check_headers.py`.
*   **Docs**: `mkdocs build --strict`.
*   **Integration**: CI smoke sweep and smoke pipeline.
*   **Research result**: the evaluation table answers G1–G3.
