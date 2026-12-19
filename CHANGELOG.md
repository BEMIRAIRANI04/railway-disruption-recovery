# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Fully pinned `requirements.txt` so the whole environment installs with one command, with its inputs in `requirements/`.

- Project structure for a Python package (`src/rail_recovery`) with a C++ core (`cpp/`) built through pybind11.
- `pyproject.toml` with pinned Flatland 3 (`flatland-rl==3.0.15`) and development tooling (pytest, Ruff, pre-commit).
- MAPF-LNS, MAPF-LNS2, the Flatland 2020 solution and mapf-lns-unified as pinned git submodules under `third_party/`.
- Smoke tests and a GitHub Actions workflow for linting, tests and the C++ build.
- Repository standards: `.editorconfig`, `.gitattributes`, `.pre-commit-config.yaml`, contribution guide, citation file, and issue and pull request templates.
- MIT license and third-party notices.
