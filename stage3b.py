"""Stage 3B: ex-ante reconstruction, robustness, and the incremental-information test.

Central question: does fiscal stress carry information BEYOND ordinary contemporaneous
macro regimes, and are the Stage 3 precious-metal results robust enough to interpret?

A null result is a valid result here and is reported as such. Nothing in this file
optimises a threshold, weight or subtype definition against forward returns.

CUTOFF: all fitting ends 2026-08-18. The 2026-08-19 Treasury buyback announcement and the
2026-07-20 episode's own forward evolution are never used to fit or tune anything.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stage2 as s2
import stage3 as s3
import stage35 as s35

ROOT = Path(__file__).parent
PROC, PLOTS = ROOT / "data/processed", ROOT / "plots"
CUTOFF, BUYBACK = s3.CUTOFF, s35.BUYBACK
EP2026 = s3.EPISODE_START

HORIZONS = (1, 5, 10, 20, 40, 60, 90)
PM_ASSETS = ["GDX-SPY", "SLV-SPY", "VNQ-SPY", "TLT-SPY", "GLD-SPY"]
EXANTE_WIN, EXANTE_MIN = 756, 252     # 3y trailing window, 1y minimum history
RNG = np.random.default_rng(3)


# --------------------------------------------------------------- ex-ante standardisation
def exante_z(s, win=EXANTE_WIN, minp=EXANTE_MIN):
    """z-score using ONLY information up to and including t. No future episode contributes."""
    m = s.rolling(win, min_periods=minp).mean()
    sd = s.rolling(win, min_periods=minp).std()
    return (s - m) / sd.where(sd > 0)


def build_world():
    """Frozen Stage 2/3 signal + Stage 3.5 macro panel + extended asset set."""
    df = s2.load()
    df = df[df.index <= CUTOFF]
    f2 = s2.features(df)
    comp, sc = s2.score(s2.zscores(f2), s2.SPECS["primary"])
    pct = s2.trailing_pct(sc)
    px = s3.load_prices()
    sig = sc.dropna().index.intersection(px.index)

    panel = df.reindex(sig)[["ust30y_nominal", "ust30y_real", "be30y", "ust10y_real",
                             "s2s30", "s5s30", "gold_usd", "dxy"]].join(s35.macro_panel(sig))
    panel["SPY"] = px.SPY.reindex(sig)
    auc = s35.auctions_30y()
    D = s35.episode_matrix(sig, panel, auc)          # daily feature matrix, trailing only
    return df, sc, pct, px, sig, panel, auc, D


def forwards(px, sig, assets):
    """Relative forward returns starting at t+1, for the extended asset list."""
    out = {}
    for h in HORIZONS:
        f = s3.forward_returns(px, h)
        cols = {}
        for a in assets:
            cols[a] = (f[a[:-4]] - f["SPY"]) if a.endswith("-SPY") else f[a]
        out[h] = pd.DataFrame(cols).reindex(sig)
    return out


def episodes_at(pct, sig, thr=80, gap=20):
    m = (pct >= thr).fillna(False)
    return pd.DatetimeIndex([g[0] for g in s2.episodes(m, min_gap=gap)]).intersection(sig)


# --------------------------------------------------------------- 1. ex-ante episode rebuild
def exante_episode_matrix(D, dates):
    """Stage 3.5 features, but standardised on trailing history rather than across episodes."""
    Zd = D[s35.CLUST].apply(exante_z)
    return Zd.reindex(dates)


def refit_clusters(Z, k=2, seed=0):
    from sklearn.cluster import KMeans
    km = KMeans(k, n_init=50, random_state=seed).fit(Z.values)
    lab = pd.Series(km.labels_, index=Z.index)
    # orient so cluster 0 is the risk-off-looking one (higher VIX change)
    if Z.groupby(lab)["vix_chg20"].mean().idxmax() != 0:
        lab = 1 - lab
    return lab


def sequential_clusters(Z, k=2, min_train=15, seed=0):
    """Fully causal variant: episode i is assigned by a model fit ONLY on episodes < i."""
    from sklearn.cluster import KMeans
    out = pd.Series(np.nan, index=Z.index)
    for i in range(min_train, len(Z)):
        tr = Z.iloc[:i]
        km = KMeans(k, n_init=20, random_state=seed).fit(tr.values)
        lab_tr = pd.Series(km.labels_, index=tr.index)
        flip = tr.groupby(lab_tr)["vix_chg20"].mean().idxmax() != 0
        p = int(km.predict(Z.iloc[[i]].values)[0])
        out.iloc[i] = (1 - p) if flip else p
    return out


# --------------------------------------------------------------- 2. leave-one-episode-out
def loo_table(F, groups, assets, horizons=(20, 60)):
    rows = []
    for gname, dates in groups.items():
        for h in horizons:
            for a in assets:
                x = F[h][a].reindex(dates).dropna()
                if len(x) < 3:
                    continue
                full = x.mean()
                loo = np.array([x.drop(d).mean() for d in x.index])
                same = np.sign(loo) == np.sign(full)
                worst = x.index[np.argmax(np.abs(loo - full))]
                rows.append({
                    "group": gname, "asset": a, "h": h, "n": len(x),
                    "full_mean_%": full * 100, "loo_min_%": loo.min() * 100,
                    "loo_max_%": loo.max() * 100,
                    "sign_stable": bool(same.all()),
                    "frac_sign_preserved": same.mean(),
                    "max_influence_episode": str(worst.date()),
                    "influence_pp": (x.drop(worst).mean() - full) * 100,
                })
    return pd.DataFrame(rows)


# --------------------------------------------------------------- 3/4. paths and placebo
def window_rel(px, t, a, b, asset):
    """Relative return from t+a to t+b in trading days. Returns NaN if out of range."""
    ix = px.index
    i = ix.get_loc(t)
    if i + a < 0 or i + b >= len(ix):
        return np.nan
    base = asset[:-4] if asset.endswith("-SPY") else asset
    r = px[base].iloc[i + b] / px[base].iloc[i + a] - 1
    if asset.endswith("-SPY"):
        r -= px["SPY"].iloc[i + b] / px["SPY"].iloc[i + a] - 1
    return r


def path_table(F, groups, assets):
    rows = []
    for g, dates in groups.items():
        for a in assets:
            for h in HORIZONS:
                x = F[h][a].reindex(dates).dropna()
                if len(x) < 3:
                    continue
                rows.append({"group": g, "asset": a, "h": h, "n": len(x),
                             "mean_%": x.mean() * 100, "median_%": x.median() * 100})
    return pd.DataFrame(rows)


def placebo_table(px, groups, assets):
    """Was the divergence already there BEFORE the episode formed?"""
    wins = {"-60_to_-20": (-60, -20), "-20_to_0": (-20, 0),
            "0_to_+20": (1, 21), "+20_to_+60": (21, 61)}
    rows = []
    for g, dates in groups.items():
        for a in assets:
            for wname, (lo, hi) in wins.items():
                v = np.array([window_rel(px, t, lo, hi, a) for t in dates], float)
                v = v[~np.isnan(v)]
                if len(v) < 3:
                    continue
                rows.append({"group": g, "asset": a, "window": wname, "n": len(v),
                             "mean_%": v.mean() * 100, "median_%": np.median(v) * 100,
                             "hit_%": (v > 0).mean() * 100})
    return pd.DataFrame(rows)


# --------------------------------------------------------------- 5. continuous regime indices
REGIME_DEFS = {
    "RiskOffIntensity": {"vix_chg20": +1, "credit_ig_chg20": +1, "SPY_ret20": -1, "move_chg20": +1},
    "DurationStress": {"ust30y_real_chg20": +1, "term_premium_chg20": +1, "ust30y_nominal_chg20": +1},
    "GrowthReflation": {"be30y_chg20": +1, "SPY_ret20": +1, "commodity_ret20": +1, "credit_ig_chg20": -1},
}


def continuous_regimes(D):
    """Equal-weight z composites, ex-ante standardised. Weights are +-1 by economic sign
    and are NEVER fitted to returns."""
    out = pd.DataFrame(index=D.index)
    for name, spec in REGIME_DEFS.items():
        parts = [sign * exante_z(D[c]) for c, sign in spec.items()]
        out[name] = pd.concat(parts, axis=1).mean(axis=1) * len(spec) ** 0.5
    return out


# --------------------------------------------------------------- 6. incremental information
def ols_hac(y, X, lag):
    """OLS with Newey-West errors. X excludes the intercept."""
    X = np.column_stack([np.ones(len(y)), np.asarray(X, float)])
    y = np.asarray(y, float)
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    n, k = X.shape
    XtXi = np.linalg.pinv(X.T @ X)
    Xe = X * e[:, None]
    S = Xe.T @ Xe
    for j in range(1, min(lag, n - 1) + 1):
        A = Xe[j:].T @ Xe[:-j]
        S += (1 - j / (lag + 1)) * (A + A.T)
    se = np.sqrt(np.diag(XtXi @ S @ XtXi))
    ss = ((y - y.mean()) ** 2).sum()
    r2 = 1 - (e @ e) / ss
    return b, se, r2, 1 - (1 - r2) * (n - 1) / (n - k)


def _r2(y, X):
    X = np.column_stack([np.ones(len(y)), np.asarray(X, float)])
    e = y - X @ np.linalg.lstsq(X, y, rcond=None)[0]
    return 1 - (e @ e) / ((y - y.mean()) ** 2).sum()


def nested_perm(y, Xbase, xadd, B=1000):
    """Circular-shift permutation of the added regressor: preserves its serial dependence."""
    y = np.asarray(y, float)
    Xb = np.asarray(Xbase, float).reshape(len(y), -1) if Xbase is not None else np.empty((len(y), 0))
    xa = np.asarray(xadd, float)
    r2b = _r2(y, Xb) if Xb.shape[1] else 0.0
    d_obs = _r2(y, np.column_stack([Xb, xa])) - r2b
    cnt = 0
    for _ in range(B):
        xp = np.roll(xa, int(RNG.integers(1, len(xa))))
        if _r2(y, np.column_stack([Xb, xp])) - r2b >= d_obs:
            cnt += 1
    return d_obs, (cnt + 1) / (B + 1)


def incremental_tests(F, R, sc, sig, assets=("GDX-SPY", "SLV-SPY", "VNQ-SPY"), horizons=(20, 60)):
    """Model A: fiscal only. B: risk-off only. C: +fiscal. D: all regimes + fiscal.

    The quantity of interest is the INCREMENT from adding FiscalRiskScore, never the level
    of in-sample R2 (which is not predictive alpha).
    """
    rows = []
    for h in horizons:
        for a in assets:
            d = pd.concat([F[h][a].rename("y"), R, sc.rename("Fiscal")], axis=1).dropna()
            y = d.y.values * 100
            specs = {
                "A_fiscal": (["Fiscal"], None),
                "B_riskoff": (["RiskOffIntensity"], None),
                "C_riskoff+fiscal": (["RiskOffIntensity", "Fiscal"], ["RiskOffIntensity"]),
                "D_all+fiscal": (["RiskOffIntensity", "DurationStress", "GrowthReflation", "Fiscal"],
                                 ["RiskOffIntensity", "DurationStress", "GrowthReflation"]),
            }
            for name, (cols, base) in specs.items():
                b, se, r2, adj = ols_hac(y, d[cols].values, lag=h)
                rec = {"asset": a, "h": h, "model": name, "n": len(d),
                       "R2": r2, "adj_R2": adj}
                for i, c in enumerate(cols):
                    rec[f"beta_{c}"] = b[i + 1]
                    rec[f"t_{c}"] = b[i + 1] / se[i + 1] if se[i + 1] > 0 else np.nan
                if "Fiscal" in cols:
                    dR2, p = nested_perm(y, d[base].values if base else None, d.Fiscal.values)
                    rec["deltaR2_from_Fiscal"] = dR2
                    rec["perm_p_Fiscal"] = p
                rows.append(rec)
    return pd.DataFrame(rows)


# --------------------------------------------------------------- 7. matched controls
MATCH_VARS = ["vix_level", "SPY_ret20", "credit_ig_level", "ust30y_real_level",
              "term_premium_level", "move_level"]
# The Fiscal Risk Score CONTAINS gold and DXY 20D returns. Matching only on macro state
# therefore leaves the score's own momentum inputs uncontrolled, and any precious-metal
# "effect" could simply be gold momentum continuation. This second specification matches on
# those inputs too, which is the honest test of incremental fiscal information.
MATCH_VARS_PLUS = MATCH_VARS + ["gold_usd_ret20", "dxy_ret20", "ust30y_real_chg20", "s2s30_chg20"]


def matched_controls(D, F, episodes, sig, assets, k=5, exclude=60, horizons=(20, 60),
                     match_vars=None, max_time_gap=None):
    """For each episode, k nearest non-event dates in ex-ante macro space (Mahalanobis).

    Matching uses only variables observable at t. Candidates within `exclude` trading days
    of ANY episode are dropped so controls are not contaminated by event windows.
    """
    Zm = D[match_vars or MATCH_VARS].apply(exante_z).dropna()
    pos = pd.Series(np.arange(len(sig)), index=sig)
    bad = np.zeros(len(sig), bool)
    for t in episodes:
        if t in pos.index:
            i = pos[t]
            bad[max(0, i - exclude): i + exclude + 1] = True
    cand = Zm.index[~pd.Series(bad, index=sig).reindex(Zm.index).fillna(True).values]
    C = Zm.loc[cand]
    VI = np.linalg.pinv(np.cov(Zm.values.T))
    rows, pairs = [], []
    cpos = pos.reindex(C.index).values
    for t in episodes:
        if t not in Zm.index:
            continue
        d = C.values - Zm.loc[t].values
        dist = np.sqrt(np.einsum("ij,jk,ik->i", d, VI, d))
        if max_time_gap is not None:            # keep controls from a comparable era
            dist = np.where(np.abs(cpos - pos[t]) <= max_time_gap, dist, np.inf)
        order = np.argsort(dist)[:k]
        order = order[np.isfinite(dist[order])]
        if len(order) < 2:
            continue
        near = C.index[order]
        pairs.append({"episode": t.date(), "n_controls": len(near),
                      "mean_dist": float(dist[order].mean())})
        for h in horizons:
            for a in assets:
                ev = F[h][a].get(t, np.nan)
                ct = F[h][a].reindex(near).dropna()
                if np.isnan(ev) or len(ct) < 2:
                    continue
                rows.append({"episode": t.date(), "asset": a, "h": h,
                             "event_%": ev * 100, "control_%": ct.mean() * 100,
                             "diff_%": (ev - ct.mean()) * 100})
    diag = {"pool_days": len(C), "pool_pct": len(C) / len(sig) * 100,
            "pool_years": sorted(set(C.index.year)),
            "episodes_used": len(pairs)}
    return pd.DataFrame(rows), pd.DataFrame(pairs), diag


def boot_mean_ci(x, B=5000):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 3:
        return np.nan, np.nan, np.nan
    m = x[RNG.integers(0, len(x), (B, len(x)))].mean(axis=1)
    p = 2 * min((m <= 0).mean(), (m >= 0).mean())
    return tuple(np.percentile(m, [2.5, 97.5])) + (max(p, 1 / B),)


# --------------------------------------------------------------- 9. multiple testing
def bh_fdr(p):
    p = np.asarray(p, float)
    n = len(p)
    o = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank, i in enumerate(o[::-1]):
        prev = min(prev, p[i] * n / (n - rank))
        q[i] = prev
    return q


# --------------------------------------------------------------- 8. threshold sensitivity
def flags_param(E, spy_thr=-3.0, real_bp=15.0, curve_bp=10.0):
    d_nom, d_real, d_be = E.ust30y_nominal_chg20, E.ust30y_real_chg20, E.be30y_chg20
    F = pd.DataFrame(index=E.index)
    F["REAL_RATE_SHOCK"] = (d_real >= real_bp) & (d_be.abs() <= 10)
    F["INFLATION_SHOCK"] = (d_nom >= 15) & (d_be >= 0.5 * d_nom)
    F["FISCAL_LONG_DURATION"] = ((d_real >= 10) & (E.s2s30_chg20 >= curve_bp)
                                 & ((E.term_premium_chg20 >= 0) | (E.move_chg20 >= 0))
                                 & ((E.dxy_ret20 <= 0) | (E.gold_usd_ret20 >= 0)))
    F["RISK_OFF"] = (E.SPY_ret20 <= spy_thr) & (E.vix_chg20 >= 0) & (d_nom <= 0)
    F["GROWTH_REFLATION"] = (d_nom >= 10) & (E.SPY_ret20 >= 2) & (E.credit_ig_chg20 <= 0)
    return F


def score_with_zwin(df, zwin):
    """Recompute the Stage 2 score under a different z lookback (sensitivity only)."""
    old = s2.Z_WIN
    s2.Z_WIN = zwin
    try:
        _, sc = s2.score(s2.zscores(s2.features(df)), s2.SPECS["primary"])
    finally:
        s2.Z_WIN = old
    return sc, s2.trailing_pct(sc)


def sensitivity(df, px, sig, panel, auc, F):
    grid = ([{"thr": t} for t in (75, 80, 85, 90)] + [{"gap": g} for g in (10, 40)]
            + [{"spy_thr": s} for s in (-2.0, -4.0)] + [{"zwin": z} for z in (126, 504)])
    rows = []
    for g in grid:
        thr, gap = g.get("thr", 80), g.get("gap", 20)
        spy_thr, zwin = g.get("spy_thr", -3.0), g.get("zwin", 252)
        sc_i, pct_i = (score_with_zwin(df, zwin) if zwin != 252 else (None, None))
        if pct_i is None:
            _, sc_i = s2.score(s2.zscores(s2.features(df)), s2.SPECS["primary"])
            pct_i = s2.trailing_pct(sc_i)
        eps = episodes_at(pct_i, sig, thr, gap)
        E_i = s35.episode_matrix(eps, panel, auc)
        fl = flags_param(E_i, spy_thr=spy_thr)
        ro, gr = eps[fl.RISK_OFF], eps[fl.GROWTH_REFLATION]
        gdx_ro = F[60]["GDX-SPY"].reindex(ro).dropna().mean() * 100
        gdx_gr = F[60]["GDX-SPY"].reindex(gr).dropna().mean() * 100
        rows.append({"variant": ",".join(f"{k}={v}" for k, v in g.items()) or "base",
                     "threshold": thr, "gap": gap, "spy_thr": spy_thr, "zwin": zwin,
                     "n_episodes": len(eps), "n_riskoff": int(fl.RISK_OFF.sum()),
                     "n_growth": int(fl.GROWTH_REFLATION.sum()),
                     "GDX-SPY_60D_riskoff_%": gdx_ro, "GDX-SPY_60D_growth_%": gdx_gr,
                     "spread_pp": gdx_ro - gdx_gr,
                     "VNQ-SPY_60D_all_%": F[60]["VNQ-SPY"].reindex(eps).dropna().mean() * 100})
    return pd.DataFrame(rows)


# --------------------------------------------------------------- plots
def plot_paths(paths, assets, name):
    fig, axes = plt.subplots(1, len(assets), figsize=(5 * len(assets), 4.2), sharex=True)
    for ax, a in zip(np.atleast_1d(axes), assets):
        for g in paths.group.unique():
            t = paths[(paths.group == g) & (paths.asset == a)].sort_values("h")
            if len(t):
                ax.plot(t.h, t["mean_%"], marker="o", ms=3.5, lw=1.4, label=f"{g} (n={t.n.iloc[0]})")
        ax.axhline(0, color="k", lw=.8)
        ax.set_title(a)
        ax.set_xlabel("trading days after entry (t+1)")
        ax.grid(alpha=.3)
    np.atleast_1d(axes)[0].set_ylabel("mean cumulative relative return (%)")
    np.atleast_1d(axes)[-1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(PLOTS / name, dpi=110)
    plt.close(fig)


def plot_placebo(pl, asset, name):
    t = pl[pl.asset == asset].pivot(index="window", columns="group", values="mean_%")
    t = t.reindex(["-60_to_-20", "-20_to_0", "0_to_+20", "+20_to_+60"])
    ax = t.plot.bar(figsize=(9, 4.5), title=f"{asset}: pre- vs post-episode relative return by subtype")
    ax.axhline(0, color="k", lw=.8)
    ax.axvline(1.5, color="red", ls="--", lw=1.2)
    ax.annotate("episode", (1.55, ax.get_ylim()[1] * .85), color="red", fontsize=9)
    ax.set_ylabel("mean %")
    ax.grid(alpha=.3, axis="y")
    ax.figure.tight_layout()
    ax.figure.savefig(PLOTS / name, dpi=110)
    plt.close(ax.figure)


def main():
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 250)
    PROC.mkdir(parents=True, exist_ok=True)
    df, sc, pct, px, sig, panel, auc, D = build_world()
    assets = PM_ASSETS
    F = forwards(px, sig, assets + ["GDX", "SLV"])
    eps = episodes_at(pct, sig, 80, 20)

    print(f"\n{'='*118}\nSTAGE 3B - ex-ante reconstruction, robustness, incremental-information test")
    print(f"fit data <= {CUTOFF.date()}; {BUYBACK.date()} buyback and the 2026 episode's forward "
          f"evolution excluded from all fitting\n{'='*118}")

    # ---- 1. ex-ante rebuild
    from sklearn.metrics import adjusted_rand_score, confusion_matrix
    E_orig = s35.episode_matrix(eps, panel, auc)
    lab_econ, flags = s35.classify(E_orig)              # raw-threshold rules: already ex-ante
    Z_orig = s35.standardize(E_orig[s35.CLUST].dropna())
    c_orig = refit_clusters(Z_orig)
    Z_ex = exante_episode_matrix(D, eps).dropna()
    c_ex = refit_clusters(Z_ex)
    seq = sequential_clusters(Z_ex)
    common = c_orig.index.intersection(c_ex.index)
    ari = adjusted_rand_score(c_orig[common], c_ex[common])
    changed = common[(c_orig[common] != c_ex[common]).values]

    print(f"\n[1] EX-ANTE REBUILD  (trailing {EXANTE_WIN}d window, min {EXANTE_MIN}d history)")
    print(f"  NOTE: the economic RULES were already ex-ante - they use raw thresholds "
          f"(bp, %) with no standardisation.\n        Only the CLUSTERING used cross-episode "
          f"scaling, so only clusters can change here.")
    print(f"  episodes with full ex-ante features: {len(Z_ex)} of {len(eps)} "
          f"({len(eps) - len(Z_ex)} lost to the {EXANTE_MIN}d minimum-history rule)")
    print(f"  ARI(original cluster, ex-ante cluster) = {ari:.3f}")
    print(f"  risk-off cluster size: original={int((c_orig[common]==0).sum())}  "
          f"ex-ante={int((c_ex[common]==0).sum())}")
    print(f"  confusion matrix (rows=original, cols=ex-ante):\n"
          f"{pd.DataFrame(confusion_matrix(c_orig[common], c_ex[common]), index=['orig_C0','orig_C1'], columns=['ex_C0','ex_C1']).to_string()}")
    print(f"  episodes that changed cluster ({len(changed)}): {[str(d.date()) for d in changed]}")
    sq = seq.dropna()
    print(f"  fully sequential assignment (fit on prior episodes only): {len(sq)} assignable, "
          f"agreement with ex-ante batch = {(sq == c_ex.reindex(sq.index)).mean():.1%}")

    ex_out = pd.DataFrame({"fiscal_score": sc.reindex(eps), "fiscal_pct": pct.reindex(eps),
                           "econ_label": lab_econ, "cluster_orig": c_orig,
                           "cluster_exante": c_ex, "cluster_sequential": seq})
    ex_out = ex_out.join(Z_ex.add_prefix("exz_"))
    ex_out.round(4).to_csv(PROC / "stage3b_exante_episodes.csv")

    # groups (economic flags are ex-ante by construction)
    G = {"RISK_OFF": eps[flags.RISK_OFF], "GROWTH_REFLATION": eps[flags.GROWTH_REFLATION],
         "REAL_RATE_SHOCK": eps[flags.REAL_RATE_SHOCK],
         "NON_RISK_OFF": eps[~flags.RISK_OFF], "ALL": eps}

    # ---- 2. leave-one-out
    loo = loo_table(F, {k: G[k] for k in ["RISK_OFF", "GROWTH_REFLATION", "NON_RISK_OFF"]},
                    ["GDX-SPY", "SLV-SPY", "VNQ-SPY"])
    loo.round(3).to_csv(PROC / "stage3b_loo.csv", index=False)
    print(f"\n[2] LEAVE-ONE-EPISODE-OUT")
    print(loo[["group", "asset", "h", "n", "full_mean_%", "loo_min_%", "loo_max_%",
               "sign_stable", "frac_sign_preserved", "max_influence_episode", "influence_pp"]]
          .round(2).to_string(index=False))
    fragile = loo[~loo.sign_stable]
    print(f"  -> {len(fragile)} of {len(loo)} statistics FLIP SIGN when one episode is removed.")

    # ---- 3. forward paths
    paths = path_table(F, G, assets)
    paths.round(3).to_csv(PROC / "stage3b_paths.csv", index=False)
    plot_paths(paths[paths.group.isin(["RISK_OFF", "GROWTH_REFLATION", "REAL_RATE_SHOCK", "NON_RISK_OFF"])],
               ["GDX-SPY", "SLV-SPY", "VNQ-SPY"], "stage3b_forward_paths_precious.png")
    plot_paths(paths[paths.group.isin(["RISK_OFF", "GROWTH_REFLATION", "REAL_RATE_SHOCK", "NON_RISK_OFF"])],
               ["TLT-SPY", "GLD-SPY"], "stage3b_forward_paths_rates_gold.png")
    print(f"\n[3] FORWARD PATHS (mean cumulative relative return, %)")
    for a in ["GDX-SPY", "SLV-SPY", "VNQ-SPY"]:
        t = paths[paths.asset == a].pivot(index="group", columns="h", values="mean_%")
        print(f"\n  --- {a} ---\n{t.round(2).to_string()}")

    # ---- 4. placebo
    pl = placebo_table(px, G, ["GDX-SPY", "SLV-SPY", "VNQ-SPY"])
    pl.round(3).to_csv(PROC / "stage3b_placebo.csv", index=False)
    plot_placebo(pl, "GDX-SPY", "stage3b_placebo_gdx.png")
    print(f"\n[4] PRE-EVENT PLACEBO / TREND TEST")
    for a in ["GDX-SPY", "SLV-SPY", "VNQ-SPY"]:
        t = pl[pl.asset == a].pivot(index="group", columns="window", values="mean_%")
        t = t[["-60_to_-20", "-20_to_0", "0_to_+20", "+20_to_+60"]]
        print(f"\n  --- {a} ---\n{t.round(2).to_string()}")

    # ---- 5/6. continuous regimes + incremental tests
    R = continuous_regimes(D)
    R.round(4).to_csv(PROC / "stage3b_continuous_regimes.csv")
    print(f"\n[5] CONTINUOUS REGIME INDICES (equal-weight ex-ante z composites; signs fixed "
          f"by economics, never fitted)")
    for k, v in REGIME_DEFS.items():
        print(f"  {k:20s} = " + " ".join(f"{'+' if s > 0 else '-'}z({c})" for c, s in v.items()))
    print("\n  correlation with the frozen Fiscal Risk Score:")
    print(pd.concat([R, sc.rename("FiscalRiskScore")], axis=1).corr().loc[list(REGIME_DEFS),
          ["FiscalRiskScore"]].round(3).to_string())

    inc = incremental_tests(F, R, sc, sig)
    inc.round(4).to_csv(PROC / "stage3b_incremental_tests.csv", index=False)
    print(f"\n[6] INCREMENTAL FISCAL-SCORE TEST (all signal days, Newey-West lag=h, "
          f"circular-shift permutation)")
    print("  In-sample R2 is NOT predictive alpha - only the increment from Fiscal is of interest.")
    for a in ["GDX-SPY", "SLV-SPY", "VNQ-SPY"]:
        t = inc[inc.asset == a][["h", "model", "n", "R2", "adj_R2", "deltaR2_from_Fiscal", "perm_p_Fiscal"]]
        print(f"\n  --- {a} ---\n{t.round(4).to_string(index=False)}")

    # ---- 7. matched controls
    all_mc, rows = [], []
    diags = {}
    for spec, mv, tg, ex in [("macro_only", MATCH_VARS, None, 60),
                             ("macro+score_inputs", MATCH_VARS_PLUS, None, 60),
                             ("+time_matched", MATCH_VARS_PLUS, 250, 60),
                             ("wide_pool_excl20", MATCH_VARS_PLUS, 250, 20)]:
        mc_i, pairs_i, dg = matched_controls(D, F, eps, sig, assets, match_vars=mv,
                                             max_time_gap=tg, exclude=ex)
        diags[spec] = dg
        mc_i["spec"] = spec
        all_mc.append(mc_i)
        for h in (20, 60):
            for a in assets:
                x = mc_i[(mc_i.h == h) & (mc_i.asset == a)]["diff_%"]
                lo, hi, p = boot_mean_ci(x.values)
                rows.append({"spec": spec, "asset": a, "h": h, "n": len(x),
                             "event_minus_control_pp": x.mean(), "ci_lo": lo, "ci_hi": hi,
                             "boot_p": p, "mean_match_dist": pairs_i.mean_dist.mean()})
    mc = pd.concat(all_mc)
    mc.round(3).to_csv(PROC / "stage3b_matched_controls.csv", index=False)
    mcs = pd.DataFrame(rows)
    print(f"\n[7] MATCHED-CONTROL EXPERIMENT (k=5 nearest non-event dates, Mahalanobis, "
          f"controls >=60 trading days from any episode)")
    print("  spec 'macro_only'        matches on macro state alone.")
    print("  spec 'macro+score_inputs' ALSO matches on gold/DXY/real-yield/curve 20D moves,")
    print("       i.e. the Fiscal Risk Score's own inputs.")
    print("  spec '+time_matched' additionally forces controls within 250 trading days of the")
    print("       event, so the comparison cannot be a secular period effect (e.g. a gold bull run).")
    print("  spec 'wide_pool_excl20' shrinks the exclusion buffer to +-20 days to enlarge the pool.")
    print("\n  *** CONTROL-POOL DIAGNOSTICS - read these before believing any number below ***")
    for k, v in diags.items():
        print(f"   {k:20s} pool={v['pool_days']:5d} days ({v['pool_pct']:4.1f}% of sample)  "
              f"episodes_matched={v['episodes_used']:2d}/{len(eps)}  years={v['pool_years']}")
    print(f"  mean match distance by spec: " +
          "  ".join(f"{r.spec}={r.mean_match_dist:.2f}" for _, r in mcs.drop_duplicates('spec').iterrows()))
    print(mcs.pivot(index=["asset", "h"], columns="spec",
                    values=["event_minus_control_pp", "boot_p"]).round(3).to_string())

    # ---- 8. sensitivity
    sens = sensitivity(df, px, sig, panel, auc, F)
    sens.round(3).to_csv(PROC / "stage3b_sensitivity.csv", index=False)
    print(f"\n[8] THRESHOLD SENSITIVITY (small pre-specified grid, not a search)")
    print(sens.round(2).to_string(index=False))

    # ---- 9. multiple testing
    tests = []
    for _, r in mcs.iterrows():
        tests.append({"family": f"matched_control[{r.spec}]", "test": f"{r.asset}_{int(r.h)}D",
                      "kind": "pre-specified", "p": r.boot_p})
    for _, r in inc[inc.perm_p_Fiscal.notna()].iterrows():
        tests.append({"family": "incremental_fiscal", "test": f"{r.asset}_{int(r.h)}D_{r.model}",
                      "kind": "pre-specified", "p": r.perm_p_Fiscal})
    for g in ["RISK_OFF", "GROWTH_REFLATION"]:
        for a in ["GDX-SPY", "SLV-SPY", "VNQ-SPY"]:
            for h in (20, 60):
                x = F[h][a].reindex(G[g]).dropna()
                if len(x) >= 3:
                    tests.append({"family": "subtype_mean", "test": f"{g}_{a}_{h}D",
                                  "kind": "exploratory", "p": boot_mean_ci(x.values * 100)[2]})
    mt = pd.DataFrame(tests)
    mt["q_BH"] = bh_fdr(mt.p.values)
    mt["sig_q10"] = mt.q_BH < 0.10
    mt.round(4).to_csv(PROC / "stage3b_multiple_testing.csv", index=False)
    print(f"\n[9] MULTIPLE TESTING - Benjamini-Hochberg across {len(mt)} main tests")
    print(mt.sort_values("p").round(4).to_string(index=False))
    print(f"  -> {int(mt.sig_q10.sum())} test(s) survive FDR q<0.10")

    # ---- 10. 2026 under ex-ante features
    print(f"\n[10] 2026 EPISODE ({EP2026.date()}) UNDER EX-ANTE FEATURES")
    r26 = R.reindex([EP2026]).iloc[0]
    prof = pd.DataFrame({
        "value": [r26.RiskOffIntensity, r26.DurationStress, r26.GrowthReflation, sc.get(EP2026)],
        "pct_all_days": [s35.pct_rank(r26[c], R[c]) for c in REGIME_DEFS] + [s35.pct_rank(sc.get(EP2026), sc)],
        "pct_episodes": [s35.pct_rank(r26[c], R[c].reindex(eps)) for c in REGIME_DEFS]
                        + [s35.pct_rank(sc.get(EP2026), sc.reindex(eps))]},
        index=list(REGIME_DEFS) + ["FiscalRiskScore"])
    print(prof.round(2).to_string())
    if EP2026 in Z_ex.index:
        d26 = np.sqrt(((Z_ex - Z_ex.loc[EP2026]) ** 2).sum(axis=1)).drop(EP2026).nsmallest(6)
        print("\n  closest historical episodes under EX-ANTE features (episode-start info only):")
        print(pd.DataFrame({"distance": d26.round(2), "econ": lab_econ.reindex(d26.index),
                            "cluster_exante": c_ex.reindex(d26.index)}).to_string())
    print(f"\n  Forward evolution of the 2026 episode is REALISED data, not used in any fit above.")
    print(f"\nWrote stage3b_*.csv to {PROC} and stage3b_*.png to {PLOTS}")


if __name__ == "__main__":
    main()
