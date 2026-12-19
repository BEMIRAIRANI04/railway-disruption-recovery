# Requirements

| File | Purpose |
|---|---|
| `requirements.in` | Top-level dependencies, edited by hand |
| `overrides.txt` | Overrides applied while generating the lock file |
| `../requirements.txt` | Generated lock file with every package pinned, for all supported platforms and Python versions |

## Why there are overrides

`flatland-rl` 3.0.15 was released in 2021 and declares two requirements that do not work on Python 3.10 and newer:

- `pytest<5`: pytest 4.x fails on Python 3.10+, and the simulator does not use pytest at runtime. The override allows a current pytest.
- `dataclasses`: a backport only needed on Python 3.6, with no release that installs on 3.10+. The override drops it, since `dataclasses` is part of the standard library.

Because the lock file already pins every other dependency, it is installed with `pip install --no-deps -r requirements.txt`, which skips pip's check of these outdated declarations. `pip check` will still list these two lines; that is expected.

## Regenerating the lock file

The lock file is generated with [uv](https://docs.astral.sh/uv/), which supports overrides and cross-platform resolution:

```bash
pip install uv
uv pip compile requirements/requirements.in \
  --override requirements/overrides.txt \
  --universal --python-version 3.10 --no-header \
  -o requirements.txt
```

Then add the header comment and the final `-e .` line back to `requirements.txt`, and commit both files together.
