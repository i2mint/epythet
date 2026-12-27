# About this build

This documentation was built on **2026-12-27 17:16 UTC** from commit 43188f0 on branch master, for **epythet 0.2.32** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 43188f0655508709830dcf8625cc7bd3acb2bdb9 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 52143264031                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 43188f0655508709830dcf8625cc7bd3acb2bdb9 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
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

Latest release: 0.2.32, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout 43188f0655508709830dcf8625cc7bd3acb2bdb9
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
