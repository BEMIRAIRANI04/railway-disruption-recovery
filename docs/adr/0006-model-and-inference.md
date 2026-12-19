# ADR-0006: Cost-sensitive linear model or small MLP, run in NumPy

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

About 1,500 labelled states from 60 scenarios are available. The model must be cheap to call,
easy to inspect and must not add heavy runtime dependencies.

## Options considered

1.  **Classifier on the teacher's action.** Ignores how much worse the other actions are.
2.  **Regression of each action's regret** (cost-sensitive), then pick the lowest.
3.  **Gradient-boosted trees.** Strong on tabular data, but need their library at runtime.

## Decision

Option 2. Each action's regret is predicted relative to the base policy's cost. A ridge
(linear) model is the default; an MLP with two hidden layers of 32 replaces it only if it lowers
grouped 5-fold cross-validated offline policy regret by 10 % or more. Training uses
scikit-learn; the fitted weights, input scaling and feature ranges are exported to `model.npz`
with a `model_card.json`, and inference is a few NumPy matrix products in `core/model/mlp.py`.

## Consequences

*   The controller runs without scikit-learn; a call takes microseconds.
*   The model card ties every model to its feature schema and label file hash; a mismatch makes
    the controller fall back to the budget table.
