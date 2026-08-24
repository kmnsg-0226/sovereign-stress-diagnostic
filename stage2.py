"""Stage 2: feature engineering, transparent regime identification, historical diagnostics.

Diagnostics only - no ML, no forward returns, no event study, no backtest, no optimisation.

TIMING CONVENTION (anti-leakage, enforced throughout)
-----------------------------------------------------
Every feature, z-score, score and regime flag dated t is built from information up to
and including the close of day t, and is treated as KNOWN ONLY AFTER day t is complete.
Therefore the earliest usable forward return for a signal at t starts at t+1.
Any later stage must use returns beginning at the next trading day - never same-day
close-to-close. Nothing here reads future data: trailing diffs, rolling(252) moments and
expanding percentile ranks are all backward-looking, and verify() proves it by
recomputing on truncated history.

Run: python3 stage2.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
PROC, PLOTS = ROOT / "data/processed", ROOT / "plots"

PRIMARY_START = "2010-02-22"     # first date with both 30Y nominal and 30Y real
LONG_START = "2003-01-02"        # robustness sample, 10Y real / 10Y breakeven
Z_WIN, Z_MIN = 252, 126          # trailing z-score window / minimum history
PCT_MIN = 252                    # minimum history before a percentile is reported
HORIZONS = (5, 20, 60)
SPLIT = "2022-01-01"             # 2010-2021 vs 2022-latest comparison

YIELDS = ["ust30y_nominal", "ust30y_real", "be30y", "ust10y_real", "be10y", "s2s30", "s5s30", "s2s10"]
PRICES = ["gold_usd", "dxy", "usd_broad"]

# score name -> (real yield feature, gold, USD, curve slope); USD enters with a minus sign
SPECS = {
    "primary":    ("ust30y_real_chg20", "gold_usd_ret20", "dxy_ret20", "s2s30_chg20"),
    "v_5s30s":    ("ust30y_real_chg20", "gold_usd_ret20", "dxy_ret20", "s5s30_chg20"),
    "v_broadusd": ("ust30y_real_chg20", "gold_usd_ret20", "usd_broad_ret20", "s2s30_chg20"),
    "v_10yreal":  ("ust10y_real_chg20", "gold_usd_ret20", "dxy_ret20", "s2s30_chg20"),
    # long-history robustness: 2s30s needs 30Y nominal, absent 2002-02..2006-02, so the
    # 2003-start sample substitutes 2s10s for the slope leg as well as 10Y for 30Y real
    "v_longhist": ("ust10y_real_chg20", "gold_usd_ret20", "dxy_ret20", "s2s10_chg20"),
}


def load():
    df = pd.read_csv(PROC / "daily.csv", index_col=0, parse_dates=True)
    for c in ["gold_stale", "dxy_stale", "usd_broad_stale"]:
        df[c] = df[c].astype(bool)
    df["s2s10"] = df.ust10y_nominal - df.ust2y_nominal   # slope leg for the 2003-start sample
    return df


def features(df):
    """Trailing changes. Yields/spreads in basis points, prices in log-return percent."""
    f = pd.DataFrame(index=df.index)
    for h in HORIZONS:
        for c in YIELDS:
            f[f"{c}_chg{h}"] = df[c].diff(h) * 100
        for c in PRICES:
            f[f"{c}_ret{h}"] = np.log(df[c]).diff(h) * 100
    return f


def zscores(f):
    """Trailing z-scores. rolling(252) uses data up to and including t only."""
    m = f.rolling(Z_WIN, min_periods=Z_MIN).mean()
    s = f.rolling(Z_WIN, min_periods=Z_MIN).std()
    return ((f - m) / s.where(s > 0)).add_prefix("z_")


def signed_components(src, spec, prefix=""):
    """Orient all four so that HIGHER = more fiscal/duration risk."""
    real, gold, usd, slope = spec
    return pd.DataFrame({
        "real_yield": src[prefix + real],
        "gold": src[prefix + gold],
        "usd": -src[prefix + usd],
        "slope": src[prefix + slope],
    })


def score(z, spec):
    """Equal-weight sum of four z-scores. NaN unless all four are present - no partial sums."""
    comp = signed_components(z, spec, prefix="z_")
    return comp, comp.sum(axis=1, min_count=4)


def trailing_pct(s, min_periods=PCT_MIN):
    """Percentile of s[t] within its own history up to t. Expanding => never full-sample."""
    return s.expanding(min_periods=min_periods).rank(pct=True) * 100


# ---------------------------------------------------------------- rule-based regimes
def rule_regimes(f, spec, pcts=(60, 70, 80, 90)):
    """Directional regime (all four signed components > 0) plus stricter percentile gates.

    Thresholds are each component's own EXPANDING percentile, so a day is judged only
    against history available at that date - no full-sample threshold.
    """
    sc = signed_components(f, spec)
    out = pd.DataFrame(index=f.index)
    out["directional"] = (sc > 0).all(axis=1) & sc.notna().all(axis=1)
    ranks = sc.apply(trailing_pct)
    for p in pcts:
        out[f"p{p}"] = (ranks >= p).all(axis=1) & ranks.notna().all(axis=1)
    return out, sc, ranks


def episodes(mask, min_gap=20):
    """Group flagged days into independent episodes separated by >= min_gap trading days."""
    pos = pd.Series(np.arange(len(mask)), index=mask.index)
    d = mask[mask.fillna(False)].index
    if len(d) == 0:
        return []
    groups, cur = [], [d[0]]
    for a, b in zip(d, d[1:]):
        if pos[b] - pos[a] > min_gap:
            groups.append(cur)
            cur = [b]
        else:
            cur.append(b)
    groups.append(cur)
    return groups


# ------------------------------------------------- inflation vs real-risk decomposition
def decompose(df, h=20, theta=0.65, min_bp=10.0):
    """Split 30Y nominal yield RISES into inflation- vs real-driven.

    Exact identity: be30y == ust30y_nominal - ust30y_real, so over any horizon
        d_nominal == d_real + d_breakeven
    with no residual. Shares are therefore d_real/d_nominal and d_be/d_nominal, summing
    to 1. Rule: classify by whichever share reaches theta. min_bp screens out episodes
    where d_nominal is too small for the ratio to be meaningful.
    """
    dn = df.ust30y_nominal.diff(h) * 100
    dr = df.ust30y_real.diff(h) * 100
    db = df.be30y.diff(h) * 100
    up = dn >= min_bp
    sr, sb = dr / dn, db / dn
    lab = pd.Series(pd.NA, index=df.index, dtype="object")
    lab[dn.notna() & dr.notna() & ~up] = "no_material_rise"
    lab[up & (sr >= theta)] = "real_driven"
    lab[up & (sb >= theta)] = "inflation_driven"
    lab[up & (sr < theta) & (sb < theta)] = "mixed"
    return lab, pd.DataFrame({"d_nominal_bp": dn, "d_real_bp": dr, "d_be_bp": db,
                              "share_real": sr, "share_be": sb})


def decomposition_sensitivity(df, thetas=(0.55, 0.60, 0.65, 0.70, 0.75, 0.80),
                              min_bps=(5.0, 10.0, 20.0)):
    rows = []
    for mb in min_bps:
        for th in thetas:
            lab, _ = decompose(df, theta=th, min_bp=mb)
            v = lab[lab != "no_material_rise"].dropna()
            n = len(v)
            rows.append({
                "min_rise_bp": mb, "theta": th, "n_rise_days": n,
                "real_driven": int((v == "real_driven").sum()),
                "inflation_driven": int((v == "inflation_driven").sum()),
                "mixed": int((v == "mixed").sum()),
                "pct_real": round((v == "real_driven").mean() * 100, 1) if n else np.nan,
                "pct_infl": round((v == "inflation_driven").mean() * 100, 1) if n else np.nan,
            })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------- diagnostics
def analogues(zc, asof, k=10, exclude_days=60):
    """Closest historical states by Euclidean distance in standardized component space."""
    v = zc.dropna()
    cur = v.loc[asof]
    hist = v.loc[: v.index[v.index.get_loc(asof) - exclude_days]]
    d = np.sqrt(((hist - cur) ** 2).sum(axis=1))
    return d.nsmallest(k).rename("distance").to_frame().join(hist)


def stale_dependence(df, sc, pct, h=20):
    """Do high-score days lean on carried-forward gold/DXY prices?

    A 20D change is a function of exactly two observations, t and t-h, so a carried-forward
    value in the MIDDLE of the window cannot affect the feature at all. The meaningful test
    is therefore endpoint staleness; the window measure is reported only to show the gap.
    """
    st = df[["gold_stale", "dxy_stale"]].any(axis=1)
    endpoint = st | st.shift(h).fillna(False)
    window = df[["gold_stale", "dxy_stale"]].rolling(h).max().astype(bool).any(axis=1)
    hi = (pct >= 90).reindex(sc.index)
    t = pd.concat([endpoint.rename("ep"), window.rename("win"), hi.rename("hi"),
                   sc.rename("score")], axis=1).dropna()
    t["hi"] = t.hi.astype(bool)
    return {
        "n_top_decile_days": int(t.hi.sum()),
        "endpoint_stale base rate (all days)": f"{t.ep.mean():.1%}",
        "endpoint_stale rate on top-decile days": f"{t[t.hi].ep.mean():.1%}",
        "mean score | endpoint stale": round(t[t.ep].score.mean(), 3),
        "mean score | endpoint clean": round(t[~t.ep].score.mean(), 3),
        "top-20 dates with a stale endpoint": int(endpoint.reindex(sc.nlargest(20).index).sum()),
        "(context) any-stale-in-window base rate": f"{t.win.mean():.1%}",
        "(context) any-stale-in-window on top decile": f"{t[t.hi].win.mean():.1%}",
    }


def gold_real_corr(df, wins=(60, 120, 252)):
    """Gold RETURNS vs CHANGES in real yields - never levels against levels."""
    g = np.log(df.gold_usd).diff() * 100
    out = {}
    for tag, col in [("30Yreal", "ust30y_real"), ("10Yreal", "ust10y_real")]:
        r = df[col].diff() * 100
        for w in wins:
            out[f"corr{w}_{tag}"] = g.rolling(w).corr(r)
    return pd.DataFrame(out)


def plots(df, sc, pct, allsc, corr):
    PLOTS.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
    ax[0].plot(sc.index, sc, lw=0.8, color="#1f77b4")
    ax[0].axhline(0, color="k", lw=0.8)
    ax[0].set_title("Fiscal Risk Score (equal-weight z: +30Y real, +gold, -DXY, +2s30s)")
    ax[1].plot(pct.index, pct, lw=0.8, color="#333")
    for p, c in [(80, "orange"), (90, "red")]:
        ax[1].axhline(p, color=c, lw=0.9, ls="--")
        ax[1].fill_between(pct.index, 0, 100, where=(pct >= p).fillna(False), color=c, alpha=0.25)
    ax[1].set_ylim(0, 100)
    ax[1].set_title("Trailing historical percentile (shaded: >=80th orange, >=90th red)")
    for a in ax:
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS / "stage2_score.png", dpi=110)
    plt.close(fig)

    ax = allsc.plot(figsize=(12, 4.5), lw=0.7, title="Fiscal Risk Score - primary vs variants")
    ax.axhline(0, color="k", lw=0.8)
    ax.grid(alpha=0.3)
    ax.figure.tight_layout()
    ax.figure.savefig(PLOTS / "stage2_variants.png", dpi=110)
    plt.close(ax.figure)

    ax = corr[[c for c in corr if c.endswith("30Yreal")]].plot(
        figsize=(12, 4.5), lw=0.8, title="Rolling corr: gold daily log return vs daily change in 30Y real yield")
    ax.axhline(0, color="k", lw=0.8)
    ax.grid(alpha=0.3)
    ax.figure.tight_layout()
    ax.figure.savefig(PLOTS / "stage2_gold_real_corr.png", dpi=110)
    plt.close(ax.figure)


def verify(df, f, z, sc):
    """Prove the pipeline is causal by rebuilding it on truncated history."""
    assert (df.index == f.index).all()
    dn = df.ust30y_nominal.diff(20) * 100
    ident = (dn - (df.ust30y_real.diff(20) * 100 + df.be30y.diff(20) * 100)).abs()
    assert ident.max() < 1e-6, "decomposition identity broken"
    assert f["ust30y_real_chg20"].first_valid_index() > pd.Timestamp(PRIMARY_START), "30Y real feature predates data"

    for asof in ["2015-06-30", "2020-03-31", "2024-09-30"]:
        t = pd.Timestamp(asof)
        cut = df.loc[:t]
        s_cut = score(zscores(features(cut)), SPECS["primary"])[1].loc[t]
        assert abs(s_cut - sc.loc[t]) < 1e-9, f"LEAKAGE: score at {asof} changes with future data"
        p_cut = trailing_pct(score(zscores(features(cut)), SPECS["primary"])[1]).loc[t]
        assert abs(p_cut - trailing_pct(sc).loc[t]) < 1e-9, f"LEAKAGE: percentile at {asof}"

    assert trailing_pct(sc).dropna().between(0, 100).all(), "percentile out of range"
    print("verify: OK  (features, z-scores, score and percentile are all causal)")


def main():
    pd.set_option("display.width", 200, "display.max_columns", 40)
    df = load()
    f = features(df)
    z = zscores(f)

    comp, sc = score(z, SPECS["primary"])
    pct = trailing_pct(sc)
    allsc = pd.DataFrame({k: score(z, s)[1] for k, s in SPECS.items()})
    allpct = allsc.apply(trailing_pct)
    reg, sgn, ranks = rule_regimes(f, SPECS["primary"])
    corr = gold_real_corr(df)

    out = pd.concat([f, z, comp.add_prefix("c_"), sc.rename("fiscal_risk_score"),
                     pct.rename("frs_pct"), allsc.add_prefix("score_"), reg.add_prefix("reg_")], axis=1)
    PROC.mkdir(parents=True, exist_ok=True)
    out.round(6).to_csv(PROC / "features.csv")
    reg.join(allpct.add_prefix("pct_")).round(3).to_csv(PROC / "regimes.csv")
    plots(df, sc, pct, allsc, corr)
    verify(df, f, z, sc)

    live = sc.dropna()
    asof = live.index[-1]
    print(f"\n{'='*100}\nSTAGE 2 - as of {asof.date()}   (signal known after close of {asof.date()}; "
          f"earliest usable return starts the next trading day)\n{'='*100}")

    print(f"\n[SAMPLES] primary score {live.index[0].date()} -> {asof.date()} ({len(live)} obs). "
          f"Score starts later than {PRIMARY_START} because the 20D change needs 20 days and "
          f"the trailing z needs {Z_MIN}+ observations of it.")
    for k in ["v_10yreal", "v_longhist"]:
        lh = allsc[k].dropna()
        print(f"          {k:11s} {lh.index[0].date()} -> {lh.index[-1].date()} ({len(lh)} obs)")
    print("          NOTE: v_10yreal still needs 2s30s, which requires 30Y nominal (absent 2002-02..2006-02).")
    print("          v_longhist substitutes 2s10s for the slope leg and is the true 2003-start sample.")
    print(f"          CAVEAT: the trailing z uses {Z_WIN} overlapping {20}D changes, i.e. ~{252 // 20} "
          f"independent observations per window - z-scores are noisier than the window length suggests.")

    print("\n[1/3] CURRENT SCORE")
    print(f"  Fiscal Risk Score : {sc.loc[asof]:+.3f}")
    print(f"  Trailing pctile   : {pct.loc[asof]:.1f}")
    print("\n[4] CURRENT COMPONENT CONTRIBUTIONS (z units, equal weight, sum = score)")
    raw = signed_components(f, SPECS["primary"]).loc[asof]
    cc = pd.DataFrame({"z_contribution": comp.loc[asof].round(3),
                       "raw_20d_move": raw.round(2),
                       "units": ["bp", "log-ret %", "log-ret % (sign-flipped)", "bp"],
                       "own_trailing_pctile": ranks.loc[asof].round(1)})
    print(cc.to_string())

    print("\n[5] TOP 20 HISTORICAL SCORE OBSERVATIONS")
    top = sc.nlargest(20)
    print(pd.DataFrame({"score": top.round(3), "pctile": pct.reindex(top.index).round(1),
                        "d30y_real_bp": f.ust30y_real_chg20.reindex(top.index).round(1),
                        "gold_20d_%": f.gold_usd_ret20.reindex(top.index).round(2),
                        "dxy_20d_%": f.dxy_ret20.reindex(top.index).round(2),
                        "d2s30_bp": f.s2s30_chg20.reindex(top.index).round(1)}).to_string())

    print("\n[6] INDEPENDENT EPISODES (score >= 90th trailing pctile, >=20 trading-day spacing)")
    for tag, thr in [("90th", 90), ("80th", 80)]:
        eps = episodes((pct >= thr).fillna(False))
        print(f"\n  -- {tag} percentile: {len(eps)} independent episodes")
        rows = [{"start": g[0].date(), "end": g[-1].date(), "days": len(g),
                 "peak_date": sc.loc[g].idxmax().date(), "peak_score": round(sc.loc[g].max(), 2)}
                for g in eps]
        print(pd.DataFrame(rows).to_string(index=False))

    print("\n[6b] RULE-BASED DIRECTIONAL REGIME (all four signed components in the risk direction)")
    r = reg.loc[live.index]
    print(pd.DataFrame({"n_days": r.sum(), "pct_of_sample": (r.mean() * 100).round(1),
                        "n_episodes": [len(episodes(r[c])) for c in r]}).to_string())

    print("\n[7] CLOSEST HISTORICAL ANALOGUES (Euclidean distance in 4-D z space, >60d before today)")
    print(analogues(comp.dropna(), asof).round(3).to_string())

    print("\n[8] 2010-2021 vs 2022-LATEST")
    per = pd.Series(np.where(sc.index < pd.Timestamp(SPLIT), "2010-2021", "2022-latest"), index=sc.index)
    tbl = pd.DataFrame({
        "n": sc.groupby(per).count(),
        "mean_score": sc.groupby(per).mean().round(3),
        "sd_score": sc.groupby(per).std().round(3),
        "pct_days_ge_80": (pct >= 80).groupby(per).mean().mul(100).round(1),
        "pct_days_ge_90": (pct >= 90).groupby(per).mean().mul(100).round(1),
        "mean_30y_real_lvl": df.ust30y_real.reindex(sc.index).groupby(per).mean().round(2),
        "mean_be30y_lvl": df.be30y.reindex(sc.index).groupby(per).mean().round(2),
        "corr_gold_vs_d30yreal": [np.log(df.gold_usd).diff().loc[m.index[m]].corr(
            df.ust30y_real.diff().loc[m.index[m]]).round(3) for _, m in
            [(k, per.eq(k)) for k in ["2010-2021", "2022-latest"]]],
        "mean_directional_regime_%": reg.directional.reindex(sc.index).groupby(per).mean().mul(100).round(1),
    })
    print(tbl.to_string())

    print("\n[9] ROLLING GOLD-RETURN vs REAL-YIELD-CHANGE CORRELATION (daily obs)")
    print(pd.DataFrame({"latest": corr.iloc[-1].round(3),
                        "mean_2010_2021": corr[corr.index < pd.Timestamp(SPLIT)].mean().round(3),
                        "mean_2022_latest": corr[corr.index >= pd.Timestamp(SPLIT)].mean().round(3),
                        "min": corr.min().round(3), "max": corr.max().round(3)}).to_string())

    print("\n[VARIANTS] sensitivity of the current reading to score definition")
    print(pd.DataFrame({"score": allsc.loc[asof].round(3), "pctile": allpct.loc[asof].round(1),
                        "corr_with_primary": allsc.corrwith(allsc.primary).round(3),
                        "first_obs": [allsc[c].first_valid_index().date() for c in allsc]}).to_string())

    print("\n[DECOMPOSITION] inflation- vs real-risk-driven 30Y nominal increases (20D)")
    print("  Rule: over 20D, d_nominal == d_real + d_breakeven exactly. Among days with")
    print("  d_nominal >= min_rise_bp, label real_driven if d_real/d_nominal >= theta,")
    print("  inflation_driven if d_be/d_nominal >= theta, else mixed. Sensitivity:")
    print(decomposition_sensitivity(df).to_string(index=False))
    lab, parts = decompose(df)
    print(f"\n  Current (theta=0.65, min_rise=10bp) as of {asof.date()}: {lab.loc[asof]}")
    print(parts.loc[asof].round(2).to_string())
    print("\n  Regime mix by period (theta=0.65, min_rise=10bp):")
    lv = lab.reindex(sc.index)
    print(pd.crosstab(pd.Series(np.where(lv.index < pd.Timestamp(SPLIT), "2010-2021", "2022-latest"),
                                index=lv.index), lv, normalize="index").mul(100).round(1).to_string())

    print("\n[STALE-DATA DEPENDENCE] does the regime lean on carried-forward prices?")
    for k, v in stale_dependence(df, sc, pct).items():
        print(f"  {k:36s} {v}")


if __name__ == "__main__":
    main()
