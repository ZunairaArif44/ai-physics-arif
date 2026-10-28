# jpsi-gpd-server: MCP server for testing gluon GPDs on HERA J/ψ data

Homework 7, *Generative AI in Physics Research*. Zunaira Arif, University of Manitoba.

This server is the first component of my course project: a Claude agent fits the H1 and ZEUS exclusive J/ψ electroproduction data **only through these tools**, so every physics number comes from tested code and not from the language model. It wraps two sources:

- the **HEPData REST API** (published H1 and ZEUS J/ψ tables), and
- my physics package **`etac-asym`** (gluon GPD models, LO evolution, J/ψ cross section), included in `etac-asym/`.

Design: `design_arif.pdf` (source `design_arif.md`). Architecture diagram: `mcp_architecture_arif.pdf`. Full tool schemas: `tool_schemas.json`.

## Files

| File | What it is |
|---|---|
| `mcp_server_arif.py` | the MCP server (Python `mcp` SDK, stdio transport), four tools |
| `test_mcp_server_arif.py` | 17 tests (16 through a real MCP client session; 7 valid-input, 10 error cases) + 1 optional live test |
| `design_arif.md` / `.pdf` | one-page design document |
| `etac-asym/` | my physics package (snapshot) |
| `demo_client_arif.py` | optional command-line demo: Claude via the Anthropic API calling the tools |
| `claude_desktop_config.example.json` | example configuration for the Claude Desktop demo |
| `hepdata_cache/` | downloaded HEPData records (created on first use) |

## Installation (fresh environment)

Requires Python 3.10 or newer (tested with 3.13). From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Environment variables

None are required. All are optional:

| Variable | Default | Meaning |
|---|---|---|
| `HEPDATA_BASE_URL` | `https://www.hepdata.net` | HEPData server |
| `HEPDATA_CACHE_DIR` | `./hepdata_cache` | where downloaded records are stored |
| `HEPDATA_OFFLINE` | `0` | `1`: never contact HEPData, use only the cache |
| `HEPDATA_TIMEOUT` | `30` | seconds allowed for one HEPData download |
| `ANTHROPIC_API_KEY` | none | only for `demo_client_arif.py`; put it in a `.env` file, which is git-ignored and never committed |

The server itself needs no key: HEPData is public.

## Run the tests

```bash
pytest -v test_mcp_server_arif.py                     # about 20 s, no internet needed
HEPDATA_LIVE=1 pytest -v test_mcp_server_arif.py      # adds the live test against hepdata.net
pytest etac-asym/tests/test_jpsi.py                   # physics tests of the J/psi cross section
```

The tests call each tool through an in-memory MCP client, check every successful result against the tool's advertised `outputSchema`, and check every error case returns a structured error. A small archive in the official HEPData YAML format stands in for HEPData, so the tests run anywhere.

## Run the server

```bash
python mcp_server_arif.py           # stdio transport; logs go to stderr
```

An MCP client normally starts the server itself (next section).

### Live demo with Claude Desktop (Meeting 2)

1. Install the requirements as above, then run once with internet so the HEPData records are cached:
   `HEPDATA_LIVE=1 pytest -k live test_mcp_server_arif.py` (or call `list_jpsi_tables` from Claude).
2. In Claude Desktop: **Claude menu → Settings… → Developer → Edit Config**. This opens `~/Library/Application Support/Claude/claude_desktop_config.json`.
3. Paste the contents of `claude_desktop_config.example.json`, replacing both paths with the **absolute** paths on your computer (the Python inside `.venv`, and this folder's `mcp_server_arif.py`). Save.
4. Quit Claude Desktop completely and reopen it. The server appears under the connectors menu in the chat box (the "+" / "Add files, connectors" button).
5. Ask, for example: *"Using the jpsi-gpd-server tools, list the ZEUS tables, fetch the dσ/dt table at the lowest Q², predict it with the dd model, and compare them with chi2_compare. Report K and χ²/ndf and say which tool gave each number."* Approve each tool call when asked.

If the server does not appear, read the logs: `tail -n 50 ~/Library/Logs/Claude/mcp*.log`. The file `mcp-server-jpsi-gpd-server.log` holds this server's own messages.

### Optional command-line demo (Anthropic API)

```bash
pip install -r requirements-demo.txt
echo "ANTHROPIC_API_KEY=your-key" > .env          # never commit this file
python demo_client_arif.py "List the H1 tables and say which hold dsigma/dt."
```

The script prints each tool call to stderr and Claude's final answer to stdout; it stops after 12 model calls. The model defaults to `claude-sonnet-5-5` (override with `CLAUDE_MODEL` in `.env`).

## Tools

All tools return `structuredContent` matching their `outputSchema`. Full schemas: `tool_schemas.json`.

### `list_jpsi_tables(experiment)`
`experiment`: `"H1"` (record `ins694372`) or `"ZEUS"` (record `ins647777`). Returns each table's name, description, observable (`dsigma_dt`, `sigma`, `ratio`, `other`, `mixed`), variables and qualifiers. Use it first, because the table numbering is HEPData's, not the paper's.

### `get_jpsi_data(experiment, table, q2_min=2.0)`
Fetches one table, takes bin centres, turns t into |t|, separates statistical, systematic and normalization errors (asymmetric errors symmetrised, percentage errors converted), drops points with Q² < `q2_min`, and stores the result under a `data_id`.

Example call `{"experiment": "ZEUS", "table": "Table 1"}`. Expected output (first point shown; values from the test table, which has the same format as HEPData):
```json
{"data_id": "ZEUS:Table 1:q2>=2", "experiment": "ZEUS", "table": "Table 1",
 "observable": "dsigma_dt", "units": "NB/GEV**2", "source": "cache (offline mode)",
 "record_url": "https://www.hepdata.net/record/ins647777", "n_points": 3, "n_dropped_q2": 0,
 "points": [{"index": 0, "W": 90.0, "Q2": 3.2, "abs_t": 0.1, "bins": {"abs_t": [0.0, 0.2]},
             "value": 120.0, "stat": 10.0, "sys": 7.0, "total_error": 12.21, "norm_error": 0.0,
             "units": "NB/GEV**2", "observable": "dsigma_dt", "missing": []}, "..."],
 "notes": []}
```

### `predict_jpsi(gpd_model, data_id | points, scale="QM", epsilon=1.0, fill_missing=None)`
Computes dσ_T/dt + ε dσ_L/dt in nb/GeV² with my leading-order gluon-GPD code, at the points of a data set (`data_id`) or at explicit points (`points`: list of `{W, Q2, abs_t}`). `gpd_model`: `"ours"` (reciprocal-Gamma + Shuvaev) or `"dd"` (double distribution). About 2 s per point; at most 60 points per call.

Example call `{"points": [{"W": 90, "Q2": 3.2, "abs_t": 0.1}], "gpd_model": "dd"}`. Expected output (real result of my code):
```json
{"pred_id": "pred|points-…|dd|QM|eps=1", "gpd_model": "dd", "scale": "QM", "epsilon": 1.0,
 "units": "nb/GeV^2", "n_points": 1,
 "points": [{"index": 0, "W": 90.0, "Q2": 3.2, "abs_t": 0.1, "x_B": 0.000395, "xi": 0.000790,
             "dsigma_dt_nb_per_gev2": 271.5, "sigmaL_over_sigmaT": 0.3337}]}
```

### `chi2_compare(data_id, pred_id, free_norm=true)`
χ² = Σ (dᵢ − K Tᵢ)²/δᵢ² with the best normalization K (or K = 1), ndf = N − 1 (or N), pulls, and `passes_E1` (χ²/ndf ≤ 2). Example on the test table with the `dd` prediction (illustrative numbers, test data):
```json
{"K": 0.528, "K_error": 0.038, "chi2": 12.58, "ndf": 2, "chi2_per_ndf": 6.29,
 "pulls": [-1.91, 2.31, 1.90], "passes_E1": false}
```

### Errors
Arguments that break the input schema (for example `experiment: "CMS"`, or no `table`) are rejected before the tool runs. Every other failure returns a result with `isError: true` and the text `Error executing tool <name>: ` followed by a JSON object, for example:
```json
{"error": "TABLE_NOT_FOUND", "message": "ZEUS has no table named 'Table 9'.",
 "details": {"available": ["Table 1", "Table 2", "..."]}}
```
Error codes: `HEPDATA_UNREACHABLE`, `HEPDATA_FORMAT`, `TABLE_NOT_FOUND`, `EMPTY_TABLE`, `NO_POINTS_AFTER_CUT`, `MISSING_INPUT`, `UNKNOWN_ID`, `MISSING_KINEMATICS`, `TOO_MANY_POINTS`, `OUT_OF_RANGE`, `NUMERICAL_FAILURE`, `UNIT_MISMATCH`, `POINT_MISMATCH`, `ZERO_ERROR`, `TOO_FEW_POINTS`.

## Known failure modes

- **HEPData unreachable** (offline, timeout, firewall): the server uses the cached record if there is one and says so in `source`; otherwise `HEPDATA_UNREACHABLE`. Run once with internet before a demo.
- **HEPData's bot filter (HTTP 403)**: HEPData refuses downloads from clients it does not recognise. Tested on 27 Oct 2026: `curl` and the `python-requests` client were accepted; a custom client name and browser-like names were refused. The server therefore downloads with `requests` and its standard identification. If HEPData still answers 403, the error includes a `hint`: open the record link in a browser (format "YAML") and copy the downloaded file, unchanged (for example `HEPData-ins694372-v1-yaml.tar.gz`), into `hepdata_cache/`. The server then reads it from there.
- **Old HEPData records** (these are from 2004 and 2006) may name variables differently or put W or Q² only in the table description. `get_jpsi_data` lists anything it could not find in `missing` and `notes`; supply it to `predict_jpsi` with `fill_missing`.
- **Real records, checked 27 Oct 2026.** H1 dσ/dt tables at Q² ≥ 2 GeV²: Tables 8, 9, 10 (|t| bins; W only as the range 40–160 GeV, so its centre is used and a note says so) and Table 12 (W bins). ZEUS: Table 11 (|t| bins in several Q² bins, W = 90 GeV) and Tables 13–16 (W bins; Table 16 has |t| > 1.2 GeV², outside `predict_jpsi`). ZEUS Table 17 is an effective Regge trajectory named after dσ/dt; it has no units and is classified `other`, so it cannot be compared by mistake.
- **Only dσ/dt can be compared yet.** σ(W, Q²) tables need the t-integrated prediction (Week 9); `chi2_compare` returns `UNIT_MISMATCH` for them.
- **Slow physics:** about 2 s per point. Large tables must be split (at most 60 points per call). Claude Desktop may show the call as running for up to about 2 minutes.
- **Leading-order normalization is uncertain**, so compare with `free_norm=true` and judge the shape by χ²/ndf. In my first look, the model's t-slope is steeper than typical HERA J/ψ slopes; the real tables will show whether E1 passes.
- **Session memory:** `data_id` and `pred_id` live only while the server runs; restarting the server (or Claude Desktop) clears them.
- **SDK version:** written for the `mcp` 1.x API (`FastMCP`). `mcp` 2.x renamed it, so `requirements.txt` pins `mcp<2`.
