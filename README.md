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

## Project status

The repository is at an early stage. **No source code, data or results have been committed yet.** Every component described in this README is planned work unless it is marked otherwise.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 1 | Flatland 3 environment setup and disruption scenario generator | Planned |
| 2 | MAPF-LNS baseline replanner with configurable group size and ordering | Planned |
| 3 | Baselines: fixed neighbourhood sizes and adaptive (bandit-style) selection | Planned |
| 4 | Budget-conditioned learned controller and training pipeline | Planned |
| 5 | Evaluation harness, experiment configs and benchmark results | Planned |
| 6 | Documentation and final report | Planned |

## Planned repository layout

The structure below is the intended layout. It will be updated as code is added.

```
railway-disruption-recovery/
├── configs/          # Experiment and scenario configurations
├── src/
│   ├── env/          # Flatland 3 wrappers and disruption injection
│   ├── lns/          # MAPF-LNS replanner
│   ├── controller/   # Budget-conditioned learned controller
│   └── baselines/    # Fixed and adaptive baseline policies
├── scripts/          # Training, evaluation and plotting entry points
├── tests/            # Unit and integration tests
└── docs/             # Design notes and results
```

## Getting started

Installation and usage instructions will be added once the first runnable component is committed. The project will target Python 3 and the `flatland-rl` package.

## Background

- Li, J., Chen, Z., Harabor, D., Stuckey, P. J., and Koenig, S. *Anytime Multi-Agent Path Finding via Large Neighborhood Search.* IJCAI 2021.
- Li, J., Chen, Z., Harabor, D., Stuckey, P. J., and Koenig, S. *MAPF-LNS2: Fast Repairing for Multi-Agent Path Finding via Large Neighborhood Search.* AAAI 2022.
- Flatland: a multi-agent railway scheduling environment. https://flatland.aicrowd.com/

## Contributing

This is a final-year research project maintained by the project team. Issues and suggestions are welcome through GitHub Issues.

## License

A license has not been chosen yet. Until one is added, all rights are reserved by the authors.
