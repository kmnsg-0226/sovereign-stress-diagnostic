"""Stage 5, Phases 2-6: cross-country sovereign-stress mechanism study.

Question: do genuine fiscal/sovereign-credibility episodes share a common market mechanism,
and can they be told apart CONTEMPORANEOUSLY from inflation, growth/reflation, real-rate and
ordinary risk-off shocks?

This is classification and description. No forward-return prediction, no supervised ML.

KEY PRIOR (from the Phase 1 audit): the UK 2022-09-15 signal was leakage-free but was reading
a pre-existing global real-rate shock, NOT the coming mini-budget. Breakevens were RISING
before 2022-09-23 and only collapsed after it. So 2022-09-23 is the fiscal-event boundary,
and the candidate discriminator for sovereign-credibility stress is the POST-EVENT
combination of sharply rising real yields WITH falling breakevens.
"""
import io
import json
import os
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
RAW, PROC, PLOTS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "plots"

ERA_BASE = {"M": 1868, "T": 1912, "S": 1926, "H": 1989, "R": 2019}


def jp_era_to_date(s):
    """'S49.9.24' -> 1974-09-24, 'R8.7.31' -> 2026-07-31.

    Japanese era years are 1-indexed: Showa 1 = 1926, so Showa 49 = 1926 + 49 - 1 = 1974.
    """
    s = str(s).strip()
    era, rest = s[0], s[1:]
    y, m, d = (int(x) for x in rest.split("."))
    return pd.Timestamp(ERA_BASE[era] + y - 1, m, d)


def _test_era():
    cases = {"S49.9.24": "1974-09-24", "H1.1.9": "1989-01-09", "H31.4.30": "2019-04-30",
             "R1.5.1": "2019-05-01", "R8.7.31": "2026-07-31", "S64.1.7": "1989-01-07"}
    for k, v in cases.items():
        got = jp_era_to_date(k)
        assert got == pd.Timestamp(v), f"era parse {k}: got {got.date()}, want {v}"
    print("  era-date unit test: OK (Showa/Heisei/Reiwa boundaries incl. 1989 double-era)")


def _get(url, cache, headers=None):
    if cache.exists():
        return cache.read_bytes()
    if os.getenv("RISK_MODEL_OFFLINE"):
        raise FileNotFoundError(f"offline mode requires cached source: {cache}")
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0 (risk-model/0.1)"})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(body)
    return body


# ------------------------------------------------------------------ country rate loaders
def jgb():
    """Japan MoF daily JGB curve. cp932 encoding, Japanese era dates, ~3-week publication lag."""
    raw = _get("https://www.mof.go.jp/jgbs/reference/interest_rate/data/jgbcm_all.csv",
               RAW / "jgb_all.csv")
    df = pd.read_csv(io.BytesIO(raw), encoding="cp932", skiprows=1)
    df.index = [jp_era_to_date(x) for x in df.iloc[:, 0]]
    df = df.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
    ren = {"2年": "y2", "5年": "y5", "10年": "nom10", "20年": "nom20", "30年": "nom30"}
    return df[[c for c in ren if c in df.columns]].rename(columns=ren).sort_index()


def ecb_curve(key, name):
    raw = _get(f"https://data-api.ecb.europa.eu/service/data/YC/{key}?format=csvdata&startPeriod=2004-01-01",
               RAW / f"ecb_{name}.csv")
    d = pd.read_csv(io.BytesIO(raw))
    s = pd.Series(pd.to_numeric(d.OBS_VALUE, errors="coerce").values,
                  index=pd.to_datetime(d.TIME_PERIOD), name=name)
    return s[~s.index.duplicated()].sort_index().dropna()


def bund10():
    """Bundesbank daily German 10Y (Svensson fit on listed Federal securities)."""
    raw = _get("https://api.statistiken.bundesbank.de/rest/download/BBSIS/"
               "D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A?format=csv&lang=en",
               RAW / "bbk_bund10.csv")
    d = pd.read_csv(io.BytesIO(raw), header=None, names=["date", "v", "flag"],
                    skiprows=1, dtype=str)
    idx = pd.to_datetime(d.date, errors="coerce", format="%Y-%m-%d")
    m = idx.notna().values
    s = pd.Series(pd.to_numeric(d.v, errors="coerce").values[m], index=idx[m], name="bund10")
    return s.dropna().sort_index()


def uk_rates():
    d = pd.read_csv(PROC / "uk_daily.csv", index_col=0, parse_dates=True)
    return pd.DataFrame({"nom_long": d.uk20y_nominal, "real_long": d.uk20y_real,
                         "be_long": d.uk_be20y, "slope": d.uk_2s20s, "y2": d.uk2y_nominal})


def us_rates():
    d = pd.read_csv(PROC / "daily.csv", index_col=0, parse_dates=True)
    return pd.DataFrame({"nom_long": d.ust30y_nominal, "real_long": d.ust30y_real,
                         "be_long": d.be30y, "slope": d.s2s30, "y2": d.ust2y_nominal})


# ------------------------------------------------------------------ Phase 2: the events
# Announcement dates are historically known and manually verified. Japan has no single
# announcement, so its date comes from a PRE-SPECIFIED market-break rule (below).
# Policy-response markers are recorded for context and NEVER enter any signal.
EVENTS = {
    "UK 2022":     dict(date="2022-09-23", kind="announcement",
                        what="'Growth Plan' mini-budget: ~GBP45bn unfunded tax cuts, no OBR forecast",
                        policy="2022-09-28 BoE emergency long-gilt purchases (LDI spiral)"),
    "Italy 2018":  dict(date="2018-09-27", kind="announcement",
                        what="coalition sets 2.4% deficit target, breaking prior EU commitments",
                        policy="2018-12 budget revised down to 2.04% after EU rejection"),
    "France 2024": dict(date="2024-06-09", kind="announcement",
                        what="snap National Assembly election called after EU election result",
                        policy="none; OAT spread persisted, later rating downgrades"),
    "Japan 2025-26": dict(date=None, kind="market-break",
                        what="long-end JGB repricing (super-long supply/demand deterioration)",
                        policy="BOJ reduced super-long purchase amounts"),
    "US 2026":     dict(date="2026-07-20", kind="market-break",
                        what="long-end Treasury / fiscal-risk episode (Stage 2 episode start)",
                        policy="2026-08-19 Treasury long-end buyback expansion (LIVE OOS)"),
    "Germany 2025 (control)": dict(date="2025-03-05", kind="announcement",
                        what="debt-brake reform + defence/infrastructure fiscal package",
                        policy="none needed; orderly repricing"),
}


def japan_event(jp, lo="2025-01-01", hi="2026-07-31"):
    """Pre-specified market-break rule: the START of the largest 20D rise in the 30Y JGB
    inside the window, i.e. argmax of y[t+20] - y[t].

    This is EX-POST EVENT IDENTIFICATION for a historical case study, exactly analogous to
    using a known announcement date for the UK/Italy/France. It is descriptive, is chosen
    before any downstream asset is examined, and is never used as a signal.
    """
    y = jp.nom30.loc[lo:hi]
    return (y.shift(-20) - y).idxmax()


# ------------------------------------------------------------------ Phase 3: assets
COUNTRY_ASSETS = {
    "UK 2022":     dict(equity="ISF.L", prop="IUKP.L", banks=None, fx="GBPUSD=X", fx_is_usd_per_local=True),
    "Italy 2018":  dict(equity="FTSEMIB.MI", prop=None, banks=["ISP.MI", "UCG.MI"], fx="EURUSD=X", fx_is_usd_per_local=True),
    "France 2024": dict(equity="^FCHI", prop=None, banks=["BNP.PA", "GLE.PA"], fx="EURUSD=X", fx_is_usd_per_local=True),
    "Japan 2025-26": dict(equity="^N225", prop="1343.T", banks=["8306.T"], fx="JPY=X", fx_is_usd_per_local=False),
    "US 2026":     dict(equity="SPY", prop="VNQ", banks=["XLF"], fx="DX-Y.NYB", fx_is_usd_per_local=None),
    "Germany 2025 (control)": dict(equity="^GDAXI", prop=None, banks=["DBK.DE"], fx="EURUSD=X", fx_is_usd_per_local=True),
}
ALL_TICKERS = ["ISF.L", "IUKP.L", "GBPUSD=X", "FTSEMIB.MI", "ISP.MI", "UCG.MI", "EURUSD=X",
               "^FCHI", "BNP.PA", "GLE.PA", "^N225", "1343.T", "8306.T", "JPY=X",
               "SPY", "VNQ", "XLF", "DX-Y.NYB", "^GDAXI", "DBK.DE"]


def assets():
    import yfinance as yf
    f = RAW / "yahoo_stage5.csv"
    if f.exists():
        px = pd.read_csv(f, index_col=0, parse_dates=True)
    else:
        px = yf.download(ALL_TICKERS, start="2000-01-01", progress=False, auto_adjust=True)["Close"]
        for t in ALL_TICKERS:            # Yahoo intermittently drops individual tickers
            if t not in px.columns or px[t].dropna().empty:
                for _ in range(3):
                    one = yf.download(t, start="2000-01-01", progress=False, auto_adjust=True)
                    if not one.empty:
                        px[t] = one["Close"].squeeze()
                        break
        px.to_csv(f)
    return px.sort_index()


def gold_usd():
    d = pd.read_csv(PROC / "daily.csv", index_col=0, parse_dates=True)
    return d.gold_usd.dropna()


def rates_for(country, uk, us, jp, bund, ea_aaa, ea_all):
    """Return (long nominal, real|None, breakeven|None, slope, sovereign spread|None)."""
    if country == "UK 2022":
        return uk.nom_long, uk.real_long, uk.be_long, uk.slope, None
    if country == "US 2026":
        return us.nom_long, us.real_long, us.be_long, us.slope, None
    if country.startswith("Japan"):
        return jp.nom30, None, None, (jp.nom30 - jp.y2), None
    if country.startswith("Germany"):
        return bund, None, None, None, None
    # Italy / France: NO free daily country yield. Documented aggregate proxy only.
    return ea_all, None, None, None, (ea_all - ea_aaa)


# ------------------------------------------------------------------ Phase 4: event windows
PRE = {"-20D_to_event": -20, "-10D_to_event": -10}
POST = {"event_to_+5D": 5, "event_to_+20D": 20, "event_to_+60D": 60}


def _at(s, idx, i):
    return s.reindex(idx).ffill(limit=3).iloc[i] if 0 <= i < len(idx) else np.nan


def snap(t0, idx):
    """Announcement dates can fall on non-trading days (France 2024-06-09 was a Sunday).
    Snap FORWARD to the next session - never backward, which would pre-date the news."""
    if t0 in idx:
        return t0
    later = idx[idx > t0]
    return later[0] if len(later) else t0


def at_peak(series, idx, i0, i_peak, is_rate):
    if series is None or i_peak is None:
        return np.nan
    s = series.reindex(idx).ffill(limit=3)
    a, b = _at(s, idx, i0), _at(s, idx, i_peak)
    # rounded: raw yield differences carry binary-float error (0.19999999999999996), which
    # silently fails a ">= 20bp" rule
    return round((b - a) * 100 if is_rate else (b / a - 1) * 100, 6)


def windows(series, idx, t0, is_rate):
    """Cumulative change from/to the event date. Rates in bp, prices in %."""
    if series is None:
        return {k: np.nan for k in list(PRE) + list(POST)}
    s = series.reindex(idx).ffill(limit=3)
    if t0 not in idx:
        return {k: np.nan for k in list(PRE) + list(POST)}
    i0 = idx.get_loc(t0)
    out = {}
    for k, off in PRE.items():
        a, b = _at(s, idx, i0 + off), _at(s, idx, i0)
        out[k] = round((b - a) * 100 if is_rate else (b / a - 1) * 100, 6)
    for k, off in POST.items():
        a, b = _at(s, idx, i0), _at(s, idx, i0 + off)
        out[k] = (b - a) * 100 if is_rate else (b / a - 1) * 100
    return out


def build_episode(country, t0, px, gold, uk, us, jp, bund, ea_aaa, ea_all):
    cfg = COUNTRY_ASSETS[country]
    nom, real, be, slope, spread = rates_for(country, uk, us, jp, bund, ea_aaa, ea_all)
    idx = nom.dropna().index
    t0 = snap(t0, idx)

    # FX oriented so NEGATIVE = local currency weakens vs USD
    fx_raw = px[cfg["fx"]].dropna()
    if cfg["fx_is_usd_per_local"] is True:
        fx = fx_raw
    elif cfg["fx_is_usd_per_local"] is False:      # JPY=X is JPY per USD
        fx = 1.0 / fx_raw
    else:
        # US: the USD IS the numeraire, so "local currency vs USD" is not meaningful. DXY is
        # used directly, so a FALL in DXY reads as the local currency weakening - matching
        # the convention used for every other country. (1/DXY would invert it.)
        fx = fx_raw
    g_usd = gold.reindex(idx).ffill(limit=3)
    fx_al = fx.reindex(idx).ffill(limit=5)
    g_loc = g_usd / fx_al                          # gold in local currency

    eq = px[cfg["equity"]].dropna()
    prop = px[cfg["prop"]].dropna() if cfg["prop"] else None
    banks = (px[cfg["banks"]].dropna(how="all").mean(axis=1) if cfg["banks"] else None)

    # peak-stress date: argmax of the stress gauge within +60D. A spike that policy reverses
    # (UK 2022: Hunt reversal 10-17, Truss resigns 10-20) round-trips inside +20D, so the
    # +20D endpoint alone badly understates the event.
    i0 = idx.get_loc(t0)
    gauge = (spread if spread is not None else nom).reindex(idx).ffill(limit=3)
    seg = gauge.iloc[i0:min(i0 + 61, len(idx))]
    i_peak = idx.get_loc(seg.idxmax()) if seg.notna().any() else None

    rows = {}
    for name, s, is_rate in [("long_nominal_bp", nom, True), ("real_yield_bp", real, True),
                             ("breakeven_bp", be, True), ("curve_slope_bp", slope, True),
                             ("sov_spread_bp", spread, True), ("fx_local_vs_usd_%", fx, False),
                             ("gold_usd_%", g_usd, False), ("gold_local_%", g_loc, False),
                             ("equity_%", eq, False), ("property_%", prop, False),
                             ("banks_%", banks, False)]:
        w = windows(s, idx, t0, is_rate)
        w["event_to_PEAK"] = at_peak(s, idx, i0, i_peak, is_rate)
        rows[name] = w
    out = pd.DataFrame(rows).T
    out.attrs["peak_date"] = str(idx[i_peak].date()) if i_peak is not None else None
    out.attrs["peak_sessions"] = (i_peak - i0) if i_peak is not None else None
    out.attrs["event_date_used"] = str(t0.date())
    return out


# ------------------------------------------------------------------ Phase 5: classification
def classify(w, country):
    """Transparent, contemporaneous rules on the event -> +20D window.

    Evaluated on what each country HAS. Italy/France/Japan/Germany have no free daily real
    yield or breakeven, so the inflation vs real-rate split CANNOT be evaluated for them -
    reported as 'not evaluable', never guessed.
    """
    c = w["event_to_PEAK"]
    have_real = not (np.isnan(c.get("real_yield_bp", np.nan)) or np.isnan(c.get("breakeven_bp", np.nan)))
    yield_up = np.nanmax([c.get("long_nominal_bp", np.nan), c.get("sov_spread_bp", np.nan)])
    fx_dn = c.get("fx_local_vs_usd_%", np.nan) < 0
    gold_loc_up = c.get("gold_local_%", np.nan) > 0
    rate_sens = np.nanmin([c.get("property_%", np.nan), c.get("banks_%", np.nan)])
    eq = c.get("equity_%", np.nan)

    flags = {}
    flags["FISCAL_SOVEREIGN"] = bool((yield_up >= 20) and fx_dn and gold_loc_up
                                     and (rate_sens < 0 if not np.isnan(rate_sens) else eq < 0))
    flags["REAL_RATE_SHOCK"] = bool(have_real and c["real_yield_bp"] >= 20 and c["breakeven_bp"] <= 5)
    flags["INFLATION_SHOCK"] = bool(have_real and c["breakeven_bp"] >= 15
                                    and c["breakeven_bp"] > c["real_yield_bp"])
    flags["GROWTH_REFLATION"] = bool(yield_up >= 10 and eq > 0 and not fx_dn)
    flags["ORDINARY_RISK_OFF"] = bool(eq < -2 and c.get("long_nominal_bp", 0) < 0)
    n = sum(flags.values())
    label = ("UNCLASSIFIED" if n == 0 else
             [k for k, v in flags.items() if v][0] if n == 1 else
             "MIXED:" + "+".join(k for k, v in flags.items() if v))
    return label, flags, have_real


# ------------------------------------------------------------------ Phase 6 + discrimination
SIG_CHANNELS = ["long_yield_or_spread", "fx_local", "gold_local", "rate_sensitive_equity"]


def signature(w):
    """The four-channel sovereign-stress signature, event -> +20D, oriented so that
    POSITIVE = more sovereign stress. Descriptive only; not a classifier, not a signal."""
    c = w["event_to_PEAK"]
    ys = np.nanmax([c.get("long_nominal_bp", np.nan), c.get("sov_spread_bp", np.nan)])
    rs = np.nanmin([c.get("property_%", np.nan), c.get("banks_%", np.nan), c.get("equity_%", np.nan)])
    return {"long_yield_or_spread": ys, "fx_local": -c.get("fx_local_vs_usd_%", np.nan),
            "gold_local": c.get("gold_local_%", np.nan), "rate_sensitive_equity": -rs}


def historical_percentile(country, t0, px, gold, uk, us, jp, bund, ea_aaa, ea_all, hz=20):
    """How unusual is each channel vs ALL 20D windows in that country's own history?
    This is what makes 'contemporaneously distinguishable' a testable statement."""
    cfg = COUNTRY_ASSETS[country]
    nom, real, be, slope, spread = rates_for(country, uk, us, jp, bund, ea_aaa, ea_all)
    idx = nom.dropna().index
    t0 = snap(t0, idx)
    hz = max(int(hz or 20), 1)
    fx_raw = px[cfg["fx"]].dropna()
    fx = (fx_raw if cfg["fx_is_usd_per_local"] is not False else 1.0 / fx_raw)
    g = gold.reindex(idx).ffill(limit=3)
    gl = g / fx.reindex(idx).ffill(limit=5)
    eq = px[cfg["equity"]].dropna().reindex(idx).ffill(limit=3)
    rs_src = (px[cfg["prop"]] if cfg["prop"] else
              (px[cfg["banks"]].mean(axis=1) if cfg["banks"] else px[cfg["equity"]]))
    rs = rs_src.dropna().reindex(idx).ffill(limit=3)
    base = (spread if spread is not None else nom).reindex(idx)

    d_y = base.diff(hz) * 100
    d_fx = -(fx.reindex(idx).ffill(limit=5).pct_change(hz) * 100)
    d_gl = gl.pct_change(hz) * 100
    d_rs = -(rs.pct_change(hz) * 100)
    if t0 not in idx:
        return {k: np.nan for k in SIG_CHANNELS}
    out = {}
    for k, s in zip(SIG_CHANNELS, [d_y, d_fx, d_gl, d_rs]):
        fwd = s.shift(-hz)                       # window STARTING at each date
        v, pool = fwd.get(t0, np.nan), fwd.dropna()
        out[k] = np.nan if np.isnan(v) or len(pool) < 100 else (pool < v).mean() * 100
    return out


def main():
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
    _test_era()
    uk, us, jp = uk_rates(), us_rates(), jgb()
    bund = bund10()
    ea_aaa = ecb_curve("B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y", "ea_aaa10")
    ea_all = ecb_curve("B.U2.EUR.4F.G_N_C.SV_C_YM.SR_10Y", "ea_all10")
    px, gold = assets(), gold_usd()
    ev = dict(EVENTS)
    ev["Japan 2025-26"]["date"] = str(japan_event(jp).date())

    print(f"\n{'='*118}\nSTAGE 5, PHASES 2-6 - CROSS-COUNTRY SOVEREIGN-STRESS MECHANISM STUDY\n{'='*118}")
    print("\n[PHASE 2] EVENT FRAMEWORK - dates fixed before any downstream asset was examined")
    for k, v in ev.items():
        print(f"  {k:24s} {v['date']}  [{v['kind']}]  {v['what']}")
        print(f"  {'':24s} {'':10s}  policy response (context only, never a signal): {v['policy']}")

    print(f"\n[PHASE 3] VARIABLE AVAILABILITY - what each country actually has")
    avail = pd.DataFrame({
        "long_nominal": ["BoE 20Y", "ECB all-bond 10Y (AGGREGATE PROXY)", "ECB all-bond 10Y (AGGREGATE PROXY)",
                         "MoF 30Y", "UST 30Y", "Bundesbank 10Y"],
        "real_yield": ["BoE 20Y real", "none", "none", "none", "TIPS 30Y", "none"],
        "breakeven": ["yes", "none", "none", "none", "yes", "none"],
        "sov_spread": ["n/a", "EA all-AAA (AGGREGATE)", "EA all-AAA (AGGREGATE)", "n/a", "n/a", "n/a"],
    }, index=list(ev))
    print(avail.to_string())
    print("  *** LIMITATION: no free daily Italy BTP or France OAT yield exists. Both use the")
    print("      ECB euro-area all-bonds minus AAA spread, which is a periphery-weighted")
    print("      AGGREGATE. No country-specific spread claim is made for Italy or France. ***")

    W, rows, sigs, pcts = {}, [], {}, {}
    for c, v in ev.items():
        t0 = pd.Timestamp(v["date"])
        w = build_episode(c, t0, px, gold, uk, us, jp, bund, ea_aaa, ea_all)
        W[c] = w
        lab, flags, have_real = classify(w, c)
        sigs[c] = signature(w)
        pcts[c] = historical_percentile(c, t0, px, gold, uk, us, jp, bund, ea_aaa, ea_all,
                                        hz=w.attrs["peak_sessions"])
        r = {"episode": c, "event_used": w.attrs["event_date_used"],
             "peak_date": w.attrs["peak_date"], "peak_sessions": w.attrs["peak_sessions"],
             "classification": lab, "real/breakeven evaluable": have_real}
        r |= {k: w.loc[k, "event_to_PEAK"] for k in w.index}
        rows.append(r)

    print(f"\n[PHASE 4] EVENT WINDOWS - cumulative change (rates bp, prices %)")
    for c in ev:
        print(f"\n  ### {c}   event {ev[c]['date']}")
        print(W[c].round(1).to_string())

    comp = pd.DataFrame(rows).set_index("episode")
    comp.round(2).to_csv(PROC / "stage5_comparison.csv")
    pd.concat({k: v for k, v in W.items()}).round(3).to_csv(PROC / "stage5_windows.csv")

    print(f"\n{'='*118}\n[PHASE 6] STANDARDISED CROSS-COUNTRY COMPARISON (event -> PEAK STRESS)\n{'='*118}")
    print("  Measured to each episode's own peak-stress date, not a fixed +20D endpoint:")
    print("  policy reversals round-trip a spike inside 20 sessions (UK 2022 retraced almost")
    print("  entirely by +20D). The +20D and +60D endpoints remain in the Phase 4 tables.\n")
    cols = ["long_nominal_bp", "sov_spread_bp", "real_yield_bp", "breakeven_bp",
            "curve_slope_bp", "fx_local_vs_usd_%", "gold_local_%", "gold_usd_%",
            "equity_%", "property_%", "banks_%"]
    print(comp[["event_used", "peak_date", "peak_sessions"] + cols].round(1).to_string())
    print(f"\n  classification:")
    print(comp[["classification", "real/breakeven evaluable"]].to_string())

    S = pd.DataFrame(sigs).T
    P = pd.DataFrame(pcts).T
    print(f"\n[SIGNATURE] four-channel sovereign-stress signature (positive = more stress)")
    print(S.round(1).to_string())
    print(f"\n[DISCRIMINATION] percentile of each channel vs ALL same-length windows in that")
    print(f"                 own history - can the episode be told apart contemporaneously?")
    print(P.round(1).to_string())
    P["channels_above_90th"] = (P[SIG_CHANNELS] >= 90).sum(axis=1)
    P["mean_pctile"] = P[SIG_CHANNELS].mean(axis=1)
    print(f"\n  channels at/above their 90th historical percentile, and mean percentile:")
    print(P[["channels_above_90th", "mean_pctile"]].round(1).to_string())
    pd.concat([S.add_prefix("sig_"), P.add_prefix("pct_")], axis=1).round(3).to_csv(
        PROC / "stage5_signature.csv")
    print(f"\nWrote stage5_comparison.csv, stage5_windows.csv, stage5_signature.csv to {PROC}")


if __name__ == "__main__":
    main()
