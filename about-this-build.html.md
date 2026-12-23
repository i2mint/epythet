# About this build

This documentation was built on **2026-12-23 17:18 UTC** from commit 19a92e0 on branch master, for **epythet 0.2.31** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.2.31) is behind the latest release on PyPI (0.2.32): `pip install epythet` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 19a92e0365bda2f0442574145ba8bf9750a6e42d |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 51391751292                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 19a92e0365bda2f0442574145ba8bf9750a6e42d (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.31  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                    |
|---------------|------------------------------------|
| theme         | auto (Sphinx theme furo)           |
| accent        | #3f6500                            |
| api_generator | autosummary                        |
| ignore        | tests/, scrap/, examples/, ledger/ |
| agent_outputs | true                               |
| aggregates    | md                                 |
| ai_artifacts  | true                               |

## Package on PyPI

Latest release: 0.2.32, newer than the documented version (0.2.31).

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout 19a92e0365bda2f0442574145ba8bf9750a6e42d
pip install "epythet==0.2.31"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
