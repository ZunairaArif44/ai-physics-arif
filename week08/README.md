# Homework 8: evaluation protocol, architecture, bibliography, baseline

Zunaira Arif, University of Manitoba. *Generative AI in Physics Research*.

| Deliverable | File |
|---|---|
| Evaluation protocol (one page) | `evaluation_protocol_arif.md` |
| Architecture diagram | `architecture_arif.pdf` (also `.png`; TikZ source in `diagram/`) |
| Annotated bibliography (3 papers) | `bibliography_arif.md` |
| Baseline notebook | `baseline_arif.ipynb` |
| Test dataset (gold set, 36 items) | `gold_set_arif.json` |
| Raw data used by the notebook | `data/` (HEPData YAML archives of H1 ins694372 and ZEUS ins647777) |
| Baseline answers (created by the live run) | `baseline_responses_arif.json` |

## Run the notebook

Use the Week 7 environment, which already contains my physics package `etac-asym`.

```bash
cd week07 && source .venv/bin/activate && cd ../week08
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace baseline_arif.ipynb
```

The notebook has two modes:

- **Live:** if `ANTHROPIC_API_KEY` is set, for example in a `.env` file in this folder, it asks `claude-sonnet-5-5` the 36 questions without tools, about 36 short API calls. It saves the answers to `baseline_responses_arif.json`. The `.env` file is git-ignored and never committed.
- **Replay:** if `baseline_responses_arif.json` exists, it replays those answers, so the notebook runs without an API key.

If `etac-asym` is not installed, the fit values are taken from the gold file instead of being recomputed.
