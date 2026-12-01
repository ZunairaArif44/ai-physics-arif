# AI Tools and Ethics Statement

Zunaira Arif, University of Manitoba. *Generative AI in Physics Research*, course project: tool-grounded tests of gluon GPD models on HERA exclusive J/ψ data.

## Tools used and their purpose

AI appears in this project in two roles: as the object of study, and as an assistant. I chose the research question and the H1/ZEUS data, set the evaluation criteria and 1% tolerance, ran and checked every step on my own computer, and made the physics interpretation.

1. **Claude Sonnet 5.5 (`claude-sonnet-5-5`, Anthropic API): the object of study.**
   - In the Week 8 baseline it answered 20 data and kinematics questions with no tools.
   - In Weeks 9–10 it answered the same questions using my two pipeline tools, `get_dsigma_dt` and `compute_kinematics`.
   - Every value it reported had to come from a tool call.
2. **Claude Opus 5.5 (`claude-opus-5-5`, Claude app), and earlier Claude models in the same app: an assistant.** Its uses were:
   - **code generation:** the MCP server fixes (Week 7), the baseline notebook (Week 8), the HEPData/INSPIRE pipeline and lab notebooks (Week 9), and the JSON logging, agent and reproduction scripts (Week 10);
   - **documentation:** drafting the READMEs, REPRODUCIBILITY.md and BUG_LOG.md;
   - **guidance and explanation:** terminal instructions; physics and Python concepts.

   Nearly all of the Python code was AI-drafted. I ran, tested and checked it.

## How AI output was verified

- **Gold values independent of AI.** The Week 8 answer key comes directly from the published HEPData tables (H1, [hep-ex/0510016](https://arxiv.org/abs/hep-ex/0510016); ZEUS, [hep-ex/0404008](https://arxiv.org/abs/hep-ex/0404008)) and closed-form kinematics; the pipeline alone reproduces all 20.
- **Agent scores.** Answers pass only within 1% of the gold value:
  - Claude alone passed 4/20;
  - Claude with the pipeline tools passed 20/20 in the Week 9 run;
  - it passed 20/20 again in a logged Week 10 live run with pinned settings.
- **Reproducibility.** Identical SHA-256 hashes for the data tables across independent downloads; bit-identical figures and tables across replay runs.
- **Physics sanity check.** My fitted |t|-slopes (3.5–4.6 GeV⁻²) agree with H1's published 3.86 ± 0.34 GeV⁻².
- **Bugs in AI-written code.** These were found by testing and recorded in BUG_LOG.md. Examples:
  - a silent failure that left 33 missing |t| bin centres unlogged;
  - over-redaction in the logger.

## Limitations a reader should know

- **I did not review the code line by line.** My Python is limited, so I verified outputs against independent values. Untested code paths may contain errors.
- **The same model family built and was evaluated.** Claude wrote the pipeline that Claude Sonnet is evaluated with. The answer key is independent, but a design that unintentionally suits Claude cannot be ruled out.
- **The model's sampling cannot be fixed.** `claude-sonnet-5-5` refuses `temperature`, so results are reproduced by replaying recorded answers.
- **The evaluation is small.** It has 20 items and a single run per condition. A 20/20 score measures faithful tool use, not physics reasoning.
- **The physics conclusions are preliminary.** The |t|-slope fits use total errors only and ignore correlations, and my GPD model's slope parameter still needs refitting.
- **Privacy.** No API key was ever given to an AI tool.
