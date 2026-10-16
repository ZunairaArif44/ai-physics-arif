# Week 5: Tool-Augmented Physics Agent with MCP

**Author:** Zunaira Arif

## Reproducing the results

To reproduce the results from scratch: clone the repository, open a terminal in the `week05` folder, and install the dependencies with `python3 -m pip install -r requirements.txt` (this pins `mcp<2`, because version 2 of the MCP SDK renamed `FastMCP` and the code uses the 1.x API). Copy `.env.example` to `.env` and put your Anthropic API key in it; the key is never written in the code, and `.env` is listed in `.gitignore`. Optionally, check the two tools on their own with `python3 mcp_server_week05_arif.py --test` (needs internet access to SIMBAD and arXiv). Then start Jupyter from the same folder (`jupyter notebook week05_arif.ipynb`) and run all cells from top to bottom. You do not need to start the MCP server by hand: the notebook launches `mcp_server_week05_arif.py` as a subprocess over stdio and connects to it automatically, with no path edits needed. The server's log messages are written to `mcp_server.log`.

## Environment

| Component | Version |
|---|---|
| Python | *3.14.7* |
| mcp | *1.30.0* (must be < 2) |
| anthropic | *1.11.0* |
| astroquery | *0.4.11* (≥ 0.4.8, TAP-based SIMBAD) |
| arxiv | *4.0.1* |
| pdg | *2026.0* (PDG 2026 edition, bundled locally) |

## LLM model and caveats

The agent uses Anthropic's `claude-sonnet-5-5`, set in `.env` via `ANTHROPIC_MODEL` (this is also the default). Caveats:

- **Model versions are retired over time.** The course's starter client used `claude-3-5-sonnet-20241022`, which no longer works. If the model above is retired, set `ANTHROPIC_MODEL` to a current model.
- **Runs are not deterministic.** The model may phrase answers differently or call tools in a different order on each run.
- **"Most recent" papers change over time.** Re-running later will return newer arXiv papers.

## Bonus extension: heavy quarkonia

Beyond the required astronomy tasks, the server has a third tool, `query_pdg`, which reads the official Particle Data Group database through the PDG Python API (data: Particle Data Group, 2026 edition, <https://pdg.lbl.gov>). Notebook Section 8 uses it with `search_arxiv` to study the pseudoscalar (η_c, J^PC = 0⁻⁺) and axial-vector (χ_c1, 1⁺⁺) charmonium states related to my thesis research. It includes charmonium sanity checks, such as the J/ψ–η_c hyperfine splitting, and a fourth failure mode: a zero width in the database that really means "not measured".

## Files

- `mcp_server_week05_arif.py`: MCP server with the `query_simbad` and `search_arxiv` tools, plus the bonus `query_pdg` tool
- `week05_arif.ipynb`: agentic loop, logs, plausibility checks, cross-checks, failure tests
- `week05_failures_arif.md`: documented failure modes
- `requirements.txt`, `.env.example`, `.gitignore`

## AI assistance

Claude (Anthropic) was used as a coding assistant to help write and debug the server and notebook, as encouraged in the course. All results, cross-checks and failure observations come from my own runs.
