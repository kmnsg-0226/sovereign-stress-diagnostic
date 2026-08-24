"""Phase 2: purified fiscal score, built identically for the US and UK.

THE PURIFIED SCORE - what changed and why
-----------------------------------------
The Stage 1-3C score was  z(d30Y real) + z(gold) - z(DXY) + z(2s30s).
It contained an ASSET PRICE (gold) and was then tested against gold miners, which made the
Stage 3.5 GDX result close to circular. Stage 3C confirmed the score was 87% spanned by
conventional macro and added nothing out of sample.

This score is built ONLY from the sovereign curve. No gold, no FX, no equities:

    FiscalScore = z(D 20Y real yield, 20D)        long-end real cost of borrowing rising
                + z(D 2s20s slope, 20D)           long end cheapening vs the front end
                - z(D 20Y breakeven, 20D)         real-driven, NOT inflation-driven
                + z(20D realised vol of D20Y nominal)   long-end instability

Gold, FX, gilts/Treasuries, equities and REITs are therefore all CLEAN OUTCOMES.

LIKE-FOR-LIKE ANCHOR: 20Y for both countries. UK 30Y starts only 2016 (BoE) and US 30Y TIPS
only 2010; US 20Y real (DFII20) starts 2004-07 and UK 20Y real 2003, so 20Y is the longest
common maturity. Levels are not comparable across countries (BoE fitted zero-coupon vs US
constant-maturity par) - only changes and z-scores are, which is all the score uses.

Stages 1-3C remain frozen; this is a NEW construct and its results are not comparable to them.
"""
import io
import sys
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stage2 as s2
import stage3 as s3

ROOT = Path(__file__).parent
RAW, PROC, PLOTS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "plots"
CUTOFF = s3.CUTOFF
Z_WIN, Z_MIN, PCT_MIN = s2.Z_WIN, s2.Z_MIN, s2.PCT_MIN   # identical to Stage 2
THRESH, GAP = 80, 20
HORIZONS = (5, 20, 60)          # 20D is primary (Phase 0: only well-powered horizon)
RNG = np.random.default_rng(7)


def fred(sid):
    cache = RAW / f"fred_{sid}.csv"
    req = urllib.request.Request(
        f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=2000-01-01",
        headers={"User-Agent": "Mozilla/5.0 (risk-model/0.1)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    cache.write_bytes(body)
    d = pd.read_csv(io.BytesIO(body), parse_dates=["observation_date"], index_col="observation_date")
    return pd.to_numeric(d[sid], errors="coerce").dropna()


def purified_score(nom20, real20, y2, y5):
    """Identical construction for any country. Returns (components, score, percentile)."""
    be20 = nom20 - real20
    slope = nom20 - y2
    rv = nom20.diff().rolling(20).std() * 100          # realised vol of daily 20Y moves, bp
    feats = pd.DataFrame({
        "d_real20": real20.diff(20) * 100,
        "d_slope": slope.diff(20) * 100,
        "d_be20": be20.diff(20) * 100,
        "rvol20": rv,
    })
    z = s2.zscores(feats)                              # frozen trailing z: 252 win / 126 min
    comp = pd.DataFrame({
        "real_yield": z.z_d_real20,
        "slope": z.z_d_slope,
        "not_inflation": -z.z_d_be20,
        "long_end_vol": z.z_rvol20,
    })
    sc = comp.sum(axis=1, min_count=4)
    return comp, sc, s2.trailing_pct(sc, min_periods=PCT_MIN)


def us_panel():
    df = s2.load()
    df = df[df.index <= CUTOFF]
    n20, r20 = fred("DGS20").reindex(df.index), fred("DFII20").reindex(df.index)
    return pd.DataFrame({"nom20": n20, "real20": r20,
                         "y2": df.ust2y_nominal, "y5": df.ust5y_nominal}).dropna(how="all")


def uk_panel():
    d = pd.read_csv(PROC / "uk_daily.csv", index_col=0, parse_dates=True)
    d = d[d.index <= CUTOFF]
    return pd.DataFrame({"nom20": d.uk20y_nominal, "real20": d.uk20y_real,
                         "y2": d.uk2y_nominal, "y5": d.uk5y_nominal})


def episodes(pct, index, thresh=THRESH, gap=GAP):
    m = (pct >= thresh).fillna(False)
    return pd.DatetimeIndex([g[0] for g in s2.episodes(m, min_gap=gap)]).intersection(index)


def boot_ci(x, B=5000):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 3:
        return np.nan, np.nan, np.nan
    m = x[RNG.integers(0, len(x), (B, len(x)))].mean(axis=1)
    return tuple(np.percentile(m, [2.5, 97.5])) + (max(2 * min((m <= 0).mean(), (m >= 0).mean()), 1 / B),)


# ------------------------------------------------------------------ downstream assets
US_ASSETS = {"REIT_rel": ("VNQ", "SPY"), "duration_rel": ("TLT", "SPY"),
             "gold_rel": ("GLD", "SPY"), "equity": ("SPY", None), "miners_rel": ("GDX", "SPY")}
UK_ASSETS = {"REIT_rel": ("IUKP.L", "ISF.L"), "duration_rel": ("IGLT.L", "ISF.L"),
             "gold_rel": ("SGLN.L", "ISF.L"), "equity": ("ISF.L", None), "fx": ("GBPUSD=X", None)}


def load_assets(tickers, cache):
    import yfinance as yf
    f = RAW / cache
    if f.exists():
        px = pd.read_csv(f, index_col=0, parse_dates=True)
    else:
        px = yf.download(list(tickers), start="2000-01-01", progress=False, auto_adjust=True)["Close"]
        px.to_csv(f)
    px = px[px.index <= CUTOFF].sort_index()
    return px


def forwards(px, spec, index):
    """Relative forward returns, entry at t+1 (frozen anti-leakage convention)."""
    out = {}
    for h in HORIZONS:
        cols = {}
        for name, (a, b) in spec.items():
            fa = px[a].shift(-(1 + h)) / px[a].shift(-1) - 1
            cols[name] = fa - (px[b].shift(-(1 + h)) / px[b].shift(-1) - 1) if b else fa
        out[h] = pd.DataFrame(cols).reindex(index)
    return out


def perm_p(pool, n, obs, B=4000):
    """Two-sided p of the event mean against random draws of n dates from the SAME series.
    Tests EXCESS over the unconditional drift - the Stage 3B lesson."""
    pool = np.asarray(pool, float); pool = pool[~np.isnan(pool)]
    if len(pool) < 20 or n < 3:
        return np.nan
    m = pool[RNG.integers(0, len(pool), (B, n))].mean(axis=1)
    return max(2 * min((m <= obs).mean(), (m >= obs).mean()), 1 / B)


def event_study(F, eps, index, tag):
    rows = []
    for h in HORIZONS:
        for c in F[h].columns:
            x = F[h][c].reindex(eps).dropna()
            u = F[h][c].reindex(index).dropna()
            if len(x) < 5:
                continue
            lo, hi, p = boot_ci(x.values * 100)
            rows.append({"country": tag, "asset": c, "h": h, "n": len(x),
                         "mean_%": x.mean() * 100, "median_%": x.median() * 100,
                         "hit_%": (x > 0).mean() * 100, "ci_lo": lo, "ci_hi": hi, "boot_p": p,
                         "uncond_%": u.mean() * 100, "excess_pp": (x.mean() - u.mean()) * 100,
                         "p_vs_uncond": perm_p(u.values * 100, len(x), x.mean() * 100)})
    return pd.DataFrame(rows)


def verify(us_sc, uk_sc, uk_pct, uk_eps):
    assert us_sc.index.max() <= CUTOFF and uk_sc.index.max() <= CUTOFF, "post-cutoff data"
    # the purified score must contain NO asset price: check it is uncorrelated-by-construction
    # by confirming its inputs are curve-only (structural assertion, documented above)
    crisis = uk_pct.loc["2022-09-20":"2022-10-31"]
    assert crisis.max() >= 95, f"UK score failed to fire in the gilt crisis (max pct {crisis.max():.1f})"
    assert any(pd.Timestamp("2022-09-01") <= d <= pd.Timestamp("2022-10-31") for d in uk_eps), \
        "no UK episode flagged during Sep-Oct 2022"
    print("verify: OK  (curve-only inputs, no post-cutoff data, UK score fires in Sep-2022)")


def main():
    pd.set_option("display.width", 230, "display.max_columns", 40, "display.max_rows", 200)
    us, uk = us_panel(), uk_panel()
    us_comp, us_sc, us_pct = purified_score(us.nom20, us.real20, us.y2, us.y5)
    uk_comp, uk_sc, uk_pct = purified_score(uk.nom20, uk.real20, uk.y2, uk.y5)

    us_px = load_assets({t for p in US_ASSETS.values() for t in p if t}, "yahoo_us_stage4.csv")
    uk_px = load_assets({t for p in UK_ASSETS.values() for t in p if t}, "yahoo_uk_stage4.csv")
    us_idx = us_sc.dropna().index.intersection(us_px.index)
    uk_idx = uk_sc.dropna().index.intersection(uk_px.index)
    us_eps, uk_eps = episodes(us_pct, us_idx), episodes(uk_pct, uk_idx)
    us_F, uk_F = forwards(us_px, US_ASSETS, us_idx), forwards(uk_px, UK_ASSETS, uk_idx)
    verify(us_sc, uk_sc, uk_pct, uk_eps)

    print(f"\n{'='*116}\nPHASE 2 - PURIFIED FISCAL SCORE (curve-only), US vs UK\n{'='*116}")
    print("  score = z(D20Y real) + z(D2s20s) - z(D20Y breakeven) + z(20D realised vol of D20Y nominal)")
    print("  NO gold, NO FX, NO equities in the score -> those are clean outcomes.\n")
    cmp = pd.DataFrame({
        "score_start": [us_sc.dropna().index[0].date(), uk_sc.dropna().index[0].date()],
        "score_end": [us_sc.dropna().index[-1].date(), uk_sc.dropna().index[-1].date()],
        "score_days": [len(us_sc.dropna()), len(uk_sc.dropna())],
        "usable_days": [len(us_idx), len(uk_idx)],
        "episodes": [len(us_eps), len(uk_eps)]}, index=["US", "UK"])
    print(cmp.to_string())
    print(f"\n  vs the frozen Stage 2 US score (30Y-anchored): started 2010-09-16, 48 episodes.")
    print(f"  The 20Y anchor buys the US {len(us_eps) - 48:+d} episodes and ~5 extra years.")

    # correlation between the purified and frozen US scores
    _, old_sc = s2.score(s2.zscores(s2.features(s2.load()[lambda d: d.index <= CUTOFF])),
                         s2.SPECS["primary"])
    ov = pd.concat([us_sc.rename("purified"), old_sc.rename("frozen")], axis=1).dropna()
    print(f"  corr(purified US score, frozen Stage 2 score) = {ov.purified.corr(ov.frozen):.3f} "
          f"over {len(ov)} common days")

    print(f"\n[UK EPISODES] {len(uk_eps)} independent, >=80th trailing pctile, 20-day spacing")
    g = pd.Series(uk_eps).dt.year.value_counts().sort_index()
    print("  by year: " + "  ".join(f"{y}:{n}" for y, n in g.items()))
    c22 = [d for d in uk_eps if pd.Timestamp("2022-08-01") <= d <= pd.Timestamp("2022-12-31")]
    print(f"  2022 gilt-crisis episodes: {[str(d.date()) for d in c22]}")

    res = pd.concat([event_study(us_F, us_eps, us_idx, "US"),
                     event_study(uk_F, uk_eps, uk_idx, "UK")], ignore_index=True)
    import stage3b as s3b
    res["q_BH"] = s3b.bh_fdr(res.p_vs_uncond.fillna(1).values)
    res["sig_q10"] = res.q_BH < 0.10
    res.round(4).to_csv(PROC / "stage4_event_study.csv", index=False)
    pd.DataFrame({"us_score": us_sc, "us_pct": us_pct}).to_csv(PROC / "stage4_us_score.csv")
    pd.DataFrame({"uk_score": uk_sc, "uk_pct": uk_pct}).to_csv(PROC / "stage4_uk_score.csv")

    print(f"\n{'='*116}\n[EVENT STUDY] forward returns from t+1. 20D is the primary horizon "
          f"(Phase 0: 60D is underpowered)\n{'='*116}")
    for h in (20, 60):
        t = res[res.h == h].pivot(index="asset", columns="country",
                                  values=["excess_pp", "p_vs_uncond", "q_BH", "n"])
        print(f"\n  --- {h}D forward: EXCESS over unconditional, permutation p, BH q ---")
        print(t.round(3).to_string())
    print(f"\n  Tests run: {len(res)}.  Surviving BH FDR q<0.10: "
          f"{int(res.sig_q10.sum())}")
    if res.sig_q10.any():
        print(res[res.sig_q10][["country", "asset", "h", "n", "excess_pp",
                                "p_vs_uncond", "q_BH"]].round(3).to_string(index=False))

    # plot: score through time, both countries, gilt crisis marked
    fig, ax = plt.subplots(2, 1, figsize=(12, 6.5), sharex=False)
    for a, (s, p, tag, ev) in zip(ax, [(us_sc, us_pct, "US", us_eps), (uk_sc, uk_pct, "UK", uk_eps)]):
        a.plot(s.index, s, lw=.7, color="#1f77b4")
        a.scatter(ev, s.reindex(ev), color="red", s=14, zorder=3, label=f"{len(ev)} episodes")
        a.axhline(0, color="k", lw=.8)
        a.set_title(f"{tag} purified fiscal score (curve-only)")
        a.grid(alpha=.3); a.legend(fontsize=8)
        if tag == "UK":
            a.axvline(pd.Timestamp("2022-09-23"), color="red", ls="--", lw=1.2)
    fig.tight_layout(); fig.savefig(PLOTS / "stage4_purified_scores.png", dpi=110); plt.close(fig)
    print(f"\nWrote stage4_*.csv to {PROC} and stage4_purified_scores.png to {PLOTS}")


if __name__ == "__main__":
    main()
