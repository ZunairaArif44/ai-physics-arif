"""Make results_fig1_arif.pdf for the draft results section (Homework 12, Step 1).

Zunaira Arif, University of Manitoba. Generative AI in Physics Research.

Panel (a): gold-set pass rates of Claude alone (Week 8 baseline, no tools) and of the
AI pipeline (Week 10 key result), with Clopper-Pearson 95 % intervals.
Panel (b): H1 Table 8 dsigma/dt (HEPData ins694372) against the leading-order DD and
"ours" gluon-GPD predictions at B = 0.86 GeV^-2, each scaled by its fitted normalization.

Inputs (no network needed):
  * pass counts: results/baseline_comparison_arif.csv (written by run_result_arif.py)
  * H1 Table 8 data: dsigma_dt_arif.parquet (written by data_pipeline_arif.py)
  * unnormalized leading-order GPD predictions: typed in below, as printed by my GPD code
    (predict_jpsi tool of the Week 7 MCP server, B = 0.86 GeV^-2; see jpsi_gpd_model_status.md, Sec. 6.3)

Run:  python make_results_fig1_arif.py   (or: make reproduce)  -> results/results_fig1_arif.pdf
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import beta, fisher_exact


def clopper_pearson(k, n, alpha=0.05):
    lo = 0.0 if k == 0 else beta.ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - alpha / 2, k + 1, n - k)
    return lo, hi


HERE = Path(__file__).resolve().parent


def load_counts():
    """(n items, passed by Claude alone, passed by the AI pipeline) for each category, from the result table."""
    df = pd.read_csv(HERE / "results" / "baseline_comparison_arif.csv")
    truth = lambda s: s.astype(str).str.lower().eq("true")
    def row(sub):
        return (len(sub), int(truth(sub["claude_alone_passed"]).sum()), int(truth(sub["ai_pipeline_passed"]).sum()))
    return {"data (A)": row(df[df["category"] == "A"]), "kinematics (C)": row(df[df["category"] == "C"]),
            "all items": row(df)}


def load_h1_table8():
    """H1 Table 8 (Q^2 = 3.2 GeV^2): |t| used, bin edges, dsigma/dt and total errors (nb/GeV^2)."""
    df = pd.read_parquet(HERE / "dsigma_dt_arif.parquet")
    g = df[(df["experiment"] == "H1") & (df["table"] == "Table 8")].sort_values("abs_t_used_GeV2")
    return (g["abs_t_used_GeV2"].to_numpy(float), g["abs_t_low_GeV2"].to_numpy(float), g["abs_t_high_GeV2"].to_numpy(float),
            g["dsigma_dt_nb_GeV2"].to_numpy(float), g["total_error_nb_GeV2"].to_numpy(float))


# Unnormalized leading-order predictions (nb/GeV^2) at B = 0.86 GeV^-2
PRED = {
    "DD, $B=0.86$": np.array([515.5, 358.5, 204.3, 39.91]),
    "ours, $B=0.86$": np.array([522.1, 350.9, 178.9, 19.12]),
}
STYLE = {"DD, $B=0.86$": ("#1F4E79", "-"), "ours, $B=0.86$": ("#B85C00", "--")}


def fit_norm(d, e, t):
    """One free normalization K: chi2(K) = sum (d - K t)^2 / e^2."""
    w = 1.0 / e**2
    k = np.sum(d * t * w) / np.sum(t**2 * w)
    sk = np.sum(t**2 * w) ** -0.5
    chi2_ndf = np.sum((d - k * t) ** 2 * w) / (len(d) - 1)
    return k, sk, chi2_ndf


def main():
    COUNTS = load_counts()
    T_CENTRE, T_LOW, T_HIGH, DATA, ERR = load_h1_table8()
    for lab, (n, kb, ka) in COUNTS.items():
        lb, hb = clopper_pearson(kb, n)
        la, ha = clopper_pearson(ka, n)
        print(f"{lab:15s} Claude alone {kb}/{n} [{lb:.3f}, {hb:.3f}]   AI pipeline {ka}/{n} [{la:.3f}, {ha:.3f}]")
    n, kb, ka = COUNTS["all items"]
    print("Fisher exact two-sided p (all items):", fisher_exact([[ka, n - ka], [kb, n - kb]])[1])

    plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 7,
                         "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False,
                         "axes.spines.right": False, "legend.frameon": False, "pdf.fonttype": 42})
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.75), gridspec_kw={"width_ratios": [1, 1.15]})

    labs = list(COUNTS)
    x = np.arange(len(labs))
    w = 0.36
    for off, key, name, colour in [(-w / 2, 1, "Claude alone (no tools)", "#9E9E9E"),
                                   (w / 2, 2, "AI pipeline (tools)", "#1F4E79")]:
        ks = np.array([COUNTS[l][key] for l in labs])
        ns = np.array([COUNTS[l][0] for l in labs])
        p = ks / ns
        ci = np.array([clopper_pearson(k, n) for k, n in zip(ks, ns)])
        a.bar(x + off, 100 * p, w, color=colour, label=name, zorder=2)
        a.errorbar(x + off, 100 * p, yerr=[100 * (p - ci[:, 0]), 100 * (ci[:, 1] - p)], fmt="none",
                   ecolor="black", elinewidth=0.8, capsize=2, zorder=3)
        for xi, k, n, hi in zip(x + off, ks, ns, ci[:, 1]):
            if key == 1:
                a.text(xi, 100 * hi + 2, f"{k}/{n}", ha="center", va="bottom", fontsize=7)
            else:
                a.text(xi, 6, f"{k}/{n}", ha="center", va="bottom", fontsize=7, color="white")
    a.set_xticks(x)
    a.set_xticklabels(labs)
    a.set_ylabel("pass rate (%), 95 % CI")
    a.set_ylim(0, 128)
    a.set_yticks([0, 25, 50, 75, 100])
    a.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.02), columnspacing=1.0, handlelength=1.2)
    a.set_title("Gold set, tolerance 1 %", loc="left", pad=10)
    a.text(-0.18, 1.02, "a", transform=a.transAxes, fontweight="bold", fontsize=10)

    b.errorbar(T_CENTRE, DATA, yerr=ERR, xerr=[T_CENTRE - T_LOW, T_HIGH - T_CENTRE], fmt="o", color="black",
               ms=3.5, elinewidth=0.8, capsize=0, label="H1 data (Table 8)", zorder=3)
    for name, t in PRED.items():
        k, sk, chi = fit_norm(DATA, ERR, t)
        print(f"H1 Table 8, {name}: K = {k:.3f} +- {sk:.3f}, chi2/ndf = {chi:.2f}")
        colour, ls = STYLE[name]
        b.plot(T_CENTRE, k * t, ls, color=colour, marker="s", ms=2.5, lw=1.2,
               label=f"{name}: $\\hat K$={k:.2f}, $\\chi^2$/ndf={chi:.2f}")
    b.set_yscale("log")
    b.set_xlim(0, 1.25)
    b.set_xlabel(r"$|t|$ (GeV$^2$)")
    b.set_ylabel(r"$d\sigma/dt$ (nb/GeV$^2$)")
    b.legend(loc="upper right")
    b.set_title(r"$Q^2=3.2$ GeV$^2$, $W=40$–$160$ GeV", loc="left", pad=10)
    b.text(-0.16, 1.02, "b", transform=b.transAxes, fontweight="bold", fontsize=10)

    fig.tight_layout()
    (HERE / "results").mkdir(exist_ok=True)
    fig.savefig(HERE / "results" / "results_fig1_arif.pdf", metadata={"CreationDate": None})
    plt.close(fig)
    print("wrote results/results_fig1_arif.pdf")


if __name__ == "__main__":
    main()
