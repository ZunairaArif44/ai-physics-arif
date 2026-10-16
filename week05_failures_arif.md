# Week 5: Failure Modes of the MCP Physics Agent

**Author:** Zunaira Arif
**Pipeline:** `mcp_server_week05_arif.py` (MCP server) + `week05_arif.ipynb` (agentic loop)

Each failure below was triggered deliberately in Section 7 of the notebook.
The *observed output* fields are copied from that run.

---

## Failure 1: Unknown object name (API-level failure)

**Triggering input**
`query_simbad(object_name="Zunairastar 42")`, both called directly and inside the agentic loop with the question *"What is the spectral type and parallax of the star Zunairastar 42?"*

**Error / incorrect output produced**
```
query_simbad({"object_name": "Zunairastar 42"}) -> isError = True

Error executing tool query_simbad: Object not found in SIMBAD: 'Zunairastar 42'

QUERY: What is the spectral type and parallax of the star Zunairastar 42?
======================================================================

[Tool call 1] query_simbad({"object_name": "Zunairastar 42"})  -> ERROR
Error executing tool query_simbad: Object not found in SIMBAD: 'Zunairastar 42'

======================================================================
FINAL ANSWER (turn 2, 1 tool calls):

I couldn't find "Zunairastar 42". SIMBAD returned the error "Object not found in SIMBAD: 'Zunairastar 42'", so I have no spectral type or parallax for it. I won't guess values.

The name may be misspelled, or it may not be a standard designation. If you meant a different star, send me the name in a form SIMBAD recognises. Examples are a catalogue ID such as HD 39801 or a Bayer designation such as alf Ori. I'll look it up as soon as I have that.
```
SIMBAD returns an empty table. The server converts this into a clear tool error ("Object not found in SIMBAD") instead of returning empty or invented values.

**Recovery**
*[Describe what the model did: reported the error honestly / retried with other names / invented values. Recovered automatically or needed manual intervention?]*

**Production fix**
Before querying, resolve the name through SIMBAD's identifier search and return close matches ("did you mean …?") so the agent can retry with a valid identifier instead of failing.

---

## Failure 2: Invalid tool argument, empty keyword (protocol / schema-level failure)

**Triggering input**
`search_arxiv(keyword="")`

**Error / incorrect output produced**
```
search_arxiv({"keyword": ""}) -> isError = True

Error executing tool search_arxiv: 1 validation error for search_arxivArguments
keyword
  String should have at least 1 character [type=string_too_short, input_value='', input_type=str]
    For further information visit https://errors.pydantic.dev/2.13/v/string_too_short
```
The JSON Schema declares `minLength: 1`, so the MCP SDK rejects the call **before** the tool runs (a validation error), rather than sending an empty search to arXiv.

**Recovery**
*[Called directly, the error is returned to the caller and no recovery happens. Note whether you observed anything else.]*

**Production fix**
Keep strict schema validation, and return the validation message to the model as a structured error so it can correct its own arguments and retry once.

---

## Failure 3: Tool-call budget exhausted (agentic-loop failure)

**Triggering input**
The Betelgeuse compound question run with `max_tool_calls=1`.

**Error / incorrect output produced**
```
QUERY: What is the spectral type and parallax of Betelgeuse, and what are the 3 most recent arXiv papers whose abstracts mention Betelgeuse? Summarize what the papers suggest about its current evolutionary status. 
======================================================================

[Tool call 1] query_simbad({"object_name": "Betelgeuse"})  -> ok
{
  "query": "Betelgeuse",
  "main_id": "* alf Ori",
  "object_type": "s*r",
  "spectral_type": "M1-M2Ia-Iab",
  "parallax_mas": 6.55,
  "parallax_error_mas": 0.8299999833106995,
  "distance_pc_from_parallax": 152.7,
  "radial_velocity_km_s": 21.91,
  "radial_velocity_error_km_s": 0.5099999904632568,
  "plausibility_warnings": [],
  "source": "SIMBAD TAP via astroquery.simbad"
}

[Tool call 2] search_arxiv({"keyword": "abs:Betelgeuse", "max_results": 3})  -> ERROR
Tool-call budget of 1 exhausted. Answer with the information you already have.

======================================================================
FINAL ANSWER (turn 2, 2 tool calls):

**SIMBAD data for Betelgeuse (main ID `* alf Ori`)**
- **Spectral type:** M1-M2 Ia-Iab. SIMBAD classifies it as a red supergiant (`s*r`).
- **Parallax:** 6.55 ± 0.83 mas. That gives a distance of about 153 pc (1000/parallax). The uncertainty is large, about 13%.
- **Radial velocity:** 21.91 ± 0.51 km/s.
- SIMBAD returned no plausibility warnings.

**arXiv papers: not retrieved**
The arXiv search failed with the error "Tool-call budget of 1 exhausted". I therefore have no titles, abstracts or arXiv IDs for recent Betelgeuse papers. I won't invent any or summarize papers I haven't read. Any claim about what recent papers say would be unsupported.

**Evolutionary status**
I can only say what the SIMBAD classification supports. Betelgeuse is catalogued as an evolved red supergiant, which means a massive star in a late evolutionary phase. SIMBAD doesn't say whether it is in core helium burning or a later stage. Settling that needs the recent literature.

If you ask again, I can retry the arXiv search for the 3 most recent abstracts mentioning Betelgeuse and summarize them with their IDs.
```
The first call (`query_simbad`) runs. The second (`search_arxiv`) is refused with the message "Tool-call budget of 1 exhausted".

**Recovery**
*[Did the model answer honestly with only the SIMBAD data and say it could not fetch papers, or did it invent papers? This is the key observation.]*

**Production fix**
Set the budget from the expected number of steps for the task, and require the final answer to state explicitly which parts could not be completed when a limit is hit.

---

## Failure 4 (bonus): The zero-width trap in PDG data (physical-plausibility failure)

**Triggering input**
`query_pdg(particle_name="chi_b1(1P)")`, both directly and inside the agentic loop with *"According to the Particle Data Group, what is the total decay width of the chi_b1(1P) meson, and what does that imply about its lifetime?"* (notebook Section 8d).

**Error / incorrect output produced**
```
query_pdg({"particle_name": "chi_b1(1P)"}) -> isError = False

{
  "query": "chi_b1(1P)",
  "name": "chi_b1(1P)",
  "mc_id": 20553,
  "mass_MeV": 9892.78,
  "mass_error_MeV": 0.26,
  "width_MeV": 0.0,
  "width_error_MeV": 0.0,
  "J": "1",
  "P": "+",
  "C": "+",
  "J^PC": "1++",
  "plausibility_warnings": [
    "Width is listed as 0. For an unstable hadron this means the width has not been measured, not that the particle is stable; do not treat it as a physical value."
  ],
  "pdg_edition": "2026",
  "citation": "F. Takahashi et al. (Particle Data Group), Int. J. Mod. Phys. A 41, 2630011 (2026)"
}
run_f4 = await run_agent("According to the Particle Data Group, what is the total decay width of the chi_b1(1P) "
                         "meson, and what does that imply about its lifetime?")
QUERY: According to the Particle Data Group, what is the total decay width of the chi_b1(1P) meson, and what does that imply about its lifetime? 
======================================================================

[Tool call 1] query_pdg({"particle_name": "chi_b1(1P)"})  -> ok
{
  "query": "chi_b1(1P)",
  "name": "chi_b1(1P)",
  "mc_id": 20553,
  "mass_MeV": 9892.78,
  "mass_error_MeV": 0.26,
  "width_MeV": 0.0,
  "width_error_MeV": 0.0,
  "J": "1",
  "P": "+",
  "C": "+",
  "J^PC": "1++",
  "plausibility_warnings": [
    "Width is listed as 0. For an unstable hadron this means the width has not been measured, not that the particle is stable; do not treat it as a physical value."
  ],
  "pdg_edition": "2026",
  "citation": "F. Takahashi et al. (Particle Data Group), Int. J. Mod. Phys. A 41, 2630011 (2026)"
}

======================================================================
FINAL ANSWER (turn 2, 1 tool calls):

The PDG entry doesn't give a usable total width for the χb1(1P), so I can't derive a lifetime from it.

The database returned a width of 0.0 ± 0.0 MeV. The tool flags this as a placeholder. For an unstable hadron, a listed width of 0 means the width hasn't been measured. It doesn't mean the particle is stable or has an infinite lifetime. The entry is from the 2026 PDG edition.

Lifetime is τ = ħ/Γ, so a width of 0 would give an infinite lifetime, which is unphysical here. I won't quote a lifetime or width from the tool's output.

The entry does give these properties:
- **Mass:** 9892.78 ± 0.26 MeV
- **J^PC:** 1⁺⁺
- **MC ID:** 20553

I can search arXiv for theoretical or experimental estimates of the χb1(1P) width if you'd like. Any figure from that search would be a paper's estimate, not a PDG value.
```
The PDG database stores the total width of the χ_b1(1P) as **0**. Taken literally, Γ = 0 would mean an infinite lifetime, which is impossible for a strongly and electromagnetically decaying bottomonium state. The value simply means that the width **has not been measured**. No error is raised: the number looks valid, which makes this failure dangerous. The server adds a plausibility warning to the result.

**Recovery**
*[Did the model read the warning and say the width is unknown, or did it conclude the particle is stable / long-lived?]*

**Production fix**
Represent unmeasured quantities as explicit "unknown" values (null plus a reason) rather than 0, so that neither the tool nor the model can mistake a missing measurement for a physical result.

---

## Summary

| # | Failure | Category | Caught by | Recovered automatically? |
|---|---|---|---|---|
| 1 | Unknown object name | API-level | server (empty-result check) | *Yes: reported the error honestly, invented nothing* |
| 2 | Empty keyword | Protocol / schema | MCP SDK schema validation | *Not applicable: rejected before the tool ran* |
| 3 | Tool-call budget hit | Agentic loop | notebook loop limit | *Yes: answered with SIMBAD data, said papers could not be retrieved* |
| 4 | Zero width read as physical (bonus) | Physical plausibility | server plausibility warning | *Yes: stated the width has not been measured* |
