# Goldfish review: antagonistic design critique (stage 7)

*   **Reviewer:** fresh design critic (feature-spec standard), with the test bench, solver and baseline results as context
*   **Target:** first draft of the design document
*   **Verdict:** revise; 5 blockers, 10 major, 6 nits

| # | Severity | Finding | Resolution |
|---|---|---|---|
| B1 | Blocker | Rollout improvement guarantee needs exact costs; single noisy samples suffer the optimiser's curse; guarantee wrongly used to reject PPO | 3 continuation seeds, mean cost, standard-error tie rule; guarantee stated only for an idealised teacher; gain shown empirically |
| B2 | Blocker | Wall-clock labels on a hybrid CPU (fast and slow cores); weak noise check | Workers pinned to the 6 performance cores; label-flip check on 10 % of states with 4 repeats and a pre-set 20 % switch rule |
| B3 | Blocker | Deadline semantics differ: overrunning iterations can be credited to the controller | Every method scored as the incumbent at time ≤ B from one clock that includes the safe-plan build; absolute epoch boundaries |
| B4 | Blocker | Screening is noise-driven and can drop the base action | Screening replaced: 5 size actions by default; base action always kept |
| B5 | Blocker | Headroom never measured; Wilcoxon does not test "3 % lower mean"; one run per scenario | Headroom measured and shown; G1 rewritten as a bootstrap lower bound on relative gain; 3 seeds; oracle labelled single-seed |
| M1 | Major | DR-ALNS described wrongly; novelty overstated; missing related work | DR-ALNS corrected (offline PPO, online control, progress feature); novelty narrowed; ADDRESS, Huang et al. 2022, DAC and anytime metareasoning added |
| M2 | Major | No hand-tuned budget-aware schedule baseline | Open-loop schedule baseline added; tabular policy discussed in alternatives |
| M3 | Major | 0.7/0.3 mixture is not DAgger; small dataset for an MLP | One DAgger round in scope; linear model default, MLP only if it wins CV by 10 % |
| M4 | Major | Policy tied to one machine's speed | Hardware transfer made a non-goal and a listed risk; CPU recorded |
| M5 | Major | Regret normalised by current delay over-weights late decisions | Normalised by the base policy's cost at that state |
| M6 | Major | Guardrail does not fire at 60 s; nearest-budget fallback ignores the 60 s table entry | Budget-range rule; fallback uses the table entry for the actual budget |
| M7 | Major | Bandit not a fair BALANCE representation | Renamed, same action set, tuned, warm-started variant |
| M8 | Major | No risks section | Risks table added |
| M9 | Major | Clone cost and copied state unspecified | Contracts list copied and shared members; clone excluded from rollout clocks; clone test |
| M10 | Major | Baseline provenance; dropped `agent_id`; new order unjustified | Config cited; `agent_id` excluded as a debugging order; longest-route-first defined as the mirror of shortest-route-first and gated |
| N1–N6 | Nit | Redundant features, near-constant train-count feature, unsourced numbers, tight 50 µs target, label reproducibility, teacher budgets | Features trimmed; claims sourced or removed; labels stored with a hash and models defined from stored labels |
