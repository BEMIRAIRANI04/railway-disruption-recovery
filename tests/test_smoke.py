"""Smoke tests: the package and its subpackages import, and the simulator runs if installed."""

import importlib

import pytest

SUBPACKAGES = [
    "rail_recovery.env",
    "rail_recovery.solver",
    "rail_recovery.controller",
    "rail_recovery.baselines",
    "rail_recovery.evaluation",
]


def test_package_has_version():
    import rail_recovery

    assert isinstance(rail_recovery.__version__, str)
    assert rail_recovery.__version__


@pytest.mark.parametrize("name", SUBPACKAGES)
def test_subpackage_imports(name):
    assert importlib.import_module(name) is not None


@pytest.mark.sim
def test_flatland_environment_resets():
    pytest.importorskip("flatland")
    from flatland.envs.line_generators import sparse_line_generator
    from flatland.envs.malfunction_generators import MalfunctionParameters, ParamMalfunctionGen
    from flatland.envs.rail_env import RailEnv
    from flatland.envs.rail_generators import sparse_rail_generator

    env = RailEnv(
        width=30,
        height=30,
        number_of_agents=3,
        rail_generator=sparse_rail_generator(max_num_cities=2, seed=1),
        line_generator=sparse_line_generator(),
        malfunction_generator=ParamMalfunctionGen(
            MalfunctionParameters(malfunction_rate=0.01, min_duration=5, max_duration=20)
        ),
    )
    env.reset(random_seed=1)

    assert len(env.agents) == 3
