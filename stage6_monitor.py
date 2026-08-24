"""Stage 6: real-time sovereign-stress diagnostic monitor.

NOT a return-prediction model. The Stage 3/3C null stands and is not revisited.

Three SEPARATE layers, deliberately never merged into one opaque number:
  Layer A  structural vulnerability   slow (annual)
  Layer B  live market stress          daily, five channels
  Layer C  policy intervention state   discrete, manually verified

All normalisation is COUNTRY-RELATIVE (each indicator against that country's own history),
because raw thresholds are meaningless across sovereigns with different yield levels.
Weights are equal and fixed. Nothing is tuned to historical crises.
"""
import io
import json
import os
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import stage5_countries as s5

ROOT = Path(__file__).parent
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
COUNTRIES = ["US", "UK", "Italy", "France", "Germany", "Japan"]
ISO = {"US": "USA", "UK": "GBR", "Italy": "ITA", "France": "FRA", "Germany": "DEU", "Japan": "JPN"}
TODAY = pd.Timestamp("2026-08-20")
CUTOFF = pd.Timestamp("2026-08-18")     # market-data cutoff; 2026-08-19+ is live OOS


# ------------------------------------------------------------------ Layer A: structural
IMF_IND = {"debt_pct_gdp": "GGXWDG_NGDP", "deficit_pct_gdp": "GGXCNL_NGDP"}


def imf(indicator):
    cache = RAW / f"imf_{indicator}.json"
    if cache.exists():
        d = json.loads(cache.read_bytes())
    elif os.getenv("RISK_MODEL_OFFLINE"):
        raise FileNotFoundError(f"offline mode requires cached source: {cache}")
    else:
        u = f"https://www.imf.org/external/datamapper/api/v1/{indicator}/" + "/".join(ISO.values())
        d = json.loads(urllib.request.urlopen(u, timeout=60).read())
        cache.write_bytes(json.dumps(d).encode())
    vals = d["values"][indicator]
    out = {}
    for c, iso in ISO.items():
        s = pd.Series({int(k): float(v) for k, v in vals.get(iso, {}).items()}).sort_index()
        out[c] = s
    return pd.DataFrame(out)


def structural():
    """Layer A. IMF WEO annual. Current-year figures are IMF ESTIMATES, not outturns, and
    later years are forecasts - only years <= the current year are used."""
    deb, def_ = imf(IMF_IND["debt_pct_gdp"]), imf(IMF_IND["deficit_pct_gdp"])
    yr = TODAY.year
    debt = deb.loc[deb.index <= yr].iloc[-1]
    defi = def_.loc[def_.index <= yr].iloc[-1]
    # US-only extras that ARE reliably free
    extra = {}
    try:
        ie = s5._get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=A091RC1Q027SBEA",
                     RAW / "fred_A091RC1Q027SBEA.csv")
        rv = s5._get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=W006RC1Q027SBEA",
                     RAW / "fred_W006RC1Q027SBEA.csv")
        f = lambda b: pd.read_csv(io.BytesIO(b), parse_dates=["observation_date"],
                                  index_col="observation_date").iloc[:, 0].astype(float)
        # the two NIPA series end on different quarters - align before dividing
        j = pd.concat([f(ie).rename("i"), f(rv).rename("r")], axis=1).dropna()
        extra["US_interest_pct_revenue_NIPA"] = float(j.i.iloc[-1] / j.r.iloc[-1] * 100)
        extra["_asof"] = str(j.index[-1].date())
        extra["_note"] = ("NIPA GROSS interest / NIPA federal current receipts. This is NOT "
                          "the commonly quoted net-interest-to-revenue ratio (~18-20%) and "
                          "is not comparable to it.")
    except Exception:
        extra["US_interest_pct_revenue_NIPA"] = np.nan

    tbl = pd.DataFrame({"debt_pct_gdp": debt, "deficit_pct_gdp": defi})
    tbl["deficit_burden"] = -tbl.deficit_pct_gdp        # orient: higher = worse
    # equal-weight, cross-sectional min-max on the two components (no crisis tuning)
    z = pd.DataFrame({
        "debt_score": (tbl.debt_pct_gdp - tbl.debt_pct_gdp.min()) /
                      (tbl.debt_pct_gdp.max() - tbl.debt_pct_gdp.min()) * 100,
        "deficit_score": (tbl.deficit_burden - tbl.deficit_burden.min()) /
                         (tbl.deficit_burden.max() - tbl.deficit_burden.min()) * 100})
    tbl["vulnerability_0_100"] = z.mean(axis=1)
    tbl["debt_only_0_100"] = z.debt_score          # sensitivity: weight all on debt
    tbl["deficit_only_0_100"] = z.deficit_score    # sensitivity: weight all on deficit
    return tbl.round(1), extra


# ------------------------------------------------------------------ Layer B: live market
def pctile(s, min_periods=252):
    """Trailing (expanding) percentile - causal, country-relative, 0-100."""
    return s.expanding(min_periods=min_periods).rank(pct=True) * 100


def country_panel(name, data):
    """Assemble every daily indicator for one country onto its rate calendar."""
    px, gold = data["px"], data["gold"]
    nom, real, be, slope, spread = s5.rates_for(EV_KEY[name], data["uk"], data["us"], data["jp"],
                                                data["bund"], data["ea_aaa"], data["ea_all"])
    idx = nom.dropna().index
    idx = idx[idx <= CUTOFF]
    cfg = s5.COUNTRY_ASSETS[EV_KEY[name]]
    fx_raw = px[cfg["fx"]].dropna()
    fx = fx_raw if cfg["fx_is_usd_per_local"] is not False else 1.0 / fx_raw
    fx = fx.reindex(idx).ffill(limit=5)
    g_usd = gold.reindex(idx).ffill(limit=3)
    g_loc = g_usd / fx

    eq = px[cfg["equity"]].dropna().reindex(idx).ffill(limit=3)
    prop = px[cfg["prop"]].dropna().reindex(idx).ffill(limit=3) if cfg["prop"] else None
    banks = (px[cfg["banks"]].dropna(how="all").mean(axis=1).reindex(idx).ffill(limit=3)
             if cfg["banks"] else None)

    d = pd.DataFrame(index=idx)
    d["gauge"] = (spread if spread is not None else nom).reindex(idx)
    d["long_nominal"] = nom.reindex(idx)
    d["real"] = real.reindex(idx) if real is not None else np.nan
    d["breakeven"] = be.reindex(idx) if be is not None else np.nan
    d["slope"] = slope.reindex(idx) if slope is not None else np.nan
    d["d_gauge_20"] = d.gauge.diff(20) * 100
    d["d_real_20"] = d["real"].diff(20) * 100
    d["d_be_20"] = d.breakeven.diff(20) * 100
    d["fx_ret20"] = fx.pct_change(20) * 100
    d["gold_usd_ret20"] = g_usd.pct_change(20) * 100
    d["gold_loc_ret20"] = g_loc.pct_change(20) * 100
    d["local_gold_excess"] = d.gold_loc_ret20 - d.gold_usd_ret20
    d["equity_ret20"] = eq.pct_change(20) * 100
    d["banks_rel20"] = (banks.pct_change(20) * 100 - d.equity_ret20) if banks is not None else np.nan
    d["prop_rel20"] = (prop.pct_change(20) * 100 - d.equity_ret20) if prop is not None else np.nan
    d["eq_rvol20"] = np.log(eq).diff().rolling(20).std() * np.sqrt(252) * 100
    for c in ["credit_ig", "hy_vs_ig", "move", "vix"]:
        d[c] = data["us_extra"][c].reindex(idx).ffill(limit=5) if c in data["us_extra"] else np.nan
    if name != "US":                       # MOVE/VIX/US credit are US-specific
        d[["credit_ig", "hy_vs_ig", "move", "vix"]] = np.nan
    d["auction_btc"] = data["auction_btc"].reindex(idx).ffill() if name == "US" else np.nan
    d["auction_indirect"] = data["auction_ind"].reindex(idx).ffill() if name == "US" else np.nan
    return d


def channels(d, name):
    """Five 0-100 channel scores. Each is the mean of the available sub-indicators'
    trailing percentiles, so a country with fewer inputs is not penalised."""
    C = pd.DataFrame(index=d.index)
    C["RatesStress"] = pctile(d.d_gauge_20)
    fund = []
    if d.auction_btc.notna().any():
        fund += [pctile(-d.auction_btc), pctile(-d.auction_indirect)]
    C["FundingStress"] = pd.concat(fund, axis=1).mean(axis=1) if fund else np.nan
    C["FXHardAssetStress"] = pd.concat([pctile(-d.fx_ret20), pctile(d.local_gold_excess)],
                                       axis=1).mean(axis=1)
    ft = [pctile(-d.banks_rel20)] if d.banks_rel20.notna().any() else []
    ft += [pctile(-d.prop_rel20)] if d.prop_rel20.notna().any() else []
    ft += [pctile(d.credit_ig.diff(20))] if d.credit_ig.notna().any() else []
    C["FinancialTransmissionStress"] = pd.concat(ft, axis=1).mean(axis=1) if ft else np.nan
    liq = [pctile(d.eq_rvol20)]
    if d.move.notna().any():
        liq += [pctile(d.move.pct_change(20) * 100), pctile(d.vix.diff(20))]
    C["LiquidityStress"] = pd.concat(liq, axis=1).mean(axis=1)
    C["OverallMarketStress"] = C[["RatesStress", "FundingStress", "FXHardAssetStress",
                                  "FinancialTransmissionStress", "LiquidityStress"]].mean(axis=1)
    return C


def credibility(d, C):
    """Transparent channel count. Interpretable starting rule, NOT an optimised classifier."""
    ch = pd.DataFrame(index=d.index)
    ch["yield_elevated"] = C.RatesStress >= 80
    ch["currency_weak"] = (d.fx_ret20 < 0) & (pctile(-d.fx_ret20) >= 70)
    ch["local_gold_bid"] = (d.local_gold_excess > 0) & (pctile(d.local_gold_excess) >= 70)
    tr = d[["banks_rel20", "prop_rel20"]].min(axis=1)
    ch["transmission"] = (tr < 0) & (pctile(-tr) >= 70)
    ch["real_not_inflation"] = (d.d_real_20 > 0) & (d.d_be_20 <= 0)
    n = ch.sum(axis=1)
    state = pd.Series(np.select([n >= 4, n == 3, n == 2], ["SOVEREIGN_STRESS",
                      "STRESS_BUILDING", "WATCH"], "NORMAL"), index=d.index)
    return ch, n, state


EV_KEY = {"US": "US 2026", "UK": "UK 2022", "Italy": "Italy 2018", "France": "France 2024",
          "Germany": "Germany 2025 (control)", "Japan": "Japan 2025-26"}

# ------------------------------------------------------------------ Layer C: policy state
POLICY_EVENTS = [
    ("UK", "2022-09-28", "BoE emergency long-gilt purchases (LDI spiral)"),
    ("Italy", "2018-12-19", "budget revised to 2.04% after EU rejection"),
    ("Japan", "2025-06-17", "BOJ slows super-long JGB purchase taper"),
    ("US", "2026-08-19", "Treasury long-end buyback expansion  [LIVE OOS MARKER]"),
]

# Pre-specified NON-crisis controls, to test false positives. Chosen for their type, before
# any channel score was computed.
CONTROLS = {
    "US taper tantrum 2013": ("US", "2013-05-22", "real-rate shock"),
    "US inflation selloff 2022": ("US", "2022-01-03", "inflation shock"),
    "US COVID risk-off 2020": ("US", "2020-02-19", "ordinary risk-off"),
    "US reflation 2016": ("US", "2016-11-09", "growth/reflation"),
}


def load_all():
    us_extra = {}
    for k, sid in [("credit_ig", "BAA10Y"), ("vix", "VIXCLS")]:
        b = s5._get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=1990-01-01",
                    RAW / f"fred_{sid}.csv")
        d = pd.read_csv(io.BytesIO(b), parse_dates=["observation_date"], index_col="observation_date")
        us_extra[k] = pd.to_numeric(d.iloc[:, 0], errors="coerce").dropna()
    px5 = s5.assets()
    import yfinance as yf
    f = RAW / "yahoo_stage6.csv"
    if f.exists():
        ex = pd.read_csv(f, index_col=0, parse_dates=True)
    else:
        ex = yf.download(["^MOVE", "HYG", "LQD"], start="2000-01-01", progress=False,
                         auto_adjust=True)["Close"]
        ex.to_csv(f)
    us_extra["move"] = ex["^MOVE"].dropna()
    us_extra["hy_vs_ig"] = (np.log(ex.HYG / ex.LQD) * 100).dropna()
    auc = s5.__dict__.get("_auc")
    import stage35 as s35
    a = s35.auctions_30y()
    return dict(px=px5, gold=s5.gold_usd(), uk=s5.uk_rates(), us=s5.us_rates(), jp=s5.jgb(),
                bund=s5.bund10(),
                ea_aaa=s5.ecb_curve("B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y", "ea_aaa10"),
                ea_all=s5.ecb_curve("B.U2.EUR.4F.G_N_C.SV_C_YM.SR_10Y", "ea_all10"),
                us_extra=us_extra, auction_btc=a.bid_to_cover, auction_ind=a.indirect_share)


def matrix_cell(vuln, stress):
    v = "High" if vuln >= 50 else "Low"
    s = "High" if stress >= 70 else ("Medium" if stress >= 40 else "Low")
    return {("Low", "Low"): "benign", ("Low", "Medium"): "monitor", ("Low", "High"): "shock",
            ("High", "Low"): "latent", ("High", "Medium"): "warning",
            ("High", "High"): "severe"}[(v, s)]


def main():
    pd.set_option("display.width", 240, "display.max_columns", 40, "display.max_rows", 200)
    struct, extra = structural()
    data = load_all()
    D, CH, ST = {}, {}, {}
    for c in COUNTRIES:
        d = country_panel(c, data)
        C = channels(d, c)
        ch, n, state = credibility(d, C)
        D[c], CH[c], ST[c] = d, C, (ch, n, state)

    print(f"\n{'='*116}\nSTAGE 6 - SOVEREIGN-STRESS DIAGNOSTIC MONITOR  (as of {CUTOFF.date()})")
    print(f"Three separate layers, never merged. Equal fixed weights. No tuning to crises."
          f"\n{'='*116}")

    print(f"\n[LAYER A] STRUCTURAL VULNERABILITY - IMF WEO annual (current year = IMF estimate)")
    print(struct.to_string())
    print(f"\n  SENSITIVITY: the ranking is highly weight-dependent. Debt-only puts Japan at 100")
    print(f"  and the US at 43.8; deficit-only reverses it (US 100, Japan 0). The combined")
    print(f"  score is one choice among several defensible ones - read all three columns.")
    print(f"  US extra: {extra}")
    print(f"\n  NOT AVAILABLE free/reliably, so omitted rather than fabricated: average debt")
    print(f"  maturity, gross financing requirement, foreign ownership share (ex-US), linker")
    print(f"  share, central-bank holdings (ex-US), primary balance (IMF endpoint returned no")
    print(f"  data), and sovereign CDS for all six.")

    print(f"\n[LAYER C] POLICY EVENTS (labels only - never enter any signal)")
    for c, dt, w in POLICY_EVENTS:
        print(f"  {c:8s} {dt}  {w}")

    print(f"\n{'='*116}\n[HISTORICAL VALIDATION] channel scores at each episode's peak-stress date"
          f"\n{'='*116}")
    ev = dict(s5.EVENTS)
    ev["Japan 2025-26"]["date"] = str(s5.japan_event(data["jp"]).date())
    rows = []
    for c in COUNTRIES:
        key = EV_KEY[c]
        w = s5.build_episode(key, pd.Timestamp(ev[key]["date"]), data["px"], data["gold"],
                             data["uk"], data["us"], data["jp"], data["bund"],
                             data["ea_aaa"], data["ea_all"])
        pk = pd.Timestamp(w.attrs["peak_date"])
        C, (ch, n, state) = CH[c], ST[c]
        if pk not in C.index:
            pk = C.index[C.index <= pk][-1]
        r = {"country": c, "episode": key, "peak": str(pk.date())}
        r |= C.loc[pk].round(0).to_dict()
        r["channels_fired"] = int(n.loc[pk])
        r["state"] = state.loc[pk]
        rows.append(r)
    V = pd.DataFrame(rows).set_index("country")
    print(V.to_string())
    V.to_csv(PROC / "stage6_validation.csv")

    print(f"\n[FALSE-POSITIVE CONTROLS] pre-specified non-crisis US episodes")
    crows = []
    for nm, (c, dt, kind) in CONTROLS.items():
        t = pd.Timestamp(dt)
        C, (ch, n, state) = CH[c], ST[c]
        if t < C.index[0]:
            continue
        t = C.index[C.index <= t][-1]
        crows.append({"control": nm, "type": kind, "date": str(t.date()),
                      **C.loc[t].round(0).to_dict(),
                      "channels_fired": int(n.loc[t]), "state": state.loc[t]})
    CTL = pd.DataFrame(crows).set_index("control")
    print(CTL.to_string())
    CTL.to_csv(PROC / "stage6_controls.csv")

    print(f"\n[VULNERABILITY x STRESS MATRIX] current, as of {CUTOFF.date()}")
    mrows = []
    for c in COUNTRIES:
        C, (ch, n, state) = CH[c], ST[c]
        last = C.dropna(subset=["OverallMarketStress"]).index[-1]
        mrows.append({"country": c, "asof": str(last.date()),
                      "structural_0_100": struct.loc[c, "vulnerability_0_100"],
                      "market_stress_0_100": round(C.loc[last, "OverallMarketStress"], 1),
                      "channels_fired": int(n.loc[last]), "state": state.loc[last],
                      "cell": matrix_cell(struct.loc[c, "vulnerability_0_100"],
                                          C.loc[last, "OverallMarketStress"])})
    M = pd.DataFrame(mrows).set_index("country")
    print(M.to_string())
    M.to_csv(PROC / "stage6_matrix.csv")

    # ---------------- US live dashboard
    c = "US"
    d, C, (ch, n, state) = D[c], CH[c], ST[c]
    t = C.dropna(subset=["OverallMarketStress"]).index[-1]
    print(f"\n{'='*116}\n[US 2026 LIVE DASHBOARD]  as of {t.date()}   "
          f"(market data through {CUTOFF.date()}; 2026-08-19 buyback = LIVE OOS)\n{'='*116}")
    print(f"  Structural Vulnerability : {struct.loc['US','vulnerability_0_100']:.0f}/100")
    for k in ["RatesStress", "FundingStress", "FXHardAssetStress",
              "FinancialTransmissionStress", "LiquidityStress"]:
        v = C.loc[t, k]
        print(f"  {k:28s}: {'n/a' if pd.isna(v) else format(v, '.0f') + '/100'}")
    print(f"  {'Overall Market Stress':28s}: {C.loc[t,'OverallMarketStress']:.0f}/100")
    print(f"  {'Current State':28s}: {state.loc[t]}   ({int(n.loc[t])} of 5 channels fired)")
    print(f"  {'Policy status':28s}: POLICY_INTERVENTION announced 2026-08-19 (post-cutoff, "
          f"not scored)")
    print(f"\n  channel detail: " + "  ".join(f"{k}={'Y' if v else 'n'}" for k, v in ch.loc[t].items()))
    lvl = d.loc[t]
    print(f"\n  levels: 30Y nom {lvl.long_nominal:.2f}%  30Y real {lvl['real']:.2f}%  "
          f"breakeven {lvl.breakeven:.2f}%  2s30s {lvl.slope:.2f}%")
    print(f"  20D moves: gauge {lvl.d_gauge_20:+.0f}bp  real {lvl.d_real_20:+.0f}bp  "
          f"b/e {lvl.d_be_20:+.0f}bp  DXY {lvl.fx_ret20:+.1f}%")
    print(f"  gold USD {lvl.gold_usd_ret20:+.1f}%  gold local {lvl.gold_loc_ret20:+.1f}%  "
          f"local-gold excess {lvl.local_gold_excess:+.1f}pp")
    print(f"  banks rel {lvl.banks_rel20:+.1f}pp  property rel {lvl.prop_rel20:+.1f}pp  "
          f"IG(Baa-10Y) {lvl.credit_ig:.2f}%  MOVE {lvl.move:.0f}  VIX {lvl.vix:.1f}")
    print(f"  last 30Y auction: bid-to-cover {lvl.auction_btc:.2f}  "
          f"indirect share {lvl.auction_indirect:.2f}")
    pd.concat({k: v for k, v in CH.items()}).to_csv(PROC / "stage6_channels.csv")
    print(f"\nWrote stage6_*.csv to {PROC}")


if __name__ == "__main__":
    main()
