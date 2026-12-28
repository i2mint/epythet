# About this build

This documentation was built on **2026-12-28 02:49 UTC** from commit 6c49384 on branch master, for **epythet 0.2.33** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 6c493847acf0843ebae7a26864989dccc130c5e6 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 52211944214                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 6c493847acf0843ebae7a26864989dccc130c5e6 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.33  |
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

Latest release: 0.2.33, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout 6c493847acf0843ebae7a26864989dccc130c5e6
pip install "epythet==0.2.33"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
