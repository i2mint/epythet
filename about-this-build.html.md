# About this build

This documentation was built on **2026-12-23 15:19 UTC** from commit 1388b01 on branch master, for **epythet 0.2.28** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.2.28) is ahead of the latest release on PyPI (0.2.27): these docs describe unreleased code.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 1388b01665c2c74e1951e6b5a21d50ad9ee8c2bd |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 51366198922                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 0e1715e6b791cad5d725082eb4f28a6a9b70328f (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.28  |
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

Latest release: 0.2.27, older than the documented version (0.2.28).

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout 1388b01665c2c74e1951e6b5a21d50ad9ee8c2bd
pip install "epythet==0.2.28"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
