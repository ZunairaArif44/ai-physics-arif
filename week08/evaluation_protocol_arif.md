# Evaluation protocol: Claude agent for gluon-GPD tests on HERA J/ψ data

**Zunaira Arif**, University of Manitoba · *Generative AI in Physics Research*, Homework 8 · 3 November 2026

**AI component evaluated.** A Claude agent (`claude-sonnet-5-5`, Anthropic API) that answers questions about exclusive J/ψ electroproduction **only through my MCP server** `jpsi-gpd-server` (Homework 7). Through its four tools the agent fetches H1 and ZEUS data, runs my gluon-GPD code and fits it. This protocol measures whether the numbers the agent reports are correct, not whether my physics model is correct (criterion E1, χ²/ndf ≤ 2, reported separately).

## (a) Primary metric

**Gold-set pass rate, in percent of gold items.** An answer *a* to item *i* passes if

$$|a_i-g_i|\le\tau_i\,|g_i|,\qquad \tau_i=1\%\ \ (0.1\%\ \text{for particle masses}),$$

where *g* is the gold value in the stated unit. A missing or unparseable answer, or one in the wrong unit, fails.

**Secondary metric:** the median absolute relative deviation, in percent. Every item is asked in a fresh context, with fixed wording; the model name and date are recorded.

## (b) Baseline

**"Claude alone"**: the same model and the same questions, with **no tools and no retrieval** (criterion E3 of my proposal). It is implemented in `baseline_arif.ipynb`.

The comparison isolates what the MCP server adds. Gold values in categories D and E come from a deterministic, non-AI run of my tested code, which the agent must reproduce.

## (c) Test dataset

`gold_set_arif.json`, version 2026-11-03, 36 items. Each item has a source and a recorded derivation.

| Category | Items | Content | Source |
|---|---|---|---|
| A. data | 12 | dσ/dt values and total errors | H1 [doi:10.17182/hepdata.46134.v1](https://doi.org/10.17182/hepdata.46134.v1) (Tables 8, 10); ZEUS [doi:10.17182/hepdata.46277.v1](https://doi.org/10.17182/hepdata.46277.v1) (Table 11) |
| B. constants | 5 | M(J/ψ), Γ(J/ψ → e⁺e⁻), m_N, H1 slopes b₀ and α′ | [PDG](https://pdglive.lbl.gov/Particle.action?node=M070); H1, Eur. Phys. J. C 46 (2006) 585, [arXiv:hep-ex/0510016](https://arxiv.org/abs/hep-ex/0510016) |
| C. kinematics | 8 | x_B, ξ, t₀ and σ_L/σ_T from stated formulas | recomputed independently in the notebook |
| D. fit | 8 | K̂ and χ²/ndf of the GK double-distribution model on H1 Tables 8–10 and ZEUS Table 11 | reference run of `etac-asym` (recomputed in the notebook) |
| E. prediction | 3 | dσ/dt predictions, Shuvaev ratio R_g | reference run of `etac-asym` |

In Week 9 it grows with the W-dependence tables (H1 Table 12, ZEUS Tables 13–15) and the fitted slope B.

## (d) Success threshold

The agent succeeds if:

1. its **pass rate is at least 95 %**, which is at least 35 of the 36 items, with τ = 1 %; and
2. **no item in category D fails**, because K̂ and χ²/ndf decide the physics verdict.

**Why these numbers are physically meaningful.** The most precise data point in the test set has a total uncertainty of 8.5 % (ZEUS Table 11, |t| = 0.29 GeV²). An error of 1 % by the agent therefore moves any point by at most 0.12 standard deviations, and cannot change whether a model passes χ²/ndf ≤ 2. The 95 % level allows a single miss, which must be explained in the error analysis (Week 10).
