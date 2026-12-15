# ai-physics-arif

Zunaira Arif, University of Manitoba. Coursework for *Generative AI in Physics Research* (instructor: Dr Wouter).

**Course project:** *Can an AI agent be trusted with gluon GPDs? A tool-grounded test on HERA J/ψ data before η_c predictions for the EIC.*

A Claude agent fits the H1 and ZEUS exclusive J/ψ electroproduction data only through my own tools, so every physics number comes from tested code and published data. The leading-order gluon-GPD model it validates is then used for weak neutral-current η_c predictions.

**Final paper:** [`paper/paper_final_arif.pdf`](paper/paper_final_arif.pdf) (source `paper/paper_final_arif.tex`). **Release:** tag `v1.0-final`.

## Reproduce the paper's results (one command)

From a fresh clone, with Python 3.13 or 3.14 (tested with 3.13.18 and 3.14.7). No API key and no network are needed:

```bash
git clone https://github.com/ZunairaArif44/ai-physics-arif.git
cd ai-physics-arif
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make reproduce
```

`make reproduce` runs the project in `week10/` and writes to `week10/results/`:

| Output | What it is | Expected value (paper) |
|---|---|---|
| `results_fig1_arif.pdf` | Fig. 1 of the paper: pass rates with 95 % intervals; H1 data against the GPD models | AI pipeline 20/20 [83.2–100 %], Claude alone 4/20 [5.7–43.7 %], p = 1.5 × 10⁻⁷ |
| `baseline_comparison_arif.csv`, `.png`, `RESULT_arif.md` | the key result, item by item | 20/20 and 4/20 |
| `slopes_arif.csv` | Table I of the paper: \|t\|-slopes | H1 mean b = 3.94 ± 0.26 GeV⁻² (H1 published 3.77–3.84 ± 0.4–0.6) |

`make check` runs the result twice and compares every output hash with the committed files (expected: `IDENTICAL`). How each claim in the paper is produced: [`claim_trace_arif.md`](claim_trace_arif.md).

| Folder | Content |
|---|---|
| `week02`, `week04`, `week05`, `work03_arif` | earlier assignments |
| `week07` | MCP server `jpsi-gpd-server`: HEPData access, GPD predictions, χ² comparison (tests, design document) |
| `week08` | evaluation protocol, architecture diagram, annotated bibliography, Claude-alone baseline notebook (`baseline_arif.ipynb`) on a 36-item gold set |
| `week09` | **data pipeline** (HEPData and INSPIRE, SQLite cache, retries, provenance), lab notebook with first results |
| `week10` | **the final project code**: pipeline, agent, JSON logging, `provenance_arif.json`, `REPRODUCIBILITY.md`, `BUG_LOG.md`, the key result, slope fits and the paper figure |
| `week11` | ethics statement and peer review of a classmate's repository |
| `week12` | draft results and limitations sections, reviewer responses, reading-group summary, reproducibility self-audit |
| `paper` | the final paper (RevTeX source and compiled PDF) |

Responses to the Week 11 peer review: [`REVIEW_RESPONSES.md`](REVIEW_RESPONSES.md).

## Run the Week 9 data pipeline and lab notebook

See `week09/README.md`. In short, using the Python environment from `week07`:

```bash
cd week09
pip install -r requirements.txt
python data_pipeline_arif.py
python -m jupyter nbconvert --to notebook --execute --inplace lab_notebook_arif.ipynb
```

A self-contained Google Colab version is `week09/lab_notebook_arif_colab.ipynb`.

API keys are read from git-ignored `.env` files and are never committed.
