"""Bridge between Python and the compiled MAPF-LNS core in ``cpp/``.

The planner works on a directed rail graph whose states are ``(cell, heading)``
pairs, encoded as ``cell * 4 + heading`` with ``cell = row * width + column``.
This module defines plain, picklable Python types for a replanning problem and
its result, converts them to and from the C++ types, and runs the solver.
"""

from __future__ import annotations

import enum
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from rail_recovery import _lns_core

NUM_HEADINGS = 4


def encode_state(row: int, column: int, heading: int, width: int) -> int:
    """Encode a grid position and heading as a planner state."""
    return (row * width + column) * NUM_HEADINGS + heading


def decode_state(state: int, width: int) -> tuple[int, int, int]:
    """Decode a planner state into ``(row, column, heading)``."""
    cell, heading = divmod(state, NUM_HEADINGS)
    row, column = divmod(cell, width)
    return row, column, heading


class TrainStatus(enum.Enum):
    """Where a train is at the moment of replanning."""

    OFF_MAP = "off_map"
    ON_MAP = "on_map"
    DONE = "done"


class InitialSolution(enum.Enum):
    """How the solver builds its first feasible plan."""

    PRIORITIZED_PLANNING = "prioritized_planning"
    DELAY_PROPAGATION = "delay_propagation"


class Neighbourhood(enum.Enum):
    """How each LNS iteration chooses the group of trains to replan."""

    RANDOM = "random"
    DELAY_BASED = "delay_based"


class ReplanOrder(enum.Enum):
    """Order in which the trains of a group are replanned."""

    RANDOM = "random"
    MOST_DELAYED_FIRST = "most_delayed_first"
    SHORTEST_ROUTE_FIRST = "shortest_route_first"
    AGENT_ID = "agent_id"


@dataclass(frozen=True)
class TrainPath:
    """A train's trajectory: ``states[k]`` is its state at ``start_time + k``.

    The train is off the map before ``start_time`` and leaves the map when it
    reaches its target, at ``arrival_time``.
    """

    start_time: int
    states: tuple[int, ...]

    def __post_init__(self) -> None:
        if not self.states:
            raise ValueError("A TrainPath needs at least one state")

    @property
    def arrival_time(self) -> int:
        """Time step at which the train reaches its target."""
        return self.start_time + len(self.states) - 1

    def state_at(self, time: int) -> int | None:
        """State at ``time``, or ``None`` when the train is not on the map."""
        if time < self.start_time or time > self.arrival_time:
            return None
        return self.states[time - self.start_time]


@dataclass(frozen=True)
class TrainSnapshot:
    """What the planner knows about one train when replanning starts."""

    handle: int
    status: TrainStatus
    target_cell: int
    earliest_move_time: int = 0
    current_state: int = -1
    entry_state: int = -1
    reference_path: TrainPath | None = None
    reference_time: int = -1


@dataclass(frozen=True)
class RepairProblem:
    """A replanning problem: the rail network and every train's situation."""

    height: int
    width: int
    transitions: np.ndarray = field(repr=False, compare=False)
    current_time: int
    horizon: int
    trains: tuple[TrainSnapshot, ...]

    @property
    def num_active_trains(self) -> int:
        """Number of trains that have not reached their target yet."""
        return sum(train.status is not TrainStatus.DONE for train in self.trains)


@dataclass(frozen=True)
class SearchSettings:
    """Limits and choices for one solver run."""

    group_size: int
    time_budget_seconds: float | None = None
    max_iterations: int | None = None
    neighbourhood: Neighbourhood = Neighbourhood.RANDOM
    replan_order: ReplanOrder = ReplanOrder.RANDOM
    seed: int = 0
    stop_at_zero_delay: bool = True

    def __post_init__(self) -> None:
        if self.group_size < 1:
            raise ValueError("group_size must be at least 1")
        if self.time_budget_seconds is not None and self.time_budget_seconds <= 0:
            raise ValueError("time_budget_seconds must be positive or None")
        if self.max_iterations is not None and self.max_iterations < 0:
            raise ValueError("max_iterations must be non-negative or None")
        if self.time_budget_seconds is None and self.max_iterations is None:
            raise ValueError("Set a time budget, an iteration limit or both")


@dataclass(frozen=True)
class AnytimePoint:
    """The incumbent solution's total delay after ``elapsed_seconds``."""

    elapsed_seconds: float
    iteration: int
    total_delay: int


@dataclass(frozen=True)
class RepairResult:
    """Outcome of a solver run."""

    success: bool
    message: str
    curve: tuple[AnytimePoint, ...]
    iterations: int
    accepted_iterations: int
    failed_iterations: int
    runtime_seconds: float
    initial_solution_seconds: float
    initial_delay: int
    final_delay: int
    paths: tuple[TrainPath | None, ...]
    free_flow_arrivals: tuple[int | None, ...]


_STATUS = {
    TrainStatus.OFF_MAP: _lns_core.AgentStatus.OFF_MAP,
    TrainStatus.ON_MAP: _lns_core.AgentStatus.ON_MAP,
    TrainStatus.DONE: _lns_core.AgentStatus.DONE,
}
_INITIAL = {
    InitialSolution.PRIORITIZED_PLANNING: _lns_core.InitialSolution.PRIORITIZED_PLANNING,
    InitialSolution.DELAY_PROPAGATION: _lns_core.InitialSolution.DELAY_PROPAGATION,
}
_NEIGHBOURHOOD = {
    Neighbourhood.RANDOM: _lns_core.NeighbourhoodStrategy.RANDOM,
    Neighbourhood.DELAY_BASED: _lns_core.NeighbourhoodStrategy.DELAY_BASED,
}
_ORDER = {
    ReplanOrder.RANDOM: _lns_core.ReplanOrder.RANDOM,
    ReplanOrder.MOST_DELAYED_FIRST: _lns_core.ReplanOrder.MOST_DELAYED_FIRST,
    ReplanOrder.SHORTEST_ROUTE_FIRST: _lns_core.ReplanOrder.SHORTEST_ROUTE_FIRST,
    ReplanOrder.AGENT_ID: _lns_core.ReplanOrder.AGENT_ID,
}


def _to_core_path(path: TrainPath) -> _lns_core.Path:
    return _lns_core.Path(path.start_time, list(path.states))


def _to_core_agent(train: TrainSnapshot) -> _lns_core.AgentSpec:
    spec = _lns_core.AgentSpec()
    spec.id = train.handle
    spec.status = _STATUS[train.status]
    spec.current_state = train.current_state
    spec.entry_state = train.entry_state
    spec.target_cell = train.target_cell
    spec.earliest_move_time = train.earliest_move_time
    if train.reference_path is not None:
        spec.reference_path = _to_core_path(train.reference_path)
    spec.reference_time = train.reference_time
    return spec


def _to_core_settings(settings: SearchSettings) -> _lns_core.LnsSettings:
    core = _lns_core.LnsSettings()
    core.group_size = settings.group_size
    core.time_budget_seconds = settings.time_budget_seconds or 0.0
    core.max_iterations = -1 if settings.max_iterations is None else settings.max_iterations
    core.neighbourhood = _NEIGHBOURHOOD[settings.neighbourhood]
    core.replan_order = _ORDER[settings.replan_order]
    core.seed = settings.seed
    core.stop_at_zero_delay = settings.stop_at_zero_delay
    return core


def build_rail_graph(height: int, width: int, transitions: np.ndarray) -> _lns_core.RailGraph:
    """Build the C++ rail graph from ``height * width * 4`` transition bitmasks."""
    masks = np.ascontiguousarray(transitions, dtype=np.uint8).reshape(-1)
    return _lns_core.RailGraph(height, width, masks)


def solve(
    problem: RepairProblem,
    settings: SearchSettings,
    initial: InitialSolution = InitialSolution.DELAY_PROPAGATION,
) -> RepairResult:
    """Build an initial plan for ``problem`` and improve it with MAPF-LNS.

    Args:
        problem: The rail network and the trains to plan.
        settings: Group size, replanning order, limits and seed.
        initial: How to build the first feasible plan. Delay propagation needs a
            reference path for every active train.

    Returns:
        The best plan found, with its anytime curve.
    """
    graph = build_rail_graph(problem.height, problem.width, problem.transitions)
    agents = [_to_core_agent(train) for train in problem.trains]
    solver = _lns_core.RepairSolver(graph, agents, problem.current_time, problem.horizon)
    raw = solver.solve(_INITIAL[initial], _to_core_settings(settings))
    return _from_core_result(raw)


def _from_core_result(raw: _lns_core.SolveResult) -> RepairResult:
    paths: list[TrainPath | None] = [
        TrainPath(path.start_time, tuple(path.states)) if len(path) else None for path in raw.paths
    ]
    free_flow: Sequence[int] = raw.free_flow_arrivals
    return RepairResult(
        success=raw.success,
        message=raw.message,
        curve=tuple(
            AnytimePoint(point.elapsed_seconds, point.iteration, point.total_delay)
            for point in raw.curve
        ),
        iterations=raw.iterations,
        accepted_iterations=raw.accepted_iterations,
        failed_iterations=raw.failed_iterations,
        runtime_seconds=raw.runtime_seconds,
        initial_solution_seconds=raw.initial_solution_seconds,
        initial_delay=raw.initial_delay,
        final_delay=raw.final_delay,
        paths=tuple(paths),
        free_flow_arrivals=tuple(None if value < 0 else value for value in free_flow),
    )
