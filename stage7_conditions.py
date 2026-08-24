"""Stage 7: financial conditions, policy transmission and Bitcoin diagnostics.

Two questions kept deliberately SEPARATE:
  A. is sovereign / fiscal credibility stress building?   (Stages 5-6, FROZEN)
  B. are financial conditions tightening or easing?        (this file, NEW LAYER)

Nothing here alters the sovereign-stress framework. Bitcoin never enters sovereign stress.
Downstream asset performance is never used to redefine the sovereign score.

Convention: FinancialConditionsScore 0 = very easy, 50 = neutral, 100 = very tight.
"""
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

import stage5_countries as s5
import stage6_monitor as s6

ROOT = Path(__file__).parent
RAW, PROC, DASH = ROOT / "data/raw", ROOT / "data/processed", ROOT / "data/dashboard"
CONFIRMED_CUTOFF = pd.Timestamp("2026-08-18")   # last fully-confirmed official session
BUYBACK = pd.Timestamp("2026-08-19")

# FC blocks. Each variable is oriented so HIGHER = TIGHTER before percentiling.
# Blocks are equal-weighted ACROSS blocks; variables equal-weighted WITHIN a block, so a
# channel represented by several correlated proxies cannot dominate (brief section 3).
FC_BLOCKS = {
    "RatesConditions":     ["nom30_chg20", "real30_chg20"],
    "CreditConditions":    ["ig_chg20", "hy_tighten20"],
    "RiskConditions":      ["vix_chg20", "spy_down20"],
    "DollarConditions":    ["dxy_chg20"],
    "LiquidityConditions": ["move_chg20"],
}


def us_inputs():
    """All FC inputs on the US Treasury calendar, oriented so higher = tighter."""
    us = s5.us_rates()
    px = s5.assets()
    import yfinance as yf
    f = RAW / "yahoo_stage7.csv"
    if f.exists():
        ex = pd.read_csv(f, index_col=0, parse_dates=True)
    else:
        ex = yf.download(["^MOVE", "HYG", "LQD", "BTC-USD", "GLD", "TLT", "SPY", "DX-Y.NYB",
                          "^VIX", "VNQ", "XLF"], start="2000-01-01", progress=False,
                         auto_adjust=True)["Close"]
        ex.to_csv(f)
    ex = ex.sort_index()

    def fred(sid):
        b = s5._get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=1990-01-01",
                    RAW / f"fred_{sid}.csv")
        d = pd.read_csv(io.BytesIO(b), parse_dates=["observation_date"], index_col="observation_date")
        return pd.to_numeric(d.iloc[:, 0], errors="coerce").dropna()

    idx = ex["SPY"].dropna().index                       # NYSE calendar, incl. latest sessions
    d = pd.DataFrame(index=idx)
    d["nom30"] = us.nom_long.reindex(idx).ffill(limit=5)
    d["real30"] = us.real_long.reindex(idx).ffill(limit=5)
    d["breakeven"] = us.be_long.reindex(idx).ffill(limit=5)
    d["slope"] = us.slope.reindex(idx).ffill(limit=5)
    d["ig"] = fred("BAA10Y").reindex(idx).ffill(limit=5)
    d["vix"] = ex["^VIX"].reindex(idx).ffill(limit=3)
    d["move"] = ex["^MOVE"].reindex(idx).ffill(limit=3)
    d["dxy"] = ex["DX-Y.NYB"].reindex(idx).ffill(limit=3)
    for c in ["SPY", "BTC-USD", "GLD", "TLT", "HYG", "LQD", "VNQ", "XLF"]:
        d[c] = ex[c].reindex(idx).ffill(limit=3)
    d["hy_ratio"] = d["HYG"] / d["LQD"]

    # oriented so HIGHER = TIGHTER
    d["nom30_chg20"] = d.nom30.diff(20) * 100
    d["real30_chg20"] = d.real30.diff(20) * 100
    d["ig_chg20"] = d.ig.diff(20) * 100
    d["hy_tighten20"] = -(np.log(d.hy_ratio).diff(20) * 100)     # HY underperformance = tighter
    d["vix_chg20"] = d.vix.diff(20)
    d["spy_down20"] = -(d.SPY.pct_change(20) * 100)
    d["dxy_chg20"] = d.dxy.pct_change(20) * 100
    d["move_chg20"] = d.move.pct_change(20) * 100
    return d


def fc_correlations(d):
    cols = [c for b in FC_BLOCKS.values() for c in b]
    return d[cols].dropna().corr().round(2)


def financial_conditions(d, min_periods=252):
    """Block-equal-weighted FC score. 0 = very easy, 100 = very tight."""
    P = pd.DataFrame(index=d.index)
    for blk, cols in FC_BLOCKS.items():
        parts = [s6.pctile(d[c], min_periods) for c in cols if d[c].notna().any()]
        P[blk] = pd.concat(parts, axis=1).mean(axis=1) if parts else np.nan
    P["FinancialConditionsScore"] = P[list(FC_BLOCKS)].mean(axis=1)
    P["FCDirection"] = np.select(
        [P.FinancialConditionsScore >= 60, P.FinancialConditionsScore <= 40],
        ["TIGHTENING", "EASING"], "NEUTRAL")
    return P


# ------------------------------------------------------------------ BTC diagnostics
def btc_diagnostics(d):
    b = pd.DataFrame(index=d.index)
    btc = d["BTC-USD"]
    b["btc_1d"] = btc.pct_change() * 100
    b["btc_5d"] = btc.pct_change(5) * 100
    b["btc_20d"] = btc.pct_change(20) * 100
    b["btc_vs_spy20"] = b.btc_20d - d.SPY.pct_change(20) * 100
    b["btc_vs_gold20"] = b.btc_20d - d.GLD.pct_change(20) * 100
    b["btc_rvol20"] = np.log(btc).diff().rolling(20).std() * np.sqrt(365) * 100
    b["btc_drawdown"] = (btc / btc.cummax() - 1) * 100
    r = np.log(btc).diff()
    for w in (20, 60, 120):
        b[f"corr_spy_{w}"] = r.rolling(w).corr(np.log(d.SPY).diff())
        b[f"corr_gold_{w}"] = r.rolling(w).corr(np.log(d.GLD).diff())
        b[f"corr_dxy_{w}"] = r.rolling(w).corr(np.log(d.dxy).diff())
        b[f"corr_dreal_{w}"] = r.rolling(w).corr(d.real30.diff())
    return b


def btc_regime(d, b, sov_stress):
    """Four pre-specified configurations (brief section 9). Descriptive labels, never causal.
    BTC is a downstream response variable and enters no sovereign-stress calculation."""
    g20 = d.GLD.pct_change(20) * 100
    spy20 = d.SPY.pct_change(20) * 100
    vix_dn = d.vix.diff(20) < 0
    cred_easier = d.ig.diff(20) < 0
    real_dn = d.real30.diff(20) < 0
    dxy_dn = d.dxy.pct_change(20) < 0
    sov = sov_stress.reindex(d.index).ffill(limit=5)

    F = pd.DataFrame(index=d.index)
    F["A_liquidity_riskon"] = (b.btc_20d > 0) & (spy20 > 0) & vix_dn & cred_easier & real_dn
    F["B_hard_asset"] = (b.btc_20d > 0) & (g20 > 0) & dxy_dn & (sov >= 60)
    F["C_flight_to_quality"] = (g20 > 0) & (b.btc_20d < 0) & (spy20 < 0) & (d.ig.diff(20) > 0)
    F["D_broad_riskon"] = (b.btc_20d > 0) & (spy20 > 0) & (g20 <= 0) & vix_dn & (sov < 40)
    n = F.sum(axis=1)
    lab = pd.Series(np.where(n == 0, "UNCLASSIFIED",
                    np.where(n == 1, F.idxmax(axis=1), "MIXED")), index=d.index)
    return F, lab


# ------------------------------------------------------------------ divergence
def divergence(sov, fc):
    j = pd.concat([sov.rename("sov"), fc.rename("fc")], axis=1).dropna()
    ds, df_ = j.sov.diff(20), j.fc.diff(20)
    return pd.Series(np.select(
        [(ds > 0) & (df_ < 0), (ds > 0) & (df_ > 0), (ds < 0) & (df_ < 0), (ds < 0) & (df_ > 0)],
        ["SOV_UP_CONDITIONS_EASING", "BOTH_WORSENING", "BOTH_IMPROVING", "SOV_DOWN_CONDITIONS_TIGHTENING"],
        "FLAT"), index=j.index)


# ------------------------------------------------------------------ policy transmission
POLICY_EVENTS = [
    dict(country="UK", date="2022-09-28", event_type="central_bank_purchase",
         description="BoE emergency long-gilt purchases (LDI spiral)", source="Bank of England"),
    dict(country="Italy", date="2018-12-19", event_type="fiscal_reversal",
         description="budget revised to 2.04% after EU rejection", source="Italian government"),
    dict(country="US", date="2026-08-19", event_type="debt_management_buyback",
         description="Treasury long-end buyback expansion (a debt-management operation, "
                     "NOT QE and not a monetary-policy easing)", source="US Treasury"),
]
WINDOWS = {"T-20": -20, "T-5": -5, "T0": 0, "T+1": 1, "T+5": 5, "T+20": 20}
TRACK = ["nom30", "real30", "breakeven", "dxy", "GLD", "SPY", "ig", "vix", "BTC-USD", "TLT"]


def event_windows(d, fc, event_date):
    """Windows that do not yet exist are PENDING - never extrapolated or back-filled.
    The updater fills them automatically once enough sessions have printed."""
    idx = d.index
    t0 = idx[idx <= pd.Timestamp(event_date)][-1]
    i0 = idx.get_loc(t0)
    # BASELINE = last close BEFORE the announcement. Measuring from the T0 close would
    # exclude the announcement-day reaction itself, which is the main move.
    i_base = max(i0 - 1, 0)
    rows = {}
    for name, off in WINDOWS.items():
        j = i0 + off
        if j < 0 or j >= len(idx):
            rows[name] = {c: "PENDING" for c in TRACK + ["FinancialConditionsScore"]}
            continue
        base, cur = idx[i_base], idx[j]
        r = {}
        for c in TRACK:
            a, bv = d[c].get(base, np.nan), d[c].get(cur, np.nan)
            r[c] = (round((bv - a) * 100, 1) if c in ("nom30", "real30", "breakeven", "ig")
                    else round((bv / a - 1) * 100, 2))
        f0, f1 = (fc.FinancialConditionsScore.get(idx[i_base], np.nan),
                  fc.FinancialConditionsScore.get(cur, np.nan))
        r["FinancialConditionsScore"] = round(f1 - f0, 1) if pd.notna(f1) and pd.notna(f0) else "PENDING"
        rows[name] = r
    out = pd.DataFrame(rows).T
    out.attrs["baseline"] = str(idx[i_base].date())
    return out, str(t0.date())


def transmission_label(w):
    """Fixed rules on the latest AVAILABLE post-event window. Descriptive wording only."""
    avail = [k for k in ["T+20", "T+5", "T+1"] if k in w.index and w.loc[k, "nom30"] != "PENDING"]
    if not avail:
        return "PENDING", None
    k = avail[0]
    r = w.loc[k]
    eas = sum([float(r["nom30"]) < 0, float(r["ig"]) < 0, float(r["vix"]) < 0,
               float(r["SPY"]) > 0, float(r["dxy"]) < 0])
    lab = ("FINANCIAL_EASING" if eas >= 4 else "PARTIAL_RELIEF" if eas == 3
           else "NO_MATERIAL_RESPONSE" if eas == 2 else "STRESS_RE_ACCELERATION")
    return f"{lab} (on {k}, {eas}/5 easing conditions met)", k
