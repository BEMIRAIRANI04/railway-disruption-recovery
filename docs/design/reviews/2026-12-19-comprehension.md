# Goldfish review: comprehension (stage 6)

*   **Reviewer:** fresh comprehension reviewer with no project context (read only the two design files)
*   **Target:** `budget-controller.md` and `budget-controller-implementation.md`, first draft
*   **Verdict:** both documents could be paraphrased; 0 blockers, 8 major, 9 nits

## Paraphrase of the feature design

When a train breaks down, the tool builds a safe plan by delay propagation, then improves it
with MAPF-LNS, which repeatedly replans a group of trains in a set order and keeps the result
if total delay does not rise; group size and order are fixed by hand. The design adds a
controller that splits the budget into 8 equal epochs. At the start of each epoch it reads 15
cheap features and picks one of up to 12 (group size, order) actions, screened from 20
candidates (5 sizes × 4 orders, one order new). The controller is a small MLP trained offline
with scikit-learn and run in NumPy, imitating a rollout teacher that tries every action for one
epoch, finishes with the best fixed setting and picks the lowest final delay. Out-of-range
inputs fall back to a per-budget lookup table. Evaluation is on 50 held-out scenarios against
the best fixed setting per budget, a BALANCE-style bandit, a hindsight oracle and the teacher,
targeting a 3 % gain at three or more of five budgets with statistical tests. The code is
restructured into core / adapters / experiments, with a step-wise, clonable C++ `LnsSession`.

## Paraphrase of the implementation plan

The C++ side gains `LnsSession` (initialise once, run bounded segments, clone by copy, per-train
delays), `SegmentRequest`, `SegmentResult` and the longest-route-first order; code moves out of
`RepairSolver`, whose `solve` becomes a thin wrapper. The Python package is reorganised into
`core/` (domain, actions, session protocol, observation and features, episode loop, controllers,
MLP and artifact), `adapters/` (C++ session, Flatland) and `experiments/` (sweep, labels,
training, evaluation command lines); old packages are deleted after the moves. Supporting work:
configs, file-length and header checkers, mypy and MkDocs in CI, Diátaxis docs, and tests
including a fake session, clone-equivalence tests and an end-to-end smoke pipeline.

## Findings and resolution

| # | Severity | Finding | Resolution in the revised doc |
|---|---|---|---|
| 1 | Major | When the budget clock starts (before or after the initial plan) is unclear | Defined: the clock starts before delay propagation; epoch boundaries at e·B/K on that clock |
| 2 | Major | "Repair group", "neighbourhood", `delay_based` and "seed train" not connected | Overview now defines them together |
| 3 | Major | "Accepted", "failed", "attempted" iterations undefined | Defined in a glossary |
| 4 | Major | Fallback target inconsistent (that budget vs nearest training budget) | `BudgetTable` holds {1, 5, 10, 30, 60} from the training sweep; same wording everywhere |
| 5 | Major | How screening states are generated is unstated | Same 0.7 / 0.3 walk as labelling, all epochs |
| 6 | Major | Clone-determinism test conflicts with wall-clock segments | Test uses iteration-limited segments |
| 7 | Major | Deleting `controller/` unexplained | Stated: empty placeholder modules |
| 8 | Major | "One 60 s run read at every budget" assumes unstated knowledge | Reason added (fixed settings ignore the budget) |
| 9 | Nit | "Train-steps" undefined | Defined |
| 10 | Nit | "Active trains" undefined | Defined |
| 11 | Nit | Flatland not introduced | Linked and described |
| 12 | Nit | First-epoch defaults and log clamps unspecified | Listed in the feature table |
| 13 | Nit | Existing orders not defined | All four orders defined |
| 14 | Nit | "C++ session" used before introduced | Forward reference added |
| 15 | Nit | Compute table has no derivation | Formula added |
| 16 | Nit | "labels.parquet-free CSV" confusing | Reworded |
| 17 | Nit | "Never more than 1 % worse" ambiguous | Made precise per budget |
