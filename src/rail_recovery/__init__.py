"""Budget-conditioned search control for railway disruption recovery.

The package is organised into subpackages that mirror the research pipeline:

- :mod:`rail_recovery.env`: Flatland 3 environment wrappers and disruption injection.
- :mod:`rail_recovery.solver`: Python bridge to the C++ MAPF-LNS replanner.
- :mod:`rail_recovery.controller`: budget-conditioned learned search controller.
- :mod:`rail_recovery.baselines`: fixed and adaptive baseline policies.
- :mod:`rail_recovery.evaluation`: metrics, experiment runners and reporting.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("railway-disruption-recovery")
except PackageNotFoundError:  # pragma: no cover - running from a source tree without install
    __version__ = "0.0.0"

__all__ = ["__version__"]
