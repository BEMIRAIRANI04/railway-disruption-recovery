# Contributing

Thank you for contributing. This guide covers how we set up, write and review code in this repository.

## Development setup

```bash
git clone --recurse-submodules https://github.com/bemiraiB/railway-disruption-recovery.git
cd railway-disruption-recovery
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[sim]"
pip install -e ".[dev]"
pre-commit install
```

The two installs are separate on purpose. `flatland-rl` 3.0.15 declares an old `pytest<5` requirement, so installing both extras in one command fails to resolve. Installing them one after the other works, and pip prints a warning that can be ignored.

## Workflow

1. Create a branch from `main` named `<type>/<short-description>`, for example `feat/lns-bridge` or `fix/malfunction-seed`.
2. Keep each change focused, and add or update tests with it.
3. Run the checks below before pushing.
4. Open a pull request using the template, and request a review.

## Checks

```bash
ruff check .
ruff format --check .
pytest
```

## Commit messages

Use the [Conventional Commits](https://www.conventionalcommits.org/) style:

```
feat(controller): add budget feature extraction
fix(env): seed malfunction generator from config
docs: describe the C++ build
```

## Code style

- Python: formatted and linted with Ruff, Google-style docstrings, `snake_case` for modules, functions and variables, `PascalCase` for classes.
- C++: C++17, one class per file where practical, `snake_case` file names.
- Configuration lives in `configs/`, not in code.

## Third-party code

External code is added only as a git submodule under `third_party/`, and never copied into `src/` or `cpp/`. Check its license first and update [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) in the same pull request.
