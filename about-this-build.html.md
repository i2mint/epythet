# About this build

This documentation was built on **2026-12-23 15:13 UTC** from commit 8ac3476 on branch master, for **epythet 0.2.26** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.2.26) is behind the latest release on PyPI (0.2.27): `pip install epythet` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 8ac34765940af124c90756dd27bd2d33c1c28528 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 51364800170                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 8ac34765940af124c90756dd27bd2d33c1c28528 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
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

Latest release: 0.2.27, newer than the documented version (0.2.26).

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout 8ac34765940af124c90756dd27bd2d33c1c28528
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
