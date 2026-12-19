# Budget-conditioned controller: detailed implementation plan

Companion to the [design document](budget-controller.md). Every file below is created or
modified; nothing is left as "to be decided". Each source file stays under 300 lines and opens
with a header (Purpose, Inputs, Outputs, Example).

## Detailed Implementation Plan

### Target Files to Create/Modify

#### C++ core (`cpp/`)

1.  `cpp/include/rail_recovery/types.hpp` (Modify) – add `ReplanOrder::kLongestRouteFirst = 4`;
    add `SegmentRequest {int group_size; NeighbourhoodStrategy neighbourhood; ReplanOrder
    order; double max_seconds; int max_iterations; bool stop_at_zero_delay;}` and
    `SegmentResult {int iterations, accepted, failed; long long delay_before, delay_after;
    double seconds; std::vector<AnytimePoint> improvements;}`.
2.  `cpp/include/rail_recovery/lns_session.hpp` (Create) – class `LnsSession`. Public:
    constructor `(shared_ptr<const RailGraph>, vector<AgentSpec>, int current_time, int
    horizon, uint64_t seed)`; `bool initialize(InitialSolution, int max_expansions, string*
    error)`; `SegmentResult run(const SegmentRequest&)`; `void reseed(uint64_t)`;
    `long long total_delay() const`; `vector<long long> train_delays() const` (0 for done
    trains); `int num_active() const`; `double elapsed_seconds() const` (initial solution time
    plus the time of every segment, so a copy carries its own clock); `int iterations() const`;
    `const vector<Path>& paths() const`; `const vector<int>& free_flow() const`. Copyable: a
    copy is an independent clone (the graph is shared and immutable).
3.  `cpp/src/lns_session.cpp` (Create) – constructor (moved from `RepairSolver`), `run` (the LNS
    loop moved from `RepairSolver::solve`, now bounded by the segment's limits), delay queries.
4.  `cpp/src/initial_solution.cpp` (Create) – `LnsSession::build_prioritized` and
    `build_delay_propagation`, moved unchanged.
5.  `cpp/src/neighbourhood.cpp` (Create) – `LnsSession::select_neighbourhood` and
    `order_group`, plus the new longest-route-first order.
6.  `cpp/include/rail_recovery/repair_solver.hpp`, `cpp/src/repair_solver.cpp` (Modify) –
    `RepairSolver::solve` becomes: build a session, `initialize`, then one `run` with the fixed
    settings and the remaining budget; it fills `SolveResult` exactly as before (curve times
    measured from the start of `solve`).
7.  `cpp/src/bindings.cpp` (Modify) – bind `SegmentRequest`, `SegmentResult`, `LnsSession`
    (with `__copy__` and `clone()`), the new order; `run` and `initialize` release the GIL.
8.  `cpp/CMakeLists.txt` (Modify) – add the three new sources.

#### Python package (`src/rail_recovery/`)

`core/` imports neither Flatland nor `_lns_core`; `adapters/` imports no `experiments/`.

9.  `_lns_core.pyi` (Create) – type stub for the compiled module, used by mypy.
10. `core/domain.py` (Create, from `solver/lns_bridge.py`) – `TrainStatus`, `TrainPath`,
    `TrainSnapshot`, `RepairProblem`, `InitialSolution`, `Neighbourhood`, `ReplanOrder` (adds
    `LONGEST_ROUTE_FIRST`), `AnytimePoint`, `RepairResult`, `encode_state`, `decode_state`.
11. `core/settings.py` (Create) – `SearchSettings` (moved, unchanged).
12. `core/actions.py` (Create) – frozen `Action(group_size, order)` with `name`
    (`g8-most_delayed_first`) and `parse`; `ActionSpace(actions: tuple[Action, ...])` with
    `index`, `__len__`, `names`; `CANDIDATE_ACTIONS` (the 20 actions).
13. `core/session.py` (Create) – `SearchSession` Protocol (`run(SegmentRequest) ->
    SegmentOutcome`, `clone() -> SearchSession`, `reseed(int)`, `status() -> SessionStatus`,
    `elapsed_seconds`); frozen dataclasses `SegmentRequest`, `SegmentOutcome`, `SessionStatus`
    (`total_delay`, `initial_delay`, `train_delays: tuple[int, ...]`, `num_active`).
14. `core/observation.py` (Create) – `Observation` (budget, seconds left, epoch index, number of
    epochs, status, last outcome, last action, epochs since improvement) and
    `ObservationTracker` that builds it after each segment.
15. `core/features.py` (Create) – `FEATURE_NAMES` (15 names in the design's order),
    `FEATURE_SCHEMA_VERSION = 1`, `extract_features(obs) -> np.ndarray[float64]`.
16. `core/episode.py` (Create) – `EpisodeConfig(budget_seconds, epochs=8)`, `EpisodeResult`
    (final delay, curve, decisions, controller seconds, fallbacks) and `run_episode(session,
    controller, config, clock=time.perf_counter)`. Epoch *e* gets `min(remaining, (e + 1) *
    B / K − elapsed)` seconds; controller time is measured and charged to the budget.
17. `core/metrics.py` (Move from `evaluation/metrics.py`) – unchanged functions.
18. `core/policies/base.py` (Create) – `Controller` Protocol (`name`, `reset(EpisodeContext)`,
    `act(Observation) -> Decision`, `observe(Observation)`); `Decision(action, fallback)`;
    `EpisodeContext(budget_seconds, epochs, action_space, seed)`.
19. `core/policies/fixed.py` (Create, from `baselines/fixed_policy.py`) – `FixedPolicy`
    (one-shot sweep settings, unchanged) and `FixedController`.
20. `core/policies/budget_table.py` (Create) – `BudgetTable` mapping budgets to actions; lookup
    by nearest budget on a log scale; load from and save to JSON; `BudgetTableController`.
21. `core/policies/bandit.py` (Create) – `BilevelThompsonController`: Gaussian Thompson
    sampling over orders, then over sizes given the order; reward = relative delay drop per
    second of the last segment; `epochs` for this controller is 32.
22. `core/policies/learned.py` (Create) – `LearnedController(artifact, fallback: BudgetTable)`:
    features → OOD check → `MlpModel` → argmin over the artifact's actions.
23. `core/model/mlp.py` (Create) – `MlpModel(weights, biases, input_mean, input_scale)` with
    `predict(x) -> np.ndarray` (ReLU hidden layers, linear output; zero hidden layers =
    linear model).
24. `core/model/artifact.py` (Create) – `ModelArtifact` (model, action names, feature names,
    schema version, feature min/max, training metadata); `save(dir)` writes `model.npz` and
    `model_card.json`; `load(dir)` checks the schema version and feature names.
25. `adapters/lns/conversion.py` (Create, from `lns_bridge.py`) – enum maps, `to_core_agent`,
    `to_core_settings`, `from_core_result`, `build_rail_graph`.
26. `adapters/lns/solver.py` (Create) – `solve(problem, settings, initial)` (moved).
27. `adapters/lns/session.py` (Create) – `CppLnsSession.create(problem, initial, seed)`
    implementing `SearchSession` over `_lns_core.LnsSession`.
28. `adapters/flatland/{rail_env,scenarios,plan_execution}.py` (Move from `env/`) – unchanged
    logic; imports updated.
29. `experiments/common/{run_info,parallel,splits}.py` (Create) – git commit and config
    hashing for `run_info.json`; a process pool with ordered progress output; seed ranges.
30. `experiments/sweep/{config,runner,summary,cli}.py` (Create, split from
    `evaluation/sweep.py`) – config gains `replan_orders: list` (old `replan_order` still
    read); output files unchanged; `summary.py` also writes `budget_table.json`.
31. `experiments/labels/{config,rollout,generator,screening,cli}.py` (Create) – `rollout_costs
    (session, actions, request_seconds, base_action, remaining, seed)`; `generate_labels
    (scenario, budgets, actions, base_table, rng)` → rows (scenario, budget, epoch, features,
    costs); screening counts top-3 frequency; output `labels.parquet`-free CSV + `actions.json`.
32. `experiments/training/{dataset,fit,cli}.py` (Create) – load label CSVs into `X`, `R`,
    groups; fit linear and MLP candidates with scikit-learn, grouped 5-fold CV on offline
    policy regret; export the winner as a `ModelArtifact`.
33. `experiments/evaluation/{config,runner,stats,report,plotting,cli}.py` (Create) – run every
    method on the test scenarios; Wilcoxon + Holm, bootstrap CI; `results.csv`, `table.md`,
    `figure.png`, `run_info.json`. `plotting.py` absorbs the current sweep plot.
34. Delete `solver/`, `env/`, `baselines/`, `controller/`, `evaluation/` after the moves.
35. `pyproject.toml` (Modify) – entry points `rail-recovery-sweep`, `-labels`, `-train`,
    `-evaluate`; `ml` extra (`scikit-learn`, `scipy`); `mypy` in dev; `[tool.mypy]` strict for
    `rail_recovery` with `ignore_missing_imports` for flatland, sklearn, scipy, matplotlib.

#### Configs, tools, docs, CI

36. `configs/sweeps/{train,test}.yaml`, `configs/labels/{screening,train}.yaml`,
    `configs/training/controller.yaml`, `configs/evaluation/{test,smoke}.yaml` (Create).
37. `tools/check_file_length.py` (Create) – fails when a tracked `.py`, `.pyi`, `.cpp`, `.hpp`,
    `.yaml`, `.toml` or docs `.md` file exceeds 300 lines; generated lock files are exempt.
38. `tools/check_headers.py` (Create) – fails when a Python module docstring or C++ leading
    comment lacks `Purpose:`, `Inputs:`, `Outputs:` and `Example:`.
39. `.github/workflows/ci.yml` (Modify) – lint job adds both tools; test job adds mypy; new
    `docs` job runs `mkdocs build --strict`. `.pre-commit-config.yaml` adds both tools.
40. `mkdocs.yml`, `requirements/docs.in`, `requirements/docs.txt` (Create) – MkDocs Material
    with mkdocstrings (static analysis, no import of the compiled module) and Mermaid.
41. `docs/` (Restructure, Diátaxis) – `tutorials/`, `how-to/`, `reference/`, `explanation/`
    (C4 diagrams in `architecture.md`), `adr/` (MADR), `design/` (this plan, its reviews).
42. `requirements/requirements.in` + `requirements.txt` (Modify) – add `scikit-learn`,
    `mypy`; regenerate with uv as in `requirements/README.md`.

#### Tests (`tests/`)

43. `tests/fakes.py` – `FakeSession`: delay falls by a fixed share per iteration that depends
    on the group size, deterministic, with a controllable clock.
44. `tests/core/` – actions (parse/name round trip), features (values on hand-built
    observations, first-epoch defaults, length = 15), episode (epoch timing sums to the
    budget, overhead charged, curve monotone), fixed/budget-table/bandit/learned controllers
    (OOD fallback, schema mismatch raises), MLP (matches a hand-computed forward pass),
    artifact save/load round trip, metrics (moved).
45. `tests/adapters/` – solver tests (moved); session tests: `solve` and session give the same
    curve shape for one seed and iteration limit, a clone continues independently and
    identically to the original under the same seed, segment limits are respected,
    longest-route-first order is applied; Flatland integration (moved).
46. `tests/experiments/` – stats (Wilcoxon/Holm on known inputs, bootstrap CI contains the
    mean), rollout costs share seeds, training on synthetic labels picks the right action,
    end-to-end smoke (sweep, labels, train, evaluate on the smoke configs), tools tests.

### Verification Plan

*   **Compilation/Build**: `pip install --no-deps -r requirements.txt` (compiles the C++ core).
*   **Unit Tests**: `pytest` – all existing 34 tests pass after the moves, plus the new ones.
*   **Static Analysis & Linting**: `ruff check .`, `ruff format --check .`, `mypy`,
    `python tools/check_file_length.py`, `python tools/check_headers.py`.
*   **Docs**: `mkdocs build --strict`.
*   **Behaviour preserved**: the smoke sweep's `summary.csv` is unchanged for the same seed and
    iteration-limited settings.
*   **E2E/Integration**: CI runs the smoke pipeline (sweep → labels → train → evaluate) on 2
    tiny scenarios with 0.2 s budgets.
*   **Research result**: after the full runs (≈ 7 h), the evaluation table answers Goal G1.
