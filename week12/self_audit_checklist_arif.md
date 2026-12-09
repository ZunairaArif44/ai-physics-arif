# Reproducibility self-audit

Zunaira Arif, University of Manitoba · *Generative AI in Physics Research*, Homework 12, Step 6

## Reproducibility audit summary

- Auditor: Zunaira Arif (self-audit)
- Author / repository: Zunaira Arif / https://github.com/ZunairaArif44/ai-physics-arif (project pipeline and key result in `week10/`)
- Commit audited (SHA): `9b16d5a64c1afe3b93bcae4844faa086ae0ff905` (after the Week 11 review fixes)
- Date: 9 December 2026
- Environment: Linux, Python 3.13.18, fresh clone and fresh venv: yes; API key: not needed (offline replay of recorded answers)
- Reproduction wall-clock time: `pip install -r requirements.txt` 5 s; `make reproduce` 3 s

| # | Item | Rating | One-sentence justification | Evidence (command + output, or file:line) |
|---|---|---|---|---|
| 1 | Clone test | PARTIAL | `make reproduce` runs with no edits from a fresh clone and regenerates the key result, but `requirements.txt` gives only minimum versions, and the paper figure `results_fig1_arif.pdf` is not built by `make`. | `make reproduce` → `AI pipeline (Claude + tools): 20/20 passed … [replay]`, exit 0, `real 0m3.016s`; `week10/requirements.txt` uses `>=` |
| 2 | Figure provenance | PARTIAL | The key-result figure maps to a named script that `make reproduce` runs, but the paper figure comes from `make_results_fig1_arif.py`, which no make target runs and whose inputs are typed into the script. | `week10/run_result_arif.py:129` `fig.savefig(…)`, called at `:207` → `make result` ← `make reproduce` (`Makefile:16`); `make_results_fig1_arif.py` → no target |
| 3 | Data provenance | PARTIAL | `week10/provenance_arif.json` records the HEPData record versions, the SHA-256 of every raw response and of each normalized table, and the regenerated tables match it, but the inputs of the paper figure (H1 Table 8 values and GPD predictions) have no entry. | `provenance_arif.json` → `outputs.tables.dsigma_dt` `414f118f1a00…`; after `make reproduce` the same three table hashes; `make_results_fig1_arif.py` lines 30–45 |
| 4 | Secret hygiene | PASS | There are no keys in the tree or the history, `.env` is ignored, `.env.example` lists every variable the code reads and says where to get the key, and a missing key gives a clear message. | `git grep` with the checklist pattern → no matches; `git log --all --oneline -- .env '*.env' '*/.env'` → no output; `git check-ignore -v week10/.env` → `.gitignore:151:.env`; `week10/.env.example` (commit `9b16d5a`); `week10/agent_arif.py:176` "No ANTHROPIC_API_KEY found…" |
| 5 | Output stability | PARTIAL | The output tables are byte-identical to the committed ones and the README states the expected scores, but a run overwrites eight committed files, and no output checksums are given in the README. | `make check` → `two runs: IDENTICAL`, `compared with the committed result in results/: IDENTICAL`; CSV `7df88d3d5960…` = committed; PNG: bytes differ, 0 differing pixels; `git status --short` → 8 modified files |

### Required fixes (every PARTIAL and FAIL)
1. **Item 1: unpinned packages; paper figure outside `make`.** Add `scipy` and a pinned `requirements-lock.txt` (from `pip freeze`), and make `make reproduce` also build the paper figure.
2. **Item 2: paper figure not wired into the reproduction.** Add `make_results_fig1_arif.py` to the repository with a `figures` target that `reproduce` depends on, and name it in the README. The figure caption already names it.
3. **Item 3: paper-figure inputs have no provenance.** Move the H1 Table 8 values and the model predictions into a data file read by the script, and record its SHA-256 and sources in `provenance_arif.json`: the HEPData table DOI, and the version of the GPD code that produced the predictions.
4. **Item 5: a run overwrites committed files; no checksums in the README.** Write new runs to `out/` and let `make check` compare `out/` with the committed `results/`. Add the SHA-256 of `baseline_comparison_arif.csv` and of the three tables to the README.

### Item for the round-robin share-out
Item 5: running `make reproduce` overwrites eight committed files, including `RESULT_arif.md`, which then names the stranger's run instead of my original live run. Fix: write new runs to `out/`.

### Self-audit only: remediation plan
1. **Clone test.** Before the final submission, I will add a pinned lock file and `scipy`, and add the paper figure to `make reproduce`. I will then repeat this clone test on my Mac.
2. **Figure provenance.** The figure script will read its inputs from committed files instead of typed-in numbers, and the `figures` target will run it.
3. **Data provenance.** I will add the paper-figure input file to `provenance_arif.json`, with its SHA-256 and sources.
4. **Output stability.** New runs will go to `out/`, so the committed result keeps its record of the original live run (the reviewer's comment A4). The README will list the expected output checksums.

Already fixed during this audit, in commits `ec05f14`, `1f5f429` and `9b16d5a`:
- a `make reproduce` target;
- the Python version and venv steps in the README;
- the expected scores in the README;
- `.env.example`.

Before these fixes, items 1 and 4 were also PARTIAL: there was no `make reproduce` target and no `.env.example`.

---

*AI-use disclosure: Claude (Opus 5.5) ran this audit in a fresh clone and drafted the text. I reviewed every rating.*
