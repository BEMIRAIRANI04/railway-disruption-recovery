# Railway Disruption Recovery

**Budget-conditioned search control for multi-agent railway replanning**

![Status](https://img.shields.io/badge/status-early%20development-orange)
![Language](https://img.shields.io/badge/language-Python-blue)
![Environment](https://img.shields.io/badge/environment-Flatland%203-informational)

---

## Overview

When a train breaks down or a section of track is blocked, a railway operator has a fixed window of time to produce a new, conflict-free schedule for every affected train. The quality of that schedule depends heavily on how the available computation time is spent.

This project studies **budget-conditioned search control** for railway disruption recovery. We use **Large Neighbourhood Search for Multi-Agent Path Finding (MAPF-LNS)** as the underlying replanner, and train a **learned controller** that decides, at each iteration, how to spend the remaining computation budget:

- **Repair-group size:** how many trains to release and replan together in the next LNS iteration.
- **Replanning order:** in which order the selected trains are replanned.

The controller conditions these decisions on the **remaining computation budget**, so it can favour fast, small repairs when time is short and broader, more expensive repairs when time allows.

All experiments run on the **[Flatland 3](https://flatland.aicrowd.com/)** railway simulation environment.

## Problem statement

Standard MAPF-LNS implementations use fixed or hand-tuned settings for neighbourhood size and agent ordering, regardless of how much time is left. In disruption recovery the time budget is short, variable and set by operational constraints, so a fixed policy is rarely the best use of it.

The research question is:

> Can a controller that observes the remaining computation budget and the current solution state choose repair-group size and replanning order better than fixed or adaptive baselines, across a range of time budgets and disruption scenarios?

## Approach

| Component | Role |
|---|---|
| **Environment** | Flatland 3 railway networks with injected malfunctions (train breakdowns and delays). |
| **Base planner** | MAPF-LNS: start from an initial plan, then repeatedly destroy a subset of trains' paths and repair them with a single-agent planner. |
| **Controller** | A learned policy that, before each LNS iteration, selects the repair-group size and the replanning order, given the remaining budget and features of the current solution. |
| **Evaluation** | Solution quality (for example total delay and number of trains reaching their destination) as a function of the time budget, compared against fixed and adaptive baselines. |

## Architecture

The project is **Python on top and C++ underneath**. Flatland, the controller, experiments and analysis are written in Python. The MAPF-LNS replanner stays in C++ for speed, and a thin pybind11 layer connects the two. This is the same pattern used by the winning solution to the NeurIPS 2020 Flatland Challenge.

```
 Flatland 3 (Python)  ──►  rail_recovery.env  ──►  rail_recovery.controller
                                                      │  group size, order
                                                      ▼
                           rail_recovery.solver  ──►  _lns_core (C++, pybind11)  ──►  MAPF-LNS
```

## Project status

The repository is in **early development**. The project structure, tooling, CI and third-party dependencies are in place. The research components are not implemented yet: the modules in `src/rail_recovery/` contain only docstrings, and the C++ module in `cpp/` is a placeholder that proves the build works.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 0 | Repository structure, tooling, CI and pinned third-party code | Done |
| 1 | Flatland 3 environment wrapper and disruption scenario generator | Planned |
| 2 | MAPF-LNS bridge with configurable group size and ordering | Planned |
| 3 | Baselines: fixed neighbourhood sizes and adaptive (bandit-style) selection | Planned |
| 4 | Budget-conditioned learned controller and training pipeline | Planned |
| 5 | Evaluation harness, experiment configs and benchmark results | Planned |
| 6 | Documentation and final report | Planned |

## Repository layout

```
railway-disruption-recovery/
├── .github/                 # CI workflow, issue and pull request templates
├── configs/                 # YAML scenario and experiment configurations
├── cpp/                     # C++ core and pybind11 bindings (CMake)
│   └── src/
├── data/                    # Local data, ignored by git
├── docs/                    # Design notes and results
├── experiments/             # Experiment records and summaries
├── notebooks/               # Exploration notebooks
├── requirements/            # Lock file inputs and how to regenerate it
├── scripts/                 # Command-line entry points
├── src/
│   └── rail_recovery/       # Python package
│       ├── env/             # Flatland 3 wrappers and disruption scenarios
│       ├── solver/          # Bridge to the C++ MAPF-LNS core
│       ├── controller/      # Budget-conditioned learned controller
│       ├── baselines/       # Fixed and adaptive baseline policies
│       └── evaluation/      # Metrics and experiment runners
├── tests/                   # Test suite
├── third_party/             # Pinned git submodules (MAPF-LNS, MAPF-LNS2, ...)
├── CHANGELOG.md
├── CITATION.cff
├── CONTRIBUTING.md
├── LICENSE
├── pyproject.toml
├── requirements.txt         # Pinned environment, installed with one command
└── THIRD_PARTY_NOTICES.md
```

## Getting started

### Requirements

- Python 3.10 or 3.11
- Git
- For the C++ core: CMake 3.20 or newer and a C++17 compiler

### Installation

```bash
git clone --recurse-submodules https://github.com/bemiraiB/railway-disruption-recovery.git
cd railway-disruption-recovery
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --no-deps -r requirements.txt
pre-commit install
```

That one command installs the package, Flatland 3, the development tools and the C++ build tools, all at pinned versions. `--no-deps` is needed because `flatland-rl` 3.0.15 declares an outdated `pytest<5` requirement; every dependency is already pinned in `requirements.txt`, so nothing is skipped. See [`requirements/README.md`](requirements/README.md) for details.

### Run the checks

```bash
ruff check .
ruff format --check .
pytest
```

### Build the C++ core

```bash
cmake -S cpp -B build -Dpybind11_DIR="$(python -m pybind11 --cmakedir)"
cmake --build build --config Release
```

See [`cpp/README.md`](cpp/README.md) for details.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the development workflow, coding conventions and how to add third-party code.

## License and acknowledgements

### License

The code written for this project is released under the [MIT License](LICENSE).

This project builds on third-party software that keeps its own license. In particular, **MAPF-LNS and MAPF-LNS2 are released under the USC Research License, which allows educational, research and non-profit use only.** They are included as unmodified git submodules, pinned to a commit, under [`third_party/`](third_party/README.md), so their original license and copyright notice stay intact. Any use of this project together with those components is limited to non-commercial purposes.

See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for every third-party component, its license and how it is used.

### Acknowledgements and citations

This work builds on the following research and software. If you use this project, please also cite the original work.

- J. Li, Z. Chen, D. Harabor, P. J. Stuckey and S. Koenig. *Anytime Multi-Agent Path Finding via Large Neighborhood Search.* In Proceedings of IJCAI, 2021. Code: [Jiaoyang-Li/MAPF-LNS](https://github.com/Jiaoyang-Li/MAPF-LNS)
- J. Li, Z. Chen, D. Harabor, P. J. Stuckey and S. Koenig. *MAPF-LNS2: Fast Repairing for Multi-Agent Path Finding via Large Neighborhood Search.* In Proceedings of AAAI, 2022. Code: [Jiaoyang-Li/MAPF-LNS2](https://github.com/Jiaoyang-Li/MAPF-LNS2)
- J. Tan, Y. Luo, J. Li and H. Ma. *Benchmarking Large Neighborhood Search for Multi-Agent Path Finding.* In Proceedings of SoCS, 2025. [arXiv:2407.09451](https://arxiv.org/abs/2407.09451). Cited as related work only; no code is used.
- S. Mohanty et al. *Flatland-RL: Multi-Agent Reinforcement Learning on Trains.* arXiv:2012.05893, 2020. Code: [flatland-association/flatland-rl](https://github.com/flatland-association/flatland-rl) (MIT)
