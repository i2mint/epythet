# About this build

This documentation was built on **2026-12-23 16:55 UTC** from commit e3890af on branch master, for **epythet 0.2.31** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | e3890af0ba59f1d5522458a736641107430202bc |
| Branch              | master                                   |
| Tags at this commit | 0.2.31                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 51387073819                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | df274a101800b23d5164d543465e7ab2b05a4787 (in the history of the built commit) |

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

Latest release: 0.2.31, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout e3890af0ba59f1d5522458a736641107430202bc
pip install "epythet==0.2.31"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
