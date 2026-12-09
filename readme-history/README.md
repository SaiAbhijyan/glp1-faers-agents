# README history

This folder keeps the earlier versions of the repo `README.md`. The latest `README.md` stays at the repo root. Each file here is an exact copy of `README.md` as it was at one commit (`git show <commit>:README.md`).

| version | file | commit | date (ET) | commit message | what changed in this version |
|---|---|---|---|---|---|
| v1 | [v1-436d201-README.md](v1-436d201-README.md) | `436d201` | 2026-12-09 13:53 | Gather, process, analyze, validate agents; supervisor; tests; README draft | First README: question, how to run, optional LLM step, architecture diagram, design decisions, limits, layout. |
| v2 | [v2-4919f1c-README.md](v2-4919f1c-README.md) | `4919f1c` | 2026-12-09 14:00 | Data: untrack large caches, add data/cache_counts + data/README.md, final run outputs and clean tables, offline default cache | Added the **Data** paragraph (link to `data/README.md`, fresh-clone offline run with `data/cache_counts/`), cache sizes, and the **Results** section (headline, 3 findings table, LLM models, dashboard image). |
| v3 | [v3-4c47ddc-README.md](v3-4c47ddc-README.md) | `4c47ddc` | 2026-12-09 14:27 | Docs: add build-decisions (architecture, agents/functions, scope and roadmap) and readme-history; link both from README | Added the **Build decisions and README history** section with links to `build-decisions/` and `readme-history/`, and listed both folders under Layout. |
| latest | [../README.md](../README.md) | this update | 2026-12-09 | Agent evals | Added the **Agent evals** section (links to `evals/report.md` and `evals/agent_actions_audit.jsonl`), the `uv run python -m glp1.evals` command, and `evals/`, `evals.py`, `test_evals.py` under Layout. |

The first commit `8f5157d` (Scaffold project) had no `README.md`, so there is no version for it.
