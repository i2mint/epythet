# About this build

This documentation was built on **2026-12-23 16:45 UTC** from commit ecf9bb1 on branch master, for **epythet 0.2.29** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.2.29) is behind the latest release on PyPI (0.2.30): `pip install epythet` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | ecf9bb1087fb7b52865eb0602bcc3ee6d8c7b033 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/epythet        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/epythet                                                                |
| Run          | 51384930702                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | ecf9bb1087fb7b52865eb0602bcc3ee6d8c7b033 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.29  |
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

Latest release: 0.2.30, newer than the documented version (0.2.29).

## Reproduce

```bash
git clone https://github.com/i2mint/epythet && cd epythet
git checkout ecf9bb1087fb7b52865eb0602bcc3ee6d8c7b033
pip install "epythet==0.2.29"
epythet quickstart . --ignore tests/ scrap/ examples/ ledger/
```

The same data, for machines: build_info.json (schema version 1).
