# Goldfish review: implementation readiness (stage 9)

*   **Reviewer:** fresh implementation-readiness reviewer with the codebase-details lens (read the whole repository)
*   **Target:** first draft of the implementation plan
*   **Verdict:** not ready; 5 blockers, 13 major, 7 nits

| # | Severity | Finding | Resolution |
|---|---|---|---|
| B1 | Blocker | No phases; deleting old packages breaks scripts, CI, entry points and tests | Plan rewritten as Phases 0–6 with exit checks; deletions happen in the phase that rewrites every importer |
| B2 | Blocker | Behaviour-preservation check impossible (sweep is wall-clock); scenario RNG must stay identical | Phase 0 golden tests: iteration-limited solver curves and scenario digests stored before any change |
| B3 | Blocker | "34 tests pass after the moves" impossible as written | Explicit test migration and expected count change (8 → 10 order cases) |
| B4 | Blocker | Session time limits ambiguous; remaining budget ≤ 0 could mean "no limit" | Contracts: infinity means no limit, ≤ 0 runs zero iterations; session-clock improvement times |
| B5 | Blocker | Random-number continuity and session members unspecified | Contracts list every member, accessor and the reseed/initialize/run order |
| M1–M3 | Major | Python session contract, feature guards, episode accounting unspecified | Contracts page: dataclasses, feature names and guards, `t0` and epoch deadlines |
| M4–M6 | Major | Budget table, bandit, model files, label layout, training and statistics settings, config schemas open | All specified in the contracts page |
| M7 | Major | Header and length tools fail on untouched files | Headers added to every existing C++ and Python file in the phase that turns the tools on |
| M8–M9 | Major | mypy stubs and pyproject gaps | Stubs added; mypy packages set; sdist exclude anchored; ruff covers `tools/` |
| M10–M11 | Major | Docs file list, renames, `__init__` files, layer test missing | Listed in Phases 2 and 5; `tests/test_architecture.py` enforces layers |
| M12–M13 | Major | Fake session and adapter-to-adapter dependency unspecified | Fake defined; adapter-to-adapter allowed, `core` stays pure |
| N1–N7 | Nit | Order definition, shared distance cache, prototype session, pickling, paths, pre-commit hooks, `sim` marker | All adopted |

Note: the reviewer reported that the checkout was not a git repository. It is one (the review
ran from the parent folder); the tools still fall back to a filesystem walk outside git.
