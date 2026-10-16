"""Week 5 homework: an MCP server exposing two physics database queries as LLM tools.

Author: Zunaira Arif

Tools
-----
query_simbad(object_name)        -> dict  : basic SIMBAD properties of a named object
search_arxiv(keyword, max_results) -> list : the most recent arXiv papers matching a keyword
query_pdg(particle_name)         -> dict  : Particle Data Group properties of a particle
                                            (bonus tool, used for heavy quarkonia)

The server speaks JSON-RPC over stdio, so it is normally started by a client
(see week05_arif.ipynb) rather than run by hand. To check it on its own:

    python mcp_server_week05_arif.py --test

Important: nothing in this file may print to standard output while the server
is running, because standard output is the JSON-RPC channel. All diagnostic
messages go to standard error through the logging module.
"""

from __future__ import annotations

import difflib
import json
import logging
import math
import sys
import warnings
from typing import Annotated, Any

import arxiv
import pdg
from astroquery.simbad import Simbad
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP  # mcp 1.x; pinned "mcp<2" in requirements.txt
from pydantic import Field

load_dotenv()  # no keys are needed by the server itself, but keep the pattern consistent

logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [server] %(levelname)s %(message)s",
)
log = logging.getLogger("mcp_server_week05_arif")

server = FastMCP("physics-tools-week05")

# --------------------------------------------------------------------------
# SIMBAD set-up (done once, not on every call, so fields are not added twice)
# --------------------------------------------------------------------------
# Since astroquery 0.4.8, SIMBAD is queried through its TAP service and the
# field names follow the SIMBAD "basic" table: sp_type, plx_value, rvz_radvel.
# The old names (sptype, plx, rv_value) found in many tutorials no longer work.
_simbad = Simbad()
_SIMBAD_FIELDS = ("otype", "sp_type", "plx_value", "plx_err", "rvz_radvel", "rvz_err")
_fields_added = False

# Physical sanity limits used to flag suspicious values
_MAX_STELLAR_PARALLAX_MAS = 800.0   # nearest star, Proxima Centauri, is about 768 mas
_MAX_STELLAR_RV_KMS = 1000.0        # stars in the Milky Way move far slower than this


def _ensure_simbad_fields() -> None:
    """Add the extra SIMBAD output columns once (this step itself needs the network)."""
    global _fields_added
    if not _fields_added:
        _simbad.add_votable_fields(*_SIMBAD_FIELDS)
        _fields_added = True


def _clean(value: Any) -> Any:
    """Turn numpy / masked astropy values into plain JSON-safe Python values."""
    if value is None:
        return None
    if getattr(value, "mask", False) is True or str(value) in ("--", ""):
        return None
    if hasattr(value, "item"):          # numpy scalar -> Python scalar
        value = value.item()
    if isinstance(value, bytes):
        value = value.decode()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _column(row, *names: str) -> Any:
    """Read the first column that exists, ignoring upper/lower case differences."""
    lookup = {c.lower(): c for c in row.colnames}
    for name in names:
        if name.lower() in lookup:
            return _clean(row[lookup[name.lower()]])
    return None


@server.tool()
def query_simbad(
    object_name: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Name or identifier of a single astronomical object as SIMBAD "
                "understands it, e.g. 'Betelgeuse', 'alf Ori', 'HD 39801', 'Vega'."
            ),
        ),
    ],
) -> dict:
    """Look up one astronomical object (usually a star) in the SIMBAD database.

    Returns a dictionary with:
      - main_id: SIMBAD's main identifier for the object
      - object_type: SIMBAD object-type code (e.g. 's*r' = red supergiant)
      - spectral_type: spectral classification, e.g. 'M1-2Ia-Iab'
      - parallax_mas, parallax_error_mas: trigonometric parallax in milliarcseconds
      - distance_pc_from_parallax: 1000 / parallax, in parsecs (None if parallax <= 0)
      - radial_velocity_km_s, radial_velocity_error_km_s: radial velocity in km/s
      - plausibility_warnings: list of physical sanity problems found (empty if none)

    Raises ValueError if SIMBAD does not recognise the object name.
    """
    log.info("query_simbad(%r)", object_name)
    _ensure_simbad_fields()
    table = _simbad.query_object(object_name)
    if table is None or len(table) == 0:
        # Older astroquery returns None, newer returns an empty table: handle both.
        raise ValueError(f"Object not found in SIMBAD: {object_name!r}")

    row = table[0]
    parallax = _column(row, "plx_value", "plx")
    rv = _column(row, "rvz_radvel", "rv_value")

    warnings: list[str] = []
    distance = None
    if parallax is None:
        warnings.append("No parallax available in SIMBAD.")
    elif parallax <= 0:
        warnings.append(f"Parallax {parallax} mas is not positive: no distance can be derived.")
    else:
        distance = round(1000.0 / parallax, 1)
        if parallax > _MAX_STELLAR_PARALLAX_MAS:
            warnings.append(
                f"Parallax {parallax} mas exceeds that of the nearest star (~768 mas): implausible."
            )
    if rv is not None and abs(rv) > _MAX_STELLAR_RV_KMS:
        warnings.append(f"|Radial velocity| = {abs(rv)} km/s is implausibly large for a star.")

    return {
        "query": object_name,
        "main_id": _column(row, "main_id"),
        "object_type": _column(row, "otype"),
        "spectral_type": _column(row, "sp_type", "sptype"),
        "parallax_mas": parallax,
        "parallax_error_mas": _column(row, "plx_err"),
        "distance_pc_from_parallax": distance,
        "radial_velocity_km_s": rv,
        "radial_velocity_error_km_s": _column(row, "rvz_err"),
        "plausibility_warnings": warnings,
        "source": "SIMBAD TAP via astroquery.simbad",
    }


# The arxiv client waits delay_seconds between requests, which respects
# arXiv's guideline of no more than one request every 3 seconds.
_arxiv_client = arxiv.Client(page_size=50, delay_seconds=3.0, num_retries=3)


@server.tool()
def search_arxiv(
    keyword: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Search text for arXiv, e.g. 'Betelgeuse'. Searches titles, "
                "abstracts and other fields. Use abs:Betelgeuse to match abstracts only."
            ),
        ),
    ],
    max_results: Annotated[
        int,
        Field(ge=1, le=20, description="How many of the most recent matching papers to return (1-20)."),
    ] = 5,
) -> list:
    """Search arXiv and return the most recently submitted papers matching a keyword.

    Results are sorted by submission date, newest first. Each item is a dict with:
      - arxiv_id: short arXiv identifier, e.g. '2401.01234v1'
      - title, authors (list of names), abstract
      - published: submission date (YYYY-MM-DD)
      - url: link to the abstract page
    """
    log.info("search_arxiv(%r, max_results=%d)", keyword, max_results)
    search = arxiv.Search(
        query=keyword,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )
    papers = []
    for r in _arxiv_client.results(search):
        papers.append(
            {
                "arxiv_id": r.get_short_id(),
                "title": " ".join(r.title.split()),
                "authors": [a.name for a in r.authors],
                "abstract": " ".join(r.summary.split()),
                "published": r.published.strftime("%Y-%m-%d"),
                "url": r.entry_id,
            }
        )
    return papers


# --------------------------------------------------------------------------
# Bonus tool: Particle Data Group (PDG)
# --------------------------------------------------------------------------
# The official PDG Python API ships the PDG database as a local file, so this
# tool works offline and never hits a rate limit.
_pdg_api = None
_pdg_names: list[str] = []


def _pdg():
    """Open the PDG database once and remember all particle names (for suggestions)."""
    global _pdg_api, _pdg_names
    if _pdg_api is None:
        warnings.filterwarnings("ignore", module="pdg")
        _pdg_api = pdg.connect()
        names = set()
        for item in _pdg_api.get_particles():
            desc = str(getattr(item, "description", "")).strip()
            if desc:
                names.add(desc)
        _pdg_names = sorted(names)
    return _pdg_api


def _sign(value: Any) -> str:
    return "" if value is None else str(value)


@server.tool()
def query_pdg(
    particle_name: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Particle name exactly as the Particle Data Group writes it, e.g. "
                "'eta_c(1S)', 'eta_b(1S)', 'chi_c1(1P)', 'chi_b1(1P)', 'h_c(1P)', 'J/psi(1S)'."
            ),
        ),
    ],
) -> dict:
    """Look up a particle (e.g. a heavy quarkonium meson) in the Particle Data Group database.

    Returns a dictionary with:
      - name, mc_id (Monte Carlo particle number)
      - mass_MeV, mass_error_MeV: PDG average mass in MeV
      - width_MeV, width_error_MeV: total decay width in MeV
      - J, P, C and J^PC: spin, parity and charge-conjugation quantum numbers
      - plausibility_warnings: physical sanity problems found (empty if none)
      - pdg_edition, citation: which PDG edition the numbers come from

    Raises ValueError (with suggested names) if the name is not a PDG particle name.
    """
    log.info("query_pdg(%r)", particle_name)
    api = _pdg()
    try:
        p = api.get_particle_by_name(particle_name)
    except Exception:
        close = difflib.get_close_matches(particle_name, _pdg_names, n=5, cutoff=0.5)
        hint = f" Did you mean one of: {', '.join(close)}?" if close else ""
        raise ValueError(f"No PDG particle named {particle_name!r}.{hint}") from None

    to_mev = lambda x: None if x is None else round(x * 1000.0, 4)
    mass, width = to_mev(p.mass), to_mev(p.width)
    J, P, C = _sign(p.quantum_J), _sign(p.quantum_P), _sign(p.quantum_C)

    warnings_found: list[str] = []
    if mass is None or mass <= 0:
        warnings_found.append("Mass missing or not positive.")
    if width is not None and width == 0:
        warnings_found.append(
            "Width is listed as 0. For an unstable hadron this means the width has not been "
            "measured, not that the particle is stable; do not treat it as a physical value."
        )

    return {
        "query": particle_name,
        "name": p.name,
        "mc_id": p.mcid,
        "mass_MeV": mass,
        "mass_error_MeV": to_mev(p.mass_error),
        "width_MeV": width,
        "width_error_MeV": to_mev(p.width_error),
        "J": J,
        "P": P,
        "C": C,
        "J^PC": f"{J}{P}{C}",
        "plausibility_warnings": warnings_found,
        "pdg_edition": str(api.edition),
        "citation": str(api.citation).replace("<i>", "").replace("</i>", ""),
    }


def _self_test() -> None:
    """Call both tools directly (no MCP, no LLM). Needs internet access."""
    result = query_simbad("Betelgeuse")
    print(json.dumps(result, indent=2))
    assert result["spectral_type"], "spectral type missing"
    papers = search_arxiv("abs:Betelgeuse", max_results=3)
    print(f"\n{len(papers)} paper(s); newest: {papers[0]['title']} ({papers[0]['published']})")
    print("\n" + json.dumps(query_pdg("eta_c(1S)"), indent=2))


if __name__ == "__main__":
    if "--test" in sys.argv:
        _self_test()
    else:
        server.run()  # stdio transport by default
