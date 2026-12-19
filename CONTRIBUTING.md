# Contributing

Thank you for contributing. This guide covers how we set up, write and review code in this repository.

## Development setup

```bash
git clone --recurse-submodules https://github.com/bemiraiB/railway-disruption-recovery.git
cd railway-disruption-recovery
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --no-deps -r requirements.txt
pre-commit install
```

Installation compiles the C++ replanner in `cpp/`, so you need a C++17 compiler (see the main README). After changing C++ code, run `pip install --no-deps -e .` again to rebuild it.

`requirements.txt` pins every dependency. To add or change one, edit `requirements/requirements.in` and regenerate the lock file as described in [`requirements/README.md`](requirements/README.md).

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

External code is added only as a git submodule under `third_party/`, and never copied into `src/` or `cpp/`. The C++ replanner is this project's own code; keep it that way. Check its license first and update [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) in the same pull request.
