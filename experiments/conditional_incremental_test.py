"""FINAL prediction-feasibility test: does country-specific EXCESS stress add information
about future escalation AFTER conditioning on the current RAW stress level?

Separates genuine country-specific early warning from mechanical persistence of the raw
score into its own future threshold crossing.

M0 = RawStress                              (baseline)
M1 = RawStress + ExcessStress               (primary test)
M2 = RawStress + Excess{Rates,FX,Transmission}

Identical test rows across models. Purged walk-forward. No new model classes, no tuning.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             roc_auc_score)

from common import CORE, COUNTRIES, OUT, load_panels, rolling_residual
import global_neutral_test as gn
import transition_prediction_test as tp

HORIZONS = (5, 10, 20)
RNG = np.random.default_rng(17)
MODELS = {"M0_raw": ["raw_core"],
          "M1_raw_plus_excess": ["raw_core", "excess_median"],
          "M2_raw_plus_channel_excess": ["raw_core"] + [f"excess_{c}" for c in CORE]}
ALLF = sorted({c for v in MODELS.values() for c in v} | {"excess_resid"})


def prep(secondary=False):
    panels = load_panels()
    feats, _ = gn.build(panels)
    X = tp.build_features(panels, feats)
    for c in COUNTRIES:
        f = feats[c]
        m = X.country == c
        for col in ["excess_resid"] + [f"excess_{ch}" for ch in CORE]:
            X.loc[m, col] = f[col].reindex(X.index[m]).values
    if secondary:
        # SECONDARY, less threshold-mechanical outcome: a single channel entering its own
        # extreme (>=90th pctile of its history) — not the 4-channel state definition.
        for c in COUNTRIES:
            p = panels[c]
            m = X.country == c
            tr = p["FinancialTransmissionStress"]
            for h in HORIZONS:
                fut = (tr >= 90).shift(-1).rolling(h, min_periods=1).max().shift(-(h - 1))
                cur_ok = tr < 90
                v = np.where(cur_ok, fut, np.nan)
                X.loc[m, f"s{h}"] = pd.Series(v, index=p.index).reindex(X.index[m]).values
    return X, panels, feats


def wf(d, cols, ycol, first_year=tp.FIRST_TEST_YEAR, keep_coefs=False):
    years = sorted({y for y in d.index.year if y >= first_year})
    preds, coefs = [], []
    for yt in years:
        test = d[d.index.year == yt]
        h = int(ycol[1:])
        cut = pd.Timestamp(f"{yt}-01-01") - pd.Timedelta(days=int(h * 1.6) + 3)
        train = d[d.index < cut]
        if len(train) < 800 or len(test) < 40 or train[ycol].sum() < 10:
            continue
        mu, sd = train[cols].mean(), train[cols].std().replace(0, 1)
        m = LogisticRegression(max_iter=3000, class_weight="balanced")
        m.fit(((train[cols] - mu) / sd).values, train[ycol].values)
        p = m.predict_proba(((test[cols] - mu) / sd).values)[:, 1]
        preds.append(pd.DataFrame({"y": test[ycol].values, "p": p,
                                   "country": test.country.values}, index=test.index))
        if keep_coefs:
            coefs.append({"year": yt, **dict(zip(cols, m.coef_[0]))})
    if not preds:
        return None, pd.DataFrame(coefs)
    return pd.concat(preds), pd.DataFrame(coefs)


def score(r):
    y, p = r.y.values, r.p.values
    return {"PR_AUC": average_precision_score(y, p), "ROC_AUC": roc_auc_score(y, p),
            "Brier": brier_score_loss(y, p), "LogLoss": log_loss(y, p, labels=[0, 1])}


def block_boot_delta(r0, r1, B=400, block=40):
    """Block bootstrap CI for ΔPR-AUC (M1 − M0) on identical rows."""
    n = len(r0)
    idx = np.arange(n)
    out = []
    nb = int(np.ceil(n / block))
    for _ in range(B):
        st = RNG.integers(0, n, nb)
        take = np.concatenate([idx[s:s + block] for s in st])[:n]
        y = r0.y.values[take]
        if len(set(y)) < 2:
            continue
        out.append(average_precision_score(y, r1.p.values[take]) -
                   average_precision_score(y, r0.p.values[take]))
    return (np.percentile(out, 2.5), np.percentile(out, 97.5)) if out else (np.nan, np.nan)


def main():
    pd.set_option("display.width", 250, "display.max_columns", 40)
    X, panels, feats = prep(secondary=True)

    # ---------- primary: identical test rows for every model
    rows, coef_rows = [], []
    store = {}
    for h in HORIZONS:
        ycol = f"y{h}"
        d = X.dropna(subset=ALLF + [ycol])          # identical sample across M0/M1/M2
        base = {}
        for tag, cols in MODELS.items():
            r, cf = wf(d, cols, ycol, keep_coefs=(tag == "M1_raw_plus_excess"))
            if r is None:
                continue
            base[tag] = r
            s = score(r)
            rec = {"h": h, "model": tag, "n_oos": len(r), "n_events": int(r.y.sum()), **s}
            if tag != "M0_raw" and "M0_raw" in base:
                b = score(base["M0_raw"])
                rec |= {"dPR_AUC": s["PR_AUC"] - b["PR_AUC"],
                        "dROC_AUC": s["ROC_AUC"] - b["ROC_AUC"],
                        "dBrier_improve": b["Brier"] - s["Brier"],      # +ve = better
                        "dLogLoss_improve": b["LogLoss"] - s["LogLoss"]}
                if tag == "M1_raw_plus_excess":
                    lo, hi = block_boot_delta(base["M0_raw"], r)
                    rec |= {"dPR_AUC_ci_lo": lo, "dPR_AUC_ci_hi": hi}
            rows.append(rec)
            if len(cf):
                cf["h"] = h
                coef_rows.append(cf)
        store[h] = base
    M = pd.DataFrame(rows)
    M.round(4).to_csv(OUT / "conditional_incremental_metrics.csv", index=False)
    print("PRIMARY — incremental value of excess stress after conditioning on raw stress")
    print(M[["h", "model", "n_oos", "n_events", "PR_AUC", "ROC_AUC", "Brier",
             "dPR_AUC", "dROC_AUC", "dBrier_improve", "dPR_AUC_ci_lo", "dPR_AUC_ci_hi"]]
          .round(4).to_string(index=False))

    C = pd.concat(coef_rows) if coef_rows else pd.DataFrame()
    C.round(4).to_csv(OUT / "conditional_coefficients.csv", index=False)
    print("\nCOEFFICIENT STABILITY — M1 (standardised features), by walk-forward fold")
    if len(C):
        g = C.groupby("h")[["raw_core", "excess_median"]].agg(["mean", "std", "min", "max"])
        print(g.round(3).to_string())
        sign = C.groupby("h").excess_median.apply(lambda s: (s > 0).mean() * 100)
        print("  % of folds with POSITIVE beta_excess: " +
              "  ".join(f"h={k}: {v:.0f}%" for k, v in sign.items()))

    # ---------- FWL residual test
    print("\nFWL RESIDUAL TEST — excess orthogonalised to raw within each training fold")
    fw = []
    for h in HORIZONS:
        ycol = f"y{h}"
        d = X.dropna(subset=ALLF + [ycol]).copy()
        years = sorted({y for y in d.index.year if y >= tp.FIRST_TEST_YEAR})
        pr = []
        for yt in years:
            test = d[d.index.year == yt]
            cut = pd.Timestamp(f"{yt}-01-01") - pd.Timedelta(days=int(h * 1.6) + 3)
            train = d[d.index < cut]
            if len(train) < 800 or len(test) < 40 or train[ycol].sum() < 10:
                continue
            b = np.polyfit(train.raw_core, train.excess_median, 1)   # train-only
            for fr in (train, test):
                fr = fr.copy()
            tr_res = train.excess_median - np.polyval(b, train.raw_core)
            te_res = test.excess_median - np.polyval(b, test.raw_core)
            Xtr = np.column_stack([train.raw_core, tr_res])
            Xte = np.column_stack([test.raw_core, te_res])
            mu, sd = Xtr.mean(0), np.where(Xtr.std(0) > 0, Xtr.std(0), 1)
            m = LogisticRegression(max_iter=3000, class_weight="balanced")
            m.fit((Xtr - mu) / sd, train[ycol].values)
            pr.append(pd.DataFrame({"y": test[ycol].values,
                                    "p": m.predict_proba((Xte - mu) / sd)[:, 1]}, index=test.index))
        if pr:
            r = pd.concat(pr)
            b0 = score(store[h]["M0_raw"])
            fw.append({"h": h, "PR_AUC_raw_plus_resid": average_precision_score(r.y, r.p),
                       "PR_AUC_M0": b0["PR_AUC"],
                       "delta": average_precision_score(r.y, r.p) - b0["PR_AUC"]})
    print(pd.DataFrame(fw).round(4).to_string(index=False))

    # ---------- matched raw-stress bands
    print("\nMATCHED RAW-STRESS BANDS — same raw stress, high vs low excess (h=10)")
    d = X.dropna(subset=["raw_core", "excess_median", "y10"])
    mb = []
    for lo in (40, 50, 60, 70):
        b = d[(d.raw_core >= lo) & (d.raw_core < lo + 10)]
        if len(b) < 400:
            continue
        thr = b.excess_median.median()
        hi_, lo_ = b[b.excess_median > thr], b[b.excess_median <= thr]
        def ci(s):
            n, k = len(s), s.y10.sum()
            p = k / n
            return 1.96 * np.sqrt(p * (1 - p) / n)
        mb.append({"raw_band": f"{lo}-{lo+10}", "n": len(b),
                   "n_high": len(hi_), "n_low": len(lo_),
                   "esc_high_%": hi_.y10.mean() * 100, "esc_low_%": lo_.y10.mean() * 100,
                   "diff_pp": (hi_.y10.mean() - lo_.y10.mean()) * 100,
                   "ci95_high_pp": ci(hi_) * 100, "ci95_low_pp": ci(lo_) * 100})
    MB = pd.DataFrame(mb)
    MB.round(2).to_csv(OUT / "matched_raw_stress.csv", index=False)
    print(MB.round(2).to_string(index=False))

    # ---------- robustness: median-neutral vs rolling-residual
    print("\nROBUSTNESS — neutralisation definition (ΔPR-AUC vs M0)")
    rb = []
    for h in HORIZONS:
        ycol = f"y{h}"
        d = X.dropna(subset=ALLF + [ycol])
        b0 = score(store[h]["M0_raw"])["PR_AUC"]
        for nm, col in [("median_neutral", "excess_median"), ("rolling_residual", "excess_resid")]:
            r, _ = wf(d, ["raw_core", col], ycol)
            if r is not None:
                rb.append({"h": h, "definition": nm,
                           "PR_AUC": average_precision_score(r.y, r.p),
                           "dPR_AUC": average_precision_score(r.y, r.p) - b0})
    RB = pd.DataFrame(rb); RB.round(4).to_csv(OUT / "conditional_robustness.csv", index=False)
    print(RB.round(4).to_string(index=False))

    # ---------- secondary, less mechanical outcome
    print("\nSECONDARY OUTCOME — future FinancialTransmissionStress entering its own >=90th pctile")
    sc = []
    for h in HORIZONS:
        ycol = f"s{h}"
        d = X.dropna(subset=ALLF + [ycol])
        if d[ycol].sum() < 50:
            continue
        r0, _ = wf(d, ["raw_core"], ycol)
        r1, _ = wf(d, ["raw_core", "excess_median"], ycol)
        if r0 is None or r1 is None:
            continue
        s0, s1 = score(r0), score(r1)
        sc.append({"h": h, "n_oos": len(r0), "n_events": int(r0.y.sum()),
                   "M0_PR": s0["PR_AUC"], "M1_PR": s1["PR_AUC"],
                   "dPR_AUC": s1["PR_AUC"] - s0["PR_AUC"]})
    print(pd.DataFrame(sc).round(4).to_string(index=False) if sc else "  insufficient events")
    return M, C, MB, RB


if __name__ == "__main__":
    main()
