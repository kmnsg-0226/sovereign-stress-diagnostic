"""Conditional LOEO and country holdout: does M1 beat M0 when events/countries are held out?"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from common import COUNTRIES, OUT
import conditional_incremental_test as ci
import transition_prediction_test as tp

MAJOR = {"UK 2022": ("UK", "2022-09-01", "2022-12-31"),
         "Italy 2018": ("Italy", "2018-09-01", "2018-12-31"),
         "US 2026": ("US", "2026-06-01", "2026-08-18")}
H = 10


def fit_pred(train, test, cols, ycol):
    mu, sd = train[cols].mean(), train[cols].std().replace(0, 1)
    m = LogisticRegression(max_iter=3000, class_weight="balanced")
    m.fit(((train[cols] - mu) / sd).values, train[ycol].values)
    return m.predict_proba(((test[cols] - mu) / sd).values)[:, 1]


def main():
    pd.set_option("display.width", 240)
    X, panels, feats = ci.prep()
    ycol = f"y{H}"
    d = X.dropna(subset=ci.ALLF + [ycol])

    # ---- conditional LOEO
    rows = []
    for name, (c, a, b) in MAJOR.items():
        mask = (d.country == c) & (d.index >= pd.Timestamp(a)) & (d.index <= pd.Timestamp(b))
        train, test = d[~mask], d[mask]
        if len(test) < 10 or test[ycol].nunique() < 2:
            rows.append({"event": name, "note": "insufficient variation"}); continue
        p0 = fit_pred(train, test, ci.MODELS["M0_raw"], ycol)
        p1 = fit_pred(train, test, ci.MODELS["M1_raw_plus_excess"], ycol)
        rows.append({"event": name, "n_test": len(test), "n_events": int(test[ycol].sum()),
                     "M0_PR": average_precision_score(test[ycol], p0),
                     "M1_PR": average_precision_score(test[ycol], p1),
                     "dPR": average_precision_score(test[ycol], p1) - average_precision_score(test[ycol], p0),
                     "M0_AUC": roc_auc_score(test[ycol], p0), "M1_AUC": roc_auc_score(test[ycol], p1)})
    L = pd.DataFrame(rows); L.round(4).to_csv(OUT / "conditional_loeo.csv", index=False)
    print(f"CONDITIONAL LEAVE-ONE-EVENT-OUT (h={H})")
    print(L.round(4).to_string(index=False))

    # ---- conditional country holdout
    rows = []
    for c in COUNTRIES:
        train = d[d.country != c]
        test = d[(d.country == c) & (d.index.year >= tp.FIRST_TEST_YEAR)]
        if len(test) < 200 or test[ycol].nunique() < 2:
            continue
        p0 = fit_pred(train, test, ci.MODELS["M0_raw"], ycol)
        p1 = fit_pred(train, test, ci.MODELS["M1_raw_plus_excess"], ycol)
        y = test[ycol]
        rows.append({"held_out": c, "n": len(test), "base_%": round(y.mean() * 100, 2),
                     "M0_PR": average_precision_score(y, p0), "M1_PR": average_precision_score(y, p1),
                     "dPR": average_precision_score(y, p1) - average_precision_score(y, p0),
                     "M0_Brier": brier_score_loss(y, p0), "M1_Brier": brier_score_loss(y, p1),
                     "dBrier_improve": brier_score_loss(y, p0) - brier_score_loss(y, p1)})
    C = pd.DataFrame(rows); C.round(4).to_csv(OUT / "conditional_country_holdout.csv", index=False)
    print(f"\nCONDITIONAL COUNTRY HOLDOUT (h={H})")
    print(C.round(4).to_string(index=False))
    print(f"  countries where M1 > M0 on PR-AUC: {int((C.dPR > 0).sum())}/{len(C)}")

    # ---- plots
    M = pd.read_csv(OUT / "conditional_incremental_metrics.csv")
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.3))
    piv = M.pivot(index="h", columns="model", values="PR_AUC")
    piv.plot.bar(ax=ax[0], rot=0); ax[0].set_title("OOS PR-AUC by model"); ax[0].set_ylabel("PR-AUC")
    dd = M[M.model == "M1_raw_plus_excess"]
    ax[1].bar(dd.h.astype(str), dd.dPR_AUC, color="#4c78a8")
    ax[1].errorbar(dd.h.astype(str), dd.dPR_AUC,
                   yerr=[dd.dPR_AUC - dd.dPR_AUC_ci_lo, dd.dPR_AUC_ci_hi - dd.dPR_AUC],
                   fmt="none", ecolor="k", capsize=5)
    ax[1].axhline(0, color="k"); ax[1].set_title("Δ PR-AUC (M1 − M0), 95% block-bootstrap CI")
    MB = pd.read_csv(OUT / "matched_raw_stress.csv")
    xx = np.arange(len(MB)); w = .38
    ax[2].bar(xx - w/2, MB["esc_low_%"], w, yerr=MB.ci95_low_pp, label="low excess", capsize=4)
    ax[2].bar(xx + w/2, MB["esc_high_%"], w, yerr=MB.ci95_high_pp, label="high excess", capsize=4)
    ax[2].set_xticks(xx, MB.raw_band); ax[2].set_xlabel("raw stress band")
    ax[2].set_ylabel("10D escalation rate (%)"); ax[2].set_title("Matched raw-stress bands"); ax[2].legend()
    for a in ax: a.grid(alpha=.3, axis="y")
    fig.tight_layout(); fig.savefig(OUT / "conditional_pr_auc_comparison.png", dpi=110); plt.close(fig)

    CO = pd.read_csv(OUT / "conditional_coefficients.csv")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for h, g in CO.groupby("h"):
        ax.plot(g.year, g.excess_median, marker="o", ms=4, label=f"beta_excess h={h}")
    ax.axhline(0, color="k", lw=.8)
    ax.set_title("Coefficient stability: beta_excess by walk-forward fold (standardised)")
    ax.set_xlabel("test year"); ax.set_ylabel("coefficient"); ax.grid(alpha=.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "conditional_coefficient_stability.png", dpi=110); plt.close(fig)

    MB.plot.bar(x="raw_band", y=["esc_low_%", "esc_high_%"], figsize=(8, 4),
                title="Escalation rate by raw-stress band and excess level").figure.savefig(
        OUT / "matched_raw_stress_escalation.png", dpi=110)
    plt.close("all")
    print("\nwrote 3 conditional plots")


if __name__ == "__main__":
    main()
