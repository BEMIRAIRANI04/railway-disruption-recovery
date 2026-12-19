"""Solution quality metrics computed from anytime curves.

Total delay is the sum, over all trains still running, of each train's planned
arrival minus its free-flow arrival: the earliest arrival it could reach if it
were alone on the network, given its own breakdown and earliest departure. It
is never negative, and zero means the plan is optimal.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from rail_recovery.solver.lns_bridge import AnytimePoint


def incumbent_at(curve: Sequence[AnytimePoint], budget_seconds: float) -> AnytimePoint | None:
    """Best solution available after ``budget_seconds``, or ``None`` if none yet.

    The curve must be in time order, as the solver returns it.
    """
    best = None
    for point in curve:
        if point.elapsed_seconds > budget_seconds:
            break
        best = point
    return best


def delay_at_budget(curve: Sequence[AnytimePoint], budget_seconds: float) -> float:
    """Total delay of the incumbent after ``budget_seconds`` (``nan`` if none)."""
    point = incumbent_at(curve, budget_seconds)
    return math.nan if point is None else float(point.total_delay)


def delay_reduction(initial_delay: float, delay: float) -> float:
    """Fraction of the initial delay removed by search, in ``[0, 1]``.

    Returns ``nan`` when there was no delay to remove.
    """
    if initial_delay <= 0 or math.isnan(delay):
        return math.nan
    return (initial_delay - delay) / initial_delay
