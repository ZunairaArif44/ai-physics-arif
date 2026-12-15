# Week 10: observability and reproducibility of the project pipeline

Zunaira Arif, University of Manitoba. *Generative AI in Physics Research*, Homework 10.

My course project tests leading-order gluon-GPD models on HERA exclusive J/ψ electroproduction data with a tool-grounded Claude agent. This week the Week 9 pipeline gains four things:

1. **Structured JSON logging of every tool call.**
2. **Fixed and documented seeds and model settings.**
3. **A bug log.**
4. **A committed key result** that can be reproduced with one command.

## Reproduce the key result (one command)

From a fresh clone, with Python 3.13 or 3.14 (tested with 3.14.7). The `make` commands work only inside this `week10/` folder, where the `Makefile` is:

```bash
git clone https://github.com/ZunairaArif44/ai-physics-arif.git
cd ai-physics-arif/week10
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
make reproduce                   # key result, |t|-slope fits and the paper figure (results/)
```

Expected output: Claude alone passes 4 of 20 items and the AI pipeline 20 of 20 (`results/RESULT_arif.md`). The slope fits (`results/slopes_arif.csv`) give an H1 mean b = 3.94 ± 0.26 GeV⁻², and the paper figure is `results/results_fig1_arif.pdf`. `make reproduce` also works from the top folder of the repository.

This needs **no API key and no network**: the data come from the committed SQLite cache, and the agent's answers from the committed `ai_pipeline_responses_arif.json`. It writes:

| File | What it is |
|---|---|
| `results/baseline_comparison_arif.png` | **the key result** (figure) |
| `results/baseline_comparison_arif.csv` | the same result as a per-item table |
| `results/RESULT_arif.md` | the scores, the settings and the name of the log file |
| `results/result_manifest_arif.json` | the command, seeds, versions, and SHA-256 of every output |
| `logs/run_<UTC time>_<mode>.jsonl` | the JSON log of the run |

To check that two runs give identical output:

```bash
make check                       # or: python check_reproducible_arif.py
```

To ask Claude again (needs `ANTHROPIC_API_KEY` in a git-ignored `.env` file; copy `.env.example` to `.env` and paste your key from console.anthropic.com → API keys):

```bash
make agent                       # or: python run_result_arif.py --agent live
```

## The key result

![AI pipeline vs Claude alone](results/baseline_comparison_arif.png)

**What is measured.** The 20 data and kinematics items of my Week 8 gold set are answered in two ways:
* **Claude alone** (Week 8 baseline): no tools.
* **The AI pipeline:** Claude with two tools backed by my data pipeline. `get_dsigma_dt` reads the normalized H1 and ZEUS tables, and `compute_kinematics` computes $x_B$, $\xi$, $t_0$ and $\sigma_L/\sigma_T$.

An answer passes if it lies within 1 % of the gold value.

**The scores** are in [`results/RESULT_arif.md`](results/RESULT_arif.md), which the run writes. That file also names the JSON log of the run that produced the committed figure. Claude alone passed 4 of 20 items. It could not see the HEPData tables, so all 12 data items went unanswered. The Week 8 baseline was run with `max_tokens=400`, while the AI pipeline uses 1024: four multi-step kinematics answers (G19, G21, G23, G24) were cut off by that limit before giving a final value. Even if all four had passed, Claude alone would score 8 of 20, still far below 20 of 20.

## Structured JSON logging

`observability_arif.py` configures Python's `logging` with `python-json-logger`'s `JsonFormatter`. A decorator, `@logged_tool`, writes **one JSON line per tool call**. Each line has these fields:

| Field | Content |
|---|---|
| `timestamp` | UTC time |
| `run_id` | which run |
| `tool` | tool name |
| `call_id`, `parent_call_id` | which call ran inside which |
| `input` | the arguments, sanitized: API keys and tokens are replaced by `[REDACTED]` |
| `output_summary` | a structured dict, or the first 200 characters of the output |
| `elapsed_ms` | wall-clock time of the call |
| `status` | `success` or `failure` (with `error` on failure) |

These tools are logged:

| Tool | What it is |
|---|---|
| `run_pipeline` | the whole data ingestion |
| `ingest_hepdata:<H1/ZEUS>`, `ingest_inspire:<H1/ZEUS>` | one data source |
| `fetch` | cache look-up, or API call |
| `http_get` | each HTTP attempt, including failed attempts before a retry |
| `agent_item:<id>` | one gold item answered by the agent |
| `llm_call` | each Claude API call: settings, a request summary, stop reason, token usage, tool requests, reply text |
| `agent_tool:get_dsigma_dt`, `agent_tool:compute_kinematics` | each tool the model used |
| `replay_item:<id>` | replay mode: re-execution of the recorded tool calls |
| `make_figure`, `write_table` | the result files and their SHA-256 |

Other events are logged as JSON lines too: `run_start` (command, seeds, versions, model settings), `retry` (tenacity), `missing_field` (with its source URL and sentinel), `replay_check` and `run_end`.

**Reading a log without running the code.** Each line is one JSON object, so a log can be filtered with `jq` or pandas. For example:

```bash
jq -c 'select(.event=="tool_call") | {call_id, parent_call_id, tool, status, elapsed_ms}' logs/run_*.jsonl
```

## Reproducibility and bugs

* [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) lists every source of randomness and how it is controlled.
  * Seeds: `random` and `numpy` are both seeded with 42, and `PYTHONHASHSEED` is set to 0.
  * `claude-sonnet-5-5` refuses `temperature` (HTTP 400). The lowest deterministic setting is used instead, and the answers are recorded and replayed.
* [`BUG_LOG.md`](BUG_LOG.md) documents three bugs found and fixed this week:
  * a silent failure in the parsing of W-binned tables;
  * the agent's unpinned model settings (non-reproducibility);
  * an over-eager log redaction (silent failure).

## Files

| File | What it is |
|---|---|
| `data_pipeline_arif.py` | data ingestion (Week 9), version 1.1.0: instrumented, with the bug 1 fix |
| `observability_arif.py` | JSON logging: `@logged_tool`, `sanitize`, `setup_json_logging` |
| `agent_arif.py` | the Claude agent (moved from the Week 9 notebook): live and replay modes |
| `run_result_arif.py` | **main script**: reproduces the key result |
| `check_reproducible_arif.py` | runs the result twice and compares the hashes |
| `Makefile` | `make result`, `make check`, `make agent`, `make pipeline` |
| `cache_arif.sqlite` | raw API responses and normalized tables (from the Week 9 run) |
| `ai_pipeline_responses_arif.json` | the agent's recorded answers, used by replay |
| `week08_reference_arif.json` | the 20 gold items, with the Claude-alone baseline answers |
| `provenance_arif.json`, `*_arif.parquet` | the provenance record and normalized tables, written by every run |
| `results/`, `logs/` | the committed result and the JSON logs |
| `REPRODUCIBILITY.md`, `BUG_LOG.md` | this week's documentation |

## Known limitations

* The score comes from one run per item. Repeated live runs, to measure the spread of the agent's answers, are planned.
* Across computers with different matplotlib versions, the PNG can differ pixel by pixel. The CSV table is the reference output.
