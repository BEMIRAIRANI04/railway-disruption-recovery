"""Run the fixed-policy baseline sweep and write the results table and figure.

Example:
    python scripts/run_baseline_sweep.py --config configs/sweeps/baseline.yaml --workers 4
"""

import sys

from rail_recovery.evaluation.sweep import main

if __name__ == "__main__":
    sys.exit(main())
