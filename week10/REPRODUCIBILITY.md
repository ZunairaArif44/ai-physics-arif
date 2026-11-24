# Reproducibility

Zunaira Arif, University of Manitoba. *Generative AI in Physics Research*, Homework 10.

This file lists every source of randomness or non-determinism in my pipeline and how each one is controlled. The pipeline consists of:

| File | Role |
|---|---|
| `data_pipeline_arif.py` | data ingestion |
| `agent_arif.py` | the Claude agent |
| `run_result_arif.py` | the key result, the main script |
| `observability_arif.py` | structured JSON logging |

## Seeds

| Seed | Value | Where it is set |
|---|---|---|
| Python `random` | 42 | `run_result_arif.py` line 24 (the first statements of the main script), and `data_pipeline_arif.py` line 697 (`main()`) |
| `numpy.random` | 42 | `run_result_arif.py` line 25, and `data_pipeline_arif.py` line 698 |
| `PYTHONHASHSEED` | 0 | `Makefile` (`export PYTHONHASHSEED = 0`) and `check_reproducible_arif.py` |

Every run writes the seeds into the `run_start` entry of its JSON log and into `results/result_manifest_arif.json`.

## Every source of non-determinism

| # | Source | Can it change the result? | How it is controlled |
|---|---|---|---|
| 1 | **Claude's answers.** The language model samples its text. | **Yes**: this is the only source that can change the score. | `claude-sonnet-5-5` does not accept `temperature`, `top_p` or `top_k`; it returns HTTP 400 ([migration guide](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide)). So temperature 0 cannot be set, and I use the lowest deterministic setting available instead. **(a)** Everything that can be fixed is fixed explicitly in `agent_arif.py` (`LLM_SETTINGS`, lines 41–46): model `claude-sonnet-5-5`; thinking `between_tools`, the model's lowest thinking setting, so it does not think before answering; effort `medium`; `max_tokens` 1024; a fixed system prompt; at most 6 model calls per item. **(b)** Even so, two live runs are not guaranteed to give the same text. The result is therefore made reproducible by **record and replay**: a live run saves the answers, the settings, the system prompt and a SHA-256 hash of every tool output in `ai_pipeline_responses_arif.json`. The default mode replays that file: no API call, identical output, and every recorded tool call is executed again and its hash compared. |
| 2 | **External data.** HEPData or INSPIRE could change a record. | Only on a fresh download. | The data are cache-first: the SQLite cache `cache_arif.sqlite` is committed, so a fresh clone makes no API call. The provenance file records the HEPData record version (`v1`), the table DOIs, INSPIRE's `updated` time and the SHA-256 of every raw response. A fresh download from the stand-in test server gave the same three table hashes. |
| 3 | **Retry waits.** tenacity adds 0–1 s of random jitter to each retry wait. | No: it changes only timing. | Python `random` is seeded with 42; every retry is logged as a JSON `retry` event. |
| 4 | **numpy random numbers.** | No: no numpy call in the pipeline draws random numbers. | Seeded with 42 anyway, so that any future use (for example bootstrap errors) is reproducible. |
| 5 | **Python hash randomization.** The order of sets and of dictionary keys built from them can vary between runs. | No: the code sorts wherever order matters. | `PYTHONHASHSEED=0` is set in the Makefile and in the check script. |
| 6 | **Timestamps.** Log times, run ids, the access times in the provenance file. | No: they are metadata, not outputs. | They are excluded from the compared outputs. The table hashes use only the data columns. |
| 7 | **Figure rendering.** | Not on the same computer. | matplotlib's file-only `Agg` backend, fixed size and resolution, and no version text in the PNG metadata. Different matplotlib versions or fonts can change pixels, so across computers the CSV table is the reference output. |
| 8 | **Floating-point text.** | No. | The CSV is written with `%.10g`, and table hashes use `%.12g`, so tiny last-digit differences cannot change a hash. |
| 9 | **Package versions.** | Possibly, between computers. | `requirements.txt` gives minimum versions. The exact versions of every run are written into the manifest, the provenance file and the `run_start` log entry. |
| 10 | **The Week 9 slope fits** (`scipy.optimize.curve_fit`). | No. | The fits are deterministic for fixed starting values (`p0`). They are not part of this week's key result. |

## How to check it

From the `week10` folder:

```bash
python check_reproducible_arif.py        # or: make check
```

The script runs the key result twice, into `reproducibility_check/run1` and `run2`. It compares the SHA-256 of:
* the figure;
* the table;
* the three normalized data tables.

It also compares them with the result committed in `results/`. It prints `IDENTICAL` or `DIFFERENT`, and saves the report in `results/reproducibility_check_arif.json`. The JSON logs of both runs are in `logs/check/`.

## What is not reproducible, stated plainly

A **new live run** of the agent (`--agent live`) can give answers that differ slightly from the saved ones, because the model's sampling cannot be fixed. Such a run is logged in full: every model call (`llm_call`) and every tool call. Its answers are saved next to the earlier ones (`ai_pipeline_responses_arif_previous.json`), so a difference can be seen and reported rather than lost.

## Reference

* J. Pineau et al., *Improving Reproducibility in Machine Learning Research (A Report from the NeurIPS 2019 Reproducibility Program)*, [arXiv:2003.12206](https://arxiv.org/abs/2003.12206). The assignment lists this paper as arXiv:2011.09961, but that number belongs to an unrelated astrophysics paper.
