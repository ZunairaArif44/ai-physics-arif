"""Fit the |t|-slope b of dsigma/dt = A exp(-b|t|) to each H1 and ZEUS Q^2 bin, and compare
with the slopes H1 published (HEPData record ins694372, Table 13).

Zunaira Arif, University of Manitoba. Generative AI in Physics Research, final project.

Input:  dsigma_dt_arif.parquet and published_slopes_arif.parquet (written by data_pipeline_arif.py)
Output: results/slopes_arif.csv
Method: weighted least squares with the total errors (stat and sys in quadrature), at the |t|
        value the pipeline records for each bin (abs_t_used_GeV2); bin-to-bin correlations and
        normalization uncertainties are ignored. b's error is the fit error scaled by
        sqrt(chi2/ndf) when chi2/ndf > 1.
Run:    python fit_slopes_arif.py        (or: make reproduce)
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

HERE = Path(__file__).resolve().parent


def model(t, a, b):
    return a * np.exp(-b * t)


def main():
    df = pd.read_parquet(HERE / "dsigma_dt_arif.parquet")
    published = pd.read_parquet(HERE / "published_slopes_arif.parquet")
    rows = []
    # Q^2-binned |t| spectra: H1 Tables 8-10, ZEUS Table 11 (Tables 12-16 are binned in W, not |t|)
    use = df[df["table"].isin(["Table 8", "Table 9", "Table 10", "Table 11"])]
    for (exp, table, q2, sel), g in use.groupby(["experiment", "table", "Q2_GeV2", "selection"]):
        g = g.sort_values("abs_t_used_GeV2")
        t = g["abs_t_used_GeV2"].to_numpy(float)
        y = g["dsigma_dt_nb_GeV2"].to_numpy(float)
        e = g["total_error_nb_GeV2"].to_numpy(float)
        if len(t) < 3:
            continue
        p, cov = curve_fit(model, t, y, p0=(y[0], 4.0), sigma=e, absolute_sigma=True)
        chi2 = float(np.sum(((y - model(t, *p)) / e) ** 2))
        ndf = len(t) - 2
        scale = max(1.0, np.sqrt(chi2 / ndf))
        rows.append({"experiment": exp, "table": table, "selection": int(sel), "Q2_GeV2": q2, "n_points": len(t),
                     "b_GeV_minus2": round(float(p[1]), 3), "b_error_GeV_minus2": round(float(np.sqrt(cov[1, 1]) * scale), 3),
                     "chi2_ndf": round(chi2 / ndf, 2)})
    out = pd.DataFrame(rows)
    (HERE / "results").mkdir(exist_ok=True)
    out.to_csv(HERE / "results" / "slopes_arif.csv", index=False)
    print(out.to_string(index=False))

    pub = published.assign(total=np.hypot(published["stat_GeV_minus2"], published["sys_GeV_minus2"]))
    for exp in ("H1", "ZEUS"):
        sub = out[out["experiment"] == exp]
        w = 1 / sub["b_error_GeV_minus2"] ** 2
        mean = float(np.sum(w * sub["b_GeV_minus2"]) / np.sum(w))
        err = float(np.sum(w) ** -0.5)
        print(f"\n{exp}: weighted mean of my fitted slopes b = {mean:.2f} +- {err:.2f} GeV^-2 ({len(sub)} Q^2 bins)")
        if exp == "H1":  # H1 published its own slopes in the same HEPData record
            for _, r in pub.iterrows():
                pull = (mean - r["b_GeV_minus2"]) / np.hypot(err, r["total"])
                print(f"  H1 published ({r['table']}, W = {r['W_GeV']} GeV): b = {r['b_GeV_minus2']:.2f} +- {r['total']:.2f}"
                      f"  -> difference {pull:+.1f} sigma")

if __name__ == "__main__":
    main()
