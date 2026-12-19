# Budget-conditioned controller: contracts

Interfaces, file formats and constants referenced by the
[implementation plan](budget-controller-implementation.md). Changing anything here needs an
ADR or a design revision.

## C++ `LnsSession` (`cpp/include/rail_recovery/lns_session.hpp`)

```cpp
struct SegmentRequest {
  int group_size = 8;
  NeighbourhoodStrategy neighbourhood = NeighbourhoodStrategy::kDelayBased;
  ReplanOrder order = ReplanOrder::kRandom;
  double max_seconds = std::numeric_limits<double>::infinity();  // <= 0: run no iteration
  int max_iterations = -1;                                       // < 0: no limit
  bool stop_at_zero_delay = true;
};
struct SegmentResult {
  int iterations = 0, accepted = 0, failed = 0;
  long long delay_before = 0, delay_after = 0;
  double seconds = 0.0;                    // time spent in this segment
  std::vector<AnytimePoint> improvements;  // session clock, running iteration count
};
class LnsSession {
 public:
  LnsSession(std::shared_ptr<const RailGraph>, std::vector<AgentSpec>, int current_time,
             int horizon, std::uint64_t seed);   // throws std::invalid_argument on bad input
  void initialize(InitialSolution, int max_expansions_per_search);  // throws on failure or twice
  SegmentResult run(const SegmentRequest&);       // throws std::logic_error before initialize
  void reseed(std::uint64_t seed);                // random_ = Random(seed)
  long long total_delay() const;  long long initial_delay() const;
  long long sum_of_costs() const; std::vector<long long> train_delays() const;
  int num_active() const;         int iterations() const;
  double elapsed_seconds() const; double initial_solution_seconds() const;
  bool initialized() const;       int horizon() const;
  const std::vector<Path>& paths() const; const std::vector<int>& free_flow() const;
 private:  // all copied on clone except graph_ and distances_, which are shared and immutable
  std::shared_ptr<const RailGraph> graph_;
  std::shared_ptr<const std::unordered_map<int, std::vector<int>>> distances_;
  std::vector<AgentSpec> agents_; int current_time_, horizon_;
  std::vector<int> active_, free_flow_; std::vector<Path> paths_;
  ReservationTable reservations_; Random random_;
  long long sum_of_costs_ = 0, initial_delay_ = 0;
  double initial_seconds_ = 0.0, segment_seconds_ = 0.0;
  int iterations_ = 0, max_expansions_ = 2000000; bool initialized_ = false;
};
```

*   `elapsed_seconds() = initial_seconds_ + segment_seconds_`; improvements use it as time.
*   `initialize` consumes `random_` (prioritized planning), and `run` continues from it, so
    `reseed(s); initialize(); run()` reproduces the old `solve` exactly.
*   The time limit is checked before each iteration, as before; overrun is handled by
    scoring the incumbent at time ≤ *B*.

## Python core types (`core/session.py`, `core/actions.py`)

```python
@dataclass(frozen=True) class Action:          group_size: int; order: ReplanOrder
    # name: "g8-random"; Action.parse(name) inverts it
@dataclass(frozen=True) class SegmentRequest:  action: Action; max_seconds: float | None = None
                                               max_iterations: int | None = None
@dataclass(frozen=True) class SegmentOutcome:  iterations: int; accepted: int; failed: int
    delay_before: int; delay_after: int; seconds: float; improvements: tuple[AnytimePoint, ...]
@dataclass(frozen=True) class SessionStatus:   total_delay: int; initial_delay: int
    train_delays: tuple[int, ...]; num_active: int; elapsed_seconds: float; iterations: int
class SearchSession(Protocol):
    def run(self, request: SegmentRequest) -> SegmentOutcome: ...
    def clone(self) -> "SearchSession": ...
    def reseed(self, seed: int) -> None: ...
    def status(self) -> SessionStatus: ...
```

`CppLnsSession` always sends the `delay_based` neighbourhood; `None` limits map to infinity /
−1. `CppLnsSession.create(problem, initial, seed, max_expansions)` builds and initialises.

## Features (`core/features.py`, `FEATURE_SCHEMA_VERSION = 1`)

`FEATURE_NAMES = (budget_fraction_left, log10_budget, delay_ratio, log1p_delay,
delayed_share, max_delay_share, last_drop, last_accept_rate, last_fail_rate,
log10_last_iterations, log2_last_group_size, epochs_since_improvement)`. Formulas and
first-epoch values are in the design's feature table. Any ratio with a zero denominator is 0;
logs use `max(x, 1e-3)`.

## Episode loop (`core/episode.py`)

```python
@dataclass(frozen=True) class EpisodeConfig: budget_seconds: float; epochs: int = 8
def run_episode(make_session: Callable[[], SearchSession], controller: Controller,
                config: EpisodeConfig, clock: Callable[[], float] = time.perf_counter
                ) -> EpisodeResult
```

`t0 = clock()` is taken before `make_session()` (which builds the safe plan). Epoch *e* ends at
`t0 + (e+1)·B/K` with `K = controller.epochs or config.epochs`; its segment gets
`deadline − clock()` seconds and is skipped when that is ≤ 0. Controller time is measured.
Curve points are on the `t0` clock: segment wall start + (improvement time − session time at
segment start). `EpisodeResult`: `final_delay` (incumbent at ≤ *B*), `curve`, `decisions`
(epoch, action name, fallback reason or `None`), `controller_seconds`, `fallbacks`.

## Controllers (`core/policies/`)

```python
class Controller(Protocol):
    name: str
    epochs: int | None

    def reset(self, context: EpisodeContext) -> None: ...
    def act(
        self, observation: Observation
    ) -> Decision: ...  # Decision(action, fallback: str | None)
    def observe(self, observation: Observation) -> None: ...
```

*   **BudgetTable** (`budget_table.json`): `{"schema_version": 1, "neighbourhood":
    "delay_based", "entries": [{"budget_seconds": 1.0, "action": "g8-random",
    "mean_delay": 328.6}]}`. Per budget the argmin of mean delay; ties go to the smaller group.
    Lookup: nearest budget on a log scale.
*   **ScheduleController**: `{"budget_seconds": [actions × K]}`; fitted by coordinate descent
    from the base action, 2 sweeps, on training scenarios.
*   **Bandit**: Gaussian Thompson sampling. Reward = `(delay_before − delay_after) /
    max(1, initial_delay) / max(seconds, 1e-3)`. Per arm: prior mean 0 (or the sweep's mean
    reward when warm-started), prior count 1, noise SD = running SD of all rewards, floor
    1e-3. Level 1 over orders is used only when order is in the action space.
*   **LearnedController**: falls back (reason `"budget"`, `"feature:<name>"`, or
    `"schema"`) per the design's CUJ 3; range widening = 25 % of each feature's training range.

## Model files (`core/model/`)

*   `model.npz`: `W0..Wn`, `b0..bn` (n = 0 for linear), `input_mean`, `input_scale`,
    `feature_min`, `feature_max`.
*   `model_card.json`: `schema_version`, `feature_names`, `action_names`, `trained_budgets`,
    `model_kind` (`linear` or `mlp`), `labels_sha256`, `git_commit`, `cv_offline_regret`,
    `created`.

## Labels and training

*   `labels.csv` columns: `scenario_seed, budget_seconds, epoch, state_id, f_<feature>…,
    cost_<action>…, sem_<action>…, base_action, teacher_action, next_action`.
*   `actions.json`: `{"actions": [names], "base_by_budget": {"1.0": name, …}}`.
*   Training: `StandardScaler`; `Ridge(alpha in {0.1, 1, 10})`;
    `MLPRegressor(hidden_layer_sizes=(32, 32), alpha=1e-3, max_iter=2000, random_state=0)`;
    `GroupKFold(5)` by scenario.

## Statistics (`experiments/evaluation/stats.py`)

Per scenario, average the 3 seeds first. Relative gain = `1 − delay_method / delay_baseline`.
Bootstrap: 10,000 resamples of scenarios, seed 0; one-sided lower bound = 5th percentile.
Wilcoxon signed-rank, two-sided, Holm correction over the 5 budgets of each comparison.

## Configs (annotated examples)

```yaml
# configs/labels/train.yaml
scenario_config: ../scenarios/baseline.yaml
scenarios: {base_seed: 2000, count: 60}
budgets_seconds: [1, 5, 10]
epochs: 8
actions_file: ../../results/train-sweep/actions.json   # from the training sweep
continuation_seeds: 3
follow_teacher_probability: 0.7
workers: 6
```

```yaml
# configs/evaluation/test.yaml
scenario_config: ../scenarios/baseline.yaml
scenarios: {base_seed: 3000, count: 50}
budgets_seconds: [1, 5, 10, 30, 60]
solver_seeds: [0, 1, 2]
methods: [best_fixed, schedule, bandit, bandit_warm, learned]
budget_table: ../../results/train-sweep/budget_table.json
schedule: ../../results/schedule/schedule.json
model_dir: ../../models/controller-v1
teacher: {scenarios: 10, budgets_seconds: [1, 5, 10]}
workers: 6
```

## Test fake (`tests/fakes.py`)

`FakeSession(initial_delay=1000)` keeps a virtual clock that `run_episode` reads through
`clock=fake.clock`. Each iteration of size *g* costs `1e-4·g` seconds and lowers delay by
`floor(0.01·g·(delay − 200/g))` when positive, so small groups are fast but stall higher.
`clone()` deep-copies; `reseed` is a no-op (the fake is deterministic).
