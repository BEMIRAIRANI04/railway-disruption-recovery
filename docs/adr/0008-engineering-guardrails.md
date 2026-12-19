# ADR-0008: Engineering guardrails enforced in CI

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

Rules that are only written down drift. The project wants small, documented, typed files.

## Decision

Every rule is a check that runs locally (pre-commit) and in CI:

| Rule | Check |
|---|---|
| No source file or docs page over 300 lines | `tools/check_file_length.py` |
| Every Python and C++ file opens with Purpose, Inputs, Outputs and Example | `tools/check_headers.py` |
| Lint and formatting | `ruff check`, `ruff format --check` |
| Static types | `mypy` (strict for `rail_recovery`), with a stub `_lns_core.pyi` for the compiled module |
| Layer boundaries | `tests/test_architecture.py` |
| Docs build without broken links | `mkdocs build --strict` |

Generated lock files are exempt from the length rule. Package `__init__.py` files carry a
one-line docstring instead of the full header, because they only re-export names.

## Consequences

*   A file that grows past 300 lines must be split along a real seam, which keeps modules
    focused.
*   Third-party libraries without type hints (Flatland, scikit-learn, SciPy, Matplotlib) are
    treated as untyped; the boundary code that calls them is kept small.
