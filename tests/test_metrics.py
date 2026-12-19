import math

from rail_recovery.evaluation.metrics import delay_at_budget, delay_reduction, incumbent_at
from rail_recovery.solver import AnytimePoint

CURVE = (
    AnytimePoint(0.001, 0, 100),
    AnytimePoint(0.5, 10, 60),
    AnytimePoint(2.0, 40, 30),
)


def test_incumbent_at_budget():
    assert incumbent_at(CURVE, 0.0) is None
    assert incumbent_at(CURVE, 0.4).total_delay == 100
    assert incumbent_at(CURVE, 0.5).total_delay == 60
    assert incumbent_at(CURVE, 10).total_delay == 30


def test_delay_at_budget_is_nan_before_first_solution():
    assert math.isnan(delay_at_budget(CURVE, 0.0))
    assert delay_at_budget(CURVE, 1.0) == 60


def test_delay_reduction():
    assert delay_reduction(100, 25) == 0.75
    assert math.isnan(delay_reduction(0, 0))
