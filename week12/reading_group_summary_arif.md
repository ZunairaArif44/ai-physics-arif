# Reading group summary, Week 12

Zunaira Arif, University of Manitoba · *Generative AI in Physics Research*, Homework 12, Step 2

These are the two cross-cutting reproducibility papers of the combined seminar.

## 1. M. Hutson, "Artificial intelligence faces reproducibility crisis", *Science* 359, 725 (2018)

[doi:10.1126/science.359.6377.725](https://doi.org/10.1126/science.359.6377.725)

**Main claim.** AI research has a reproducibility crisis, because code, data and training details are rarely shared and results depend on choices that papers do not report.

**Strongest aspect of the evidence.** Concrete numbers. O. E. Gundersen's survey of 400 algorithms from two top AI conferences found that only 6 % of presenters shared the algorithm's code. P. Henderson showed that reinforcement-learning results change with nothing more than the random seed.

**Weakest aspect.** It is a news report, and the survey counts whether code was *shared*, not whether results *reproduced*.

**Question for the author.** How many of the papers that did share code could actually be rerun by an outsider?

## 2. S. Kapoor and A. Narayanan, "Leakage and the reproducibility crisis in machine-learning-based science", *Patterns* 4, 100804 (2023)

[arXiv:2207.07048](https://arxiv.org/abs/2207.07048)

**Main claim.** Data leakage is a widespread cause of irreproducible machine-learning-based science. It affects at least 294 papers in 17 fields.

**Strongest aspect of the evidence.** The civil-war-prediction case study. By reviewing the code, the authors showed that once leakage is corrected, complex ML models do no better than decades-old logistic regression. They also give an eight-type taxonomy of leakage and propose "model info sheets" to catch it.

**Weakest aspect.** The 294 papers are compiled from earlier reviews in fields that happened to be reviewed. The number is therefore a lower bound, not an estimated rate.

**Question for the authors.** Would model info sheets catch errors in physics pipelines, where the "data" are curated tables and the risk is wrong units or binning rather than train–test overlap?

## Relevance to my project

My Week 10 pipeline had a silent error of this kind (33 |t| bin centres filled in without any log entry); a record of every step exposed it.
