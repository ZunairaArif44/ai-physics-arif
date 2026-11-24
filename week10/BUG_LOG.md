# Bug log, Week 10

Zunaira Arif, University of Manitoba. *Generative AI in Physics Research*, Homework 10.

Failure-mode categories are from the class taxonomy: silent failure, hallucination, context overflow, loop, non-reproducibility.

| # | Bug | Category | Where | Status |
|---|---|---|---|---|
| 1 | Missing \|t\| bin centres in W-binned tables were never logged | **silent failure** | `data_pipeline_arif.py` | fixed in v1.1.0 |
| 2 | The AI agent's model settings were neither pinned nor recorded | **non-reproducibility** | Week 9 lab notebook, cell [10] | fixed in `agent_arif.py` |
| 3 | The new log redaction also hid `max_tokens` | **silent failure** | `observability_arif.py` | fixed before the first logged run |

---

## Bug 1: missing |t| bin centres in W-binned tables were never logged

**Category:** silent failure.

**How I found it.** While adding the JSON logging I compared the number of NaN values in the normalized table with the list of missing fields in the provenance file. They did not agree:

* the `dsigma_dt` table has 61 data points;
* 47 of them have no published |t| bin centre (`abs_t_GeV2` = NaN);
* `provenance_arif.json` listed only 14 of them, plus 3 missing mean W values (17 missing fields in total).

The 33 unlogged points are all in the **W-binned** tables:

* H1 Table 12: 9 points;
* ZEUS Tables 13–16: 24 points.

**Description.** There are two table layouts:
* **|t|-binned tables** (H1 Tables 8–10, ZEUS Table 11): |t| is the independent variable, and a missing bin centre was logged correctly.
* **W-binned tables**: |t| comes from the `ABS(T)` qualifier, which gives only a range, for example `0.0-0.1`.

In W-binned tables, the parser set the centre to NaN and then quietly replaced it with the bin midpoint in `abs_t_used_GeV2`, with no log line and no entry in `missing_fields`. The Week 9 README said that every missing field was listed, which was not true. Homework 9 required each missing field to be logged with its source URL, so this was a gap in that requirement too.

**Affected lines** (Week 9 version 1.0.0, `week09/data_pipeline_arif.py`, function `normalize_dsigma_table`):

| Line | Code | What went wrong |
|---|---|---|
| 345–346 | `t_txt, t_unit = qualifier(dv, "ABS(T)")`, then `t_q, t_lo_q, t_hi_q = parse_spec(t_txt)` | the qualifier is parsed, but a missing centre is never checked |
| 375 | `t_c, t_lo, t_hi = t_q * f_t, t_lo_q * f_t, t_hi_q * f_t` | `t_c` becomes NaN |
| 376 | `t_used = t_c if not math.isnan(t_c) else 0.5 * (t_lo + t_hi)` | NaN is replaced by the midpoint, silently |
| 372 | `W = b["value"] * f_w if "value" in b else SENTINELS["numeric"]` | the same pattern for a missing W bin centre; latent, as it does not occur in these tables |

**Fix** (version 1.1.0, `week10/data_pipeline_arif.py`):

* **Lines 367–372.** For W-binned tables, a missing |t| centre is now logged with `note_missing(...)`, once per dependent variable, with its source URL. It appears both in the JSON log (`event: missing_field`) and in `provenance_arif.json`. The midpoint is still used, as before, but now it is documented.
* **Lines 396–397.** A missing W bin centre is logged the same way.

**Verification.**
* `missing_fields` grows from 17 to 24. The 7 new entries are H1 Table 12 selections 0, 1 and 2, and ZEUS Tables 13, 14, 15 and 16.
* The SHA-256 hashes of the three normalized tables are unchanged:
  * `dsigma_dt`: `414f118f1a00ac1c…`
  * `published_slopes`: `8a7ac3ac5683b925…`
  * `publications`: `0032f817cd6f22db…`

  So no number changed; only the record of the gaps is now complete.

---

## Bug 2: the AI agent's model settings were neither pinned nor recorded

**Category:** non-reproducibility.

**Description.** In Week 9 the agent called Claude with only `model` and `max_tokens`, so every other setting came from the API defaults. For `claude-sonnet-5-5`, those defaults include adaptive thinking (the model thinks before answering) and the API's default effort level. The saved answers file recorded only the model name and the date.

Two consequences:
1. A rerun could give different answers whenever an API default changed.
2. There was no record of which settings produced the Week 9 score of 20/20.

The usual fix, `temperature = 0`, is not possible for this model: `claude-sonnet-5-5` returns HTTP 400 for `temperature`, `top_p` and `top_k` ([Claude Sonnet 5.5 migration guide](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide)).

**Affected lines** (`week09/lab_notebook_arif.ipynb`, section 6b, code cell [10]):

| Line | Code |
|---|---|
| 25 | `r = client.messages.create(model=MODEL, max_tokens=1024, system=SYSTEM, tools=dp.AGENT_TOOLS, messages=messages)` |
| 47 | `agent = dict(model=MODEL, date=time.strftime("%Y-%m-%d %H:%M"), answers=out)` |

**Fix** (the agent moved from the notebook to `week10/agent_arif.py`, so it can be logged and rerun from a script):

* **Lines 41–46: `LLM_SETTINGS`.** Every setting that can change the answer is fixed explicitly:
  * `thinking: {"type": "between_tools"}`, the lowest thinking setting of this model, so it does not think before answering;
  * `output_config.effort = "medium"`;
  * `max_tokens = 1024`;
  * a note that temperature cannot be set.
* **`llm_call` (line 134).** Sends these settings with every request.
* **`run_live` (line 172).** Saves the settings, the system prompt and a SHA-256 hash of every tool output together with the answers.
* **`run_replay` (line 224), the default mode.** Reproduces the result from the saved answers without calling the API, and re-executes every recorded tool call to check its hash.

**Verification.**
* A local stand-in for the Claude API recorded the request bodies. Every request contained `thinking` and `output_config`, and none contained `temperature`.
* `python check_reproducible_arif.py` reports identical SHA-256 hashes for the figure and the table in two replay runs.

---

## Bug 3: the new log redaction also hid `max_tokens`

**Category:** silent failure, in the logging added this week.

**Description.** The first version of `sanitize()` removed any argument whose name contained `token` anywhere, so that API tokens could not leak into the log. But `max_tokens` also contains `token`. Every `llm_call` log entry therefore showed `"max_tokens": "[REDACTED]"`: one of the settings the log is meant to document was silently hidden. I found this by reading the first log of a test run.

**Affected lines** (`observability_arif.py`, first version):

| Line | Old code |
|---|---|
| 43 | `_SECRET_NAME = re.compile(r"(api[_-]?key\|token\|secret\|password\|authorization\|x-api-key\|cookie)", re.IGNORECASE)` |
| 83 | `_SECRET_NAME.search(str(k))`, which finds a match anywhere in the name |

**Fix** (lines 43–46 and 86 of the current file). The pattern now matches whole names only, using `.match` and an anchored pattern:
* `api_key`, `x-api-key`, `token`, `access_token` and `client_secret` are still redacted;
* `max_tokens`, `input_tokens` and `output_tokens` are not.

Key-like text inside values, such as `sk-ant-...`, is still redacted everywhere.

**Verification.**
* A test dictionary containing all these names is redacted correctly.
* `grep` finds the test key in neither the log, the answers file nor the results.
