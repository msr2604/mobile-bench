# Data licence

This repository holds code and data under different terms.

| What | Licence |
| --- | --- |
| Code: `review_bench/`, `tests/` and the repository's workflows | [Apache-2.0](LICENSE) |
| Our data: seeded (synthetic) tasks, answer keys and labels (`expected`, `labels`), task metadata, taxonomy, lessons, documentation, leaderboard and community files | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Excerpts of open-source apps inside mined tasks (`input.diff`, `input.full_diff`, `input.title`, `input.description`) | **The original project's licence and copyright**, listed per project in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and per task in `source.license`; the licence texts are in [LICENSES/](LICENSES/README.md) |

## Using the data

- Attribute this benchmark when you use our data (CC BY 4.0), and keep the source projects' notices with any excerpts you redistribute.
- Some excerpts come from copyleft projects (AGPL-3.0 and MPL-2.0). Their terms apply to those excerpts. If you need permissively licensed tasks only, filter on `source.license` or run with `--exclude-licenses AGPL-3.0,MPL-2.0`.
- Excerpts are pull request diffs used for evaluation and research: a trimmed diff for every task and, for some, the whole commit (up to 2,500 lines). Each task records the original commits.
- This project is not affiliated with or endorsed by the source projects or their owners.

## Removal requests

If you maintain a source project and want a task removed or its attribution changed, open an issue; we will act on it promptly.

This file explains the intended terms; it is not legal advice.
