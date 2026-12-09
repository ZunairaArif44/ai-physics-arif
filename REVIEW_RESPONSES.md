# Responses to the Week 11 peer review

- **Author:** Zunaira Arif, repository `ZunairaArif44/ai-physics-arif`
- **Reviewer:** Bianca Alexis ([`peer_review_alexis_reviews_arif.md`](https://github.com/bhalex86/ai-physics-alexis/blob/HW11/peer_review_alexis_reviews_arif.md), branch `HW11`)
- **Commit reviewed:** `acd742c47304d76b53862131d158dc2504ca0dcc`
- **Fix commits (9 Dec 2026):** `ec05f14` (week09 README), `1f5f429` (week10 README and Makefile), `9b16d5a` (week10 `.env.example`)

I thank the reviewer for running the code on her own computer and for a careful, specific review. Below, each comment is quoted briefly, followed by what I did.

## Blocking comments

### A1. `week09/README.md:57–65`: the instructions cannot be followed from scratch — **fixed**

The "How to run" block now starts from nothing:
1. `git clone` the repository;
2. go into `week09/`;
3. create and activate a new virtual environment with `python3 -m venv .venv`;
4. install the requirements and run the pipeline.

It no longer depends on my Week 7 folder. The block also states the tested Python versions (3.13 or 3.14).

Fixed in commit `ec05f14` (`week09/README.md`, section "How to run").

### C1. `week08/baseline_arif.ipynb`, cell 9: "Claude alone" had `max_tokens=400` against 1024 for the AI pipeline — **justified alternative, documented**

The reviewer is right that the limits differ, and that four kinematics answers (G19, G21, G23, G24) were cut off before a final value. I have not rerun the baseline. Instead I report the truncation and bound its effect, for three reasons:

- **The baseline was fixed in advance.** It was defined in my Week 8 evaluation protocol before the AI pipeline existed. Changing it after seeing the results would change the protocol after the fact.
- **The truncation cannot change the conclusion.** The 12 data items were unanswered because Claude alone has no access to the HEPData tables, which no token limit can fix. Even if all four truncated items had passed, Claude alone would score 8/20 (40 %, 95 % CI 19–64 %). That is still significantly below the AI pipeline's 20/20 (Fisher exact test, p = 4.5 × 10⁻⁵, against 1.5 × 10⁻⁷ as measured). For G19, the cut-off working had already reached ξ = 6.39782 × 10⁻⁴, within 0.003 % of the gold value.
- **The truncation is now stated wherever the score appears:**
  - `week10/README.md`, under "The key result" (commit `1f5f429`);
  - the draft results section, `results_draft_arif.tex`, as an unexpected result;
  - the limitations section.

A rerun of the 20 baseline items with `max_tokens=1024` is planned for the final paper, if API time allows. It will be reported next to the original, not instead of it.

## Other comments

| # | Comment (short) | Response |
|---|---|---|
| A2 | `week10/README.md:16–19`: no virtual environment step and no Python version | **Fixed** in `1f5f429`. The Week 10 instructions now start with `git clone`, `python3 -m venv .venv` and `source .venv/bin/activate`, and say "Python 3.13 or 3.14 (tested with 3.14.7)". |
| A3 | `week09/README.md:67`: the `MISSING` warnings look like a failure | **Fixed** in `ec05f14`. A sentence under the run command says that about 17 `MISSING` warnings are normal, and why. |
| A4 | `week10/run_result_arif.py:176`: a run overwrites the committed `results/` | **Accepted; planned before Week 13.** New runs will write to `out/` by default, and `make check` will compare `out/` with the committed `results/`. Until then, `git checkout results/` restores the committed files. |
| A5 | `make check` fails outside `week10/` | **Fixed** in `1f5f429`. `week10/README.md` now says that the `make` commands work only inside `week10/`, where the `Makefile` is. A `make reproduce` target was also added (same as `make result`), so the course's standard command works. Checked from a fresh clone of `9b16d5a`: `make reproduce` and `make check` both succeed, and `make check` reports IDENTICAL. |
| B1 | Praise for record-and-replay | Thank you. |
| B2 | No `.env.example` | **Fixed** in `9b16d5a`. `week10/.env.example` lists `ANTHROPIC_API_KEY` (and says where to get one), plus the optional `CLAUDE_MODEL`, `HEPDATA_BASE_URL` and `INSPIRE_BASE_URL`. The README tells users to copy it to `.env`. |
| C2 | The main log has `"git_commit": "UNKNOWN"` | **Accepted; planned.** My files were uploaded through the GitHub web page, so the run happened outside a git checkout. Before the final run I will work in a cloned copy, so the log records a real commit. I will also add the SHA-256 of each code file to the manifest, which identifies the code even without git. |
| D1 | Praise for naming the AI models and versions | Thank you. |
| D2 | `ethics_statement_arif.md:18`: which files did the AI write? | **Accepted.** The final paper's AI-use statement will list the main files, each marked "written by AI", "AI-drafted, edited by me" or "written by me". |
| D3 | `ethics_statement_arif.md:28`: do the slopes (3.5–4.6) have error bars? | **Good question; accepted.** The slope fits will be reported with their fit uncertainties and χ²/ndf, and compared with H1's b₀ = 3.86 ± 0.34 GeV⁻² using those errors rather than by eye. |

---

*AI-use disclosure: Claude (Opus 5.5) helped me draft these responses and the README fixes. I checked each response against the reviewer's comments and my repository.*
