"""Data ingestion layer for the J/psi gluon-GPD project (Homework 9, instrumented in Homework 10).

Zunaira Arif, University of Manitoba. Course: Generative AI in Physics Research.

What this module does
---------------------
1. Fetches data from two external sources:
   * HEPData REST API: the H1 (INSPIRE 694372) and ZEUS (INSPIRE 647777)
     measurements of exclusive J/psi electroproduction, as YAML archives.
   * INSPIRE-HEP REST API: publication metadata for the same two papers
     (title, arXiv id, DOI, journal reference).
2. Normalizes units and identifiers to one internal schema:
   * cross sections in nb/GeV^2 (pb and ub are converted);
   * |t|, Q^2 in GeV^2 and W in GeV (MeV is converted);
   * identifiers as "inspire:<id>", bare arXiv ids, lower-case DOIs.
3. Caches every raw API response and the normalized tables in one SQLite
   file (``cache_arif.sqlite``), so a second run makes no API call. It also
   exports the tables to parquet files when pyarrow is installed.
4. Handles two failure modes:
   * timeouts, dropped connections, rate limits (HTTP 429) and server errors
     (5xx) are retried with tenacity: exponential backoff with jitter,
     3 retries (4 attempts);
   * missing or null fields are logged with their source URL and replaced by
     a documented sentinel (``SENTINELS``), never by 0.
5. Writes ``provenance_arif.json``: for each dataset the source URL, access
   timestamp, source version, raw-file SHA-256 and every transformation.
6. (Homework 10) Logs every tool call as one structured JSON line, through
   ``observability_arif.logged_tool``: HTTP requests, cache look-ups, the ingestion
   of each source, the whole run, and every tool call made by the AI agent.
   Retries and missing fields are logged as JSON events too.

Run
---
    python data_pipeline_arif.py              # fetch (or reuse the cache), normalize, write provenance
    python data_pipeline_arif.py --refresh    # ignore the cache and download again
    python data_pipeline_arif.py --offline    # never touch the network; cache only
    python data_pipeline_arif.py --log logs/pipeline.jsonl   # JSON log file (default: logs/pipeline_<time>.jsonl)

Environment variables (all optional): HEPDATA_BASE_URL, INSPIRE_BASE_URL
(used by the tests to point at a local stand-in server).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import math
import os
import platform
import re
import sqlite3
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
import yaml
from tenacity import (retry, retry_if_exception, stop_after_attempt, wait_exponential,
                      wait_random)

from observability_arif import log_event, logged_tool, setup_json_logging

PIPELINE_VERSION = "1.1.0"
HERE = Path(__file__).resolve().parent
DEFAULT_CACHE = HERE / "cache_arif.sqlite"
DEFAULT_PROVENANCE = HERE / "provenance_arif.json"

HEPDATA_BASE = os.environ.get("HEPDATA_BASE_URL", "https://www.hepdata.net").rstrip("/")
INSPIRE_BASE = os.environ.get("INSPIRE_BASE_URL", "https://inspirehep.net").rstrip("/")
INSPIRE_FIELDS = "titles,arxiv_eprints,dois,publication_info,collaborations,control_number"
TIMEOUT_S = (10, 60)                 # (connect, read) seconds for one HTTP request

M_JPSI = 3.0969                      # GeV, PDG
M_P = 0.93827                        # GeV, PDG

# Which records and tables are ingested.
RECORDS = {"H1": 694372, "ZEUS": 647777}
DSIGMA_TABLES = {"H1": ["Table 8", "Table 9", "Table 10", "Table 12"],
                 "ZEUS": ["Table 11", "Table 13", "Table 14", "Table 15", "Table 16"]}
SLOPE_TABLES = {"H1": ["Table 13"]}  # published t-slopes b(W), used as a reference

# Documented sentinel values for missing or null fields.
SENTINELS = {
    "numeric": float("nan"),         # NaN propagates through arithmetic, so it cannot hide in a sum
    "text": "UNKNOWN",              # for identifiers and titles
}

log = logging.getLogger("pipeline")
MISSING: list[dict] = []             # every missing field met during one run (goes into provenance)


# --------------------------------------------------------------------------------------------
# 1. Fetching with retries and a SQLite cache
# --------------------------------------------------------------------------------------------

class SourceUnavailable(RuntimeError):
    """Raised when a source cannot be reached and no cached copy exists."""


def is_transient(exc: BaseException) -> bool:
    """Return True for errors that waiting can fix.

    Retried: timeouts, dropped connections, HTTP 429 (rate limit) and 5xx (server errors).
    Not retried: HTTP 400/401/403/404 and malformed content, which waiting cannot fix.
    """
    if isinstance(exc, (requests.Timeout, requests.ConnectionError)):
        return True
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code in (429, 500, 502, 503, 504)
    return False


def _log_retry(state) -> None:
    """tenacity ``before_sleep`` callback: log the failed attempt and the coming wait (also as JSON)."""
    exc = state.outcome.exception()
    log_event("retry", f"attempt {state.attempt_number} failed ({type(exc).__name__}: {str(exc)[:80]}); "
              f"retrying in {state.next_action.sleep:.1f} s", logging.WARNING, tool=state.fn.__name__,
              attempt=state.attempt_number, error=f"{type(exc).__name__}: {str(exc)[:200]}",
              wait_s=round(state.next_action.sleep, 3))


@retry(stop=stop_after_attempt(4),                                   # 1 try + 3 retries
       wait=wait_exponential(multiplier=1, min=1, max=16) + wait_random(0, 1),
       retry=retry_if_exception(is_transient),
       before_sleep=_log_retry,
       reraise=True)
@logged_tool("http_get", summary=lambda r: dict(final_url=r.url, http_status=r.status_code,
                                                content_type=r.headers.get("content-type", ""),
                                                bytes=len(r.content)))
def http_get(url: str, accept: str | None = None) -> requests.Response:
    """GET ``url`` with a timeout; raise ``requests.HTTPError`` for 4xx/5xx answers.

    Uses the standard ``python-requests`` client identification, which HEPData's bot
    filter accepts (a custom client name was refused with 403 in Week 7).
    """
    headers = {"Accept": accept} if accept else {}
    response = requests.get(url, timeout=TIMEOUT_S, headers=headers)
    response.raise_for_status()
    return response


def open_cache(path: Path) -> sqlite3.Connection:
    """Open (or create) the SQLite cache and make sure the raw-response table exists."""
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE IF NOT EXISTS raw_responses (
                       url TEXT PRIMARY KEY, final_url TEXT, http_status INTEGER,
                       content_type TEXT, fetched_utc TEXT, sha256 TEXT, body BLOB)""")
    return con


@logged_tool("fetch", skip=("con",),
             summary=lambda e: dict(final_url=e["final_url"], http_status=e["http_status"],
                                    from_cache=e["from_cache"], fetched_utc=e["fetched_utc"],
                                    sha256=e["sha256"], bytes=len(e["body"])))
def fetch(con: sqlite3.Connection, url: str, *, accept: str | None = None,
          refresh: bool = False, offline: bool = False) -> dict:
    """Return the raw response for ``url``, from the cache if possible.

    A cached response is reused unless ``refresh`` is True, so repeated runs make no
    API call. With ``offline`` the network is never contacted.
    """
    row = con.execute("SELECT final_url, http_status, content_type, fetched_utc, sha256, body "
                      "FROM raw_responses WHERE url = ?", (url,)).fetchone()
    if row and not refresh:
        log.info("cache HIT   %s", url)
        return dict(url=url, final_url=row[0], http_status=row[1], content_type=row[2],
                    fetched_utc=row[3], sha256=row[4], body=row[5], from_cache=True)
    if offline:
        raise SourceUnavailable(f"offline mode and no cached copy of {url}")
    log.info("cache MISS  %s -> calling the API", url)
    r = http_get(url, accept=accept)
    entry = dict(url=url, final_url=r.url, http_status=r.status_code,
                 content_type=r.headers.get("content-type", ""),
                 fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 sha256=hashlib.sha256(r.content).hexdigest(), body=r.content, from_cache=False)
    con.execute("INSERT OR REPLACE INTO raw_responses VALUES (?,?,?,?,?,?,?)",
                (url, entry["final_url"], entry["http_status"], entry["content_type"],
                 entry["fetched_utc"], entry["sha256"], entry["body"]))
    con.commit()
    return entry


# --------------------------------------------------------------------------------------------
# 2. Small parsing and unit helpers
# --------------------------------------------------------------------------------------------

_NUM = r"\d+(?:\.\d*)?(?:[eE][-+]?\d+)?|\.\d+"

# Factors that convert a HEPData unit string to the internal unit.
CROSS_SECTION_TO_NB = {"NB": 1.0, "PB": 1e-3, "FB": 1e-6, "UB": 1e3, "MUB": 1e3, "MB": 1e6}
ENERGY_TO_GEV = {"GEV": 1.0, "MEV": 1e-3, "TEV": 1e3}


def canonical_unit(unit: str | None) -> str:
    """Upper-case a unit string and write powers as ``**`` (``GeV^2`` -> ``GEV**2``)."""
    return (unit or "").upper().replace("^", "**").replace(" ", "")


def to_internal_units(unit: str | None, kind: str) -> float:
    """Return the factor that converts ``unit`` to the internal unit of ``kind``.

    ``kind`` is ``"dsigma_dt"`` (nb/GeV^2), ``"energy"`` (GeV), ``"energy2"`` (GeV^2)
    or ``"slope"`` (GeV^-2). Unknown units raise ``ValueError`` instead of passing silently.
    """
    u = canonical_unit(unit)
    if kind == "dsigma_dt":
        xs, _, per = u.partition("/")
        e = ENERGY_TO_GEV[per.removesuffix("**2")]
        return CROSS_SECTION_TO_NB[xs] / e ** 2
    if kind == "energy":
        return ENERGY_TO_GEV[u]
    if kind == "energy2":
        return ENERGY_TO_GEV[u.removesuffix("**2")] ** 2
    if kind == "slope":
        return ENERGY_TO_GEV[u.removesuffix("**-2")] ** -2
    raise ValueError(f"unknown unit kind {kind!r}")


def parse_spec(text) -> tuple[float, float, float]:
    """Parse a HEPData value specification into (central, low, high).

    Handles the forms met in these records:
    ``"3.2 (BIN=2 TO 5)"``, ``"6.8 (2.0-100.0)"``, ``"40 TO 160"``, ``"30.0-220.0"``,
    ``"90 (C=MEAN)"``, ``"30 TO 220 (MEAN=90,C=E+E-)"``, ``"< 1.2"`` and plain numbers.
    A missing central value or limit is returned as NaN.
    """
    nan = float("nan")
    if text is None:
        return nan, nan, nan
    s = str(text).strip()
    main, _, paren = s.partition("(")
    paren = paren.rstrip(")")
    central, low, high = nan, nan, nan
    upper = re.match(rf"^\s*<\s*({_NUM})\s*$", main)
    rng = re.match(rf"^\s*({_NUM})\s*(?:TO|-)\s*({_NUM})\s*$", main, re.IGNORECASE)
    single = re.match(rf"^\s*({_NUM})\s*$", main)
    if upper:
        low, high = 0.0, float(upper.group(1))
    elif rng:
        low, high = float(rng.group(1)), float(rng.group(2))
    elif single:
        central = float(single.group(1))
    if paren:
        mean = re.search(rf"MEAN\s*=\s*({_NUM})", paren, re.IGNORECASE)
        prng = re.search(rf"({_NUM})\s*(?:TO|-)\s*({_NUM})", paren, re.IGNORECASE)
        if mean:
            central = float(mean.group(1))
        if prng:
            low, high = float(prng.group(1)), float(prng.group(2))
    return central, low, high


def error_value(e, value: float) -> float:
    """Return one error component as a number; ``"5%"`` is converted with the central value."""
    if isinstance(e, str) and e.strip().endswith("%"):
        return abs(float(e.strip()[:-1]) / 100.0 * value)
    return abs(float(e))


def split_errors(errors: list[dict], value: float) -> tuple[float, float, float]:
    """Return (stat, sys_plus, sys_minus) for one data point.

    Statistical errors are labelled ``stat``; every other component is systematic.
    Several components of one kind are added in quadrature.
    """
    stat2 = plus2 = minus2 = 0.0
    for e in errors or []:
        if "symerror" in e:
            p = m = error_value(e["symerror"], value)
        else:
            p = error_value(e["asymerror"]["plus"], value)
            m = error_value(e["asymerror"]["minus"], value)
        if "stat" in str(e.get("label", "")).lower():
            stat2 += ((p + m) / 2) ** 2
        else:
            plus2 += p ** 2
            minus2 += m ** 2
    return math.sqrt(stat2), math.sqrt(plus2), math.sqrt(minus2)


def note_missing(field: str, source_url: str, where: str, sentinel, note: str = "") -> None:
    """Log a missing or null field with its source URL and remember it for the provenance file."""
    log_event("missing_field", f"MISSING {field} in {where} ({source_url}) -> sentinel {sentinel} {note}",
              logging.WARNING, field=field, where=where, source_url=source_url, sentinel=str(sentinel), note=note)
    MISSING.append(dict(field=field, where=where, source_url=source_url,
                        sentinel=str(sentinel), note=note))


def kinematics(W: float, Q2: float, M: float = M_JPSI) -> dict:
    """Return x_B, skewness xi, t0 and sigma_L/sigma_T for gamma* p -> J/psi p.

    x_B = Q^2/(W^2 + Q^2 - m_p^2); xi = x_B(1 + M^2/Q^2)/(2 - x_B(1 + M^2/Q^2));
    t0 = -4 xi^2 m_p^2/(1 - xi^2); sigma_L/sigma_T = Q^2/M^2 (leading-order gluon kernel).
    Any NaN input gives NaN outputs.
    """
    xB = Q2 / (W ** 2 + Q2 - M_P ** 2)
    a = xB * (1 + M ** 2 / Q2)
    xi = a / (2 - a)
    return dict(x_B=xB, xi=xi, t0_GeV2=-4 * xi ** 2 * M_P ** 2 / (1 - xi ** 2),
                sigmaL_over_sigmaT=Q2 / M ** 2)


# --------------------------------------------------------------------------------------------
# 3. Source 1: HEPData
# --------------------------------------------------------------------------------------------

def hepdata_url(inspire_id: int) -> str:
    """URL of the YAML archive of one HEPData record."""
    return f"{HEPDATA_BASE}/record/ins{inspire_id}?format=yaml"


def read_archive(body: bytes) -> tuple[str, dict, dict]:
    """Unpack a HEPData YAML archive.

    Returns the archive's top folder name (it carries the record version, e.g. ``-v1``),
    the submission header, and ``{table name: (table metadata, table YAML)}``.
    """
    if body[:2] != b"\x1f\x8b":
        raise ValueError("HEPData did not return a .tar.gz archive")
    with tarfile.open(fileobj=io.BytesIO(body)) as tar:
        files = {m.name: m for m in tar.getmembers() if m.isfile()}
        sub_name = next(n for n in files if n.endswith("submission.yaml"))
        folder = sub_name.rsplit("/", 1)[0] if "/" in sub_name else ""
        docs = list(yaml.safe_load_all(tar.extractfile(files[sub_name]).read()))
        tables = {}
        for doc in docs[1:]:
            path = f"{folder}/{doc['data_file']}" if folder else doc["data_file"]
            tables[doc["name"]] = (doc, yaml.safe_load(tar.extractfile(files[path]).read()))
    return folder, docs[0], tables


def qualifier(dv: dict, name: str):
    """Return (value, units) of one qualifier of a dependent variable, or (None, None)."""
    for q in dv.get("qualifiers", []):
        if q["name"].upper().replace(" ", "") == name:
            return q.get("value"), q.get("units")
    return None, None


def normalize_dsigma_table(exp: str, tname: str, meta: dict, table: dict, url: str) -> list[dict]:
    """Convert one HEPData dsigma/dt table to rows of the internal schema.

    Two table layouts occur: |t|-binned (|t| is the independent variable) and W-binned
    (W is the independent variable, |t| a qualifier). Missing W means, bin centres or
    errors are logged and replaced by NaN.
    """
    where = f"{exp} {tname}"
    rows = []
    iv = table["independent_variables"][0]
    iv_name = iv["header"]["name"].upper()
    for k, dv in enumerate(table["dependent_variables"]):
        f_xs = to_internal_units(dv["header"].get("units"), "dsigma_dt")
        q2_txt, q2_unit = qualifier(dv, "Q**2")
        Q2, Q2_lo, Q2_hi = (x * to_internal_units(q2_unit or "GEV**2", "energy2") for x in parse_spec(q2_txt))
        w_txt, w_unit = qualifier(dv, "W")
        W_q, W_lo_q, W_hi_q = (x * to_internal_units(w_unit or "GEV", "energy") for x in parse_spec(w_txt))
        t_txt, t_unit = qualifier(dv, "ABS(T)")
        t_q, t_lo_q, t_hi_q = parse_spec(t_txt)
        if iv_name != "W" and math.isnan(W_q):
            note_missing("W (mean)", url, where, "NaN",
                         f"only the range {W_lo_q:g}-{W_hi_q:g} GeV is given; x_B and xi left NaN")
        # BUG FIX (Week 10, BUG_LOG.md, bug 1): in W-binned tables the |t| bin centre comes from the
        # ABS(T) qualifier, which gives only a range. It became NaN (and abs_t_used the midpoint)
        # without being logged, so missing_fields under-reported the gaps. Now it is logged.
        if iv_name != "ABS(T)" and math.isnan(t_q):
            note_missing("|t| bin centre", url, f"{where}, selection {k}, |t| {t_lo_q:g}-{t_hi_q:g}",
                         "NaN", "only the |t| range is given; abs_t_used = bin midpoint")
        for b, v in zip(iv["values"], dv["values"]):
            raw_value = v.get("value")
            if raw_value in (None, "-", ""):
                note_missing("value", url, where, "NaN")
                value = SENTINELS["numeric"]
            else:
                value = float(raw_value) * f_xs
            pct_base = value / f_xs if not math.isnan(value) else 0.0      # for errors given in %
            stat, sp, sm = (x * f_xs for x in split_errors(v.get("errors"), pct_base))
            if not v.get("errors"):
                note_missing("errors", url, where, "NaN")
                stat = sp = sm = SENTINELS["numeric"]
            if iv_name == "ABS(T)":
                f_t = to_internal_units(iv["header"].get("units") or "GEV**2", "energy2")
                t_lo, t_hi = b.get("low", float("nan")) * f_t, b.get("high", float("nan")) * f_t
                t_c = b["value"] * f_t if "value" in b else SENTINELS["numeric"]
                if "value" not in b:
                    note_missing("|t| bin centre", url, f"{where}, bin {t_lo:g}-{t_hi:g}", "NaN",
                                 "abs_t_used = bin midpoint")
                W, W_lo, W_hi = W_q, W_lo_q, W_hi_q
            else:                                         # W-binned table
                f_w = to_internal_units(iv["header"].get("units") or "GEV", "energy")
                W = b["value"] * f_w if "value" in b else SENTINELS["numeric"]
                if "value" not in b:                      # BUG FIX (Week 10, bug 1): log it, as above
                    note_missing("W bin centre", url, where, "NaN", "x_B and xi left NaN")
                W_lo, W_hi = b.get("low", float("nan")) * f_w, b.get("high", float("nan")) * f_w
                f_t = to_internal_units(t_unit or "GEV**2", "energy2")
                t_c, t_lo, t_hi = t_q * f_t, t_lo_q * f_t, t_hi_q * f_t
            t_used = t_c if not math.isnan(t_c) else 0.5 * (t_lo + t_hi)
            kin = kinematics(W, Q2)
            rows.append(dict(
                record=f"inspire:{RECORDS[exp]}", experiment=exp, table=tname,
                table_doi=meta.get("table_doi", SENTINELS["text"]), selection=k,
                Q2_GeV2=Q2, Q2_low_GeV2=Q2_lo, Q2_high_GeV2=Q2_hi,
                W_GeV=W, W_low_GeV=W_lo, W_high_GeV=W_hi,
                abs_t_GeV2=t_c, abs_t_low_GeV2=t_lo, abs_t_high_GeV2=t_hi, abs_t_used_GeV2=t_used,
                dsigma_dt_nb_GeV2=value, stat_nb_GeV2=stat, sys_plus_nb_GeV2=sp, sys_minus_nb_GeV2=sm,
                total_error_nb_GeV2=math.sqrt(stat ** 2 + ((sp + sm) / 2) ** 2),
                x_B=kin["x_B"], xi=kin["xi"]))
    return rows


def normalize_slope_table(exp: str, tname: str, meta: dict, table: dict, url: str) -> list[dict]:
    """Convert a HEPData table of published t-slopes b(W) to rows of the internal schema."""
    rows = []
    iv = table["independent_variables"][0]
    for dv in table["dependent_variables"]:
        f_b = to_internal_units(dv["header"].get("units"), "slope")
        q2_txt, _ = qualifier(dv, "Q**2")
        Q2, Q2_lo, Q2_hi = parse_spec(q2_txt)
        for b, v in zip(iv["values"], dv["values"]):
            stat, sp, sm = split_errors(v.get("errors"), float(v["value"]))
            rows.append(dict(record=f"inspire:{RECORDS[exp]}", experiment=exp, table=tname,
                             table_doi=meta.get("table_doi", SENTINELS["text"]),
                             Q2_GeV2=Q2, Q2_low_GeV2=Q2_lo, Q2_high_GeV2=Q2_hi,
                             W_GeV=b.get("value", SENTINELS["numeric"]),
                             W_low_GeV=b.get("low", float("nan")), W_high_GeV=b.get("high", float("nan")),
                             b_GeV_minus2=float(v["value"]) * f_b, stat_GeV_minus2=stat * f_b,
                             sys_GeV_minus2=(sp + sm) / 2 * f_b))
    return rows


@logged_tool(lambda a: f"ingest_hepdata:{a['exp']}", skip=("con",),
             summary=lambda r: dict(dsigma_rows=len(r[0]), slope_rows=len(r[1]),
                                    served_from_cache=r[2]["served_from_cache"],
                                    record_version=r[2]["source_version"]["record_version"]))
def ingest_hepdata(con, exp: str, refresh: bool, offline: bool):
    """Fetch, unpack and normalize one HEPData record. Returns (dsigma rows, slope rows, provenance)."""
    url = hepdata_url(RECORDS[exp])
    raw = fetch(con, url, refresh=refresh, offline=offline)
    folder, header, tables = read_archive(raw["body"])
    inspire_ids = [r["id"] for r in header.get("record_ids", []) if r.get("type") == "inspire"]
    if RECORDS[exp] not in inspire_ids:
        raise ValueError(f"{url}: archive belongs to INSPIRE {inspire_ids}, expected {RECORDS[exp]}")
    dsig, slopes = [], []
    for tname in DSIGMA_TABLES.get(exp, []):
        meta, table = tables[tname]
        dsig += normalize_dsigma_table(exp, tname, meta, table, url)
    for tname in SLOPE_TABLES.get(exp, []):
        meta, table = tables[tname]
        slopes += normalize_slope_table(exp, tname, meta, table, url)
    version = re.search(r"-v(\d+)", folder)
    prov = dict(
        source="HEPData REST API", experiment=exp, endpoint=f"{HEPDATA_BASE}/record/ins<id>?format=yaml",
        source_url=url, final_url=raw["final_url"], http_status=raw["http_status"],
        accessed_utc=raw["fetched_utc"], served_from_cache=raw["from_cache"], raw_sha256=raw["sha256"],
        source_version=dict(hepdata_doi=header.get("hepdata_doi"),
                            record_version=f"v{version.group(1)}" if version else SENTINELS["text"],
                            hepdata_dateupdated=header.get("dateupdated", SENTINELS["text"])),
        tables=DSIGMA_TABLES.get(exp, []) + SLOPE_TABLES.get(exp, []),
        table_dois=[tables[t][0].get("table_doi") for t in DSIGMA_TABLES.get(exp, []) + SLOPE_TABLES.get(exp, [])],
        transformations=[
            "unpacked the .tar.gz archive; read submission.yaml and the listed table files",
            "checked that the archive's INSPIRE id matches the requested record",
            "cross sections converted to nb/GeV^2, |t| and Q^2 to GeV^2, W to GeV (factor 1 for these tables)",
            "t-binned tables: HEPData bin centre kept in abs_t_GeV2 (NaN if not given); abs_t_used_GeV2 = centre, else bin midpoint",
            "W-binned tables: |t| range taken from the ABS(T) qualifier",
            "Q^2 and W: central value and range parsed from the qualifier text; mean W not given -> NaN",
            "errors: stat = statistical; sys = other components in quadrature; total = sqrt(stat^2 + ((sys_plus + sys_minus)/2)^2)",
            "computed x_B = Q^2/(W^2 + Q^2 - m_p^2) and xi = x_B(1 + M^2/Q^2)/(2 - x_B(1 + M^2/Q^2)), M = 3.0969 GeV",
        ],
        rows_out=dict(dsigma_dt=len(dsig), published_slopes=len(slopes)))
    return dsig, slopes, prov


# --------------------------------------------------------------------------------------------
# 4. Source 2: INSPIRE-HEP
# --------------------------------------------------------------------------------------------

def inspire_url(inspire_id: int) -> str:
    """URL of the INSPIRE literature search for one record, restricted to stable fields."""
    return f"{INSPIRE_BASE}/api/literature?q=recid:{inspire_id}&fields={INSPIRE_FIELDS}"


def _first(meta: dict, key: str, field: str, url: str, where: str, prefer=None):
    """Return ``meta[key][i][field]`` (preferring an entry that satisfies ``prefer``), else the text sentinel."""
    items = meta.get(key) or []
    if prefer:
        items = sorted(items, key=lambda d: 0 if prefer(d) else 1)
    for item in items:
        if item.get(field) not in (None, ""):
            return item[field]
    note_missing(f"{key}.{field}", url, where, SENTINELS["text"])
    return SENTINELS["text"]


@logged_tool(lambda a: f"ingest_inspire:{a['exp']}", skip=("con",),
             summary=lambda r: dict(record=r[0]["record"], arxiv_id=r[0]["arxiv_id"], doi=r[0]["doi"],
                                    served_from_cache=r[1]["served_from_cache"]))
def ingest_inspire(con, exp: str, refresh: bool, offline: bool):
    """Fetch and normalize the INSPIRE metadata of one paper. Returns (row, provenance)."""
    url = inspire_url(RECORDS[exp])
    raw = fetch(con, url, accept="application/json", refresh=refresh, offline=offline)
    data = json.loads(raw["body"])
    hits = data.get("hits", {}).get("hits", [])
    if not hits:
        raise ValueError(f"{url}: INSPIRE returned no record")
    meta, where = hits[0]["metadata"], f"INSPIRE {RECORDS[exp]}"
    pub = (meta.get("publication_info") or [{}])[0]
    for f in ("journal_title", "journal_volume", "page_start", "year"):
        if f not in pub:
            note_missing(f"publication_info.{f}", url, where, SENTINELS["text"])
    arxiv = str(_first(meta, "arxiv_eprints", "value", url, where)).removeprefix("arXiv:")
    row = dict(record=f"inspire:{meta.get('control_number', RECORDS[exp])}", experiment=exp,
               collaboration=_first(meta, "collaborations", "value", url, where),
               title=_first(meta, "titles", "title", url, where, prefer=lambda d: "source" not in d),
               arxiv_id=arxiv,
               doi=str(_first(meta, "dois", "value", url, where)).lower(),
               journal=f"{pub.get('journal_title', SENTINELS['text'])} {pub.get('journal_volume', '')} "
                       f"({pub.get('year', '')}) {pub.get('page_start', '')}".strip(),
               year=pub.get("year", SENTINELS["text"]))
    prov = dict(source="INSPIRE-HEP REST API", experiment=exp,
                endpoint=f"{INSPIRE_BASE}/api/literature?q=recid:<id>&fields=...",
                source_url=url, final_url=raw["final_url"], http_status=raw["http_status"],
                accessed_utc=raw["fetched_utc"], served_from_cache=raw["from_cache"],
                raw_sha256=raw["sha256"],
                source_version=dict(inspire_updated=hits[0].get("updated", SENTINELS["text"])),
                transformations=["parsed JSON; first hit",
                                 "title: first title without a 'source' tag (the journal title)",
                                 "identifiers normalized: record -> 'inspire:<id>', arXiv prefix removed, DOI lower-cased",
                                 "journal reference built as '<journal> <volume> (<year>) <first page>'",
                                 "volatile fields (citation counts) not requested, so repeated runs give identical output"],
                rows_out=1)
    return row, prov


# --------------------------------------------------------------------------------------------
# 5. Orchestration, cache tables and provenance
# --------------------------------------------------------------------------------------------

def table_sha256(df: pd.DataFrame) -> str:
    """SHA-256 of a table in a fixed text form; equal hashes mean identical normalized data."""
    text = df.to_csv(index=False, float_format="%.12g", lineterminator="\n")
    return hashlib.sha256(text.encode()).hexdigest()


def _git_commit() -> str:
    """Commit hash of the repository holding this module, if it is a git checkout."""
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True,
                              text=True, timeout=5, check=True).stdout.strip()
    except Exception:
        return SENTINELS["text"]


@logged_tool("run_pipeline",
             summary=lambda r: dict(tables={k: v for k, v in r["provenance"]["outputs"]["tables"].items()},
                                    missing_fields=len(r["provenance"]["missing_fields"])))
def run_pipeline(cache_path: Path = DEFAULT_CACHE, provenance_path: Path = DEFAULT_PROVENANCE,
                 refresh: bool = False, offline: bool = False) -> dict:
    """Run the whole ingestion: fetch both sources, normalize, cache, write provenance.

    Returns a dict with the three normalized tables (pandas DataFrames) and the provenance.
    """
    MISSING.clear()
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con = open_cache(Path(cache_path))
    dsig, slopes, pubs, datasets = [], [], [], []
    for exp in RECORDS:
        d, s, p = ingest_hepdata(con, exp, refresh, offline)
        dsig += d; slopes += s; datasets.append(p)
        row, p = ingest_inspire(con, exp, refresh, offline)
        pubs.append(row); datasets.append(p)
    tables = {"dsigma_dt": pd.DataFrame(dsig), "published_slopes": pd.DataFrame(slopes),
              "publications": pd.DataFrame(pubs)}
    for name, df in tables.items():
        df.to_sql(name, con, if_exists="replace", index=False)
    con.commit()
    con.close()
    parquet = {}
    try:
        import pyarrow  # noqa: F401
        for name, df in tables.items():
            path = Path(cache_path).with_name(f"{name}_arif.parquet")
            df.to_parquet(path, index=False)
            parquet[name] = path.name
    except ImportError:
        log.info("pyarrow not installed: parquet export skipped (the SQLite cache is complete)")
    module_bytes = Path(__file__).read_bytes()
    provenance = dict(
        project="Tool-grounded tests of gluon GPDs on HERA exclusive J/psi data (Z. Arif)",
        pipeline=dict(module="data_pipeline_arif.py", version=PIPELINE_VERSION,
                      module_sha256=hashlib.sha256(module_bytes).hexdigest(), git_commit=_git_commit(),
                      python=platform.python_version(), pandas=pd.__version__,
                      requests=requests.__version__, pyyaml=yaml.__version__),
        run=dict(started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 mode="offline" if offline else ("refresh" if refresh else "cache-first")),
        retry_policy=dict(library="tenacity", attempts=4, retries=3,
                          wait="exponential, 1 s to 16 s, plus 0-1 s random jitter",
                          retried="timeouts, connection errors, HTTP 429 and 5xx",
                          not_retried="HTTP 400/401/403/404 and malformed content"),
        sentinels={"numeric": "NaN", "text": SENTINELS["text"]},
        datasets=datasets,
        missing_fields=list(MISSING),
        outputs=dict(cache=Path(cache_path).name, parquet=parquet,
                     tables={name: dict(rows=len(df), sha256=table_sha256(df)) for name, df in tables.items()}),
    )
    Path(provenance_path).write_text(json.dumps(provenance, indent=2, default=str))
    log.info("wrote %s and %s", Path(cache_path).name, Path(provenance_path).name)
    return dict(tables=tables, provenance=provenance)


def load_table(name: str, cache_path: Path = DEFAULT_CACHE) -> pd.DataFrame:
    """Read one normalized table from the SQLite cache."""
    with sqlite3.connect(cache_path) as con:
        return pd.read_sql(f"SELECT * FROM {name}", con)


def raw_response(url: str, cache_path: Path = DEFAULT_CACHE) -> dict:
    """Return one cached raw API response (for inspection in the lab notebook)."""
    with sqlite3.connect(cache_path) as con:
        row = con.execute("SELECT final_url, http_status, content_type, fetched_utc, sha256, body "
                          "FROM raw_responses WHERE url = ?", (url,)).fetchone()
    if row is None:
        raise KeyError(url)
    return dict(zip(["final_url", "http_status", "content_type", "fetched_utc", "sha256", "body"], row))


# --------------------------------------------------------------------------------------------
# 6. Tools for the AI agent (used in the lab notebook)
# --------------------------------------------------------------------------------------------

AGENT_TOOLS = [
    {"name": "get_dsigma_dt",
     "description": ("Return the normalized dsigma/dt data points (nb/GeV^2) of one HEPData table of the "
                     "H1 (INSPIRE 694372) or ZEUS (INSPIRE 647777) exclusive J/psi measurement, from the "
                     "pipeline cache. Each point has its Q^2 selection, |t| bin, W, value, statistical and "
                     "systematic errors, and total error = sqrt(stat^2 + ((sys_plus+sys_minus)/2)^2)."),
     "input_schema": {"type": "object", "required": ["experiment", "table"], "properties": {
         "experiment": {"type": "string", "enum": ["H1", "ZEUS"]},
         "table": {"type": "string", "description": "HEPData table name, e.g. 'Table 8'"}}}},
    {"name": "compute_kinematics",
     "description": ("For gamma* p -> J/psi p at given W [GeV] and Q^2 [GeV^2], return x_B, the skewness xi, "
                     "t0 [GeV^2] and sigma_L/sigma_T, using M = 3.0969 GeV and m_p = 0.93827 GeV."),
     "input_schema": {"type": "object", "required": ["W_GeV", "Q2_GeV2"], "properties": {
         "W_GeV": {"type": "number"}, "Q2_GeV2": {"type": "number"}}}},
]

_POINT_COLUMNS = ["selection", "Q2_GeV2", "Q2_low_GeV2", "Q2_high_GeV2", "W_GeV", "W_low_GeV", "W_high_GeV",
                  "abs_t_low_GeV2", "abs_t_high_GeV2", "abs_t_GeV2", "dsigma_dt_nb_GeV2", "stat_nb_GeV2",
                  "sys_plus_nb_GeV2", "sys_minus_nb_GeV2", "total_error_nb_GeV2"]


def _tool_result_summary(out: dict):
    """Log summary of an agent tool result: kinematics in full, data tables by size and first point."""
    if "points" in out:
        return dict(experiment=out["experiment"], table=out["table"], table_doi=out["table_doi"],
                    n_points=len(out["points"]), first_point=out["points"][0] if out["points"] else None)
    return out


@logged_tool(lambda a: f"agent_tool:{a['name']}", skip=("cache_path",), summary=_tool_result_summary,
             failed=lambda out: out.get("error"))
def call_tool(name: str, args: dict, cache_path: Path = DEFAULT_CACHE) -> dict:
    """Execute one agent tool call and return a JSON-serializable result (errors as ``{"error": ...}``)."""
    try:
        if name == "get_dsigma_dt":
            df = load_table("dsigma_dt", cache_path)
            sel = df[(df.experiment == args["experiment"]) & (df.table == args["table"])]
            if sel.empty:
                return {"error": f"no table {args['table']!r} for {args['experiment']} in the cache",
                        "available": sorted(df[df.experiment == args["experiment"]].table.unique().tolist())}
            pts = sel[_POINT_COLUMNS].astype(object).where(sel[_POINT_COLUMNS].notna(), None)
            return {"experiment": args["experiment"], "table": args["table"],
                    "table_doi": sel.table_doi.iloc[0], "units": "nb/GeV^2, GeV, GeV^2",
                    "points": pts.to_dict(orient="records")}
        if name == "compute_kinematics":
            return kinematics(float(args["W_GeV"]), float(args["Q2_GeV2"]))
        return {"error": f"unknown tool {name}"}
    except Exception as exc:                       # tool errors go back to the agent, never crash it
        return {"error": f"{type(exc).__name__}: {exc}"}


def main(argv=None) -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description="J/psi data ingestion pipeline (Homework 9-10, Z. Arif)")
    ap.add_argument("--refresh", action="store_true", help="ignore the cache and download again")
    ap.add_argument("--offline", action="store_true", help="never contact the network; use the cache only")
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE, help="SQLite cache file")
    ap.add_argument("--out", type=Path, default=DEFAULT_PROVENANCE, help="provenance JSON file")
    ap.add_argument("--log", type=Path, default=None, help="JSON log file (default logs/pipeline_<UTC time>.jsonl)")
    args = ap.parse_args(argv)
    import random
    import numpy
    random.seed(42)                     # only tenacity's retry jitter uses random numbers here
    numpy.random.seed(42)               # the pipeline itself draws no random numbers; set for safety
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_file = setup_json_logging(args.log or HERE / "logs" / f"pipeline_{run_id}.jsonl", run_id)
    log_event("run_start", "pipeline run started", command=" ".join(sys.argv), seed=42)
    result = run_pipeline(args.cache, args.out, refresh=args.refresh, offline=args.offline)
    log_event("run_end", "pipeline run finished", log_file=str(log_file))
    print(f"JSON log: {log_file}")
    for name, info in result["provenance"]["outputs"]["tables"].items():
        print(f"{name:17s} {info['rows']:3d} rows   sha256 {info['sha256'][:16]}...")
    print(f"missing fields logged: {len(result['provenance']['missing_fields'])}")


if __name__ == "__main__":
    main()
