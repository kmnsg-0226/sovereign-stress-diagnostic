"""Stage 3C: incremental-information testing and final research conclusion.

H0: the Fiscal Risk Score adds NO incremental information once conventional macro state is known.
H1: it contributes economically and statistically meaningful incremental information.

Everything from Stages 1-3.5 is frozen and imported. No trading strategy, no flexible
supervised ML (ridge/elastic net appear only as a regularisation robustness check).

Anti-leakage: forward returns start at t+1. All fitting data ends 2026-08-18; the
2026-08-19 Treasury buyback announcement onward is a live out-of-sample policy period.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stage2 as s2
import stage3 as s3
import stage35 as s35
import stage3b as s3b

ROOT = Path(__file__).parent
PROC, PLOTS = ROOT / "data/processed", ROOT / "plots"
CUTOFF, BUYBACK = s3.CUTOFF, s35.BUYBACK

TARGETS = ["GDX-SPY", "SLV-SPY", "VNQ-SPY", "XHB-SPY", "XLU-SPY", "EFA-SPY", "QQQ-SPY"]
HORIZONS = (5, 20, 60)
RNG = np.random.default_rng(11)

# Candidate controls from the Stage 3C brief. Pruned by VIF before use.
CANDIDATES = ["SPY_ret20", "spy_rvol20", "vix_chg20", "vix_level", "credit_ig_chg20",
              "credit_ig_level", "hy_vs_ig_ret20", "ust30y_real_chg20", "ust30y_real_level",
              "be30y_chg20", "term_premium_chg20", "s2s30_chg20", "dxy_ret20", "gold_usd_ret20"]

# Pre-specified risk-off state = the FROZEN Stage 3.5 economic rule, applied daily.
def riskoff_dummy(D):
    return ((D.SPY_ret20 <= -3) & (D.vix_chg20 >= 0) & (D.ust30y_nominal_chg20 <= 0)).astype(float)


def vif_prune(X, thresh=10.0, keep=("SPY_ret20", "vix_chg20", "credit_ig_chg20",
                                    "ust30y_real_chg20", "be30y_chg20", "term_premium_chg20")):
    """Drop the highest-VIF variable until all VIF < thresh. `keep` are economically primary."""
    cols, dropped = list(X.columns), []
    while True:
        v = {}
        for c in cols:
            others = [o for o in cols if o != c]
            r2 = s3b._r2(X[c].values, X[others].values)
            v[c] = 1 / max(1 - r2, 1e-12)
        worst = max((c for c in cols if c not in keep), key=lambda c: v[c], default=None)
        if worst is None or v[worst] < thresh:
            return cols, dropped, pd.Series(v).sort_values(ascending=False)
        cols.remove(worst)
        dropped.append((worst, round(v[worst], 1)))


def build():
    df = s2.load()
    df = df[df.index <= CUTOFF]
    comp, sc = s2.score(s2.zscores(s2.features(df)), s2.SPECS["primary"])
    pct = s2.trailing_pct(sc)
    px = s3.load_prices()
    sig = sc.dropna().index.intersection(px.index)
    panel = df.reindex(sig)[["ust30y_nominal", "ust30y_real", "be30y", "ust10y_real",
                             "s2s30", "s5s30", "gold_usd", "dxy"]].join(s35.macro_panel(sig))
    panel["SPY"] = px.SPY.reindex(sig)
    D = s35.episode_matrix(sig, panel, s35.auctions_30y())
    F = s3b.forwards(px, sig, TARGETS)
    return df, sc, pct, px, sig, D, F


def dataset(F, D, sc, a, h, controls, extra=None):
    cols = [F[h][a].rename("y"), D[controls], sc.rename("Fiscal")]
    if extra is not None:
        cols.append(extra)
    return pd.concat(cols, axis=1).dropna()


def _ic(y, X, k):
    e = y - np.column_stack([np.ones(len(y)), X]) @ np.linalg.lstsq(
        np.column_stack([np.ones(len(y)), X]), y, rcond=None)[0]
    n = len(y)
    ll = n * np.log(max((e @ e) / n, 1e-300))
    return ll + 2 * k, ll + k * np.log(n)


def nested(F, D, sc, controls, mask=None, tag="full", targets=TARGETS, horizons=HORIZONS):
    """Model A (macro only) vs Model B (macro + Fiscal). gamma is the coefficient of interest."""
    from scipy.stats import norm
    rows = []
    for a in targets:
        for h in horizons:
            d = dataset(F, D, sc, a, h, controls)
            if mask is not None:
                d = d.loc[d.index.intersection(mask)]
            if len(d) < 200:
                continue
            y = d.y.values * 100
            XA, XB = d[controls].values, d[controls + ["Fiscal"]].values
            bA, seA, r2A, adjA = s3b.ols_hac(y, XA, h)
            bB, seB, r2B, adjB = s3b.ols_hac(y, XB, h)
            g, se = bB[-1], seB[-1]
            t = g / se if se > 0 else np.nan
            aicA, bicA = _ic(y, XA, XA.shape[1] + 1)
            aicB, bicB = _ic(y, XB, XB.shape[1] + 1)
            f = d.Fiscal
            rows.append({
                "sample": tag, "asset": a, "h": h, "n": len(d),
                "gamma": g, "se": se, "t": t, "p": 2 * (1 - norm.cdf(abs(t))),
                "R2_A": r2A, "R2_B": r2B, "dR2": r2B - r2A,
                "adjR2_A": adjA, "adjR2_B": adjB,
                "partial_R2": (r2B - r2A) / max(1 - r2A, 1e-12),
                "dAIC_B_minus_A": aicB - aicA, "dBIC_B_minus_A": bicB - bicA,
                "econ_p50_to_p90_pp": g * (f.quantile(.90) - f.quantile(.50)),
            })
    return pd.DataFrame(rows)


def residualization(F, D, sc, controls):
    """Is the Fiscal Risk Score just a recombination of conventional macro variables?"""
    from scipy.stats import norm
    rows = []
    for a in TARGETS:
        for h in HORIZONS:
            d = dataset(F, D, sc, a, h, controls)
            if len(d) < 200:
                continue
            X = np.column_stack([np.ones(len(d)), d[controls].values])
            fit = X @ np.linalg.lstsq(X, d.Fiscal.values, rcond=None)[0]
            resid = d.Fiscal.values - fit
            span = 1 - (resid @ resid) / ((d.Fiscal.values - d.Fiscal.mean()) ** 2).sum()
            b, se, r2, adj = s3b.ols_hac(d.y.values * 100, resid.reshape(-1, 1), h)
            t = b[1] / se[1] if se[1] > 0 else np.nan
            rows.append({"asset": a, "h": h, "n": len(d),
                         "R2_fiscal_on_macro": span, "beta_resid": b[1], "t_resid": t,
                         "p_resid": 2 * (1 - norm.cdf(abs(t))), "R2_from_resid": r2})
    return pd.DataFrame(rows)


def interaction(F, D, sc, controls, ro):
    """Pre-specified: is any fiscal effect confined to the frozen risk-off state?"""
    from scipy.stats import norm
    rows = []
    for a in TARGETS:
        for h in (20, 60):
            d = dataset(F, D, sc, a, h, controls, extra=ro.rename("RiskOff"))
            if len(d) < 200 or d.RiskOff.sum() < 20:
                continue
            d = d.assign(FiscalxRiskOff=d.Fiscal * d.RiskOff)
            cols = controls + ["Fiscal", "RiskOff", "FiscalxRiskOff"]
            b, se, r2, adj = s3b.ols_hac(d.y.values * 100, d[cols].values, h)
            idx = {c: i + 1 for i, c in enumerate(cols)}
            out = {"asset": a, "h": h, "n": len(d), "n_riskoff_days": int(d.RiskOff.sum()), "R2": r2}
            for c in ["Fiscal", "RiskOff", "FiscalxRiskOff"]:
                i = idx[c]
                tt = b[i] / se[i] if se[i] > 0 else np.nan
                out |= {f"beta_{c}": b[i], f"t_{c}": tt, f"p_{c}": 2 * (1 - norm.cdf(abs(tt)))}
            rows.append(out)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ 6/7. out-of-sample
def walk_forward(F, D, sc, controls, a, h, first_test=2014, model="ols", alpha=1.0):
    """Expanding walk-forward by calendar year. No random splits, no tuning on test folds.

    The last h+1 training observations are PURGED because their forward windows overlap the
    test year - without this the 'out-of-sample' test leaks.
    """
    from sklearn.linear_model import Ridge, ElasticNet
    d = dataset(F, D, sc, a, h, controls)
    years = sorted({y for y in d.index.year if y >= first_test})
    rec = []
    for yt in years:
        tr, te = d[d.index.year < yt], d[d.index.year == yt]
        if len(tr) < 500 or len(te) < 40:
            continue
        tr = tr.iloc[:-(h + 1)] if len(tr) > h + 1 else tr
        ytr, yte = tr.y.values * 100, te.y.values * 100
        for name, cols in [("A", controls), ("B", controls + ["Fiscal"])]:
            Xtr, Xte = tr[cols].values, te[cols].values
            mu, sd = Xtr.mean(0), Xtr.std(0)
            sd = np.where(sd > 0, sd, 1)
            Xtr_s, Xte_s = (Xtr - mu) / sd, (Xte - mu) / sd
            if model == "ols":
                Z = np.column_stack([np.ones(len(Xtr_s)), Xtr_s])
                b = np.linalg.lstsq(Z, ytr, rcond=None)[0]
                pred = np.column_stack([np.ones(len(Xte_s)), Xte_s]) @ b
            else:
                m = (Ridge(alpha=alpha) if model == "ridge"
                     else ElasticNet(alpha=alpha, l1_ratio=0.5, max_iter=5000))
                m.fit(Xtr_s, ytr)
                pred = m.predict(Xte_s)
            rec.append(pd.DataFrame({"year": yt, "model": name, "pred": pred, "actual": yte,
                                     "train_mean": ytr.mean()}))
    if not rec:
        return None
    R = pd.concat(rec)
    out = []
    for name, g in R.groupby("model"):
        err = g.actual - g.pred
        base = g.actual - g.train_mean          # Campbell-Thompson benchmark
        out.append({"asset": a, "h": h, "model": name, "model_type": model, "n_oos": len(g),
                    "oos_R2": 1 - (err ** 2).sum() / (base ** 2).sum(),
                    "MAE": err.abs().mean(), "RMSE": np.sqrt((err ** 2).mean()),
                    "dir_acc_%": (np.sign(g.pred) == np.sign(g.actual)).mean() * 100,
                    "corr_pred_actual": g.pred.corr(g.actual)})
    return pd.DataFrame(out)


def oos_suite(F, D, sc, controls, model="ols", alpha=1.0, horizons=(20, 60)):
    parts = [walk_forward(F, D, sc, controls, a, h, model=model, alpha=alpha)
             for a in TARGETS for h in horizons]
    R = pd.concat([p for p in parts if p is not None], ignore_index=True)
    w = R.pivot_table(index=["asset", "h"], columns="model",
                      values=["oos_R2", "RMSE", "MAE", "dir_acc_%", "corr_pred_actual"])
    inc = pd.DataFrame({
        "oos_R2_A": w[("oos_R2", "A")], "oos_R2_B": w[("oos_R2", "B")],
        "delta_oos_R2": w[("oos_R2", "B")] - w[("oos_R2", "A")],
        "RMSE_A": w[("RMSE", "A")], "RMSE_B": w[("RMSE", "B")],
        "delta_RMSE": w[("RMSE", "B")] - w[("RMSE", "A")],
        "dir_acc_A": w[("dir_acc_%", "A")], "dir_acc_B": w[("dir_acc_%", "B")],
        "corr_A": w[("corr_pred_actual", "A")], "corr_B": w[("corr_pred_actual", "B")],
    }).reset_index()
    inc["model_type"] = model
    return R, inc


SCORE_INPUTS = ["gold_usd_ret20", "dxy_ret20", "ust30y_real_chg20", "s2s30_chg20"]


def interaction_augmented(F, D, sc, controls, ro):
    """Is Fiscal x RiskOff genuinely fiscal, or just the score's GOLD leg in risk-off?

    The score is z(d30Yreal) + z(gold) - z(DXY) + z(2s30), and GDX is a levered gold play.
    This model interacts EACH score input with the risk-off dummy. If Fiscal x RiskOff
    survives, the fiscal COMBINATION carries something its parts do not; if it collapses,
    the earlier interaction was mechanical.
    """
    from scipy.stats import norm
    rows = []
    for a in ["GDX-SPY", "SLV-SPY", "XHB-SPY"]:
        for h in (20, 60):
            d = dataset(F, D, sc, a, h, controls, extra=ro.rename("RiskOff"))
            if len(d) < 200:
                continue
            d = d.assign(FiscalxRiskOff=d.Fiscal * d.RiskOff)
            for c in SCORE_INPUTS:
                d[f"{c}xRiskOff"] = d[c] * d.RiskOff
            cols = controls + ["Fiscal", "RiskOff", "FiscalxRiskOff"] + [f"{c}xRiskOff" for c in SCORE_INPUTS]
            b, se, r2, adj = s3b.ols_hac(d.y.values * 100, d[cols].values, h)
            i = cols.index("FiscalxRiskOff") + 1
            ig = cols.index("gold_usd_ret20xRiskOff") + 1
            t = b[i] / se[i] if se[i] > 0 else np.nan
            tg = b[ig] / se[ig] if se[ig] > 0 else np.nan
            rows.append({"asset": a, "h": h, "n": len(d),
                         "beta_FiscalxRiskOff": b[i], "t_FiscalxRiskOff": t,
                         "p_FiscalxRiskOff": 2 * (1 - norm.cdf(abs(t))),
                         "beta_GoldxRiskOff": b[ig], "t_GoldxRiskOff": tg,
                         "p_GoldxRiskOff": 2 * (1 - norm.cdf(abs(tg))), "R2": r2})
    return pd.DataFrame(rows)


def main():
    pd.set_option("display.width", 250, "display.max_columns", 50, "display.max_rows", 200)
    PROC.mkdir(parents=True, exist_ok=True)
    df, sc, pct, px, sig, D, F = build()
    ro = riskoff_dummy(D)

    print(f"\n{'='*118}\nSTAGE 3C - does the Fiscal Risk Score add information beyond conventional macro?")
    print(f"H0: no incremental information.  Fitting data <= {CUTOFF.date()}; "
          f"{BUYBACK.date()}+ held out as live OOS.\n{'='*118}")

    # ---- 3. parsimonious baseline
    Xc = D[CANDIDATES].dropna()
    controls, dropped, vifs = vif_prune(Xc)
    print(f"\n[3] BASELINE MACRO CONTROLS (VIF-pruned from {len(CANDIDATES)} candidates)")
    print(f"  RETAINED ({len(controls)}): {controls}")
    print(f"  DROPPED for collinearity: {dropped}")
    print(f"  final VIFs:\n   " + "  ".join(f"{k}={v:.1f}" for k, v in vifs.items()))
    print(f"  risk-off dummy (frozen Stage 3.5 rule) fires on {int(ro.sum())} of {len(ro)} days "
          f"({ro.mean():.1%})")

    # ---- 4/5. nested models
    nst = nested(F, D, sc, controls)
    nst.round(5).to_csv(PROC / "stage3c_nested.csv", index=False)
    print(f"\n[4/5] NESTED MODELS - gamma = coefficient on FiscalRiskScore (Newey-West lag=h)")
    print(nst[["asset", "h", "n", "gamma", "se", "t", "p", "R2_A", "R2_B", "dR2",
               "partial_R2", "dBIC_B_minus_A", "econ_p50_to_p90_pp"]].round(4).to_string(index=False))

    # ---- 11. FDR on gamma
    from scipy.stats import norm
    nst20 = nst.copy()
    nst20["q_BH"] = s3b.bh_fdr(nst20.p.values)
    nst20["sig_q10"] = nst20.q_BH < 0.10
    nst20.round(5).to_csv(PROC / "stage3c_fdr.csv", index=False)
    print(f"\n[11] MULTIPLE TESTING - BH FDR over the {len(nst20)} gamma coefficients")
    print(nst20[["asset", "h", "gamma", "t", "p", "q_BH", "sig_q10"]].sort_values("p")
          .round(4).to_string(index=False))
    print(f"  -> {int(nst20.sig_q10.sum())} of {len(nst20)} survive q<0.10")

    # ---- 8. residualization
    res = residualization(F, D, sc, controls)
    res.round(5).to_csv(PROC / "stage3c_residualization.csv", index=False)
    print(f"\n[8] RESIDUALIZATION TEST - how much of the score is spanned by macro controls?")
    print(res.round(4).to_string(index=False))
    print(f"  mean R2 of FiscalRiskScore on macro controls = {res.R2_fiscal_on_macro.mean():.3f}")

    # ---- 9. risk-off interaction
    itx = interaction(F, D, sc, controls, ro)
    itx.round(5).to_csv(PROC / "stage3c_interaction.csv", index=False)
    print(f"\n[9] RISK-OFF INTERACTION (risk-off state = frozen Stage 3.5 rule, not re-optimised)")
    print(itx[["asset", "h", "n", "n_riskoff_days", "beta_Fiscal", "t_Fiscal",
               "beta_FiscalxRiskOff", "t_FiscalxRiskOff", "p_FiscalxRiskOff"]]
          .round(4).to_string(index=False))

    aug = interaction_augmented(F, D, sc, controls, ro)
    aug.round(5).to_csv(PROC / "stage3c_interaction_augmented.csv", index=False)
    print(f"\n[9b] IS THE INTERACTION GENUINELY FISCAL? each score INPUT also interacted with risk-off")
    print(aug.round(4).to_string(index=False))

    # ---- 10. pre/post 2022
    pre = sig[sig < pd.Timestamp("2022-01-01")]
    post = sig[sig >= pd.Timestamp("2022-01-01")]
    sub = pd.concat([nested(F, D, sc, controls, mask=pre, tag="2010-2021", horizons=(20, 60)),
                     nested(F, D, sc, controls, mask=post, tag="2022-latest", horizons=(20, 60))])
    sub.round(5).to_csv(PROC / "stage3c_pre_post_2022.csv", index=False)
    print(f"\n[10] PRE/POST-2022 (n shown prominently - post-2022 power is limited)")
    print(sub[["sample", "asset", "h", "n", "gamma", "t", "p", "dR2", "partial_R2"]]
          .round(4).to_string(index=False))

    # ---- 6/7. out-of-sample
    R_ols, inc_ols = oos_suite(F, D, sc, controls, "ols")
    R_rdg, inc_rdg = oos_suite(F, D, sc, controls, "ridge", alpha=10.0)
    R_en, inc_en = oos_suite(F, D, sc, controls, "elasticnet", alpha=0.5)
    oos = pd.concat([inc_ols, inc_rdg, inc_en], ignore_index=True)
    oos.round(5).to_csv(PROC / "stage3c_oos.csv", index=False)
    print(f"\n[6] OUT-OF-SAMPLE EXPANDING WALK-FORWARD (by year, training purged by h+1 days)")
    for m in ["ols", "ridge", "elasticnet"]:
        t = oos[oos.model_type == m]
        print(f"\n  --- {m} ---")
        print(t[["asset", "h", "oos_R2_A", "oos_R2_B", "delta_oos_R2", "RMSE_A", "RMSE_B",
                 "delta_RMSE", "dir_acc_A", "dir_acc_B"]].round(4).to_string(index=False))
        print(f"   mean delta OOS R2 = {t.delta_oos_R2.mean():+.5f}   "
              f"cases improved: {int((t.delta_oos_R2 > 0).sum())}/{len(t)}   "
              f"mean delta RMSE = {t.delta_RMSE.mean():+.4f}")

    # ---- plot
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
    t = oos[oos.model_type == "ols"]
    lbl = t.asset + "\n" + t.h.astype(str) + "D"
    ax[0].bar(range(len(t)), t.delta_oos_R2, color=np.where(t.delta_oos_R2 > 0, "#2a9d8f", "#e76f51"))
    ax[0].set_xticks(range(len(t)), lbl, fontsize=6.5)
    ax[0].axhline(0, color="k", lw=.8)
    ax[0].set_title("Change in OOS R² from adding FiscalRiskScore (OLS walk-forward)")
    ax[0].set_ylabel("Δ OOS R²")
    ax[0].grid(alpha=.3, axis="y")
    ax[1].scatter(nst.dR2, -np.log10(nst.p.clip(1e-6)), s=45)
    ax[1].axhline(-np.log10(0.05), color="red", ls="--", lw=1)
    ax[1].set_xlabel("in-sample ΔR² from Fiscal")
    ax[1].set_ylabel("-log10(p) of gamma")
    ax[1].set_title("In-sample incremental power of FiscalRiskScore")
    ax[1].grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(PLOTS / "stage3c_incremental.png", dpi=110)
    plt.close(fig)

    print(f"\n[14] LIVE OOS: {BUYBACK.date()} Treasury long-end buyback expansion onward is "
          f"excluded from every regression and fold above.")
    print(f"\nWrote stage3c_*.csv to {PROC} and stage3c_incremental.png to {PLOTS}")


if __name__ == "__main__":
    main()
