"""Phase B–D: can escalation into SOVEREIGN_STRESS be predicted out of sample?

Target (uses the FROZEN production state machine, never redefined):
    y_h = 1 if state_t in {NORMAL, WATCH, STRESS_BUILDING}
          and max(rank) over t+1..t+h reaches SOVEREIGN_STRESS (rank 3)

Evaluation is PURGED walk-forward by year: any training row whose h-day label window
overlaps the test year is dropped. No random K-fold, no shuffling.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             roc_auc_score)

from common import CORE, COUNTRIES, OUT, global_factor, load_panels, rolling_residual
import global_neutral_test as gn

HORIZONS = (5, 10, 20)
FIRST_TEST_YEAR = 2012

FEATURE_SETS = {
    "A_raw_only": ["raw_core"],
    "B_raw_dynamics": ["raw_core", "raw_acc5", "raw_acc20", "persistence", "breadth"],
    "C_global_neutral": ["excess_median", "exc_acc5", "exc_acc20", "exc_persistence", "exc_breadth"],
    "D_combined": ["raw_core", "raw_acc5", "raw_acc20", "persistence", "breadth",
                   "excess_median", "exc_acc5", "exc_acc20", "exc_breadth", "structural"],
}
STRUCT = {"US": 71.9, "UK": 31.2, "Italy": 33.7, "France": 45.6, "Germany": 16.4, "Japan": 50.0}
STRUCT_BUCKET = {"US": 2, "UK": 1, "Italy": 1, "France": 1, "Germany": 0, "Japan": 2}


def build_features(panels, feats):
    frames = []
    for c in COUNTRIES:
        p, f = panels[c], feats[c]
        x = pd.DataFrame(index=p.index)
        x["country"] = c
        x["raw_core"] = f.raw_core
        x["excess_median"] = f.excess_median
        x["raw_acc5"] = f.raw_core.diff(5)
        x["raw_acc20"] = f.raw_core.diff(20)
        x["exc_acc5"] = f.excess_median.diff(5)
        x["exc_acc20"] = f.excess_median.diff(20)
        x["persistence"] = (p["rank"] >= 1).rolling(20).sum()
        x["exc_persistence"] = (f.excess_median > 10).rolling(20).sum()
        x["breadth"] = p.channels_fired
        x["exc_breadth"] = sum((f[f"excess_{ch}"] > 10).astype(float) for ch in CORE)
        x["structural"] = STRUCT[c]
        x["structural_bucket"] = STRUCT_BUCKET[c]
        x["rank"] = p["rank"]
        for h in HORIZONS:
            fut = p["rank"].shift(-1).rolling(h, min_periods=1).max().shift(-(h - 1))
            x[f"y{h}"] = ((p["rank"] < 3) & (fut >= 3)).astype(float)
            x.loc[p["rank"] >= 3, f"y{h}"] = np.nan      # at-risk set only (hazard framing)
        frames.append(x)
    return pd.concat(frames).sort_index()


def purged_walk_forward(X, cols, h, model="logit"):
    """Expanding by year; training rows whose label window overlaps the test year are purged."""
    d = X.dropna(subset=cols + [f"y{h}"]).copy()
    years = sorted({y for y in d.index.year if y >= FIRST_TEST_YEAR})
    preds = []
    for yt in years:
        test = d[d.index.year == yt]
        cut = pd.Timestamp(f"{yt}-01-01") - pd.Timedelta(days=int(h * 1.6) + 3)
        train = d[d.index < cut]                          # PURGE overlapping label windows
        if len(train) < 800 or len(test) < 40 or train[f"y{h}"].sum() < 10:
            continue
        mu, sd = train[cols].mean(), train[cols].std().replace(0, 1)
        m = LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")
        m.fit(((train[cols] - mu) / sd).values, train[f"y{h}"].values)
        p = m.predict_proba(((test[cols] - mu) / sd).values)[:, 1]
        preds.append(pd.DataFrame({"y": test[f"y{h}"].values, "p": p,
                                   "country": test.country.values}, index=test.index))
    return pd.concat(preds) if preds else None


def metrics(r, tag, h):
    y, p = r.y.values, r.p.values
    base = y.mean()
    out = {"model": tag, "h": h, "n_oos": len(y), "n_events": int(y.sum()),
           "event_rate_%": base * 100,
           "ROC_AUC": roc_auc_score(y, p) if len(set(y)) > 1 else np.nan,
           "PR_AUC": average_precision_score(y, p) if len(set(y)) > 1 else np.nan,
           "PR_AUC_lift_vs_base": (average_precision_score(y, p) / base) if base > 0 else np.nan,
           "Brier": brier_score_loss(y, p), "LogLoss": log_loss(y, p, labels=[0, 1])}
    for thr in (0.3, 0.5, 0.7):
        sel = p >= thr
        out[f"prec@{thr}"] = y[sel].mean() if sel.sum() else np.nan
        out[f"recall@{thr}"] = y[sel].sum() / y.sum() if y.sum() else np.nan
        yrs = (r.index.max() - r.index.min()).days / 365.25
        out[f"falsealarm_per_yr@{thr}"] = ((sel) & (y == 0)).sum() / yrs if yrs else np.nan
    return out


def main():
    pd.set_option("display.width", 250, "display.max_columns", 40)
    panels = load_panels()
    feats, _ = gn.build(panels)
    X = build_features(panels, feats)
    X.to_parquet(OUT / "transition_features.parquet")

    print("SAMPLE")
    for h in HORIZONS:
        s = X[f"y{h}"].dropna()
        print(f"  h={h:2d}  at-risk rows {len(s):6d}  escalations {int(s.sum()):5d}  "
              f"base rate {s.mean()*100:.2f}%")

    rows = []
    for h in HORIZONS:
        d = X.dropna(subset=["raw_core", f"y{h}"])
        # Baseline 0: unconditional frequency
        r0 = pd.DataFrame({"y": d[f"y{h}"].values, "p": d[f"y{h}"].mean(),
                           "country": d.country.values}, index=d.index)
        r0 = r0[r0.index.year >= FIRST_TEST_YEAR]
        rows.append(metrics(r0, "Baseline0_unconditional", h))
        # Baseline 2: frozen monitor state only
        r2 = purged_walk_forward(X.assign(state_only=X["rank"]), ["state_only"], h)
        if r2 is not None:
            rows.append(metrics(r2, "Baseline2_monitor_state", h))
        for tag, cols in FEATURE_SETS.items():
            r = purged_walk_forward(X, cols, h)
            if r is not None:
                rows.append(metrics(r, tag, h))
                r.to_parquet(OUT / f"preds_{tag}_h{h}.parquet")
    M = pd.DataFrame(rows)
    M.round(4).to_csv(OUT / "oos_metrics.csv", index=False)
    show = ["model", "h", "n_oos", "n_events", "event_rate_%", "ROC_AUC", "PR_AUC",
            "PR_AUC_lift_vs_base", "Brier", "prec@0.7", "recall@0.7", "falsealarm_per_yr@0.7"]
    print("\nOUT-OF-SAMPLE METRICS (purged walk-forward by year)")
    print(M[show].round(3).to_string(index=False))
    return X, M


if __name__ == "__main__":
    main()
