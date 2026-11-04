# Annotated bibliography

**Zunaira Arif**, University of Manitoba · *Generative AI in Physics Research*, Homework 8

Project: a Claude agent that tests leading-order gluon-GPD models on HERA exclusive J/ψ data, only through my MCP server. Citations are in AIP style.

---

**[1]** A. M. Bran, S. Cox, O. Schilter, C. Baldassari, A. D. White, and P. Schwaller, "Augmenting large language models with chemistry tools," Nat. Mach. Intell. **6**, 525–535 (2024). [doi:10.1038/s42256-024-00832-8](https://doi.org/10.1038/s42256-024-00832-8); [arXiv:2304.05376](https://arxiv.org/abs/2304.05376).

**(a) AI method.** ChemCrow is a GPT-4 agent (temperature 0.1) that reasons step by step and calls 18 expert-designed chemistry tools.

**(b) Evaluation.** On 14 tasks, four expert chemists graded ChemCrow and GPT-4 without tools for chemical correctness, quality of reasoning and task completion. An LLM judge ("EvaluatorGPT") graded the same answers.

**(c) Adequacy.** One strength: the comparison of the same model with and without tools isolates what the tools add. The authors also show the LLM judge is unreliable: it preferred GPT-4 even when GPT-4 was clearly wrong. One omission: there is no numerical ground truth, only 14 subjectively scored tasks, and repeatability was checked on a single task (five runs, two with a wrong mechanism).

**(d) Adaptation.** My E3 comparison uses their design of the same model with and without tools. I will score only against numeric gold values, never with an LLM judge. In Week 10 I will ask every gold item five times in each condition and report the spread of the pass rate.

---

**[2]** J. Grigsby, B. Kriesten, J. Hoskins, S. Liuti, P. Alonzi, and M. Burkardt, "Deep learning analysis of deeply virtual exclusive photoproduction," Phys. Rev. D **104**, 016001 (2021). [doi:10.1103/PhysRevD.104.016001](https://doi.org/10.1103/PhysRevD.104.016001); [arXiv:2012.04801](https://arxiv.org/abs/2012.04801).

**(a) AI method.** FemtoNet is a pair of fully connected neural networks (hidden layers of 2048 units, with dropout) that map (x_B, t, Q², beam energy, φ) to the DVCS cross sections σ_UU and σ_LU. Uncertainties come from Monte Carlo dropout.

**(b) Evaluation.** About 3,900 Jefferson Lab points are split 70/20/10 by kinematic bin. The metrics are the median absolute percentage error and an "accuracy": the fraction of predictions inside the experimental error bars. FemtoNet scores 9.99 % and 61.97 % (σ_UU, test set), beating linear regression, support vector regression and a theory model.

**(c) Adequacy.** Strengths: the split is by bin, the baselines are named, and the accuracy metric is tied to the experimental errors. Omission: no χ²/ndf is reported, correlated systematic errors are ignored, and extrapolation in ξ and Q² is judged only by eye.

**(d) Adaptation.** For every table in Week 9, next to χ²/ndf I will report their accuracy metric: the percentage of J/ψ dσ/dt points whose fitted prediction lies inside the experimental error bar.

---

**[3]** H. Moutarde, P. Sznajder, and J. Wagner, "Unbiased determination of DVCS Compton form factors," Eur. Phys. J. C **79**, 614 (2019). [doi:10.1140/epjc/s10052-019-7117-5](https://doi.org/10.1140/epjc/s10052-019-7117-5); [arXiv:1905.02089](https://arxiv.org/abs/1905.02089).

**(a) AI method.** Eight small neural networks (inputs ξ, t, Q²; six tanh neurons) parametrize four Compton form factors. They are trained by a genetic algorithm with early stopping, and the uncertainties come from 100 data replicas.

**(b) Evaluation.** A global fit to 2624 DVCS points (HERMES, CLAS, Hall A, COMPASS, H1, ZEUS) gives χ² per point 0.85, also listed per data set. A closure test on pseudo-data from the GK model gives 1.13.

**(c) Adequacy.** Strengths: the per-data-set χ² exposes tensions (H1 2005: 3.17), and the closure test uses a known truth. Omissions: the random validation split thins the sparse HERA points, and the Hall A unpolarized cross sections are excluded from the nominal fit (χ²/n = 9.96 when tested).

**(d) Adaptation.** In Week 9 I will run a closure test. I will generate pseudo-data from my DD model at the exact H1 and ZEUS kinematics and errors, with Gaussian noise, and require the agent's fit to recover the input slope B within one standard deviation.
