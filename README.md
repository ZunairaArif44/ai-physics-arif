# ai-physics-arif

Zunaira Arif, University of Manitoba. Coursework for *Generative AI in Physics Research* (instructor: Dr Wouter).

**Course project:** *Can an AI agent be trusted with gluon GPDs? A tool-grounded test on HERA J/ψ data before η_c predictions for the EIC.*

A Claude agent fits the H1 and ZEUS exclusive J/ψ electroproduction data only through my own tools, so every physics number comes from tested code and published data. The leading-order gluon-GPD model it validates is then used for weak neutral-current η_c predictions.

| Folder | Content |
|---|---|
| `week02`, `week04`, `week05`, `work03_arif` | earlier assignments |
| `week07` | MCP server `jpsi-gpd-server`: HEPData access, GPD predictions, χ² comparison (tests, design document) |
| `week08` | evaluation protocol, architecture diagram, annotated bibliography, Claude-alone baseline on a 36-item gold set |
| `week09` | **data pipeline** (HEPData and INSPIRE, SQLite cache, retries, provenance), lab notebook with first results |
| `week10` | **observability and reproducibility**: JSON logging of every tool call, seeds and model settings (`REPRODUCIBILITY.md`), bug log (`BUG_LOG.md`), and the committed key result |

## Key result (reproduce with one command)

The AI pipeline (Claude + my data-pipeline tools) against Claude alone on 20 items of my gold set:

```bash
cd week10
pip install -r requirements.txt
make result                 # or: python run_result_arif.py
```

The figure, the table and the JSON log of the run are in `week10/results/` and `week10/logs/`. No API key or network is needed. See `week10/README.md`.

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
