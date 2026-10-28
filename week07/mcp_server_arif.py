"""jpsi-gpd-server: MCP server for testing gluon-GPD models on HERA J/psi data.

Generative AI in Physics Research, Homework 7 (Zunaira Arif, University of Manitoba).
Project: a Claude agent fits the H1 and ZEUS exclusive J/psi data only through these tools, so that every
physics number comes from tested code (the etac-asym package), never from the language model.

Tools
  list_jpsi_tables(experiment)                      HEPData record -> table names and contents
  get_jpsi_data(experiment, table, q2_min)          HEPData table -> cleaned data points + data_id
  predict_jpsi(data_id | points, gpd_model, ...)    etac-asym -> predicted dsigma/dt at those points + pred_id
  chi2_compare(data_id, pred_id, free_norm)         best normalization K, chi^2, ndf, pulls

Every tool reports failures as a structured error (JSON with "error", "message", "details") instead of
crashing; the MCP client receives it as a tool result with isError = true.

Run (stdio transport):  python mcp_server_arif.py
Environment variables (all optional):
  HEPDATA_BASE_URL   default https://www.hepdata.net
  HEPDATA_CACHE_DIR  default ./hepdata_cache next to this file
  HEPDATA_OFFLINE    "1": never contact HEPData, use only the cache
  HEPDATA_TIMEOUT    seconds for one HEPData request, default 30

Downloads use the `requests` library with its standard identification. HEPData's bot filter refuses
unrecognised clients (HTTP 403; tested 27 Oct 2026: curl and python-requests accepted, a custom
"jpsi-gpd-server" name and browser-like names refused). If HEPData still refuses, download the record in a
browser ("YAML" format) and put the file, unchanged, into the cache folder: the server also reads a file
named like HEPData-ins694372-v1-yaml.tar.gz there.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import math
import os
import re
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Annotated, Any, Literal, Optional

import requests
import yaml
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("jpsi-gpd-server")

mcp = FastMCP("jpsi-gpd-server")

HERE = Path(__file__).resolve().parent
RECORDS = {
    "H1": dict(inspire="ins694372",
               reference="H1 Collaboration, Elastic J/psi production at HERA, Eur. Phys. J. C 46 (2006) 585, "
                         "arXiv:hep-ex/0510016"),
    "ZEUS": dict(inspire="ins647777",
                 reference="ZEUS Collaboration, Exclusive electroproduction of J/psi mesons at HERA, "
                           "Nucl. Phys. B 695 (2004) 3, arXiv:hep-ex/0404008"),
}
MAX_POINTS = 60                      # about 2 s of physics per point
MAX_ARCHIVE_BYTES = 50_000_000

# in-memory session store: large arrays stay in the server and are referred to by id
DATASETS: dict[str, dict] = {}
PREDICTIONS: dict[str, dict] = {}
_RECORD_MEMO: dict[tuple[str, str], list[dict]] = {}


# ============================================================================ structured errors
def fail(code: str, message: str, **details: Any) -> None:
    """Raise a tool error whose text is a JSON object; the client sees isError = true."""
    payload = {"error": code, "message": message, "details": details}
    log.warning("tool error %s: %s", code, message)
    raise ToolError(json.dumps(payload))


def log_call(tool: str, args: dict, result: str, t0: float) -> None:
    """Call log (stderr; Claude Desktop keeps it in ~/Library/Logs/Claude/mcp-server-<name>.log)."""
    log.info("CALL %s %s -> %s (%.2f s)", tool, json.dumps(args, default=str), result, time.time() - t0)


# ============================================================================ output schemas
class TableSummary(BaseModel):
    name: str
    description: str
    observable: str = Field(description="dsigma_dt, sigma, ratio, other or mixed (guessed from the headers)")
    dependent: list[str] = Field(description="dependent variables as 'NAME [UNITS]'")
    independent: list[str] = Field(description="independent variables as 'NAME [UNITS]'")
    qualifiers: list[str] = Field(description="distinct qualifiers as 'NAME = VALUE'")
    n_values: int


class RecordSummary(BaseModel):
    experiment: str
    inspire_id: str
    reference: str
    record_url: str
    source: str = Field(description="'live' or 'cache ...'")
    tables: list[TableSummary]


class DataPoint(BaseModel):
    index: int
    W: Optional[float] = Field(None, description="GeV (bin centre if binned)")
    Q2: Optional[float] = Field(None, description="GeV^2 (bin centre if binned)")
    abs_t: Optional[float] = Field(None, description="|t| in GeV^2 (bin centre if binned)")
    bins: dict[str, list[float]] = Field(default_factory=dict, description="bin edges [low, high] by variable")
    value: float
    stat: float
    sys: float
    total_error: float = Field(description="stat and sys in quadrature (normalization errors excluded)")
    norm_error: float = 0.0
    units: str
    observable: str
    missing: list[str] = Field(default_factory=list, description="kinematic variables not found in the table")


class DataSet(BaseModel):
    data_id: str
    experiment: str
    table: str
    description: str
    observable: str
    units: str
    source: str
    record_url: str
    n_points: int
    n_dropped_q2: int
    points: list[DataPoint]
    notes: list[str]


class PredPoint(BaseModel):
    index: int
    W: float
    Q2: float
    abs_t: float
    x_B: float
    xi: float
    dsigma_dt_nb_per_gev2: float
    sigmaL_over_sigmaT: float


class Prediction(BaseModel):
    pred_id: str
    data_id: Optional[str]
    gpd_model: str
    scale: str
    epsilon: float
    units: str = "nb/GeV^2"
    n_points: int
    seconds: float
    points: list[PredPoint]
    notes: list[str]


class Chi2Result(BaseModel):
    data_id: str
    pred_id: str
    free_norm: bool
    K: float = Field(description="best normalization (1 if free_norm is false)")
    K_error: float
    chi2: float
    ndf: int
    chi2_per_ndf: float
    pulls: list[float] = Field(description="(data - K prediction)/error for each point")
    passes_E1: bool = Field(description="chi2/ndf <= 2, the project's criterion E1")


class Kinematics(BaseModel):
    W: float = Field(description="photon-proton energy W in GeV")
    Q2: float = Field(description="photon virtuality Q^2 in GeV^2")
    abs_t: float = Field(description="|t| in GeV^2")


class Fill(BaseModel):
    W: Optional[float] = Field(None, description="use this W (GeV) where the table gives none")
    Q2: Optional[float] = Field(None, description="use this Q^2 (GeV^2) where the table gives none")


# ============================================================================ HEPData access
def _config() -> dict:
    return dict(base=os.environ.get("HEPDATA_BASE_URL", "https://www.hepdata.net").rstrip("/"),
                cache=Path(os.environ.get("HEPDATA_CACHE_DIR", HERE / "hepdata_cache")),
                offline=os.environ.get("HEPDATA_OFFLINE", "0") == "1",
                timeout=float(os.environ.get("HEPDATA_TIMEOUT", "30")))


def _is_archive(data: bytes) -> bool:
    return data[:2] == b"\x1f\x8b" or data[:2] == b"PK" or data[257:262] == b"ustar"


def fetch_archive(experiment: str) -> tuple[bytes, str]:
    """Return the record's YAML archive and where it came from; fall back to the cache on any failure."""
    cfg = _config()
    ins = RECORDS[experiment]["inspire"]
    cfg["cache"].mkdir(parents=True, exist_ok=True)
    cached = cfg["cache"] / f"{ins}.archive"
    url = f"{cfg['base']}/record/{ins}?format=yaml"

    def from_cache() -> tuple[bytes, str] | None:
        """The server's own cached copy, or a record the user downloaded in a browser and copied here."""
        if cached.exists():
            return cached.read_bytes(), "cache"
        for f in sorted(cfg["cache"].glob(f"HEPData-{ins}-*.tar.gz"), reverse=True):   # newest version first
            data = f.read_bytes()
            if _is_archive(data):
                return data, f"browser download {f.name}"
        return None

    if cfg["offline"]:
        hit = from_cache()
        if hit:
            return hit[0], f"{hit[1]} (offline mode)"
        fail("HEPDATA_UNREACHABLE", f"Offline mode and no cached copy of {ins}.",
             cache_dir=str(cfg["cache"]), hint="Run once with internet access (HEPDATA_OFFLINE unset).")
    try:
        data = b""
        with requests.get(url, timeout=cfg["timeout"], stream=True) as r:
            r.raise_for_status()
            for chunk in r.iter_content(chunk_size=1 << 16):
                data += chunk
                if len(data) > MAX_ARCHIVE_BYTES:
                    raise ValueError("archive larger than 50 MB")
        if not _is_archive(data):
            raise ValueError("HEPData did not return an archive (got HTML or JSON)")
        cached.write_bytes(data)
        (cfg["cache"] / f"{ins}.json").write_text(json.dumps({"url": url, "fetched": time.strftime("%Y-%m-%d %H:%M:%S")}))
        return data, "live"
    except (requests.RequestException, OSError, ValueError) as exc:
        reason = f"{type(exc).__name__}: {exc}"
        hit = from_cache()
        if hit:
            return hit[0], f"{hit[1]} (live request failed: {reason})"
        details = dict(url=url, reason=reason, timeout_s=cfg["timeout"])
        if isinstance(exc, requests.HTTPError) and exc.response is not None and exc.response.status_code == 403:
            details["hint"] = (f"HEPData's bot filter refused the download. Open {url} in a browser and copy the "
                               f"downloaded file, unchanged, into {cfg['cache']}.")
        fail("HEPDATA_UNREACHABLE", f"Could not download {ins} from HEPData and no cached copy exists.", **details)


def read_archive(data: bytes) -> dict[str, bytes]:
    """Files in a .tar(.gz) or .zip archive, by base name, read in memory (nothing is extracted to disk)."""
    files: dict[str, bytes] = {}
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if not n.endswith("/"):
                    files[os.path.basename(n)] = z.read(n)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as t:
            for m in t.getmembers():
                if m.isfile():
                    f = t.extractfile(m)
                    if f is not None:
                        files[os.path.basename(m.name)] = f.read()
    return files


def load_record(experiment: str) -> tuple[list[dict], str]:
    data, source = fetch_archive(experiment)
    key = (experiment, hashlib.sha1(data).hexdigest())
    if key not in _RECORD_MEMO:
        try:
            files = read_archive(data)
            sub = files.get("submission.yaml")
            if sub is None:
                raise ValueError("submission.yaml not found in the archive")
            Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
            tables = []
            for doc in yaml.load_all(sub, Loader=Loader):
                if not isinstance(doc, dict) or "data_file" not in doc:
                    continue
                fname = os.path.basename(doc["data_file"])
                if fname not in files:
                    raise ValueError(f"data file {fname} listed in submission.yaml is missing")
                tables.append(dict(name=str(doc.get("name", fname)), description=str(doc.get("description", "")),
                                   data=yaml.load(files[fname], Loader=Loader)))
        except (tarfile.TarError, zipfile.BadZipFile, yaml.YAMLError, ValueError) as exc:
            fail("HEPDATA_FORMAT", f"Could not read the HEPData archive for {experiment}.",
                 reason=f"{type(exc).__name__}: {exc}", source=source)
        _RECORD_MEMO[key] = tables
    return _RECORD_MEMO[key], source


# ============================================================================ table parsing
_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def parse_number(v: Any) -> tuple[Optional[float], Optional[list[float]]]:
    """Centre and optional [low, high] from a number, '3.2', '3.2 GeV', '2-5', '2 TO 5'."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v), None
    if v is None:
        return None, None
    s = str(v).strip()
    m = re.match(rf"^\s*({_NUM})\s*(?:-|TO|to|\.\.)\s*(\d+\.?\d*(?:[eE][-+]?\d+)?)\b", s)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        if hi > lo:
            return round(0.5 * (lo + hi), 12), [lo, hi]
    m = re.search(_NUM, s)
    return (float(m.group(0)), None) if m else (None, None)


def classify_variable(name: str) -> Optional[str]:
    n = name.upper().replace(" ", "")
    if n.startswith(("Q**2", "Q^2", "Q2")):
        return "Q2"
    if n == "W" or n.startswith(("W(", "W_", "W[", "WGAMMA", "W**", "W[GEV]")):
        return "W"
    if n in ("T", "-T", "|T|", "ABS(T)", "MOD(T)") or n.startswith(("|T|", "ABS(T)", "-T(", "T(", "MOD(T)")):
        return "t"
    return None


def classify_observable(name: str, units: str) -> str:
    n, u = name.upper().replace(" ", ""), units.upper().replace(" ", "")
    per_t = u.endswith(("/GEV**2", "/GEV2", "/GEV^2")) and u.split("/")[0] in _TO_NB
    if per_t:
        return "dsigma_dt"
    if "/DT" in n or "DSIG/D|T|" in n or "DSIG/DABS(T)" in n:
        # named after dsigma/dt but without cross-section units: a derived quantity, e.g. the ZEUS effective
        # trajectory '1 + POWER(N=W,YN=DSIG/DT)/4' (no units) -- not comparable with a cross section
        return "dsigma_dt" if not u and n.startswith(("D(SIG)/DT", "DSIG/DT", "DSIGMA/DT")) else "other"
    if u in ("NB", "PB", "MUB", "UB", "MB", "FB"):
        return "sigma"
    if n.startswith(("R", "SIG(L)/SIG(T)", "SIGL/SIGT", "SIG_L/SIG_T")):
        return "ratio"
    return "other"


_TO_NB = {"NB": 1.0, "PB": 1e-3, "FB": 1e-6, "MUB": 1e3, "UB": 1e3, "MB": 1e6}


def to_nb_per_gev2(units: str) -> Optional[float]:
    """Factor converting a dsigma/dt unit such as 'NB/GEV**2' to nb/GeV^2, or None."""
    u = units.upper().replace(" ", "")
    m = re.match(r"^(NB|PB|FB|MUB|UB|MB)/GEV(\*\*2|\^2|2)$", u)
    return _TO_NB[m.group(1)] if m else None


def _err(x: Any, central: float) -> float:
    if isinstance(x, str) and x.strip().endswith("%"):
        return abs(float(x.strip()[:-1])) / 100.0 * abs(central)
    return abs(float(x))


def split_errors(errors: list[dict], central: float) -> tuple[float, float, float]:
    """(stat, sys, norm) from a HEPData error list; asymmetric errors are symmetrised (mean of |plus|, |minus|)."""
    stat2 = sys2 = norm2 = 0.0
    for i, e in enumerate(errors or []):
        if "symerror" in e:
            val = _err(e["symerror"], central)
        else:
            a = e.get("asymerror", {})
            val = 0.5 * (_err(a.get("plus", 0), central) + _err(a.get("minus", 0), central))
        label = str(e.get("label", "")).lower()
        if "norm" in label or "lumi" in label:
            norm2 += val**2
        elif "stat" in label or (not label and i == 0):
            stat2 += val**2
        else:
            sys2 += val**2
    return math.sqrt(stat2), math.sqrt(sys2), math.sqrt(norm2)


def summarize_table(t: dict) -> TableSummary:
    d = t["data"] or {}
    dep, ind, quals, obs, nval = [], [], [], set(), 0
    for v in d.get("independent_variables", []):
        h = v.get("header", {})
        ind.append(f"{h.get('name', '?')} [{h.get('units', '')}]")
    for v in d.get("dependent_variables", []):
        h = v.get("header", {})
        dep.append(f"{h.get('name', '?')} [{h.get('units', '')}]")
        obs.add(classify_observable(str(h.get("name", "")), str(h.get("units", ""))))
        nval += len(v.get("values", []))
        for q in v.get("qualifiers", []) or []:
            s = f"{q.get('name')} = {q.get('value')}" + (f" {q['units']}" if q.get("units") else "")
            if s not in quals:
                quals.append(s)
    return TableSummary(name=t["name"], description=t["description"][:500],
                        observable=obs.pop() if len(obs) == 1 else ("mixed" if obs else "other"),
                        dependent=dep, independent=ind, qualifiers=quals[:20], n_values=nval)


def table_points(t: dict) -> list[DataPoint]:
    d = t["data"] or {}
    indep = d.get("independent_variables", [])
    pts: list[DataPoint] = []
    for dv in d.get("dependent_variables", []):
        h = dv.get("header", {})
        name, units = str(h.get("name", "")), str(h.get("units", ""))
        obs = classify_observable(name, units)
        qual = {}
        for q in dv.get("qualifiers", []) or []:
            kind = classify_variable(str(q.get("name", "")))
            if kind:
                qual[kind] = parse_number(q.get("value"))
        for row, val in enumerate(dv.get("values", [])):
            central, _ = parse_number(val.get("value"))
            if central is None:          # '-' or missing entries in old tables
                continue
            kin: dict[str, Optional[float]] = {"W": None, "Q2": None, "t": None}
            bins: dict[str, list[float]] = {}
            for kind, (c, b) in qual.items():
                kin[kind] = c
                if b:
                    bins[kind] = b
            for iv in indep:
                kind = classify_variable(str(iv.get("header", {}).get("name", "")))
                vals = iv.get("values", [])
                if kind and row < len(vals):
                    x = vals[row]
                    if "low" in x and "high" in x:
                        lo, hi = float(x["low"]), float(x["high"])
                        kin[kind] = float(x["value"]) if "value" in x else round(0.5 * (lo + hi), 12)
                        bins[kind] = [lo, hi]
                    else:
                        kin[kind] = parse_number(x.get("value"))[0]
            if kin["t"] is not None:
                kin["t"] = abs(kin["t"])
                if "t" in bins:
                    bins["abs_t"] = sorted(abs(b) for b in bins.pop("t"))
            stat, sys_, norm = split_errors(val.get("errors", []), central)
            pts.append(DataPoint(index=len(pts), W=kin["W"], Q2=kin["Q2"], abs_t=kin["t"], bins=bins,
                                 value=central, stat=stat, sys=sys_, total_error=math.hypot(stat, sys_),
                                 norm_error=norm, units=units, observable=obs,
                                 missing=[k if k != "t" else "abs_t" for k, v in kin.items() if v is None]))
    return pts


def _find_table(tables: list[dict], name: str) -> Optional[dict]:
    norm = lambda s: re.sub(r"\s+", "", s).lower()
    for t in tables:
        if norm(t["name"]) == norm(name):
            return t
    return None


# ============================================================================ tools
Experiment = Annotated[Literal["H1", "ZEUS"], Field(description="HERA experiment")]


@mcp.tool()
def list_jpsi_tables(experiment: Experiment) -> RecordSummary:
    """List the data tables in the HEPData record of the H1 or ZEUS exclusive J/psi measurement,
    with each table's description, variables and qualifiers (such as Q^2 or W bins).
    Use this first to choose a table for get_jpsi_data."""
    t0 = time.time()
    tables, source = load_record(experiment)
    rec = RECORDS[experiment]
    log_call("list_jpsi_tables", {"experiment": experiment}, f"{len(tables)} tables, source={source}", t0)
    return RecordSummary(experiment=experiment, inspire_id=rec["inspire"], reference=rec["reference"],
                         record_url=f"https://www.hepdata.net/record/{rec['inspire']}", source=source,
                         tables=[summarize_table(t) for t in tables])


@mcp.tool()
def get_jpsi_data(
    experiment: Experiment,
    table: Annotated[str, Field(min_length=1, description="table name exactly as listed, e.g. 'Table 3'")],
    q2_min: Annotated[float, Field(ge=0.0, le=100.0, description="drop points with Q^2 below this (GeV^2)")] = 2.0,
) -> DataSet:
    """Fetch one table of the H1 or ZEUS exclusive J/psi measurement from HEPData (cached locally),
    clean it (bin centres, |t|, stat and sys errors in quadrature, Q^2 cut) and keep it under a data_id
    for predict_jpsi and chi2_compare."""
    t0 = time.time()
    tables, source = load_record(experiment)
    t = _find_table(tables, table)
    if t is None:
        fail("TABLE_NOT_FOUND", f"{experiment} has no table named '{table}'.",
             available=[x["name"] for x in tables])
    pts = table_points(t)
    if not pts:
        fail("EMPTY_TABLE", f"Table '{table}' contains no numerical values.")
    kept = [p for p in pts if p.Q2 is None or p.Q2 >= q2_min]
    dropped = len(pts) - len(kept)
    for i, p in enumerate(kept):
        p.index = i
    if not kept:
        fail("NO_POINTS_AFTER_CUT", f"All {len(pts)} points have Q^2 < {q2_min} GeV^2.",
             q2_values=sorted({p.Q2 for p in pts if p.Q2 is not None}))
    obs = {p.observable for p in kept}
    units = {p.units for p in kept}
    notes = []
    if any(p.missing for p in kept):
        miss = sorted({m for p in kept for m in p.missing})
        notes.append(f"Kinematic variables not given in the table: {', '.join(miss)}. "
                     "Read them from the table description and pass them to predict_jpsi as fill_missing.")
    if any(p.Q2 is None for p in kept):
        notes.append("Q^2 not found, so the Q^2 cut could not be applied to every point.")
    wide = sorted({tuple(p.bins["W"]) for p in kept if p.bins and "W" in p.bins})
    if wide:
        notes.append("W is given only as a range (" + ", ".join(f"{a:g}-{b:g} GeV" for a, b in wide) + "); its centre is "
                     "used. The measurement's mean W may differ (see the paper); the shape in |t| is barely affected and "
                     "a free normalization K absorbs the rest.")
    n_far = sum(1 for p in kept if p.abs_t is not None and p.abs_t > 1.2)
    if n_far:
        notes.append(f"{n_far} point(s) have |t| > 1.2 GeV^2, outside the range of predict_jpsi; leave them out "
                     "(predict_jpsi with explicit points, or a comparison restricted to the other points).")
    data_id = f"{experiment}:{t['name']}:q2>={q2_min:g}"
    ds = DataSet(data_id=data_id, experiment=experiment, table=t["name"], description=t["description"][:500],
                 observable=obs.pop() if len(obs) == 1 else "mixed", units=units.pop() if len(units) == 1 else "mixed",
                 source=source, record_url=f"https://www.hepdata.net/record/{RECORDS[experiment]['inspire']}",
                 n_points=len(kept), n_dropped_q2=dropped, points=kept, notes=notes)
    DATASETS[data_id] = ds.model_dump()
    log_call("get_jpsi_data", {"experiment": experiment, "table": table, "q2_min": q2_min},
             f"{data_id}: {len(kept)} points ({dropped} dropped), source={source}", t0)
    return ds


@mcp.tool()
def predict_jpsi(
    gpd_model: Annotated[Literal["ours", "dd"], Field(description="'ours': reciprocal-Gamma + Shuvaev; 'dd': double distribution")],
    data_id: Annotated[Optional[str], Field(description="predict at the points of this data set")] = None,
    points: Annotated[Optional[list[Kinematics]], Field(description="or give the points explicitly", max_length=MAX_POINTS)] = None,
    scale: Annotated[Literal["QM", "QM4"], Field(description="mu_F^2 = Q^2+M^2 ('QM') or (Q^2+M^2)/4 ('QM4')")] = "QM",
    epsilon: Annotated[float, Field(ge=0.0, le=1.0, description="photon polarization parameter in sigma_T + eps sigma_L")] = 1.0,
    fill_missing: Annotated[Optional[Fill], Field(description="W or Q^2 to use where the data table gives none")] = None,
) -> Prediction:
    """Predict the exclusive J/psi cross section dsigma_T/dt + eps dsigma_L/dt (nb/GeV^2) from my gluon-GPD
    code (etac-asym, leading order) at the points of a data set or at explicit points. Takes about 2 s per
    point; at most 60 points per call."""
    from etac_asym import jpsi                     # imported here so that the data tools work without it

    if (data_id is None) == (points is None):
        fail("MISSING_INPUT", "Give exactly one of data_id or points.",
             data_id_given=data_id is not None, points_given=points is not None)
    if data_id is not None:
        if data_id not in DATASETS:
            fail("UNKNOWN_ID", f"No data set '{data_id}' in this session; call get_jpsi_data first.",
                 known=list(DATASETS))
        kin = []
        for p in DATASETS[data_id]["points"]:
            W = p["W"] if p["W"] is not None else (fill_missing.W if fill_missing else None)
            Q2 = p["Q2"] if p["Q2"] is not None else (fill_missing.Q2 if fill_missing else None)
            if W is None or Q2 is None or p["abs_t"] is None:
                fail("MISSING_KINEMATICS", f"Point {p['index']} of {data_id} lacks W, Q^2 or |t|.",
                     point=p["index"], missing=p["missing"], hint="Pass fill_missing with W and/or Q2.")
            kin.append((W, Q2, p["abs_t"]))
    else:
        if not points:
            fail("MISSING_INPUT", "points is empty.")
        kin = [(k.W, k.Q2, k.abs_t) for k in points]
    if len(kin) > MAX_POINTS:
        fail("TOO_MANY_POINTS", f"{len(kin)} points; at most {MAX_POINTS} per call.", n_points=len(kin))
    bad = []
    for i, (W, Q2, at) in enumerate(kin):
        try:
            jpsi.check_point(W, Q2, at)
        except jpsi.OutOfRange as exc:
            bad.append({"index": i, "W": W, "Q2": Q2, "abs_t": at, "reason": str(exc)})
    if bad:
        fail("OUT_OF_RANGE", f"{len(bad)} point(s) are outside the range of the leading-order description.",
             points=bad[:10], valid_range=dict(Q2_min=jpsi.Q2_MIN, abs_t_max=jpsi.ABS_T_MAX, W_GeV=[jpsi.W_MIN, jpsi.W_MAX]))
    t0 = time.time()
    out = []
    for i, (W, Q2, at) in enumerate(kin):
        r = jpsi.predict(W, Q2, at, model=gpd_model, scale=scale, eps=epsilon)
        if not math.isfinite(r["dsigma_dt_nb_per_gev2"]):
            fail("NUMERICAL_FAILURE", f"Non-finite prediction at point {i}.", point=i)
        out.append(PredPoint(index=i, W=W, Q2=Q2, abs_t=at, x_B=r["x_B"], xi=r["xi"],
                             dsigma_dt_nb_per_gev2=r["dsigma_dt_nb_per_gev2"], sigmaL_over_sigmaT=r["sigmaL_over_sigmaT"]))
    if data_id is not None:
        pred_id = f"pred|{data_id}|{gpd_model}|{scale}|eps={epsilon:g}"
    else:
        h = hashlib.sha1(json.dumps([[round(x, 6) for x in k] for k in kin]).encode()).hexdigest()[:8]
        pred_id = f"pred|points-{h}|{gpd_model}|{scale}|eps={epsilon:g}"
    pred = Prediction(pred_id=pred_id, data_id=data_id, gpd_model=gpd_model, scale=scale, epsilon=epsilon,
                      n_points=len(out), seconds=round(time.time() - t0, 2), points=out,
                      notes=["Leading-order gluon-GPD prediction; the overall size is uncertain, so compare shapes "
                             "with chi2_compare(free_norm=true).",
                             "Kernel-to-cross-section step verified against the Ryskin limit (etac-asym tests)."])
    PREDICTIONS[pred_id] = pred.model_dump()
    log_call("predict_jpsi", {"data_id": data_id, "n_points": len(kin), "gpd_model": gpd_model, "scale": scale,
                              "epsilon": epsilon}, f"{pred_id}", t0)
    return pred


@mcp.tool()
def chi2_compare(
    data_id: Annotated[str, Field(min_length=1, description="from get_jpsi_data")],
    pred_id: Annotated[str, Field(min_length=1, description="from predict_jpsi, made at the same points")],
    free_norm: Annotated[bool, Field(description="fit one overall normalization K (true) or fix K = 1")] = True,
) -> Chi2Result:
    """Compare a data set with a prediction: chi^2 = sum (d_i - K T_i)^2 / delta_i^2 with the best K,
    ndf = N - 1 (or N if K is fixed), pulls, and whether chi^2/ndf <= 2."""
    if data_id not in DATASETS:
        fail("UNKNOWN_ID", f"No data set '{data_id}' in this session.", known=list(DATASETS))
    if pred_id not in PREDICTIONS:
        fail("UNKNOWN_ID", f"No prediction '{pred_id}' in this session.", known=list(PREDICTIONS))
    ds, pr = DATASETS[data_id], PREDICTIONS[pred_id]
    if ds["observable"] != "dsigma_dt":
        fail("UNIT_MISMATCH", f"{data_id} holds '{ds['observable']}' in {ds['units']}; predictions are dsigma/dt "
             "in nb/GeV^2. (sigma(W, Q^2) needs the t-integrated prediction, planned for Week 9.)")
    f = to_nb_per_gev2(ds["units"])
    if f is None:
        fail("UNIT_MISMATCH", f"Cannot convert data units '{ds['units']}' to nb/GeV^2.")
    dp, tp = ds["points"], pr["points"]
    if len(dp) != len(tp) or any(abs(a["abs_t"] - b["abs_t"]) > 1e-9 or
                                 (a["Q2"] is not None and abs(a["Q2"] - b["Q2"]) > 1e-9) for a, b in zip(dp, tp)):
        fail("POINT_MISMATCH", "The prediction was not made at the data points; call predict_jpsi with this data_id.",
             n_data=len(dp), n_pred=len(tp))
    d = [f * p["value"] for p in dp]
    s = [f * p["total_error"] for p in dp]
    T = [p["dsigma_dt_nb_per_gev2"] for p in tp]
    zero = [i for i, e in enumerate(s) if e <= 0]
    if zero:
        fail("ZERO_ERROR", "Some data points have zero uncertainty, so chi^2 is undefined.", points=zero)
    if free_norm:
        A = sum(Ti**2 / si**2 for Ti, si in zip(T, s))
        K = sum(di * Ti / si**2 for di, Ti, si in zip(d, T, s)) / A
        K_err, ndf = 1 / math.sqrt(A), len(d) - 1
    else:
        K, K_err, ndf = 1.0, 0.0, len(d)
    if ndf < 1:
        fail("TOO_FEW_POINTS", "Need at least 2 points to fit a normalization (1 if K is fixed).", n_points=len(d))
    pulls = [(di - K * Ti) / si for di, Ti, si in zip(d, T, s)]
    chi2 = sum(p**2 for p in pulls)
    log.info("CALL chi2_compare %s -> K=%.4g chi2=%.4g ndf=%d", json.dumps([data_id, pred_id, free_norm]), K, chi2, ndf)
    return Chi2Result(data_id=data_id, pred_id=pred_id, free_norm=free_norm, K=K, K_error=K_err, chi2=chi2,
                      ndf=ndf, chi2_per_ndf=chi2 / ndf, pulls=pulls, passes_E1=chi2 / ndf <= 2.0)


if __name__ == "__main__":
    mcp.run()          # stdio transport
