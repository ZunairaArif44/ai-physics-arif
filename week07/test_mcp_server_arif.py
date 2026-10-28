"""Tests for mcp_server_arif.py (Homework 7), run through a real MCP client session.

Every tool is called through the MCP protocol (in-memory client), with valid and invalid inputs, and each
valid result is checked against the tool's advertised outputSchema. HEPData is replaced by a small archive
in the official HEPData YAML format (schema 1.1.1), so the tests need no internet; set HEPDATA_LIVE=1 to
also run the live test against the real H1 and ZEUS records.

Run:  pytest -v test_mcp_server_arif.py
"""
import io
import json
import os
import sys
import tarfile
from pathlib import Path

import jsonschema
import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mcp_server_arif as server  # noqa: E402
from mcp.shared.memory import create_connected_server_and_client_session  # noqa: E402

pytestmark = pytest.mark.anyio
TOOLS = {"list_jpsi_tables", "get_jpsi_data", "predict_jpsi", "chi2_compare"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


# ----------------------------------------------------------------------------- a HEPData-format archive
KNOWN = [(90.0, 3.2, 0.1), (90.0, 3.2, 0.3), (90.0, 3.2, 0.6)]      # (W, Q2, |t|) of the 'Table 4' points


def _table(indep, dep_name, dep_units, quals, values):
    return {"independent_variables": [indep],
            "dependent_variables": [{"header": {"name": dep_name, "units": dep_units},
                                     "qualifiers": quals, "values": values}]}


@pytest.fixture(scope="session")
def zeus_archive():
    """Tables in the style of old (SPIRES-converted) HERA records:
    Table 1: dsigma/dt vs ABS(T) at Q**2 = 3.2, W = 90 (asymmetric and percentage errors)
    Table 2: sigma vs W at Q**2 = 3.2 (nb, not dsigma/dt)
    Table 3: photoproduction, Q**2 = 0.05 (removed by the Q^2 cut)
    Table 4: dsigma/dt = exactly 2 x my model prediction at KNOWN, 5% errors (tests K and chi^2)."""
    from etac_asym import jpsi
    tvals = [{"low": 0.0, "high": 0.2}, {"low": 0.2, "high": 0.4}, {"low": 0.4, "high": 0.8}]
    t1 = _table({"header": {"name": "ABS(T)", "units": "GEV**2"}, "values": tvals},
                "D(SIG)/DT", "NB/GEV**2",
                [{"name": "RE", "value": "E+ P --> E+ J/PSI P"}, {"name": "Q**2", "value": "3.2", "units": "GEV**2"},
                 {"name": "W", "value": "90.0", "units": "GEV"}],
                [{"value": 120.0, "errors": [{"symerror": 10.0, "label": "stat"},
                                              {"asymerror": {"plus": 8.0, "minus": -6.0}, "label": "sys"}]},
                 {"value": 45.0, "errors": [{"symerror": "10%", "label": "stat"}, {"symerror": 2.0, "label": "sys"}]},
                 {"value": 6.0, "errors": [{"symerror": 1.0, "label": "stat"}, {"symerror": 0.5, "label": "sys"}]}])
    t2 = _table({"header": {"name": "W", "units": "GEV"}, "values": [{"value": 50.0}, {"value": 90.0}]},
                "SIG", "NB", [{"name": "Q**2", "value": "3.2", "units": "GEV**2"}],
                [{"value": 25.0, "errors": [{"symerror": 2.0, "label": "stat"}]},
                 {"value": 35.0, "errors": [{"symerror": 3.0, "label": "stat"}]}])
    t3 = _table({"header": {"name": "ABS(T)", "units": "GEV**2"}, "values": [{"value": 0.1}]},
                "D(SIG)/DT", "NB/GEV**2", [{"name": "Q**2", "value": "0.05"}, {"name": "W", "value": "90"}],
                [{"value": 300.0, "errors": [{"symerror": 20.0, "label": "stat"}]}])
    model = [jpsi.predict(W, Q2, at, model="dd")["dsigma_dt_nb_per_gev2"] for W, Q2, at in KNOWN]
    t4 = {"independent_variables": [
            {"header": {"name": "W", "units": "GEV"}, "values": [{"value": k[0]} for k in KNOWN]},
            {"header": {"name": "Q**2", "units": "GEV**2"}, "values": [{"value": k[1]} for k in KNOWN]},
            {"header": {"name": "|T|", "units": "GEV**2"}, "values": [{"value": k[2]} for k in KNOWN]}],
          "dependent_variables": [{"header": {"name": "DSIG/DT", "units": "NB/GEV**2"},
                                   "values": [{"value": 2 * m, "errors": [{"symerror": 0.05 * 2 * m, "label": "stat"}]}
                                              for m in model]}]}
    sub = [{"comment": "Test archive in HEPData format"}] + [
        {"name": f"Table {i}", "description": d, "keywords": [{"name": "observables", "values": ["DSIG/DT"]}],
         "data_file": f"Table{i}.yaml"}
        for i, d in [(1, "dsigma/dt at Q2 = 3.2 GeV2, W = 90 GeV"), (2, "sigma(gamma* p -> J/psi p) vs W"),
                     (3, "photoproduction dsigma/dt"), (4, "synthetic: 2 x model prediction")]]
    files = {"submission.yaml": yaml.safe_dump_all(sub).encode(),
             "Table1.yaml": yaml.safe_dump(t1).encode(), "Table2.yaml": yaml.safe_dump(t2).encode(),
             "Table3.yaml": yaml.safe_dump(t3).encode(), "Table4.yaml": yaml.safe_dump(t4).encode()}
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(f"HEPData-ins647777-v1-yaml/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue(), model


@pytest.fixture
def offline_cache(tmp_path, monkeypatch, zeus_archive):
    """ZEUS record available only from the local cache (no network)."""
    (tmp_path / "ins647777.archive").write_bytes(zeus_archive[0])
    monkeypatch.setenv("HEPDATA_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("HEPDATA_OFFLINE", "1")
    return tmp_path


async def call(name, args):
    """Call one tool through an MCP client session; return (result, parsed JSON or structured content)."""
    async with create_connected_server_and_client_session(server.mcp) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
        res = await client.call_tool(name, args)
    if res.isError:
        # my tool errors: "Error executing tool <name>: {"error": ...}"; schema violations: a validation message
        text = res.content[0].text
        if '{"error"' in text:
            out = json.loads(text[text.index('{"error"'):])
            assert {"error", "message", "details"} <= set(out)            # the structured error format
            return res, out
        return res, {"error": "VALIDATION", "message": text}
    jsonschema.validate(res.structuredContent, tools[name].outputSchema)      # schema-conforming output
    return res, res.structuredContent


# ============================================================================ valid inputs
async def test_tools_listed_with_input_schemas():
    async with create_connected_server_and_client_session(server.mcp) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert TOOLS <= set(tools)
    get = tools["get_jpsi_data"].inputSchema
    assert set(get["required"]) == {"experiment", "table"}
    assert get["properties"]["experiment"]["enum"] == ["H1", "ZEUS"]
    assert all(tools[n].outputSchema for n in TOOLS)


async def test_list_tables_valid(offline_cache):
    res, out = await call("list_jpsi_tables", {"experiment": "ZEUS"})
    assert not res.isError
    assert out["inspire_id"] == "ins647777" and out["source"].startswith("cache")
    obs = {t["name"]: t["observable"] for t in out["tables"]}
    assert obs["Table 1"] == "dsigma_dt" and obs["Table 2"] == "sigma"


async def test_get_jpsi_data_valid(offline_cache):
    res, out = await call("get_jpsi_data", {"experiment": "ZEUS", "table": "Table 1"})
    assert not res.isError
    assert out["n_points"] == 3 and out["observable"] == "dsigma_dt" and out["units"] == "NB/GEV**2"
    p0, p1 = out["points"][0], out["points"][1]
    assert (p0["W"], p0["Q2"], p0["abs_t"]) == (90.0, 3.2, 0.1)          # bin centre of 0-0.2
    assert p0["bins"]["abs_t"] == [0.0, 0.2]
    assert p0["sys"] == pytest.approx(7.0)                               # asymmetric 8/-6 symmetrised
    assert p0["total_error"] == pytest.approx((10.0**2 + 7.0**2) ** 0.5)
    assert p1["stat"] == pytest.approx(4.5)                              # '10%' of 45


async def test_predict_and_chi2_recover_known_normalization(offline_cache, zeus_archive):
    """Data = 2 x model: chi2_compare must return K = 2 and chi^2 = 0 (passes E1)."""
    _, ds = await call("get_jpsi_data", {"experiment": "ZEUS", "table": "Table 4"})
    res, pred = await call("predict_jpsi", {"data_id": ds["data_id"], "gpd_model": "dd"})
    assert not res.isError and pred["n_points"] == 3
    for p, m in zip(pred["points"], zeus_archive[1]):
        assert p["dsigma_dt_nb_per_gev2"] == pytest.approx(m, rel=1e-10)
    res, chi = await call("chi2_compare", {"data_id": ds["data_id"], "pred_id": pred["pred_id"]})
    assert not res.isError
    assert chi["K"] == pytest.approx(2.0, rel=1e-9) and chi["chi2"] == pytest.approx(0.0, abs=1e-12)
    assert chi["ndf"] == 2 and chi["passes_E1"]


async def test_predict_explicit_points_valid():
    res, out = await call("predict_jpsi", {"points": [{"W": 90.0, "Q2": 10.0, "abs_t": 0.2}], "gpd_model": "ours"})
    assert not res.isError
    p = out["points"][0]
    assert p["dsigma_dt_nb_per_gev2"] > 0
    assert p["sigmaL_over_sigmaT"] == pytest.approx(10.0 / 3.0969**2)


# ============================================================================ invalid inputs (structured errors)
async def test_invalid_experiment_rejected_by_schema():
    res, out = await call("get_jpsi_data", {"experiment": "CMS", "table": "Table 1"})
    assert res.isError and "validation" in out["message"].lower()


async def test_missing_required_parameter():
    res, out = await call("get_jpsi_data", {"experiment": "ZEUS"})
    assert res.isError and "table" in out["message"]


async def test_table_not_found(offline_cache):
    res, out = await call("get_jpsi_data", {"experiment": "ZEUS", "table": "Table 99"})
    assert res.isError and out["error"] == "TABLE_NOT_FOUND"
    assert "Table 1" in out["details"]["available"]


async def test_q2_cut_removes_photoproduction(offline_cache):
    res, out = await call("get_jpsi_data", {"experiment": "ZEUS", "table": "Table 3", "q2_min": 2})
    assert res.isError and out["error"] == "NO_POINTS_AFTER_CUT"


async def test_hepdata_unreachable_without_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("HEPDATA_CACHE_DIR", str(tmp_path / "empty"))
    monkeypatch.setenv("HEPDATA_OFFLINE", "0")
    monkeypatch.setenv("HEPDATA_BASE_URL", "http://127.0.0.1:9")       # nothing listens here
    monkeypatch.setenv("HEPDATA_TIMEOUT", "3")
    res, out = await call("list_jpsi_tables", {"experiment": "H1"})
    assert res.isError and out["error"] == "HEPDATA_UNREACHABLE"
    assert "ins694372" in out["message"]


async def test_cache_fallback_when_network_fails(offline_cache, monkeypatch):
    monkeypatch.setenv("HEPDATA_OFFLINE", "0")
    monkeypatch.setenv("HEPDATA_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("HEPDATA_TIMEOUT", "3")
    res, out = await call("list_jpsi_tables", {"experiment": "ZEUS"})
    assert not res.isError and out["source"].startswith("cache (live request failed")


async def test_browser_download_in_cache(tmp_path, monkeypatch, zeus_archive):
    """A record downloaded in a browser and copied, unchanged, into the cache folder is used."""
    (tmp_path / "HEPData-ins647777-v1-yaml.tar.gz").write_bytes(zeus_archive[0])
    monkeypatch.setenv("HEPDATA_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("HEPDATA_OFFLINE", "1")
    res, out = await call("list_jpsi_tables", {"experiment": "ZEUS"})
    assert not res.isError and out["source"].startswith("browser download HEPData-ins647777-v1-yaml.tar.gz")
    assert len(out["tables"]) == 4


async def test_403_refusal_gives_hint(tmp_path, monkeypatch):
    """HEPData's bot filter answers 403: structured error with a hint, no crash."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Refuse(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(403); self.end_headers(); self.wfile.write(b"Forbidden")

        def log_message(self, *a):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Refuse)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("HEPDATA_CACHE_DIR", str(tmp_path / "empty"))
        monkeypatch.setenv("HEPDATA_OFFLINE", "0")
        monkeypatch.setenv("HEPDATA_BASE_URL", f"http://127.0.0.1:{httpd.server_port}")
        res, out = await call("list_jpsi_tables", {"experiment": "H1"})
    finally:
        httpd.shutdown()
    assert res.isError and out["error"] == "HEPDATA_UNREACHABLE"
    assert "403" in out["details"]["reason"] and "browser" in out["details"]["hint"]


def test_classify_real_hepdata_headers():
    """Headers as they appear in the real H1 (ins694372) and ZEUS (ins647777) records."""
    c = server.classify_observable
    assert c("D(SIG)/DT", "NB/GEV**2") == "dsigma_dt"
    assert c("SIG", "NB") == "sigma"
    assert c("1 + POWER(N=W,YN=DSIG/DT)/4", "") == "other"       # ZEUS Table 17: effective trajectory


async def test_predict_out_of_range():
    res, out = await call("predict_jpsi", {"points": [{"W": 90.0, "Q2": 1.0, "abs_t": 0.2}], "gpd_model": "dd"})
    assert res.isError and out["error"] == "OUT_OF_RANGE"
    assert "Q^2" in out["details"]["points"][0]["reason"]


async def test_predict_missing_input():
    res, out = await call("predict_jpsi", {"gpd_model": "dd"})
    assert res.isError and out["error"] == "MISSING_INPUT"


async def test_chi2_unit_mismatch(offline_cache):
    _, ds = await call("get_jpsi_data", {"experiment": "ZEUS", "table": "Table 2"})
    res, out = await call("chi2_compare", {"data_id": ds["data_id"], "pred_id": "anything"})
    assert res.isError and out["error"] == "UNKNOWN_ID"
    server.PREDICTIONS["dummy"] = {"points": []}
    res, out = await call("chi2_compare", {"data_id": ds["data_id"], "pred_id": "dummy"})
    assert res.isError and out["error"] == "UNIT_MISMATCH"


# ============================================================================ live (optional)
@pytest.mark.skipif(os.environ.get("HEPDATA_LIVE") != "1", reason="set HEPDATA_LIVE=1 to contact hepdata.net")
async def test_live_records(tmp_path, monkeypatch):
    monkeypatch.setenv("HEPDATA_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("HEPDATA_OFFLINE", "0")
    for exp in ("H1", "ZEUS"):
        res, out = await call("list_jpsi_tables", {"experiment": exp})
        assert not res.isError, out
        assert out["source"] == "live" and len(out["tables"]) > 0
        print(exp, [(t["name"], t["observable"], t["qualifiers"][:3]) for t in out["tables"]])
