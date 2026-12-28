# About this build

This documentation was built on **2026-12-28 03:39 UTC** from commit 7ed2b7c on branch master, for **epythet 0.2.35** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 7ed2b7cd9bf6facc20b2a724adfd5c7305728de5 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 52218093015                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 7ed2b7cd9bf6facc20b2a724adfd5c7305728de5 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.35  |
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

Latest release: 0.2.35, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout 7ed2b7cd9bf6facc20b2a724adfd5c7305728de5
pip install "epythet==0.2.35"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
