# ADR-0007: Data splits, baselines and statistics

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

Final delay varies a lot between scenarios (standard deviation 130–250 train-steps) and between
runs, while settings differ by tens of train-steps. A careless protocol would report noise.

## Decision

*   **Splits.** Development seeds 1000–1049 (design and gates only), training 2000–2059, test
    3000–3049. Test results are computed once, after all choices are frozen.
*   **Same harness.** Every method runs through the same episode loop, once per budget and
    solver seed {0, 1, 2}, with the same worker count and core pinning.
*   **Baselines.** Best fixed setting per budget; best open-loop schedule; epoch-level Thompson
    bandit (BALANCE-inspired), cold and warm-started; single-seed hindsight oracle; rollout
    teacher on 10 test scenarios.
*   **Primary endpoint.** Mean per-scenario relative gain over the best fixed setting, seeds
    averaged first, pooled over {1, 5, 10} s; success if the one-sided bootstrap 95 % lower
    bound (10,000 resamples) is above 0.
*   **Secondary.** Per-budget gains with intervals; Wilcoxon signed-rank with Holm correction
    over the five budgets; non-inferiority at 30 and 60 s (upper bound of relative loss
    ≤ 1 %); fallback counts and controller overhead.

## Consequences

*   The thesis can report a negative or "schedule is enough" result honestly.
*   Evaluation costs three times more than single-seed runs (about 33 CPU-hours).
