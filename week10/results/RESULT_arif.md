# Key result: Claude with my data pipeline vs. Claude alone

Written automatically by `run_result_arif.py`; do not edit by hand.

| Condition | Passed (of 20) | Unanswered |
|---|---|---|
| Claude alone (Week 8 baseline, no tools) | 4 | 16 |
| AI pipeline: Claude + data-pipeline tools | 20 | 0 |
| Data pipeline alone, no AI (consistency check) | 20 | 0 |

An answer passes if it is within 1 % of the gold value.

* Figure: `baseline_comparison_arif.png` (sha256 `c3fcca21c0a3bfb3...`)
* Table: `baseline_comparison_arif.csv` (sha256 `7df88d3d596020b8...`)
* Agent answers: claude-sonnet-5-5, run of 2026-11-24 21:57 UTC; settings: {"max_tokens": 1024, "thinking": {"type": "between_tools"}, "output_config": {"effort": "medium"}, "temperature": "not settable: claude-sonnet-5-5 returns HTTP 400 for temperature/top_p/top_k"}
* Produced by: `python run_result_arif.py --agent live` (live mode)
* JSON log of that run: `logs/run_20261124T215606Z_live.jsonl`
* Reproduce: `make result` or `python run_result_arif.py` (from the week10 folder)
