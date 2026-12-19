# Third-party code

This folder will hold external projects that this repository builds on. Each one keeps its own license, which is separate from the MIT License that covers this project's own code. See [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) for the full list and terms.

## Planned contents

| Path | Project | License | Status |
|---|---|---|---|
| `third_party/MAPF-LNS2` | [MAPF-LNS2](https://github.com/Jiaoyang-Li/MAPF-LNS2), which also covers the original MAPF-LNS method | USC Research License (non-commercial) | Planned |

## How external code is included

- MAPF-LNS will be added as a **git submodule**, not copied in. This keeps its original `license.txt` and USC copyright notice intact and makes the upstream version explicit.
- Submodules are not modified in place. Any changes we need will live in this project's own source tree or in a clearly marked fork.
- Code from repositories without a license, such as mapf-lns-unified, is never added here.

Once the submodule is added, clone the repository with:

```bash
git clone --recurse-submodules https://github.com/bemiraiB/railway-disruption-recovery.git
```

or, in an existing clone:

```bash
git submodule update --init --recursive
```
