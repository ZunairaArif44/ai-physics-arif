# Week 9: data pipeline for the J/ψ gluon-GPD project

Zunaira Arif, University of Manitoba. *Generative AI in Physics Research*, Homework 9.

This folder holds the **data ingestion layer** of my course project, which tests leading-order gluon-GPD models on HERA exclusive J/ψ electroproduction data with a tool-grounded Claude agent. The module fetches, normalizes, caches and documents the data that the agent and my physics code use.

| File | What it is |
|---|---|
| `data_pipeline_arif.py` | the ingestion module (documented functions, command-line interface) |
| `provenance_arif.json` | provenance record, written by every run |
| `lab_notebook_arif.ipynb` | lab notebook: raw and normalized data, first analysis, comparison with the Week 8 baseline |
| `lab_notebook_arif_colab.ipynb` | the same notebook, self-contained for Google Colab |
| `week08_reference_arif.json` | the 20 data and kinematics items of my Week 8 gold set, with the Claude-alone baseline answers |
| `ai_pipeline_responses_arif.json` | the AI pipeline's answers (written by the notebook's first live run) |
| `requirements.txt` | Python packages |

## Data sources

| Source | What | Endpoint |
|---|---|---|
| HEPData REST API | H1, Eur. Phys. J. C 46 (2006) 585, [arXiv:hep-ex/0510016](https://arxiv.org/abs/hep-ex/0510016): dσ/dt Tables 8, 9, 10, 12 and published t-slopes, Table 13 ([doi:10.17182/hepdata.46134.v1](https://doi.org/10.17182/hepdata.46134.v1)). ZEUS, Nucl. Phys. B 695 (2004) 3, [arXiv:hep-ex/0404008](https://arxiv.org/abs/hep-ex/0404008): dσ/dt Tables 11, 13–16 ([doi:10.17182/hepdata.46277.v1](https://doi.org/10.17182/hepdata.46277.v1)) | `https://www.hepdata.net/record/ins<id>?format=yaml` |
| INSPIRE-HEP REST API | title, arXiv id, DOI and journal reference of the two papers | `https://inspirehep.net/api/literature?q=recid:<id>&fields=...` |

## Internal schema

The module writes three tables, both into the SQLite cache and as parquet files.

**`dsigma_dt`** has one row per data point:
* `record` (`inspire:<id>`), `experiment`, `table`, `table_doi`, `selection`;
* `Q2_GeV2` with its range, and `W_GeV` with its range;
* `abs_t_GeV2` (the published bin centre, or NaN), the bin limits, and `abs_t_used_GeV2` (the centre, else the midpoint);
* `dsigma_dt_nb_GeV2`, `stat_nb_GeV2`, `sys_plus_nb_GeV2`, `sys_minus_nb_GeV2`, `total_error_nb_GeV2`;
* `x_B`, `xi`.

**`published_slopes`** holds the published t-slopes, with `b_GeV_minus2` and its errors.

**`publications`** holds `record`, `collaboration`, `title`, `arxiv_id` (no prefix), `doi` (lower case), `journal`, `year`.

Units are normalized to nb/GeV², GeV and GeV²; pb, μb and MeV are converted. An unknown unit stops the run instead of passing silently.

## Failure handling

1. **Timeouts and rate limits.**
   * Every HTTP request has a timeout: 10 s to connect, 60 s to read.
   * `tenacity` retries timeouts, connection errors, HTTP 429 and 5xx: 3 retries (4 attempts), with exponential backoff from 1 s to 16 s plus 0–1 s of random jitter. Each retry is logged.
   * HTTP 400/401/403/404 and malformed content are **not** retried, because waiting cannot fix them.
2. **Missing or null fields.** These are logged as `MISSING <field> in <table> (<source URL>)` and replaced by a documented sentinel:
   * NaN for numbers;
   * `UNKNOWN` for text.

   They are never replaced by 0, which is a possible physical value. Every case is listed under `missing_fields` in the provenance file. Real cases in these records:
   * H1 gives W only as the range 40–160 GeV, with no mean, so `W_GeV`, `x_B` and `xi` are NaN for H1 Tables 8–10;
   * several |t| bins have no published centre (`abs_t_GeV2` = NaN; `abs_t_used_GeV2` = bin midpoint).

## How to run (Mac, Terminal)

Starting from nothing, with Python 3.13 or 3.14. Paste one line at a time:

```bash
cd ~/Downloads
git clone https://github.com/ZunairaArif44/ai-physics-arif.git
cd ai-physics-arif/week09
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python data_pipeline_arif.py
```

You will see about 17 `MISSING` warnings and the line "missing fields logged: 17". This is normal: they are the published bins without a |t| centre or a mean W (see "Missing or null fields" above), not an error.

The first run downloads the 4 sources (cache MISS). Later runs use `cache_arif.sqlite` (cache HIT) and make no API call. The other modes:

```bash
python data_pipeline_arif.py --refresh     # download everything again
python data_pipeline_arif.py --offline     # never touch the network (cache only)
```

Then run the lab notebook:

```bash
python -m jupyter nbconvert --to notebook --execute --inplace lab_notebook_arif.ipynb
```

Section 6b of the notebook asks Claude (`claude-sonnet-5-5`) to answer the 20 gold items using the pipeline as its tools. It needs `ANTHROPIC_API_KEY` in a `.env` file in this folder or in `../week07`. That file is never committed. The answers are saved to `ai_pipeline_responses_arif.json`, and later runs replay them without the key.

## How to run in Google Colab

1. Open <https://colab.research.google.com>, choose **File → Upload notebook**, and select `lab_notebook_arif_colab.ipynb`.
2. Optional, for the AI comparison: click the key icon (**Secrets**) in the left sidebar, add `ANTHROPIC_API_KEY`, and switch on notebook access.
3. Choose **Runtime → Run all**.

The notebook installs the packages and writes the module and the reference file itself, so no other upload is needed.

## Reproducibility

* Each normalized table has a SHA-256 hash recorded in `provenance_arif.json`, under `outputs.tables`.
* A rerun, or a fresh clone that downloads again, must reproduce the same hashes. The lab notebook checks this (section 4).
* Volatile fields, such as citation counts, are not requested, so they cannot change the output.
* The provenance file also records the source versions:
  * HEPData DOI with record version `v1`, and the HEPData update date;
  * INSPIRE's `updated` timestamp;
  * the SHA-256 of each raw response;
  * the module's SHA-256 and git commit (if run from a git checkout);
  * package versions.

## First results (lab notebook)

* **t-slopes [preliminary].** Fitting dσ/dt = A e^{−b|t|}, averaged over each |t| bin, gives b ≈ 3.5–4.6 GeV⁻² for H1 Tables 8–10 and ZEUS Table 11. This agrees with H1's published b₀ = 3.86 ± 0.34 GeV⁻². It confirms that my GPD model's Goloskokov–Kroll slope parameter (predicted b ≈ 7 GeV⁻²) must be refitted.
* **AI pipeline versus the Week 8 baseline** on 20 gold items:
  * Claude alone passed 4/20 (20 %);
  * the data pipeline alone reproduces all 20/20;
  * the AI pipeline (Claude plus the pipeline tools, live run of 16 Nov 2026) passed **20/20 (100 %)**, with 0 unanswered, above the ≥ 95 % success threshold of my Week 8 protocol. The table hashes of that run matched an independent test run exactly.

## Known limitations

* The fits use total errors only and ignore correlations.
* ZEUS Table 11 selection 0 overlaps the three narrower Q² selections.
* The H1 mean W is not published in these tables.
* Single runs per item; Week 10 adds five repeats and equal output budgets.
