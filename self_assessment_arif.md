# Self-assessment: final project

Zunaira Arif, University of Manitoba · *Generative AI in Physics Research*, Homework 13

Project: *Can a language-model agent be trusted with gluon GPDs? A tool-grounded test on HERA exclusive J/ψ electroproduction.* Paper: `paper/paper_final_arif.pdf`. Release: `v1.0-final`.

## My strongest result

The tool-grounded Claude agent returned all 20 pre-registered physics quantities within 1 % of independent gold values: 12 measured dσ/dt values and 8 kinematic quantities.
- **The scores:** a pass rate of 100 % (95 % interval 83.2–100 %), against 4/20 for the same model without tools (5.7–43.7 %; Fisher p = 1.5 × 10⁻⁷).
- **The checks:** my code alone, with no AI, also scores 20/20, so the comparison isolates what the agent adds. The result rebuilds offline from a fresh clone with one command (`make reproduce`), and `make check` confirms identical output hashes.
- **The physics cross-check:** fits to the H1 spectra the agent retrieves give a |t|-slope b = 3.94 ± 0.26 GeV⁻². This agrees within 0.3σ with H1's own published slopes (3.77–3.84 ± 0.4–0.6 GeV⁻²).

## My biggest methodological limitation

**The evaluation certifies transmission, not correctness, and it is small.**
- **The agent cannot check my code.** It repeats faithfully what my code produces, so an error in my pipeline would pass straight through. My pipeline did have such an error: 33 |t| bin centres filled in silently. It was found by logging, not by the agent.
- **Twenty items are too few.** Even a perfect score proves only a pass rate above 83 %; demonstrating 95 % needs at least 72 items.
- **One run per item.** The run-to-run spread of live answers is unmeasured, because this model does not accept a temperature setting.
- **The model I tested is incomplete.** The leading-order GPD model fits the |t|-shape only with a slope parameter I set rather than fitted, and its normalization is 2–5 times too large.

## One specific thing I would do differently

I would **build the evaluation before the tools, and make it large and repeated from the start.**
- **More items:** at least 72 gold items, including items whose correct answer requires noticing a problem in the data (a missing bin centre, an overlapping Q² selection), so that the test measures whether the agent detects errors, not only whether it transmits numbers.
- **Repeated runs:** five live runs per item, with the same token budget for the baseline and the agent.

I would also put the paper figure and the slope fits into `make reproduce` from the first week, instead of adding them at the end.

## After the showcase

**Questions I was asked, and how I answered**
- *Why did Claude alone answer only 4 of 20?* I said it was because of the 400-token limit I had set on the baseline, and that I should not have put a token limit on either Claude alone or the pipeline.
- *Did Claude alone and the pipeline have access to the latest HEP data?* *What was the pipeline built on?* I could not explain these well on the spot. The answers are below.
- *What is the pipeline for?* I said I built it to improve my proposed GPD model: to keep testing the model against the data and fixing it until the fit is good (χ²/ndf ≈ 1).

**What I would now explain differently**
- **Why Claude alone failed: the token limit is only part of the answer.** Claude alone had no internet, files or tools, so it could not open any data table. It failed all 12 measured-value questions because it could only guess plausible numbers from training. The token limit explains only the 4 failed multi-step kinematics questions. Even if those had passed, it would score 8/20, still far below 20/20 (p = 4.5 × 10⁻⁵). In future I would use the same, generous token budget for both.
- **Data access:** only the pipeline had the data. It downloads the published H1 (HEPData record ins694372) and ZEUS J/ψ tables from the HEPData API, keeps a cached copy, and records the source, download time and SHA-256 fingerprint of each in a provenance file.
- **What the pipeline is built on:**
  - Python 3.13, with pandas for the tables, requests and tenacity for downloading with retries, and scipy for the fits.
  - A SQLite cache, so it runs offline.
  - Claude Sonnet 5.5 as the agent, allowed to answer only through two tools: a cross-section lookup and a kinematics calculator.
  - A Makefile, so `make reproduce` rebuilds everything with one command, and `requirements.txt` for the environment.
- **The pipeline's purpose:** I would say more precisely that the version I presented tests whether the AI reports the data and kinematics correctly. The GPD model was tested by my own code, not by the AI. Using the pipeline to refit and fix my model, by dropping R(z) and fitting B and α′ until χ²/ndf ≈ 1, is the next step I am building towards.

---

*AI-use disclosure: Claude (Opus 5.5) helped draft this self-assessment from my paper and repository; the judgements are mine.*
