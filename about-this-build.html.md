# About this build

This documentation was built on **2026-12-28 03:10 UTC** from commit b4fa19b on branch master, for **epythet 0.2.34** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | b4fa19b5ea7fbd2b174d21ed999a05e3e4d7ebf6 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 52214431809                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | b4fa19b5ea7fbd2b174d21ed999a05e3e4d7ebf6 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.34  |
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

Latest release: 0.2.34, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout b4fa19b5ea7fbd2b174d21ed999a05e3e4d7ebf6
pip install "epythet==0.2.34"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
