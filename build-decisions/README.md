# Build decisions

This folder records the decisions that shaped the GLP-1 FAERS multi-agent pipeline. It tells why we built it this way, what we rejected, and the evidence behind each choice. Every file path, function name, threshold and number in these docs comes from the code in `src/glp1/`, from `notes/api-probe.md`, or from the final run in `runs/final/`.

## Documents

| file | what it covers | level |
|---|---|---|
| [01-high-level-architecture.md](01-high-level-architecture.md) | System design decisions and trade-offs, end-to-end flow, data-handoff diagram, plain pipeline vs workflow engine comparison, high-level action map | high level |
| [02-agents-and-functions.md](02-agents-and-functions.md) | Each agent and module: key functions, local decisions, internal flow diagram, function-level action map | agent and function level |
| [03-scope-and-future-features.md](03-scope-and-future-features.md) | V1 scope (in and out), and the roadmap for production: cyclic loops, distributed runs, full-population data, pharmacovigilance statistics, monitoring, governance | scope and roadmap |

## Quick guide for reviewers and interviewers

1. Read the summary table below (2 minutes).
2. Read section 1 of `01-high-level-architecture.md` for the "why" and the end-to-end diagram.
3. To check one agent, go to its section in `02-agents-and-functions.md`. Each section has a diagram and an action map that point to exact function names.
4. To ask "what next?", read `03-scope-and-future-features.md`.
5. To check a number, open `runs/final/findings.json` (each finding has its numerator and denominator query) or `runs/final/audit.jsonl` (each API call and LLM call).

## Core engineering decisions

| # | Decision | Chosen option | Rejected alternative(s) | Why / evidence |
|---|---|---|---|---|
| 1 | Orchestration | Plain Python supervisor, fixed order (`run.py` `main()` with a `step()` helper) | LangGraph, CrewAI, Temporal, Prefect, Airflow | The flow is 4 fixed steps with no loops. Plain code is easy to read, test and replay. An engine adds setup and hides control flow. |
| 2 | Data volume | Count queries for full-population tables + 1 record page (up to 999) per drug per year | Full raw pull (about 206 calls, about 6.3 GB) | Probe: full pull uses about 1/5 of the 1,000/day unkeyed budget per rerun. Final live run used 83 live calls. Timebox was 1-1.5 h. |
| 3 | Drug match | generic name OR active substance OR brand (`config.drug_query`) | `patient.drug.openfda.generic_name` only (the brief's field) | Probe: generic_name finds **0** tirzepatide reports (404) and only 54,721 of 72,041 semaglutide reports. Wegovy, Mounjaro, Zepbound entries have `"openfda": {}`. |
| 4 | Age | `patientonsetage` with unit 801 (years), bands `<18`, `18-44`, `45-64`, `65+` | `patientagegroup` | Probe: age group missing in 77% / 38% / 77% (sema / tirz / lira); onset age missing in 44% / 30% / 38%. |
| 5 | Who makes numbers | Deterministic code only | LLM computes or picks numbers | Numbers must be reproducible and checkable. `llm.rewrite_summary` rejects any LLM text with a new number. |
| 6 | LLM role | Optional OpenAI-compatible client: `meta-llama/Llama-3.3-70B-Instruct` (wording), `openai/gpt-oss-safeguard-20b` (advisory check), template fallback | LLM required; LLM as final judge | Run must work with no key. `guardrail.py` rules are final; the LLM opinion is only logged. |
| 7 | Validation | Separate `search ... &limit=1` totals (numerator / denominator), 2% relative tolerance (`TOLERANCE = 0.02`) | Re-read the same count tables | A different query shape is an independent check. All 3 final findings were CONFIRMED (max relative diff 0.0005). |
| 8 | Reproducibility | Cache by sha256 of the request URL (`data/raw/<sha256>.json.gz` + `manifest.jsonl`), `--offline` replay | No cache; database | Same URL gives same file. Offline replay makes 0 network calls. Small `data/cache_counts/` (68 responses, about 1 MB) is in git. |
| 9 | Handoffs | Typed pydantic models (`GatherOutput` -> `ProcessOutput` -> `AnalyzeOutput` -> `ValidateOutput`), big data by file path | Free-text messages between agents; shared global state | Schema errors fail at the boundary. No prompt drift. |
| 10 | Dedupe | Keep the highest `safetyreportversion` per `safetyreportid` | Drop on `duplicate=1` | Probe and openFDA field docs: `duplicate=1` means earlier versions exist, not a copy. |
| 11 | Audit | One append-only `audit.jsonl` per run (`audit.Audit.log`) | Print logs only | Every agent start/end, API call (URL, sha256, live/cache) and LLM call (model, latency, tokens) can be traced. |
| 12 | Dashboard | One self-contained HTML file with Plotly inlined (`dashboard.render_dashboard`) | Web server app (Streamlit, Dash) | Opens offline from a file. Nothing to install for the reader. |
