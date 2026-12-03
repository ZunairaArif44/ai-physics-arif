# Reproducibility audit: phys7440-week11-ly

## Reproducibility audit summary

- Auditor: Zunaira Arif
- Author / repository: Thanh Ly / https://github.com/Thanh-Ly66235/phys7440-week11-ly
- Commit audited (SHA): `1f5efdddebc1aa504350b548ac94f87e4e3ee16c` ("Initial commit for PHYS 7440 Week 11 Assignment")
- Date: 3 December 2026
- Environment: full run on Linux x86_64, Python 3.13.18, fresh venv: yes; repeated on macOS (MacBook Air), Python 3.14.7, fresh clone (`make reproduce` and `bash reproduce.sh`); API key: not needed (the key result is offline)
- Reproduction wall-clock time: `pip install -r requirements.txt` 21 s; `bash reproduce.sh` 35 s (including creating `.venv`)

| # | Item | Rating | One-sentence justification | Evidence (command + output, or file:line) |
|---|---|---|---|---|
| 1 | Clone test | PARTIAL | The documented command `bash reproduce.sh` regenerates the key result from a fresh clone with no edits, but the checklist's `make reproduce` exits 0 without running anything, and the README does not state the Python version. | `make reproduce` → `cat reproduce.sh >reproduce; chmod a+x reproduce` (exit 0); `bash reproduce.sh` → `run … finished: success, 45 tool calls (0 failed)`, `real 0m35.284s` |
| 2 | Figure provenance | PARTIAL | `key_result_ly.png` maps to a named script run by the reproduction command, but `first_result_vs_baseline_ly.png` is written only by the notebook, is not named in the README and is not run by `reproduce.sh`. | `analysis_ly.py:79` and `:290` → `make result` / `reproduce.sh`; notebook cell 21: `fig.savefig(RESULTS / "first_result_vs_baseline_ly.png", dpi=150)` → `make notebook` only |
| 3 | Data provenance | PARTIAL | `provenance_ly.json` lists both datasets and all six APIs with URL or endpoint, access date and SHA-256, and the hashes I checked match, but three files the code reads have no recorded hash. | `sha256sum data/raw/s669_uniprot.csv` → `d6e82c53…0efe51` = provenance; no hash for `baseline/baseline_predictions_s669_ly.csv` (`analysis_ly.py:192`), `ground_truth_ly.json` (`eval_harness.py:92`, `:393`) or `data/processed/missing_fields_ly.csv` (path only) |
| 4 | Secret hygiene | PARTIAL | There are no real keys in the tree or history (only fake test keys), `.env` is ignored, and a missing key gives a clear message, but there is no `.env.example`. | `git check-ignore -v .env` → `.gitignore:7:.env`; `git log --all --oneline -- .env '*.env'` → nothing; `ls -a` shows no `.env.example`; `eval_harness.py:402` exits with "ANTHROPIC_API_KEY not set…" |
| 5 | Output stability | PASS | The numbers match the README's table on both Linux and macOS, the CSV, JSON and Markdown outputs are byte-identical to the committed files, and the PNG differs only in bytes, with identical decoded pixels, as REPRODUCIBILITY.md row 14 documents. | Run log: `AF-ΔΔG RMSE 1.568 … baseline 1.538; ΔRMSE +0.030 [-0.049, +0.093]` = README; `git status --short` → only `M logs/key_result_ly.jsonl`, `M results/key_result_ly.png`; decoded pixels: 0 differing |

### Required fixes (every PARTIAL and FAIL)
1. Item 1 — `make reproduce` silently does nothing — add a phony target (`reproduce: result`, and add `reproduce` to `.PHONY`), name `make reproduce` in the README, and state the Python version (3.13 or 3.14) in the README.
2. Item 2 — notebook figure outside the reproduction — either generate `first_result_vs_baseline_ly.png` from a script that `make reproduce` runs, or add `make notebook` to the reproduction target and name the script for each figure in the README.
3. Item 3 — three inputs not hashed — add SHA-256 entries to `provenance_ly.json` for `baseline/baseline_predictions_s669_ly.csv` (`e64f395e…`), `ground_truth_ly.json` (`6228e7dc…`) and `data/processed/missing_fields_ly.csv` (`8e4fea04…`).
4. Item 4 — no `.env.example` — add `.env.example` listing `ANTHROPIC_API_KEY` (from console.anthropic.com → API keys; needed only for `--mode llm`), and the optional `EVAL_MODEL`, `EVAL_TEMPERATURE` and `AFMCP_*` variables.

### Item for the round-robin share-out
Item 1: typing `make reproduce` gives exit 0 but only copies `reproduce.sh` to a file called `reproduce` (GNU make's built-in `.sh` rule), so a stranger thinks the reproduction ran when nothing did. Fix: add a `reproduce` target that runs `make result`.

---

## Item 1 — Clone test: PARTIAL

**Justification.** The documented command `bash reproduce.sh` (or `make result`) regenerates the key result from a fresh clone with no edits, in 35 s and offline. The checklist's literal `make reproduce` exits 0 without running anything, and the README does not state the Python version.

**Evidence.**
```
python3 -m venv audit-env && source audit-env/bin/activate
git clone https://github.com/Thanh-Ly66235/phys7440-week11-ly.git audit-ly && cd audit-ly
git rev-parse HEAD            -> 1f5efdddebc1aa504350b548ac94f87e4e3ee16c
python --version              -> Python 3.13.18
pip install -r requirements.txt   -> exit 0, real 0m20.777s
make reproduce                -> cat reproduce.sh >reproduce
                                 chmod a+x reproduce          (exit 0, real 0m0.009s)
git status --short            -> ?? reproduce
bash reproduce.sh             -> INFO run key-result-20261203T201406Z-d32f finished: success, 45 tool calls (0 failed)
                                 real 0m35.284s (exit 0)
```

Confirmed on macOS (Python 3.14.7), fresh clone:
```
git clone https://github.com/Thanh-Ly66235/phys7440-week11-ly.git audit-ly && cd audit-ly
make reproduce                -> cat reproduce.sh >reproduce
                                 chmod a+x reproduce          (no analysis run)
```

- [x] **Package versions pinned:** `requirements.txt` uses ranges, but `requirements-lock.txt` pins exact versions as a pip constraints file, which both `reproduce.sh` and `make result` use. Note that the checklist's literal `pip install -r requirements.txt` ignores that lock file.
- [ ] **README states the Python version:** no. It is only in a comment at the top of `requirements.txt` ("Python >= 3.10; tested with 3.14.10 … and 3.13.18").
- [x] **Install completes in the fresh environment.**
- [~] **Reproduction command exists and is named in the README:** `bash reproduce.sh` / `make result` is. There is no `make reproduce` target; GNU make's built-in `.sh` rule turns `make reproduce` into a file copy.
- [x] **Runs to completion without edits.**
- [~] **Regenerates all paper figures:** only the key figure (see item 2). No paper draft is in the repository, so I could not list the paper's figures.
- [x] **No hardcoded absolute paths hit.**

**Fix.** Add the following to the Makefile, and write `make reproduce` and the Python version in the README:
```make
.PHONY: reproduce
reproduce: result
```

## Item 2 — Figure provenance: PARTIAL

**Justification.** The key figure maps to a named script that the reproduction command runs. The notebook figure is written only by `make notebook` and is not named in the README.

**Evidence.**

| Figure | Script:line of savefig | make target | Named in README / caption? | Regenerated by my run? |
|---|---|---|---|---|
| `results/key_result_ly.png` | `analysis_ly.py:290` (path set at `:79`) | `make result`, `bash reproduce.sh` | yes (README, and the figure's own footer: "Reproduce: make result") | yes |
| `results/first_result_vs_baseline_ly.png` | `lab_notebook_ly.ipynb`, cell 21 | `make notebook` only | no | no |

I ran `grep -rnE "savefig|write_image|\.pdf['\"]" --include='*.py' .` plus a search of the notebook cells. Modification times after my run (`ls -l --time-style=full-iso results/*.png`): `key_result_ly.png` 15:14:25 (regenerated by `bash reproduce.sh`); `first_result_vs_baseline_ly.png` 15:12:56 (clone time, not regenerated). No paper draft is in the repository, so I could not check which of the two figures the paper uses.

**Fix.** Make `make reproduce` also produce the notebook figure (a script, or `make notebook`). Name the script behind each figure in the README, or in each figure's caption.

## Item 3 — Data provenance: PARTIAL

**Justification.** All external sources are in `provenance_ly.json` with URL or endpoint, access date and SHA-256, and the hashes I spot-checked match. But three files the code reads have no recorded hash.

**Evidence.**

| Source read by the code | In provenance? | URL / date / hash |
|---|---|---|
| S669 (`data/raw/s669_uniprot.csv`) | yes | commit-pinned GitHub URL, 2026-11-17T04:00:13Z, `d6e82c53…` |
| S2648 (`data/raw/s2648.csv`) | yes | commit-pinned GitHub URL, 2026-11-17T04:00:14Z, `e708b274…` |
| PDBe SIFTS, AlphaFold DB prediction, pLDDT, PDB and AlphaMissense files, UniProt REST | yes | endpoint, first and last access, `responses_sha256` for each |
| `data/processed/variants_ly.parquet` | yes (`outputs`) | `parquet_file_sha256 2e883917…` |
| `baseline/baseline_results_ly.json` | yes (`results/key_result_ly.json`, inputs) | `891aef4f…` |
| `baseline/baseline_predictions_s669_ly.csv` (`analysis_ly.py:192`, notebook) | **no** | — (sha256 `e64f395e…`) |
| `ground_truth_ly.json` (`eval_harness.py:92`, read at `:393`) | **no** | — (sha256 `6228e7dc…`) |
| `data/processed/missing_fields_ly.csv` (read by the notebook) | path only | no hash (sha256 `8e4fea04…`) |

Search used (the checklist's): `grep -rnE "read_csv|read_parquet|np\.load|h5py\.File|open\(|requests\.(get|post)|urlretrieve" --include='*.py' --include='*.ipynb' .` (tests excluded).

Spot checks:
```
sha256sum data/raw/s669_uniprot.csv        -> d6e82c53c6554988bdfa0f5cf5e457b421c3bcdc279e3bbf9e5304dddf0efe51  (provenance: same)
sha256sum data/raw/s2648.csv               -> e708b274574b02d8cc0b39efc0f09b6180ae211c714306ec05c685c86b55766c  (provenance: same)
sha256sum data/processed/variants_ly.parquet -> 2e8839172ae57130a848c1d3b9cbfc03b991251d810c8d160b117ffa66dd51c0  (provenance: same)
```
Transformations between raw and processed data are named for each source (`transformations`).

**Fix.** Record these in `provenance_ly.json` with their SHA-256:
```
baseline/baseline_predictions_s669_ly.csv  e64f395eca591bbcdfe8a245ee2e3aa0198adaaee384f43b558b6a4ce75a3248
ground_truth_ly.json                       6228e7dc40b9855fbfdbb54f808175915d48e11732a5c77e925bdd2ab468a3e4
data/processed/missing_fields_ly.csv       8e4fea049b100834e0c6344ae8a84a2e4484588d2aa7b18a1907b1fc6250bace
```

## Item 4 — Secret hygiene: PARTIAL

**Justification.** There are no secrets in the tree, the committed logs or the history, `.env` is ignored, and a missing key gives a clear error. But `.env.example` does not exist.

**Evidence.**
```
git grep -nE "sk-ant-|sk-[A-Za-z0-9_-]{20,}|ghp_…|AKIA…|Bearer …|api[_-]?key…"
   -> README.md:100 (documentation), obs_ly.py:95 (redaction regex),
      tests/test_assignment10_ly.py:97 and tests/test_eval_harness_ly.py:30 (fake test keys "sk-ant-api03-" + "x"*40). No real keys.
git log --all --oneline -- .env '*.env'   -> (nothing)
git check-ignore -v .env                  -> .gitignore:7:.env	.env
ls -a                                     -> no .env.example
grep -rn "os.environ|getenv" .            -> ANTHROPIC_API_KEY (eval_harness.py:402), EVAL_MODEL (:88), EVAL_TEMPERATURE (:89), AFMCP_* (mcp_server/mcp_server_ly.py)
eval_harness.py:402-404                   -> sys.exit("ANTHROPIC_API_KEY not set. Add it to a .env file, or use --mode tool.")
```

**Fix.** Add `.env.example`:
```
# Needed only for: python eval_harness.py --mode llm  (the key result needs no key)
# Get a key at https://console.anthropic.com -> API keys
ANTHROPIC_API_KEY=
# Optional
EVAL_MODEL=claude-sonnet-5-5
```

## Item 5 — Output stability: PASS

**Justification.** The key numbers match the README. The CSV, JSON and Markdown outputs are byte-identical to the committed ones. The PNG differs only in its bytes; its decoded pixels are identical, as REPRODUCIBILITY.md (row 14) documents.

**Evidence.**

| Output | Documented | Obtained |
|---|---|---|
| AF-ΔΔG RMSE | 1.568 kcal/mol (README table) | 1.568 |
| Baseline RMSE | 1.538 | 1.538 |
| ΔRMSE [95 % CI] | +0.030 [−0.049, +0.093] | +0.030 [−0.049, +0.093] |
| `results/key_result_ly.csv` / `.json` / `.md` | committed files | unchanged (`git status` clean for them) |
| `results/key_result_ly.png` | `figure_pixels_sha256` in `results/key_result_ly.json` | bytes changed (224443 → 218673), **0 differing pixels** |
| `logs/key_result_ly.jsonl` | — | changed (new run_id and timestamps, as expected for a log) |

```
git status --short  ->  M logs/key_result_ly.jsonl
                        M results/key_result_ly.png
```

Repeated on macOS (Python 3.14.7), `bash reproduce.sh` in the fresh clone:
```
INFO run key-result-20261203T203205Z-f18e started
INFO AF-ΔΔG RMSE 1.568 kcal/mol vs baseline 1.538; ΔRMSE +0.030 [-0.049, +0.093]
INFO RMSE = 1.568 kcal/mol vs threshold 1.36 kcal/mol (RT ln10 at 298.15 K): DOES NOT MEET the success threshold; improvement over baseline is NOT significant
INFO run key-result-20261203T203205Z-f18e finished: success, 45 tool calls (0 failed)
```
Same numbers as the README and as the Linux run.

**Note (not part of the rating; the key result does not use an LLM).**
- **Temperature with Sonnet 5.5:** REPRODUCIBILITY.md and BUG-003 rely on `temperature=0` for the LLM harness, and `eval_harness.py:181` sends `temperature` to `claude-sonnet-5-5` (`:88`). Anthropic's migration guide for Sonnet 5.5 says sampling parameters (`temperature`, `top_p`, `top_k`) now return an error. I did not run `--mode llm` (no key), so I could not confirm this.
- **Temperature 0 is not fully deterministic:** even on models that accept it, LLM outputs can still drift slightly.

Suggestion: record the model's answers and replay them, and give a range rather than exact values for LLM pass rates.

---

*Disclosure: Claude (Opus 5.5) helped run the checks and draft this audit. I reviewed every rating.*
