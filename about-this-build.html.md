# About this build

This documentation was built on **2026-12-23 16:35 UTC** from commit 989ca00 on branch master, for **epythet 0.2.28** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 989ca008b8c71761ac9958c37f93679f6a76ab6c |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 51382755086                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 989ca008b8c71761ac9958c37f93679f6a76ab6c (in the history of the built commit) |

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

Latest release: 0.2.28, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout 989ca008b8c71761ac9958c37f93679f6a76ab6c
pip install "epythet==0.2.28"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
