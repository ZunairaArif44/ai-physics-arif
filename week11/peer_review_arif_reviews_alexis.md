# Peer review summary

- **Reviewer:** Zunaira Arif
- **Author / repository:** Bianca Alexis, [bhalex86/ai-physics-alexis](https://github.com/bhalex86/ai-physics-alexis), branch `week10observability`
- **Commit reviewed (SHA):** `8935ff0173feae5dd1506615cf9e4671137458a3` (26 Nov 2026, "Update AI_USE.md")
- **Reproduction attempted:** yes. **Outcome:** `make result` reproduced the key result exactly, on macOS with Python 3.13.15, after two workarounds that are not in the README (comments A1 and A2). Every graded number matched `results/tilt_recovery_grades_alexis.md`:
  - **b1p.01 and b1p1 (PASS):** median error 1.9° and 1.9°, slopes 0.75 and 0.81;
  - **b.1p.01 and b.1p1 (FAIL):** 9.0° and 6.9°, slopes 0.03 and 0.04;
  - **Athena++ (FAIL):** 19.0°, slope 0.62;
  - the cache check printed `VERIFY OK`.

| Category | Rating (0–3) | One-line justification |
|---|---|---|
| A. Reproducibility from README | 2 | One command reproduces the result exactly, but on macOS the README's code block stalls the shell, and the Python 3.13 requirement has no install route. |
| B. Seeds and API keys | 2 | Seeds are thorough and no secrets were found, but the documented `temperature=0` setting is likely refused by the pinned model, and there is no `.env.example`. |
| C. Traceability of claims | 2 | The key result traces cleanly to code, cache and source files, but the committed cache predates the current pipeline and still holds one wrong source URL (documented by the author). |
| D. AI tool documentation | 2 | Roles and verification are well described, but the coding assistant's model and version are not named, and AI-written code is not identified. |

### Blocking issues

1. **`README.md:32–33`.** The reproduction block stalls a zsh shell (the macOS default) at `quote>`. **Fix:** move the comments out of the code block (comment A1).
2. **`hw8/eval_harness.py:131`.** The harness sends `temperature` to `claude-sonnet-5-5`, which the model refuses with an error. This blocks the documented LLM-evaluation mode, though not the tilt result. **Fix:** remove `temperature` for this model, and pin and log its lowest available setting instead (comment B1).

### Top 3 findings (to discuss with the author)

1. **The README reproduction block (A1).** It is the first thing a stranger runs, and it fails silently on macOS.
2. **The `temperature=0` call (B1).** The live LLM mode has only been tested with a fake client (`AI_USE.md:16`). One real call would confirm whether it is refused.
3. **The pending CATS rebuild (C1).** The key-result table comes from the pipeline 1.0 cache. Labelling it as such until the rebuild would let readers judge it correctly.

### What works well

- **`make result`.** It checks the cache hash before grading and finishes in seconds, which is exactly what a reviewer needs.
- **Provenance.** Every downloaded file has its URL, access time, HTTP headers and SHA-256.
- **REPRODUCIBILITY.md.** It is unusually honest about what is and is not yet confirmed.
- **BUG_LOG.md.** Each bug has line numbers, a failure-mode category and a regression test.

*Disclosure: I ran the reproduction myself. I used Claude (Anthropic, Claude Opus 5.5 in the Claude app) to help read the code, locate line numbers and draft the wording of these comments. I checked each cited line in the repository.*

---

## Inline comments

### A. Can I reproduce the main result from the README alone?

**A1. `README.md`, lines 32–33**

**[blocking]**

- **Observation.** The "Reproduce it" block puts `#` comments after the commands. Line 33's comment contains an apostrophe: "the run**'**s JSON log". In an interactive zsh shell, the macOS default, `#` does not start a comment unless `interactivecomments` is set. So when the block is pasted, the apostrophe opens a quoted string, and the shell waits at `quote>`. Nothing runs, not even `git clone`, and there is no error message.
- **Why it matters.** This is the first command a stranger runs, and it was my first failure point. Most reviewers on a Mac will paste the block as it stands.
- **Proposed fix.** Move the two comments onto their own lines above the block, as plain text outside the code fence. Alternatively, drop the apostrophe ("the JSON log of the run") and add one line: "macOS/zsh users: paste one line at a time." The same applies to the comment on `README.md:90–91`.

**A2. `README.md`, line 32**

**[suggestion]**

- **Observation.** The README says the lock file is for Python 3.13 but gives no way to get it. My `python3` was 3.14.7, and `python3.13` did not exist. I created an environment with `conda create -n py313 python=3.13` before `pip install -r requirements-lock.txt` would match your setup.
- **Why it matters.** `REPRODUCIBILITY.md:88` itself warns that "some pinned versions may not exist" for another Python version. A stranger on 3.14 hits that warning without a path forward.
- **Proposed fix.** Add a "Python 3.13" line before the venv step, with one tested route (conda, `uv python install 3.13`, or python.org). Also consider making `make check-env` (`check_env_alexis.py`) report the Python version alongside the packages.

**A3. `Makefile`, lines 34–39**

**[praise]**

- **Observation.** `make result` first runs `data_pipeline_alexis.py --verify`, which checks the cache's content hash (`8f9c8db5…`, which matched for me). Only then does it grade, and it appends both steps to one committed JSON log.
- **Why it matters.** A reviewer knows the inputs are the committed ones before looking at any number.
- **Proposed fix.** None. Other projects should copy this pattern.

**A4. `make_key_result_alexis.py`, line 324**

**[suggestion]**

- **Observation.** The terminal summary prints only `median|err|`. But the README's key-result table (`README.md:13–17`) quotes signed errors: −1.9°, +6 to +9°, −19.0°.
- **Why it matters.** A reviewer comparing the terminal output with the README sees 19.0 where the README says −19.0, and must open the Markdown table to confirm that the sign, which carries the "biased low" conclusion, is right.
- **Proposed fix.** Print `median_signed_err_deg` next to the absolute value on this line, for example `median err=-19.0 |err|=19.0`.

**A5. `make_key_result_alexis.py`, lines 113–115 and 321–326**

**[question]**

- **Observation.** The terminal prints ten "extended" rows identical to the ten "pre-registered" rows.
- **Why it matters.** `results/tilt_recovery_grades_alexis.md:20` explains why ("Identical to the table above until the cache is rebuilt with the HW10 method"), but the terminal gives no such note. On first reading I thought the extended analysis had not run.
- **Question.** Could the script print that one-line note, or skip the extended rows while they equal the pre-registered ones?

### B. Are random seeds and API keys handled correctly?

**B1. `hw8/eval_harness.py`, line 131 (with lines 55 and 58)**

**[blocking]** This concerns the documented LLM-evaluation mode, not the tilt result.

- **Observation.** The default model is `claude-sonnet-5-5` (line 55), and `temperature=TEMPERATURE` (default 0, line 58) is sent with every request (line 131). Anthropic's Claude Sonnet 5.5 migration guide states: "Sampling parameters return an error. Remove `temperature`, `top_p`, and `top_k`." ([source](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide)). `AI_USE.md:16` says the harness "was tested with a fake client only". So the first live request in `--mode llm` will most likely be refused. `README.md:104` and `REPRODUCIBILITY.md:56` also state that LLM calls use temperature 0.
- **Why it matters.** The evaluation of Claude cannot be rerun as documented, and the reproducibility documents describe a setting the model does not accept.
- **Proposed fix.**
  1. Send `temperature` only when the model accepts it.
  2. For Sonnet 5.5, set its lowest-variability options explicitly, so a change of API default cannot change a run: for example thinking `{"type": "between_tools"}` and a fixed `output_config.effort`. Write them into the `anthropic.messages.create` span at lines 125–127.
  3. Update `REPRODUCIBILITY.md:54–63` and `README.md:104` to say that temperature cannot be set for this model.
  4. Run one real item with a key to confirm.

  Your existing three repeats per question, and checking every number against the signed log, already handle the remaining nondeterminism well.

**B2. `.gitignore`, line 24 (`.env`)**

**[suggestion]**

- **Observation.** `.env` is correctly ignored, and a missing key gives a clear message (`hw8/eval_harness.py:285–286`). But the repository has no `.env.example`.
- **Why it matters.** A stranger must read the harness source to learn which variables exist: `ANTHROPIC_API_KEY`, `EVAL_MODEL` and `EVAL_TEMPERATURE`.
- **Proposed fix.** Add a `.env.example` listing the three variables, with a placeholder value and where to get a key, for example "create one at platform.claude.com, Settings → API keys".

**B3. `test_observability_alexis.py`, line 29**

**[praise]**

- **Observation.** I searched the working tree for `sk-ant-`, `Bearer`, and assignments to `api_key`, and checked the git history with `git log -p -S "sk-ant-"` and for `.env`. The only key-like string is this obviously fake test key, used to check that the logger redacts keys. `.env` has never been committed.
- **Proposed fix.** None. Testing the redaction with a fake key, instead of trusting it, is a good pattern.

### C. Is every quantitative claim traceable to a specific output?

**C1. `README.md`, line 24, and `REPRODUCIBILITY.md`, line 25**

**[question]**

- **Observation.** The key-result table (`README.md:13–17`) is computed from a cache built on 17 Nov by pipeline 1.0. The CATS rows have not been rebuilt with the HW10 method (cubic sampling, KDE on every pixel, 5° tilts). The committed cache also still holds the wrong `source_url` of BUG_LOG bug 1 (`BUG_LOG.md:15`). This is clearly disclosed, which I appreciate.
- **Why it matters.** A reader who skips the "Pending rebuild" box may take the table as the output of the current method. For Athena++, the rebuild moved estimates by up to 0.2°, which doesn't change any grade, but the CATS effect is unknown.
- **Question.** Is the CATS rebuild (`make check-full-rebuild CATS_DATA=<folder> ADOPT=1`) planned before the final paper?
- **Suggestion.** Until then, add "(pipeline 1.0 cache)" to the table heading on `README.md:13`.

**C2. `provenance_alexis.json`, and the chain from `README.md:15` to `evaluate.py:49`**

**[praise]**

- **Observation.** I traced the main claim, "b1p1/b1p.01: median error −1.9°, PASS", backwards through four steps:
  1. **The output table:** `README.md:15` → `results/tilt_recovery_grades_alexis.md` (rows for b1p.01 and b1p1, low-S).
  2. **The code:** `make_key_result_alexis.py:139` (`median_signed_err_deg`) → `evaluate.py:49` (`np.median(err)`).
  3. **The cache:** content hash `8f9c8db5…` (verified by `make result`).
  4. **The source files:** `provenance_alexis.json`, which gives for each FITS cube its URL, access time (17 Nov 2026), HTTP headers and SHA-256.

  The chain is unbroken. Units are in degrees throughout, and each grade carries a bootstrap 95% interval.
- **Proposed fix.** None.

**C3. `evaluate.py`, lines 7–10**

**[suggestion]**

- **Observation.** The pre-registered test uses |median *signed* error| < 15°, while the stricter test uses median |error|. Both are reported, which is good. The turbulent runs pass the first test (+6.1°, +9.0°) and fail only through the slope test added in Week 7.
- **Why it matters.** For the paper, readers should see clearly that the pre-registered criterion alone would have passed the turbulent runs.
- **Proposed fix.** State this once in the key-result paragraph near `README.md:19`. The README already says it ("They would pass the pre-registered median-error test alone"), so this only needs carrying into the paper. No code change.

### D. Is AI tool use documented?

**D1. `AI_USE.md`, line 6**

**[suggestion]**

- **Observation.** The coding-and-writing assistant is named only as "Claude (Anthropic)", with no model name, version or interface (Claude app, Claude Code or API) and no dates. Line 5 names the evaluated model ("Claude Sonnet 5.5"), and it matches the code (`hw8/eval_harness.py:55`, `claude-sonnet-5-5`), which is good.
- **Why it matters.** The rubric and Homework 11 ask for name and version. Results built with different assistant models would not be comparable.
- **Proposed fix.** Give the model identifier, interface and the weeks it was used for each role, for example: "Claude Opus 5.5 (claude-opus-5-5) in Claude Code, HW9–HW10: code generation and documentation."

**D2. `AI_USE.md`, line 8**

**[suggestion]**

- **Observation.** Line 8 says that lines marked "(author to confirm)" still need checking, but no line in the file carries that mark. Also, neither `AI_USE.md` nor `BUG_LOG.md` says which files are substantially AI-written, or which of the eight logged bugs were introduced by AI-written code.
- **Why it matters.** A reader cannot tell which code paths were written by a human and which were only tested.
- **Proposed fix.**
  1. Remove or resolve line 8.
  2. Add a short table of the main files with "AI-drafted / human-written / human-edited".
  3. Add an "origin" column to the bug tables in `BUG_LOG.md`.

**D3. `AI_USE.md`, line 16**

**[praise]**

- **Observation.** "Things the AI could not check" states plainly that the CATS rebuild and the live LLM harness were never run in the assistant's session.
- **Why it matters.** This is exactly the kind of genuine limitation an ethics statement needs, and it pointed me straight to comment B1.
- **Proposed fix.** None. Keep this section in the final statement.
