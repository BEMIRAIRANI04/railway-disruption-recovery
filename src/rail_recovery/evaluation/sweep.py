"""Budget sweep of the fixed-policy baseline.

For every scenario and every repair-group size, the solver repairs the
disruption once with the largest time budget and logs its anytime curve. The
fixed policy ignores the budget, so the result for each smaller budget is read
off the same curve (see :mod:`rail_recovery.baselines.fixed_policy`).

Outputs, in the chosen directory:

- ``results.csv``: one row per scenario, group size and time budget.
- ``summary.csv``: mean and spread per group size and time budget.
- ``anytime_curves.csv``: every improvement of every run.
- ``sweep.png``: delay against budget, and mean anytime curves.
- ``run_info.json``: the resolved config, versions and machine details.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import platform
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from rail_recovery.baselines.fixed_policy import FixedPolicy
from rail_recovery.env.scenarios import (
    NoDisruptionError,
    ScenarioConfig,
    generate_disruption_scenario,
    load_scenario_config,
)
from rail_recovery.evaluation.metrics import delay_at_budget, delay_reduction, incumbent_at
from rail_recovery.solver.lns_bridge import InitialSolution, Neighbourhood, ReplanOrder, solve

LOGGER = logging.getLogger("rail_recovery.sweep")

#: Seed offset between retries of one scenario slot when a seed has no disruption.
SEED_RETRY_STRIDE = 100_000


@dataclass(frozen=True)
class SweepConfig:
    """Settings of a budget sweep, usually loaded from ``configs/sweeps/``."""

    scenario_config: Path
    num_scenarios: int
    base_seed: int
    group_sizes: tuple[int, ...]
    time_budgets_seconds: tuple[float, ...]
    neighbourhood: Neighbourhood = Neighbourhood.DELAY_BASED
    replan_order: ReplanOrder = ReplanOrder.RANDOM
    solver_seed: int = 0
    max_seed_attempts: int = 5
    workers: int = 1
    scenario: ScenarioConfig = field(default_factory=ScenarioConfig, compare=False)

    def __post_init__(self) -> None:
        if self.num_scenarios < 1:
            raise ValueError("num_scenarios must be at least 1")
        if not self.group_sizes or min(self.group_sizes) < 1:
            raise ValueError("group_sizes must be positive integers")
        if not self.time_budgets_seconds or min(self.time_budgets_seconds) <= 0:
            raise ValueError("time_budgets_seconds must be positive")
        if self.workers < 1:
            raise ValueError("workers must be at least 1")

    @property
    def max_budget(self) -> float:
        """Largest time budget; every run uses it."""
        return max(self.time_budgets_seconds)

    def to_dict(self) -> dict[str, Any]:
        """Resolved settings, for the run record."""
        return {
            "scenario_config": str(self.scenario_config),
            "num_scenarios": self.num_scenarios,
            "base_seed": self.base_seed,
            "group_sizes": list(self.group_sizes),
            "time_budgets_seconds": list(self.time_budgets_seconds),
            "neighbourhood": self.neighbourhood.value,
            "replan_order": self.replan_order.value,
            "solver_seed": self.solver_seed,
            "max_seed_attempts": self.max_seed_attempts,
            "workers": self.workers,
            "scenario": self.scenario.to_dict(),
        }


def load_sweep_config(path: str | Path) -> SweepConfig:
    """Load a sweep config; its scenario config path is relative to the file."""
    path = Path(path)
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    scenarios = data.get("scenarios", {})
    policy = data.get("policy", {})
    scenario_path = (path.parent / data["scenario_config"]).resolve()
    return SweepConfig(
        scenario_config=scenario_path,
        num_scenarios=int(scenarios.get("count", 50)),
        base_seed=int(scenarios.get("base_seed", 0)),
        max_seed_attempts=int(scenarios.get("max_seed_attempts", 5)),
        group_sizes=tuple(int(g) for g in policy["group_sizes"]),
        neighbourhood=Neighbourhood(policy.get("neighbourhood", "delay_based")),
        replan_order=ReplanOrder(policy.get("replan_order", "random")),
        time_budgets_seconds=tuple(float(b) for b in data["time_budgets_seconds"]),
        solver_seed=int(data.get("solver_seed", 0)),
        workers=int(data.get("workers", 1)),
        scenario=load_scenario_config(scenario_path),
    )


@dataclass
class ScenarioOutcome:
    """Rows produced for one scenario slot."""

    scenario_index: int
    seed: int | None
    results: list[dict[str, Any]] = field(default_factory=list)
    curves: list[dict[str, Any]] = field(default_factory=list)
    skipped_reason: str | None = None


def run_scenario(config: SweepConfig, scenario_index: int) -> ScenarioOutcome:
    """Generate scenario ``scenario_index`` and repair it with every group size."""
    scenario = None
    seed = None
    for attempt in range(config.max_seed_attempts):
        seed = config.base_seed + scenario_index + attempt * SEED_RETRY_STRIDE
        try:
            scenario = generate_disruption_scenario(config.scenario, seed)
            break
        except NoDisruptionError:
            continue
    if scenario is None:
        return ScenarioOutcome(scenario_index, None, skipped_reason="no disruption")

    outcome = ScenarioOutcome(scenario_index, seed)
    for group_size in config.group_sizes:
        policy = FixedPolicy(group_size, config.neighbourhood, config.replan_order)
        settings = policy.search_settings(config.max_budget, config.solver_seed + scenario_index)
        result = solve(scenario.problem, settings, InitialSolution.DELAY_PROPAGATION)
        if not result.success:
            raise RuntimeError(f"Seed {seed}, group size {group_size}: {result.message}")
        for point in result.curve:
            outcome.curves.append(
                {
                    "scenario_index": scenario_index,
                    "scenario_seed": seed,
                    "group_size": group_size,
                    "elapsed_seconds": point.elapsed_seconds,
                    "iteration": point.iteration,
                    "total_delay": point.total_delay,
                }
            )
        for budget in config.time_budgets_seconds:
            incumbent = incumbent_at(result.curve, budget)
            delay = delay_at_budget(result.curve, budget)
            outcome.results.append(
                {
                    "scenario_index": scenario_index,
                    "scenario_seed": seed,
                    "disruption_step": scenario.time_step,
                    "num_trains": scenario.num_trains,
                    "num_active_trains": scenario.num_active_trains,
                    "broken_trains": " ".join(map(str, scenario.broken_trains)),
                    "breakdown_steps": " ".join(map(str, scenario.breakdown_steps)),
                    "policy": policy.name,
                    "group_size": group_size,
                    "effective_group_size": min(group_size, scenario.num_active_trains),
                    "neighbourhood": config.neighbourhood.value,
                    "replan_order": config.replan_order.value,
                    "time_budget_seconds": budget,
                    "initial_delay": result.initial_delay,
                    "total_delay": delay,
                    "delay_reduction": delay_reduction(result.initial_delay, delay),
                    "best_found_seconds": (
                        math.nan if incumbent is None else incumbent.elapsed_seconds
                    ),
                    "run_iterations": result.iterations,
                    "run_seconds": result.runtime_seconds,
                }
            )
    return outcome


def summarise(results: pd.DataFrame) -> pd.DataFrame:
    """Mean, standard deviation and standard error per group size and budget."""
    grouped = results.groupby(["group_size", "time_budget_seconds"])
    summary = grouped.agg(
        scenarios=("scenario_index", "nunique"),
        mean_initial_delay=("initial_delay", "mean"),
        mean_total_delay=("total_delay", "mean"),
        std_total_delay=("total_delay", "std"),
        sem_total_delay=("total_delay", "sem"),
        median_total_delay=("total_delay", "median"),
        mean_delay_reduction=("delay_reduction", "mean"),
    )
    return summary.reset_index()


def run_sweep(config: SweepConfig, output_dir: str | Path, *, plot: bool = True) -> pd.DataFrame:
    """Run the sweep, write all outputs to ``output_dir`` and return the summary."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    LOGGER.info(
        "Sweep: %d scenarios x %d group sizes, budgets %s s, %d worker(s)",
        config.num_scenarios,
        len(config.group_sizes),
        ", ".join(f"{b:g}" for b in config.time_budgets_seconds),
        config.workers,
    )

    outcomes: list[ScenarioOutcome] = []
    indices = range(config.num_scenarios)
    if config.workers == 1:
        for index in indices:
            outcomes.append(_report(run_scenario(config, index), len(outcomes) + 1, config))
    else:
        with ProcessPoolExecutor(max_workers=config.workers) as pool:
            futures = [pool.submit(run_scenario, config, index) for index in indices]
            for future in as_completed(futures):
                outcomes.append(_report(future.result(), len(outcomes) + 1, config))
    outcomes.sort(key=lambda outcome: outcome.scenario_index)

    results = pd.DataFrame([row for outcome in outcomes for row in outcome.results])
    curves = pd.DataFrame([row for outcome in outcomes for row in outcome.curves])
    skipped = [outcome.scenario_index for outcome in outcomes if outcome.skipped_reason]
    if results.empty:
        raise RuntimeError("No scenario produced a disruption; check the scenario config")

    summary = summarise(results)
    results.to_csv(output_dir / "results.csv", index=False)
    summary.to_csv(output_dir / "summary.csv", index=False)
    curves.to_csv(output_dir / "anytime_curves.csv", index=False)
    if plot:
        from rail_recovery.evaluation.plotting import plot_sweep

        plot_sweep(results, curves, output_dir / "sweep.png")

    elapsed = time.perf_counter() - started
    _write_run_info(config, output_dir, elapsed, skipped)
    LOGGER.info("Done in %.1f s. Results in %s", elapsed, output_dir)
    return summary


def _report(outcome: ScenarioOutcome, done: int, config: SweepConfig) -> ScenarioOutcome:
    if outcome.skipped_reason:
        LOGGER.warning(
            "[%d/%d] scenario %d skipped: %s",
            done,
            config.num_scenarios,
            outcome.scenario_index,
            outcome.skipped_reason,
        )
    else:
        first = outcome.results[0]
        LOGGER.info(
            "[%d/%d] scenario %d (seed %d): breakdown at step %d, initial delay %d",
            done,
            config.num_scenarios,
            outcome.scenario_index,
            outcome.seed,
            first["disruption_step"],
            first["initial_delay"],
        )
    return outcome


def _write_run_info(
    config: SweepConfig, output_dir: Path, elapsed: float, skipped: Sequence[int]
) -> None:
    from rail_recovery import __version__, _lns_core

    try:
        from importlib.metadata import version

        flatland_version = version("flatland-rl")
    except Exception:  # pragma: no cover - metadata missing in unusual installs
        flatland_version = "unknown"
    info = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_seconds": round(elapsed, 2),
        "skipped_scenarios": list(skipped),
        "config": config.to_dict(),
        "versions": {
            "rail_recovery": __version__,
            "lns_core": _lns_core.version(),
            "flatland_rl": flatland_version,
            "python": platform.python_version(),
        },
        "machine": {
            "platform": platform.platform(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
        },
    }
    (output_dir / "run_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


def build_argument_parser() -> argparse.ArgumentParser:
    """Command-line interface of the sweep."""
    parser = argparse.ArgumentParser(
        description="Sweep repair-group sizes and time budgets for the fixed-policy baseline."
    )
    parser.add_argument("--config", type=Path, required=True, help="sweep config YAML file")
    parser.add_argument("--output", type=Path, help="output directory (default: results/<name>)")
    parser.add_argument("--workers", type=int, help="parallel worker processes")
    parser.add_argument("--num-scenarios", type=int, help="override the number of scenarios")
    parser.add_argument("--group-sizes", type=int, nargs="+", help="override the group sizes")
    parser.add_argument(
        "--budgets", type=float, nargs="+", help="override the time budgets (seconds)"
    )
    parser.add_argument("--no-plot", action="store_true", help="skip the figure")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point: ``python scripts/run_baseline_sweep.py --config <file>``."""
    args = build_argument_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    config = load_sweep_config(args.config)
    overrides: dict[str, Any] = {}
    if args.workers is not None:
        overrides["workers"] = args.workers
    if args.num_scenarios is not None:
        overrides["num_scenarios"] = args.num_scenarios
    if args.group_sizes:
        overrides["group_sizes"] = tuple(args.group_sizes)
    if args.budgets:
        overrides["time_budgets_seconds"] = tuple(args.budgets)
    config = replace(config, **overrides)

    output = args.output or Path("results") / args.config.stem
    summary = run_sweep(config, output, plot=not args.no_plot)
    with pd.option_context("display.width", 120, "display.max_columns", 20):
        print(summary.to_string(index=False, float_format=lambda value: f"{value:.2f}"))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())


__all__ = [
    "ScenarioOutcome",
    "SweepConfig",
    "load_sweep_config",
    "main",
    "run_scenario",
    "run_sweep",
    "summarise",
]
