"""Event-level, leave-one-event-out, country-holdout and calibration tests."""
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from common import COUNTRIES, OUT, load_panels
import global_neutral_test as gn
import transition_prediction_test as tp

MAJOR = {"UK 2022": ("UK", "2022-09-01", "2022-12-31"),
         "Italy 2018": ("Italy", "2018-09-01", "2018-12-31"),
         "US 2026": ("US", "2026-06-01", "2026-08-18")}


def fit_predict(train, test, cols, h):
    mu, sd = train[cols].mean(), train[cols].std().replace(0, 1)
    m = LogisticRegression(max_iter=2000, class_weight="balanced")
    m.fit(((train[cols] - mu) / sd).values, train[f"y{h}"].values)
    return m, m.predict_proba(((test[cols] - mu) / sd).values)[:, 1]


def main():
    pd.set_option("display.width", 240, "display.max_columns", 30)
    panels = load_panels()
    feats, _ = gn.build(panels)
    X = tp.build_features(panels, feats)
    H, COLS = 10, tp.FEATURE_SETS["A_raw_only"]

    # ---------------- event-level: independent escalation episodes and lead time
    preds = pd.read_parquet(OUT / f"preds_A_raw_only_h{H}.parquet")
    rows = []
    for c in COUNTRIES:
        p = panels[c]
        r = p["rank"]
        ent = r.index[(r == 3) & (r.shift(1).fillna(0) < 3)]
        pos = pd.Series(range(len(p)), index=p.index)
        keep, last = [], None
        for dte in ent:
            if last is None or pos[dte] - pos[last] > 20:
                keep.append(dte); last = dte
        pc = preds[preds.country == c]
        for dte in keep:
            if dte < pc.index.min() or dte > pc.index.max():
                continue
            win = pc[(pc.index < dte) & (pc.index >= dte - pd.Timedelta(days=45))]
            if win.empty:
                continue
            hit = win[win.p >= 0.7]
            rows.append({"country": c, "episode_start": str(dte.date()),
                         "max_risk_before": round(float(win.p.max()), 3),
                         "first_alert_date": str(hit.index[0].date()) if len(hit) else None,
                         "lead_time_sessions": (len(win[win.index >= hit.index[0]]) if len(hit) else 0),
                         "alerted": bool(len(hit))})
    EV = pd.DataFrame(rows)
    EV.to_csv(OUT / "event_level_results.csv", index=False)
    yrs = (preds.index.max() - preds.index.min()).days / 365.25
    fa = ((preds.p >= 0.7) & (preds.y == 0)).sum() / yrs
    print(f"EVENT-LEVEL (h={H}, alert threshold 0.70)")
    print(f"  independent OOS episodes: {len(EV)}   alerted: {int(EV.alerted.sum())} "
          f"({EV.alerted.mean()*100:.0f}%)")
    print(f"  median lead time (alerted): {EV[EV.alerted].lead_time_sessions.median():.0f} sessions")
    print(f"  false alarms per year: {fa:.0f}")

    # ---------------- leave-one-event-out
    loo = []
    for name, (c, a, b) in MAJOR.items():
        d = X.dropna(subset=COLS + [f"y{H}"])
        mask = (d.country == c) & (d.index >= pd.Timestamp(a)) & (d.index <= pd.Timestamp(b))
        train, test = d[~mask], d[mask]
        if len(test) < 10 or train[f"y{H}"].sum() < 10:
            loo.append({"event": name, "result": "insufficient data"}); continue
        _, p = fit_predict(train, test, COLS, H)
        loo.append({"event": name, "n_test": len(test), "n_events_in_window": int(test[f"y{H}"].sum()),
                    "mean_risk": round(float(p.mean()), 3), "max_risk": round(float(p.max()), 3),
                    "auc": round(float(roc_auc_score(test[f"y{H}"], p)), 3)
                    if test[f"y{H}"].nunique() > 1 else np.nan})
    L = pd.DataFrame(loo); L.to_csv(OUT / "leave_one_event_out.csv", index=False)
    print(f"\nLEAVE-ONE-EVENT-OUT (event window removed from training)")
    print(L.to_string(index=False))

    # ---------------- country holdout
    ch = []
    d = X.dropna(subset=COLS + [f"y{H}"])
    for c in COUNTRIES:
        train, test = d[d.country != c], d[d.country == c]
        test = test[test.index.year >= tp.FIRST_TEST_YEAR]
        if len(test) < 200 or test[f"y{H}"].nunique() < 2:
            ch.append({"held_out": c, "result": "insufficient"}); continue
        _, p = fit_predict(train, test, COLS, H)
        base = test[f"y{H}"].mean()
        ch.append({"held_out": c, "n": len(test), "base_rate_%": round(base * 100, 2),
                   "ROC_AUC": round(roc_auc_score(test[f"y{H}"], p), 3),
                   "PR_AUC": round(average_precision_score(test[f"y{H}"], p), 3),
                   "PR_lift": round(average_precision_score(test[f"y{H}"], p) / base, 2)})
    C = pd.DataFrame(ch); C.to_csv(OUT / "country_holdout.csv", index=False)
    print(f"\nCOUNTRY HOLDOUT (train on 5 countries, test on the 6th)")
    print(C.to_string(index=False))

    # ---------------- calibration
    cal = []
    for h in tp.HORIZONS:
        pr = pd.read_parquet(OUT / f"preds_A_raw_only_h{h}.parquet")
        ft, mp = calibration_curve(pr.y, pr.p, n_bins=10, strategy="quantile")
        sl = np.polyfit(mp, ft, 1)
        cal.append({"h": h, "brier": round(brier_score_loss(pr.y, pr.p), 4),
                    "calib_slope": round(float(sl[0]), 3), "calib_intercept": round(float(sl[1]), 3),
                    "mean_pred": round(float(pr.p.mean()), 3), "actual_rate": round(float(pr.y.mean()), 3)})
    CAL = pd.DataFrame(cal); CAL.to_csv(OUT / "calibration.csv", index=False)
    print(f"\nCALIBRATION (slope 1.0 / intercept 0.0 = perfect)")
    print(CAL.to_string(index=False))
    return EV, L, C, CAL


if __name__ == "__main__":
    main()
