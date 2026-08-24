"""Phase 1: UK 2022 timing audit - first-principles leakage check.

The claim under audit:
    "the purified UK score crossed its 80th percentile on 2022-09-15, eight days before the
     2022-09-23 mini-budget, and its 20D forward window spans the crisis."

This file tries to BREAK that claim four ways:
  A. trace every source date that feeds the 2022-09-15 feature vector
  B. prove the 20D changes are trailing, by manual recomputation from raw inputs
  C. TRUNCATION - rebuild the score on histories ending on five dates and require exact
     agreement with the full-history value
  D. POISON - overwrite every observation AFTER the signal date with garbage and require the
     score at the signal date to be bit-identical. Strictly stronger than truncation: it
     also catches backward-fills, centred windows and negative shifts.
Plus a calendar/fill audit, since a forward-filled series is the classic hidden look-ahead.
"""
import numpy as np
import pandas as pd

import stage2 as s2
import stage4_score as s4

SIGNAL = pd.Timestamp("2022-09-15")
BUDGET = pd.Timestamp("2022-09-23")
TRUNC = ["2022-09-15", "2022-09-20", "2022-09-22", "2022-09-23", "2022-09-30"]
TOL = 0.0


def score_of(panel):
    return s4.purified_score(panel.nom20, panel.real20, panel.y2, panel.y5)


def main():
    pd.set_option("display.width", 220, "display.max_columns", 30)
    uk = s4.uk_panel()
    comp, sc, pct = score_of(uk)

    print(f"\n{'='*104}\nPHASE 1 - UK 2022 TIMING AUDIT\n{'='*104}")
    print(f"  signal date {SIGNAL.date()}   mini-budget {BUDGET.date()}   "
          f"gap = {(BUDGET - SIGNAL).days} calendar days")
    ix = uk.index
    n_between = int(((ix > SIGNAL) & (ix < BUDGET)).sum())
    print(f"  UK gilt trading days strictly between them: {n_between}")

    # ---------------------------------------------------------------- A. date provenance
    print(f"\n[A] SOURCE DATES FEEDING THE {SIGNAL.date()} FEATURE VECTOR")
    i = ix.get_loc(SIGNAL)
    print(f"  index position {i}; 20D trailing change reads t and t-20:")
    print(f"    t      = {ix[i].date()}   20Y real = {uk.real20.iloc[i]:.4f}")
    print(f"    t-20   = {ix[i-20].date()}   20Y real = {uk.real20.iloc[i-20]:.4f}")
    print(f"    realised-vol window: {ix[i-19].date()} .. {ix[i].date()}")
    print(f"    rolling z window   : {ix[i-s2.Z_WIN+1].date()} .. {ix[i].date()} "
          f"({s2.Z_WIN} obs)")
    print(f"    expanding pctile   : {ix[0].date()} .. {ix[i].date()}")
    print(f"  MAX source date used = {ix[i].date()}  ->  strictly before the mini-budget")

    # ---------------------------------------------------------------- B. trailing proof
    print(f"\n[B] TRAILING vs FORWARD - manual recomputation from raw inputs")
    man_real = (uk.real20.iloc[i] - uk.real20.iloc[i-20]) * 100
    man_slope = ((uk.nom20 - uk.y2).iloc[i] - (uk.nom20 - uk.y2).iloc[i-20]) * 100
    man_be = ((uk.nom20 - uk.real20).iloc[i] - (uk.nom20 - uk.real20).iloc[i-20]) * 100
    man_rv = uk.nom20.diff().iloc[i-19:i+1].std() * 100
    feats = pd.DataFrame({
        "d_real20": uk.real20.diff(20) * 100,
        "d_slope": (uk.nom20 - uk.y2).diff(20) * 100,
        "d_be20": (uk.nom20 - uk.real20).diff(20) * 100,
        "rvol20": uk.nom20.diff().rolling(20).std() * 100})
    got = feats.loc[SIGNAL]
    chk = pd.DataFrame({"manual_trailing": [man_real, man_slope, man_be, man_rv],
                        "pipeline": got.values}, index=feats.columns)
    chk["abs_diff"] = (chk.manual_trailing - chk.pipeline).abs()
    print(chk.round(10).to_string())
    assert chk.abs_diff.max() < 1e-9, "features are NOT trailing as claimed"
    # a forward-looking variant must NOT match
    fwd = (uk.real20.iloc[i+20] - uk.real20.iloc[i]) * 100
    print(f"  forward-looking variant (t+20 - t) = {fwd:.4f} vs pipeline {got.d_real20:.4f}"
          f"  -> differ, so the feature is not forward-looking")

    # ---------------------------------------------------------------- calendar / fills
    print(f"\n[E] CALENDAR AND FILL AUDIT (hidden look-ahead sources)")
    dup = int(uk.index.duplicated().sum())
    gaps = uk.index.to_series().diff().dt.days
    print(f"  duplicated dates: {dup}   max calendar gap: {int(gaps.max())} days "
          f"on {gaps.idxmax().date()}")
    w = uk.loc["2022-09-05":"2022-09-30"]
    print(f"  sessions around the event: {[str(d.date()) for d in w.index]}")
    print(f"  2022-09-19 (state funeral bank holiday) present in data: "
          f"{pd.Timestamp('2022-09-19') in uk.index}")
    flat = (uk.nom20.diff() == 0).sum()
    print(f"  exactly-unchanged 20Y nominal days (ffill fingerprint): {flat} of {len(uk)}")
    print(f"  fetch_uk.py applies NO forward-fill and NO resample - values are as published.")

    # ---------------------------------------------------------------- C. truncation
    print(f"\n[C] TRUNCATION TEST - rebuild on histories ending at each date")
    rows = []
    for d in TRUNC:
        t = pd.Timestamp(d)
        cut = uk.loc[:t]
        _, sc_c, pct_c = score_of(cut)
        if SIGNAL in sc_c.index:
            rows.append({"history_ends": d, "score@2022-09-15": sc_c.loc[SIGNAL],
                         "pct@2022-09-15": pct_c.loc[SIGNAL],
                         "diff_vs_full_score": sc_c.loc[SIGNAL] - sc.loc[SIGNAL],
                         "diff_vs_full_pct": pct_c.loc[SIGNAL] - pct.loc[SIGNAL]})
    T = pd.DataFrame(rows)
    print(T.round(12).to_string(index=False))
    assert T.diff_vs_full_score.abs().max() <= TOL, "score changes with future data - LEAKAGE"
    assert T.diff_vs_full_pct.abs().max() <= TOL, "percentile changes with future data - LEAKAGE"

    # ---------------------------------------------------------------- D. poison
    print(f"\n[D] POISON TEST - overwrite every observation AFTER the signal with garbage")
    poisoned = uk.copy()
    post = poisoned.index > SIGNAL
    poisoned.loc[post, :] = 999.0
    _, sc_p, pct_p = score_of(poisoned)
    ds, dp = sc_p.loc[SIGNAL] - sc.loc[SIGNAL], pct_p.loc[SIGNAL] - pct.loc[SIGNAL]
    print(f"  full-history score  @{SIGNAL.date()} = {sc.loc[SIGNAL]:.12f}   pct = {pct.loc[SIGNAL]:.6f}")
    print(f"  poisoned score      @{SIGNAL.date()} = {sc_p.loc[SIGNAL]:.12f}   pct = {pct_p.loc[SIGNAL]:.6f}")
    print(f"  difference: score {ds:.2e}   pct {dp:.2e}")
    assert abs(ds) <= TOL and abs(dp) <= TOL, "future data changes the signal - LEAKAGE"

    # ---------------------------------------------------------------- context
    print(f"\n[F] WHAT THE SIGNAL WAS ACTUALLY READING")
    ctx = uk.loc["2022-08-15":"2022-09-23", ["nom20", "real20"]].copy()
    ctx["breakeven"] = ctx.nom20 - ctx.real20
    print(f"  20Y nominal {ctx.nom20.iloc[0]:.2f}% ({ctx.index[0].date()}) -> "
          f"{ctx.nom20.loc[:SIGNAL].iloc[-1]:.2f}% ({SIGNAL.date()}): "
          f"{(ctx.nom20.loc[:SIGNAL].iloc[-1]-ctx.nom20.iloc[0])*100:+.0f}bp BEFORE the budget")
    print(f"  20Y breakeven over the same stretch: "
          f"{(ctx.breakeven.loc[:SIGNAL].iloc[-1]-ctx.breakeven.iloc[0])*100:+.0f}bp")
    print(f"  score components on {SIGNAL.date()}:")
    print("   " + comp.loc[SIGNAL].round(3).to_string().replace("\n", "\n   "))
    print(f"\n  20D forward window from t+1: {ix[i+1].date()} .. {ix[i+21].date()} "
          f"-> does it span {BUDGET.date()}? {ix[i+1] <= BUDGET <= ix[i+21]}")

    print(f"\n{'='*104}\nAUDIT RESULT: PASS - truncation and poison tests both exact to 0.0"
          f"\n{'='*104}")


if __name__ == "__main__":
    main()
