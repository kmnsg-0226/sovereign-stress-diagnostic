"""Stage 3: downstream asset event study on the FROZEN Stage 2 fiscal-risk regime.

Diagnostics only - no ML, no portfolio construction, no threshold/weight optimisation.
The score, its weights, windows and thresholds are imported unchanged from stage2.py.

TIMING (mandatory, inherited from Stage 2)
-----------------------------------------
Signal dated t is known only after the close of t. Every forward return therefore starts
at the next tradable observation:
    fwd_h(t) = P(t+1+h) / P(t+1) - 1
No same-day close-to-close returns are used anywhere.

SAMPLE CENSORING
----------------
All data is truncated at 2026-08-18. The 2026-08-19 Treasury buyback announcement and
everything after it is deliberately EXCLUDED and reserved as a live out-of-sample policy
intervention period to be evaluated separately.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stage2 as s2

ROOT = Path(__file__).parent
RAW, PROC, PLOTS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "plots"

CUTOFF = pd.Timestamp("2026-08-18")     # last in-sample date; 2026-08-19+ is live OOS
HORIZONS = (1, 5, 10, 20, 60)
EPISODE_START = pd.Timestamp("2026-07-20")
BOOT = 2000
RNG = np.random.default_rng(20260818)

ABS = ["GDX", "SLV", "EFA", "VNQ", "XLRE", "XHB", "ITB", "XLU", "QQQ", "SPY", "BTC-USD"]
RELS = ["GDX", "SLV", "EFA", "VNQ", "XLRE", "XHB", "ITB", "XLU", "QQQ", "BTC-USD"]
KEY = ["VNQ-SPY", "XLRE-SPY", "GDX-SPY", "EFA-SPY", "XHB-SPY", "ITB-SPY", "XLU-SPY",
       "QQQ-SPY", "SLV", "GDX", "BTC-USD"]


# ------------------------------------------------------------------ data
def load_prices():
    """All assets on ONE US equity trading calendar.

    BTC-USD trades 7 days a week; leaving its weekend rows in the union index would make
    shift(-h) count calendar rows instead of trading days for every equity. Everything is
    therefore sampled on SPY's calendar, so a horizon of h means h TRADING days for all
    assets. BTC weekend moves are embedded in the following session's observation.
    """
    px = pd.read_csv(RAW / "yahoo_assets.csv", index_col=0, parse_dates=True).sort_index()
    px = px[px.index <= CUTOFF]
    return px.reindex(px["SPY"].dropna().index)


def forward_returns(px, h):
    """Enter at the close AFTER the signal day, exit h trading days later."""
    return px.shift(-(1 + h)) / px.shift(-1) - 1


def build_forwards(px, signal_dates):
    """{h: DataFrame[abs assets + 'X-SPY' relatives] indexed by signal dates}."""
    out = {}
    for h in HORIZONS:
        f = forward_returns(px, h)
        rel = pd.DataFrame({f"{a}-SPY": f[a] - f["SPY"] for a in RELS})
        out[h] = pd.concat([f, rel], axis=1).reindex(signal_dates)
    return out


# ------------------------------------------------------------------ statistics
def hac_se(x, lag):
    """Newey-West standard error of the mean; lag = forward-window overlap."""
    x = np.asarray(x, float)
    n = len(x)
    e = x - x.mean()
    v = e @ e / n
    for j in range(1, min(lag, n - 1) + 1):
        v += 2 * (1 - j / (lag + 1)) * (e[j:] @ e[:-j]) / n
    return np.sqrt(max(v, 1e-24) / n)


def boot_ci(x, block=1, B=BOOT):
    """Circular block bootstrap of the mean (block=1 => ordinary iid bootstrap)."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 3:
        return np.nan, np.nan
    block = max(1, min(block, n))
    nb = int(np.ceil(n / block))
    starts = RNG.integers(0, n, size=(B, nb))
    idx = (starts[:, :, None] + np.arange(block)) % n
    means = x[idx.reshape(B, -1)[:, :n]].mean(axis=1)
    return tuple(np.percentile(means, [2.5, 97.5]))


def perm_p(pool, n, obs, block=1, B=BOOT):
    """Two-sided p-value of the event mean against random draws of n dates from the SAME
    forward-return series. This tests excess over the UNCONDITIONAL drift, which matters
    because several relative series (VNQ-SPY especially) drift negative on their own."""
    pool = np.asarray(pool, float)
    N = len(pool)
    if N < 10 or n < 3:
        return np.nan
    block = max(1, min(block, N))
    nb = int(np.ceil(n / block))
    idx = (RNG.integers(0, N, size=(B, nb))[:, :, None] + np.arange(block)) % N
    means = pool[idx.reshape(B, -1)[:, :n]].mean(axis=1)
    return 2 * min((means <= obs).mean(), (means >= obs).mean())


def summarise(x, uncond, h, independent):
    """One row of event-study statistics.

    independent=True  -> events are spaced, so an ordinary t-test and iid bootstrap apply.
    independent=False -> overlapping windows, so the naive t is reported but flagged and
                         the HAC t / block bootstrap are the ones to read.
    """
    x = np.asarray(x.dropna(), float)
    n = len(x)
    if n < 3:
        return None
    m, sd = x.mean(), x.std(ddof=1)
    se = sd / np.sqrt(n) if independent else hac_se(x, h)
    lo, hi = boot_ci(x, block=1 if independent else max(h, 5))
    u = np.asarray(uncond.dropna(), float)
    um = float(u.mean())
    blk = 1 if independent else max(h, 5)
    return {
        "n": n, "mean_%": m * 100, "median_%": np.median(x) * 100, "sd_%": sd * 100,
        "win_%": (x > 0).mean() * 100, "t": m / se if se > 0 else np.nan,
        "ci_lo_%": lo * 100, "ci_hi_%": hi * 100,
        "uncond_%": um * 100, "diff_%": (m - um) * 100,
        "p_vs_uncond": perm_p(u, n, m, block=blk),
    }


# ------------------------------------------------------------------ event sampling
def space(dates, min_gap, index):
    """Greedily keep dates at least min_gap trading days apart."""
    pos = pd.Series(np.arange(len(index)), index=index)
    keep, last = [], -10**9
    for d in dates:
        p = pos[d]
        if p - last >= min_gap:
            keep.append(d)
            last = p
    return pd.DatetimeIndex(keep)


def event_study(F, dates, uncond_dates, cols, horizons=HORIZONS, independent=False,
                strict_nonoverlap=False, index=None):
    rows = []
    for h in horizons:
        d = dates
        if strict_nonoverlap:
            d = space(dates, max(20, h + 1), index)
        for c in cols:
            r = summarise(F[h][c].reindex(d), F[h][c].reindex(uncond_dates), h, independent)
            if r:
                rows.append({"asset": c, "h": h, **r})
    return pd.DataFrame(rows)


def show(tbl, horizons=(5, 20, 60), cols=None, title=""):
    if title:
        print(f"\n{title}")
    for h in horizons:
        t = tbl[tbl.h == h].set_index("asset")
        if cols:
            t = t.reindex([c for c in cols if c in t.index])
        if t.empty:
            continue
        print(f"\n  --- {h}D forward ---")
        print(t.drop(columns="h").round(2).to_string())


# ------------------------------------------------------------------ analyses
def current_episode(px, gold, start=EPISODE_START, end=CUTOFF):
    p = px.loc[start:end].copy()
    p["GOLD_LBMA"] = gold.reindex(p.index).ffill(limit=3)   # metal itself, for miners-vs-metal
    r = (p.iloc[-1] / p.iloc[0] - 1) * 100
    out = pd.DataFrame({"abs_return_%": r.round(2)})
    out["vs_SPY_pp"] = (r - r["SPY"]).round(2)
    out["n_days"] = p.notna().sum()
    order = [a for a in ABS if a in out.index] + ["GOLD_LBMA"]
    return out.loc[order], p


def episode_percentile(px, col, length, events, sig):
    """Where does the current episode's move sit in history? Compares against (a) ALL
    overlapping windows of the same length and (b) windows starting at independent events."""
    a = col[:-4] if col.endswith("-SPY") else col
    f = px[a] / px[a].shift(length) - 1
    if col.endswith("-SPY"):
        f = f - (px["SPY"] / px["SPY"].shift(length) - 1)
    hist = (f.shift(-length) * 100).dropna()          # window STARTING at each date
    cur = hist.reindex([EPISODE_START]).iloc[0]
    ev = hist.reindex(events).dropna()
    return {"current_%": round(cur, 2),
            "pctile_vs_all_windows": round((hist.loc[:EPISODE_START] < cur).mean() * 100, 1),
            "pctile_vs_regime_events": round((ev < cur).mean() * 100, 1),
            "n_regime_events": len(ev), "regime_event_mean_%": round(ev.mean(), 2)}


def analogue_study(px, dates, index, assets, horizons=(5, 20, 60)):
    """Forward returns after each INDEPENDENT analogue episode. All shown, none dropped."""
    ev = space(pd.DatetimeIndex(sorted(dates)), 20, index)
    rows = []
    for d in ev:
        row = {"analogue": d.date()}
        for h in horizons:
            f = forward_returns(px, h)
            rel = {f"{a}-SPY": f[a] - f["SPY"] for a in RELS}
            for a in assets:
                v = (rel[a] if a.endswith("-SPY") else f[a])
                row[f"{a}_{h}D"] = v.reindex([d]).iloc[0] * 100
        rows.append(row)
    return pd.DataFrame(rows).set_index("analogue"), ev


def buckets(F, pct, cols, horizons=(20, 60)):
    edges = [0, 20, 40, 60, 80, 90, 100]
    lab = pd.cut(pct, edges, labels=[f"{a}-{b}" for a, b in zip(edges, edges[1:])],
                 include_lowest=True)
    out = {}
    for h in horizons:
        g = F[h][cols].groupby(lab, observed=False)
        out[h] = pd.concat([g.mean().mul(100).round(2).add_suffix("_mean%"),
                            g.count().iloc[:, [0]].rename(columns=lambda c: "n")], axis=1)
    return out, lab


def monotonicity(F, pct, cols, h):
    """Spearman rank correlation between score percentile and the forward return."""
    return pd.Series({c: F[h][c].corr(pct, method="spearman") for c in cols}).round(3)


# ------------------------------------------------------------------ plots
def make_plots(F, pct, px, ep_px, bk):
    PLOTS.mkdir(parents=True, exist_ok=True)
    for c in ["VNQ-SPY", "GDX-SPY", "EFA-SPY"]:
        fig, ax = plt.subplots(figsize=(9, 4))
        w = 0.38
        x = np.arange(len(bk[20]))
        ax.bar(x - w / 2, bk[20][f"{c}_mean%"], w, label="20D fwd")
        ax.bar(x + w / 2, bk[60][f"{c}_mean%"], w, label="60D fwd")
        ax.set_xticks(x, bk[20].index.astype(str))
        ax.axhline(0, color="k", lw=0.8)
        ax.set_title(f"{c}: mean forward return by Fiscal Risk Score percentile bucket")
        ax.set_xlabel("score percentile bucket")
        ax.set_ylabel("mean forward return (%)")
        ax.legend()
        ax.grid(alpha=0.3, axis="y")
        fig.tight_layout()
        fig.savefig(PLOTS / f"stage3_buckets_{c.replace('-', '_')}.png", dpi=110)
        plt.close(fig)

    norm = ep_px[[a for a in ABS if a != "BTC-USD"]].dropna(axis=1, how="all")
    norm = norm / norm.iloc[0] * 100
    ax = norm.plot(figsize=(11, 5.5), lw=1.3,
                   title=f"Current episode {EPISODE_START.date()} -> {CUTOFF.date()} (normalised to 100)")
    ax.axhline(100, color="k", lw=0.8)
    ax.grid(alpha=0.3)
    ax.legend(ncol=5, fontsize=8)
    ax.figure.tight_layout()
    ax.figure.savefig(PLOTS / "stage3_current_episode.png", dpi=110)
    plt.close(ax.figure)


def forward_paths(px, events, assets, maxh=60):
    """Mean cumulative forward path after independent events, day 1..maxh."""
    out = {}
    for a in assets:
        f = (px[a.split("-")[0]] if not a.endswith("-SPY") else None)
        paths = []
        for h in range(1, maxh + 1):
            fr = forward_returns(px, h)
            v = (fr[a[:-4]] - fr["SPY"]) if a.endswith("-SPY") else fr[a]
            paths.append(v.reindex(events).mean() * 100)
        out[a] = paths
    return pd.DataFrame(out, index=range(1, maxh + 1))


def plot_paths(paths, name):
    ax = paths.plot(figsize=(10, 5), lw=1.4,
                    title="Mean cumulative forward return after independent >=90th-pctile events")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xlabel("trading days after entry (entry = signal day + 1)")
    ax.set_ylabel("mean cumulative return (%)")
    ax.grid(alpha=0.3)
    ax.figure.tight_layout()
    ax.figure.savefig(PLOTS / name, dpi=110)
    plt.close(ax.figure)


# ------------------------------------------------------------------ verification
def verify(px, F, sig):
    a, h = "SPY", 5
    t = sig[len(sig) // 2]
    ix = px.index
    i = ix.get_loc(t)
    manual = px[a].iloc[i + 1 + h] / px[a].iloc[i + 1] - 1
    assert abs(manual - F[h][a].loc[t]) < 1e-12, "forward return does not start at t+1"
    # a same-day return must NOT reproduce the forward return
    same = px[a].iloc[i + h] / px[a].iloc[i] - 1
    assert abs(same - F[h][a].loc[t]) > 1e-12, "forward return looks same-day"
    assert px.index.max() <= CUTOFF, "data past the 2026-08-18 cutoff leaked in"
    assert px["SPY"].notna().all(), "non-trading rows left in the equity calendar"
    assert (px.index.dayofweek < 5).all(), "weekend rows left in the equity calendar"
    assert F[5]["VNQ-SPY"].sub(F[5]["VNQ"] - F[5]["SPY"]).abs().max() < 1e-12, "relative return mismatch"
    for h_ in HORIZONS:
        assert F[h_].index.equals(pd.DatetimeIndex(sig)), "forward frame misaligned to signal dates"
    print("verify: OK  (returns start at t+1, relatives consistent, no post-cutoff data)")


def main():
    pd.set_option("display.width", 250, "display.max_columns", 60, "display.max_rows", 200)

    # ---- frozen Stage 2 signal, rebuilt by importing stage2 unchanged
    df = s2.load()
    df = df[df.index <= CUTOFF]
    f2 = s2.features(df)
    z2 = s2.zscores(f2)
    comp, sc = s2.score(z2, s2.SPECS["primary"])
    pct = s2.trailing_pct(sc)
    reg, sgn, ranks = s2.rule_regimes(f2, s2.SPECS["primary"])

    px = load_prices()
    sig = sc.dropna().index.intersection(px.index)
    dropped = len(sc.dropna()) - len(sig)
    F = build_forwards(px, sig)
    pct_s, sc_s, reg_s = pct.reindex(sig), sc.reindex(sig), reg.reindex(sig)
    verify(px, F, sig)

    print(f"\n{'='*118}\nSTAGE 3 - downstream event study on the FROZEN Stage 2 regime")
    print(f"in-sample through {CUTOFF.date()}; 2026-08-19 Treasury buyback announcement and after "
          f"= live OOS, EXCLUDED\n{'='*118}")
    print(f"\nSignal days usable: {len(sig)} ({sig[0].date()} -> {sig[-1].date()}); "
          f"{dropped} score days dropped (bond market open, equity market closed).")
    cov = pd.DataFrame({"first": [px[a].dropna().index[0].date() for a in ABS],
                        "obs_in_signal_sample": [F[20][a].notna().sum() for a in ABS]}, index=ABS)
    print("\n[COVERAGE] adjusted daily closes, Yahoo Finance, auto-adjusted for splits/dividends")
    print(cov.to_string())

    # ---------------------------------------------------------- 1. current episode
    ep, ep_px = current_episode(px, df.gold_usd)
    print(f"\n{'='*118}\n[TABLE 1] CURRENT EPISODE {EPISODE_START.date()} -> {CUTOFF.date()} "
          f"(realised, descriptive - not a tradable claim)\n{'='*118}")
    print(ep.to_string())
    print(f"  GDX vs the metal itself: {ep.loc['GDX','abs_return_%'] - ep.loc['GOLD_LBMA','abs_return_%']:+.2f}pp")

    # ---------------------------------------------------------- 2/3. threshold studies
    d80, d90 = sig[(pct_s >= 80).fillna(False)], sig[(pct_s >= 90).fillna(False)]
    cols = ABS + [f"{a}-SPY" for a in RELS]
    t80 = event_study(F, d80, sig, cols)
    t90 = event_study(F, d90, sig, cols)
    print(f"\n{'='*118}\n[TABLE 2] SCORE >= 80th PERCENTILE - ALL regime days (OVERLAPPING: "
          f"t is Newey-West, CI is block bootstrap)\n{'='*118}")
    show(t80, cols=KEY)
    print(f"\n{'='*118}\n[TABLE 3] SCORE >= 90th PERCENTILE - ALL regime days (OVERLAPPING: "
          f"t is Newey-West, CI is block bootstrap)\n{'='*118}")
    show(t90, cols=KEY)

    # ---------------------------------------------------------- 4. independent events
    ep90 = pd.DatetimeIndex([g[0] for g in s2.episodes((pct >= 90).fillna(False))]).intersection(sig)
    ep80 = pd.DatetimeIndex([g[0] for g in s2.episodes((pct >= 80).fillna(False))]).intersection(sig)
    epdir = pd.DatetimeIndex([g[0] for g in s2.episodes(reg.directional.fillna(False))]).intersection(sig)
    i90 = event_study(F, ep90, sig, cols, independent=True)
    i80 = event_study(F, ep80, sig, cols, independent=True)
    idir = event_study(F, epdir, sig, cols, independent=True)
    strict = event_study(F, ep90, sig, cols, independent=True, strict_nonoverlap=True, index=sig)
    print(f"\n{'='*118}\n[TABLE 4] INDEPENDENT EVENTS - PRIMARY INFERENCE SAMPLE\n"
          f"one event per episode (first day), episodes >=20 trading days apart; "
          f"iid bootstrap CI, ordinary t\n{'='*118}")
    print(f"\n  >=90th pctile: {len(ep90)} independent events | >=80th: {len(ep80)} | "
          f"directional: {len(epdir)}")
    show(i90, cols=KEY, title=">> >=90th percentile, independent events")
    show(i80, cols=KEY, title=">> >=80th percentile, independent events")
    show(idir, cols=KEY, title=">> Stage 2 directional regime, independent events")
    show(strict, cols=KEY, title=">> >=90th, STRICTLY non-overlapping (spacing >= h+1 days)")

    L = len(px.loc[EPISODE_START:CUTOFF]) - 1
    print(f"\n  [IS THE CURRENT REIT UNDERPERFORMANCE UNUSUAL?] {L}-trading-day windows")
    print(pd.DataFrame({c: episode_percentile(px, c, L, ep90, sig)
                        for c in ["VNQ-SPY", "XLRE-SPY", "GDX-SPY", "EFA-SPY", "XLU-SPY"]}).T.to_string())

    # ---------------------------------------------------------- 5. pre/post 2022
    print(f"\n{'='*118}\n[TABLE 5] PRE-2022 vs POST-2022 (independent >=80th-pctile events; "
          f"counts are small - read the n column)\n{'='*118}")
    for tag, sel in [("2010-2021", ep80[ep80 < pd.Timestamp("2022-01-01")]),
                     ("2022-latest", ep80[ep80 >= pd.Timestamp("2022-01-01")])]:
        u = sig[sig < pd.Timestamp("2022-01-01")] if tag == "2010-2021" else sig[sig >= pd.Timestamp("2022-01-01")]
        t = event_study(F, sel, u, ["VNQ-SPY", "GDX-SPY", "EFA-SPY", "XLRE-SPY", "XHB-SPY", "SPY"],
                        horizons=(20, 60), independent=True)
        print(f"\n  ### {tag}  ({len(sel)} independent events)")
        show(t, horizons=(20, 60))

    # ---------------------------------------------------------- 6. analogues
    an_dates = s2.analogues(comp.dropna(), sc.dropna().index[-1]).index
    print(f"\n{'='*118}\n[TABLE 6] HISTORICAL ANALOGUES - every independent analogue episode, "
          f"none dropped\n{'='*118}")
    print(f"  Stage 2 analogue dates: {[str(d.date()) for d in sorted(an_dates)]}")
    an, anev = analogue_study(px, an_dates, sig, ["GDX", "SLV", "VNQ", "XHB", "XLU", "QQQ", "EFA-SPY"])
    print(f"  -> {len(anev)} independent analogue episodes after 20-day spacing\n")
    for h in (5, 20, 60):
        c = [x for x in an.columns if x.endswith(f"_{h}D")]
        t = an[c].rename(columns=lambda s: s.replace(f"_{h}D", ""))
        t.loc["MEAN"] = t.mean()
        t.loc["HIT_%"] = (an[c] > 0).mean().values * 100
        print(f"  --- {h}D after analogue (%)"); print(t.round(2).to_string()); print()

    # ---------------------------------------------------------- 7. score buckets
    bcols = ["GDX", "GDX-SPY", "VNQ-SPY", "XLRE-SPY", "XHB-SPY", "XLU-SPY", "EFA-SPY",
             "QQQ-SPY", "SLV", "SPY"]
    bk, lab = buckets(F, pct_s, bcols)
    print(f"\n{'='*118}\n[TABLE 7] SCORE-PERCENTILE BUCKETS (fixed 0/20/40/60/80/90/100 edges, "
          f"NOT optimised)\n{'='*118}")
    for h in (20, 60):
        print(f"\n  --- mean {h}D forward return by bucket (%) ---")
        print(bk[h].to_string())
    print("\n  Spearman rank corr(score percentile, forward return) - monotonicity check:")
    print(pd.DataFrame({f"{h}D": monotonicity(F, pct_s, bcols, h) for h in (20, 60)}).to_string())

    # ---------------------------------------------------------- controls
    spy20 = px.SPY.pct_change(20).reindex(sig)
    riskoff = (spy20 <= spy20.expanding(252).quantile(0.20)) & (pct_s < 80)
    print(f"\n{'='*118}\n[CONTROL] high fiscal-risk regime vs ordinary risk-off\n"
          f"EXPLORATORY definition (pre-specified here, not tuned): trailing 20D SPY return in the "
          f"bottom 20% of\nits own expanding distribution AND score < 80th pctile. "
          f"n(risk-off)={int(riskoff.sum())}\n{'='*118}")
    ro = event_study(F, sig[riskoff.fillna(False)], sig, ["SPY", "VNQ-SPY", "GDX-SPY", "EFA-SPY", "XLU-SPY"],
                     horizons=(20, 60))
    show(ro, horizons=(20, 60), title=">> ordinary risk-off (overlapping; NW t, block-bootstrap CI)")

    make_plots(F, pct_s, px, ep_px, bk)
    paths = forward_paths(px, ep90, ["GDX-SPY", "VNQ-SPY", "EFA-SPY", "XLU-SPY", "SPY"])
    plot_paths(paths, "stage3_event_paths.png")
    PROC.mkdir(parents=True, exist_ok=True)
    for nm, t in [("es_80", t80), ("es_90", t90), ("es_indep90", i90), ("es_indep80", i80),
                  ("es_strict90", strict)]:
        t.round(4).to_csv(PROC / f"stage3_{nm}.csv", index=False)
    ep.to_csv(PROC / "stage3_current_episode.csv")
    an.round(4).to_csv(PROC / "stage3_analogues.csv")
    print(f"\nWrote stage3_*.csv to {PROC} and stage3_*.png to {PLOTS}")


if __name__ == "__main__":
    main()
