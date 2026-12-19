# Scripts

Command-line entry points for training, evaluation and plotting. Scripts stay thin: they parse arguments, load a config from `configs/` and call into the `rail_recovery` package.

No scripts have been added yet. Planned:

| Script | Purpose |
|---|---|
| `train_controller.py` | Train the budget-conditioned controller |
| `evaluate.py` | Run the controller and baselines across budgets and scenarios |
| `plot_results.py` | Produce figures from experiment outputs |
