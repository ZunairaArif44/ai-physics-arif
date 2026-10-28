# Design: `jpsi-gpd-server` (Homework 7)

**Zunaira Arif**, University of Manitoba · *Generative AI in Physics Research* · project: *Can an AI agent be trusted with gluon GPDs? A tool-grounded test on HERA J/ψ data before η~c~ predictions for the EIC*

## Purpose

The server lets a Claude agent fetch the H1 and ZEUS exclusive J/ψ electroproduction data and compute my leading-order gluon-GPD prediction at the same points, so the theory–experiment comparison (criterion E1: χ²/ndf ≤ 2 with one normalization K) is done by tested code. Claude chooses the steps and reports; it never produces a physics number itself.

## (a) Endpoints, (c) output formats, (d) data sources

| Endpoint | Output (structuredContent, conforms to the advertised outputSchema) | External source |
|---|---|---|
| **`get_jpsi_data`** (required 1) | `data_id`, `experiment`, `table`, `observable`, `units`, `source` (`live`/`cache`), `n_points`, `n_dropped_q2`, `points[]` with `W`, `Q2`, `abs_t`, `bins`, `value`, `stat`, `sys`, `total_error`, `units`; `notes[]` | **HEPData REST API**, `https://www.hepdata.net/record/<id>?format=yaml` (`.tar.gz` of `submission.yaml` + one YAML per table): H1 `ins694372` (EPJC 46 (2006) 585), ZEUS `ins647777` (NPB 695 (2004) 3); cached in `hepdata_cache/` |
| **`predict_jpsi`** (required 2) | `pred_id`, `gpd_model`, `scale`, `epsilon`, `units` = nb/GeV², `points[]` with `W`, `Q2`, `abs_t`, `x_B`, `xi`, `dsigma_dt_nb_per_gev2`, `sigmaL_over_sigmaT` | **my physics package `etac-asym`**: gluon GPD models, LO evolution, J/ψ cross section |
| `list_jpsi_tables` (support) | `inspire_id`, `reference`, `record_url`, `source`, `tables[]` with `name`, `description`, `observable`, variables, qualifiers | HEPData (as above) |
| `chi2_compare` (support) | `K`, `K_error`, `chi2`, `ndf`, `chi2_per_ndf`, `pulls[]`, `passes_E1` | session store (no external call) |

## (b) inputSchema of the two required tools

Compact form of the JSON Schema the server advertises (full generated input and output schemas of all four tools: `tool_schemas.json`).

```json
get_jpsi_data:
{"type": "object", "required": ["experiment", "table"], "properties": {
  "experiment": {"type": "string", "enum": ["H1", "ZEUS"]},
  "table":      {"type": "string", "minLength": 1, "description": "name as listed, e.g. 'Table 3'"},
  "q2_min":     {"type": "number", "minimum": 0, "maximum": 100, "default": 2.0, "description": "GeV^2"}}}

predict_jpsi:  (exactly one of data_id or points; checked by the server)
{"type": "object", "required": ["gpd_model"], "properties": {
  "gpd_model":    {"type": "string", "enum": ["ours", "dd"]},
  "data_id":      {"type": ["string", "null"]},
  "points":       {"type": ["array", "null"], "maxItems": 60, "items": {"type": "object",
                   "required": ["W", "Q2", "abs_t"], "properties": {"W": {"type": "number"},
                   "Q2": {"type": "number"}, "abs_t": {"type": "number"}}}},
  "scale":        {"type": "string", "enum": ["QM", "QM4"], "default": "QM"},
  "epsilon":      {"type": "number", "minimum": 0, "maximum": 1, "default": 1.0},
  "fill_missing": {"type": ["object", "null"], "properties": {"W": {"type": "number"}, "Q2": {"type": "number"}}}}}
```

Supporting tools: `list_jpsi_tables` requires `experiment` (`H1` | `ZEUS`); `chi2_compare` requires `data_id` and `pred_id` (strings), optional `free_norm` (boolean, default true).

## Error handling

Arguments that break the schema (e.g. `experiment = "CMS"`, no `table`) are rejected before the tool runs. Every other failure returns `isError = true` with a JSON object `{"error": CODE, "message": …, "details": {…}}`; the server never crashes.

- **`get_jpsi_data`**: HEPData unreachable or timed out → cached copy, else `HEPDATA_UNREACHABLE`; unknown table → `TABLE_NOT_FOUND` (lists the names); all points below the Q² cut → `NO_POINTS_AFTER_CUT`; unreadable archive → `HEPDATA_FORMAT`.
- **`predict_jpsi`**: neither or both of `data_id`/`points` → `MISSING_INPUT`; outside Q² ≥ 2 GeV², \|t\| ≤ 1.2 GeV², 20–300 GeV in W, or \|t\| < \|t₀\| → `OUT_OF_RANGE`; table without W or Q² → `MISSING_KINEMATICS`.
- **`chi2_compare`**: `UNKNOWN_ID`, `UNIT_MISMATCH` (data not dσ/dt), `POINT_MISMATCH`, `ZERO_ERROR`.

## Decisions carried forward to Weeks 8–13

- **Ids, not arrays, pass through Claude**: data and predictions stay in the server, so the agent's context stays small and it cannot change numbers.
- **Cache first**: the first live download of each record is stored with its URL and date; tests, reruns and the Week 8 gold set use the same bytes (`HEPDATA_OFFLINE=1` forces cache-only).
- **Authentication**: HEPData is public, so the server needs no key; the Anthropic key is used only by the agent client, read from an untracked `.env`.
- **Physics status**: the J/ψ formula reduces exactly to the Ryskin et al. forward result (tested); σ(W, Q²) comparisons and `check_invariants` follow in Week 9.

Architecture diagram: `mcp_architecture_arif.pdf`.
