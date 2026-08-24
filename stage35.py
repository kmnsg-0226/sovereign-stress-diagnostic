"""Stage 3.5: regime decomposition and current-episode diagnosis.

Question: does the broad high-score regime contain economically distinct SUBTYPES, and
does the 2026 episode belong to an unusual one?

Everything from Stages 1-3 is FROZEN and imported, never redefined: the Fiscal Risk Score,
its thresholds, the episode rule and the forward-return convention.

HARD CUTOFF: all fitting data ends 2026-08-18. The 2026-08-19 US Treasury long-end buyback
expansion is recorded as the start of a live out-of-sample policy-intervention period and
is NEVER used to define features, episodes, clusters or classifications.

No supervised model is fitted. Clustering uses macro state only - forward returns are
attached strictly AFTER the clusters are frozen, as labels for evaluation.
"""
import io
import json
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stage2 as s2
import stage3 as s3
from fetch_data import _get

ROOT = Path(__file__).parent
RAW, PROC, PLOTS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "plots"
CUTOFF = s3.CUTOFF                       # 2026-08-18
BUYBACK = pd.Timestamp("2026-08-19")     # live OOS policy intervention - excluded
EPISODE_2026 = s3.EPISODE_START          # 2026-07-20

FRED_IDS = {
    "term_premium": "THREEFYTP10",   # Kim-Wright 10Y term premium (ACM not on FRED)
    "vix": "VIXCLS",
    "credit_ig": "BAA10Y",           # Moody's Baa - 10Y UST; ICE OAS is licence-truncated
    "wti": "DCOILWTICO",
}
YF_IDS = {"move": "^MOVE", "commodity": "^SPGSCI", "hyg": "HYG", "lqd": "LQD"}


def fred(sid):
    raw = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=1990-01-01",
               RAW / f"fred_{sid}.csv", refresh=True)
    df = pd.read_csv(io.BytesIO(raw), parse_dates=["observation_date"], index_col="observation_date")
    return pd.to_numeric(df[sid], errors="coerce").dropna()


def yahoo(tickers, cache):
    import yfinance as yf
    f = RAW / cache
    if f.exists():
        return pd.read_csv(f, index_col=0, parse_dates=True)
    d = yf.download(list(tickers), start="1990-01-01", progress=False, auto_adjust=True)["Close"]
    d.to_csv(f)
    return d


def lbma_silver():
    raw = _get("https://prices.lbma.org.uk/json/silver.json", RAW / "lbma_silver.json", refresh=True)
    r = {pd.Timestamp(x["d"]): x["v"][0] for x in json.loads(raw) if x.get("v") and x["v"][0]}
    return pd.Series(r).sort_index()


def auctions_30y():
    """Official 30Y bond auction demand metrics from TreasuryDirect.

    The endpoint caps at 250 records (~2012 onward), so this is a SLOW-MOVING confirmation
    variable with genuine coverage limits - never interpolated into a daily signal.
    """
    u = "https://www.treasurydirect.gov/TA_WS/securities/auctioned?format=json&type=Bond&pagesize=1000"
    raw = _get(u, RAW / "treasurydirect_bonds.json", refresh=True)
    rows = []
    for x in json.loads(raw):
        if not x.get("securityTerm", "").startswith("30-Year") or not x.get("bidToCoverRatio"):
            continue
        tot, ind = float(x.get("totalAccepted") or 0), float(x.get("indirectBidderAccepted") or 0)
        rows.append({"date": pd.Timestamp(x["auctionDate"][:10]),
                     "bid_to_cover": float(x["bidToCoverRatio"]),
                     "indirect_share": ind / tot if tot else np.nan})
    return pd.DataFrame(rows).set_index("date").sort_index()


def macro_panel(index):
    """All explanatory variables on the frozen signal calendar, censored at CUTOFF."""
    m = pd.DataFrame(index=index)
    for name, sid in FRED_IDS.items():
        m[name] = fred(sid).reindex(index.union(fred(sid).index)).ffill(limit=5).reindex(index)
    y = yahoo(YF_IDS.values(), "yahoo_stage35.csv")
    y = y[y.index <= CUTOFF]
    for name, t in YF_IDS.items():
        m[name] = y[t].reindex(index.union(y.index)).ffill(limit=3).reindex(index)
    sv = lbma_silver()
    m["silver"] = sv.reindex(index.union(sv.index)).ffill(limit=3).reindex(index)
    return m


# ------------------------------------------------------- episode-level feature matrix
BP = ["ust30y_nominal", "ust30y_real", "be30y", "ust10y_real", "s2s30", "s5s30",
      "term_premium", "credit_ig"]          # in percent -> differenced then x100 = bp
RET = ["gold_usd", "silver", "dxy", "wti", "commodity", "SPY"]   # log returns, %
PTS = ["vix", "move"]                        # index points, differenced
LEVELS = ["vix", "move", "credit_ig", "term_premium", "ust30y_real", "be30y", "s2s30"]


def episode_matrix(dates, panel, auc, horizons=(5, 20, 60)):
    """State of every explanatory variable at each episode START, trailing only."""
    out = pd.DataFrame(index=pd.DatetimeIndex(dates))
    for h in horizons:
        for c in BP:
            out[f"{c}_chg{h}"] = (panel[c].diff(h) * 100).reindex(dates)
        for c in RET:
            out[f"{c}_ret{h}"] = (np.log(panel[c]).diff(h) * 100).reindex(dates)
        for c in PTS:
            out[f"{c}_chg{h}"] = panel[c].diff(h).reindex(dates)
        out[f"hy_vs_ig_ret{h}"] = (np.log(panel.hyg / panel.lqd).diff(h) * 100).reindex(dates)
    for c in LEVELS:
        out[f"{c}_level"] = panel[c].reindex(dates)
    out["spy_rvol20"] = (np.log(panel.SPY).diff().rolling(20).std() * np.sqrt(252) * 100).reindex(dates)
    # slow-moving official demand metrics: last 30Y auction STRICTLY BEFORE the episode date
    a = pd.merge_asof(pd.DataFrame(index=out.index).reset_index(names="d"),
                      auc.reset_index().rename(columns={"date": "d"}),
                      on="d", allow_exact_matches=False)
    out["auction_bid_to_cover"] = a.bid_to_cover.values
    out["auction_indirect_share"] = a.indirect_share.values
    return out


# ------------------------------------------------------- transparent economic taxonomy
def classify(E):
    """Pre-specified economic rules on 20D state. Written BEFORE any return was attached.

    An episode gets a single label only if exactly one rule fires; otherwise it is MIXED
    or UNCLASSIFIED. Nothing is forced into a category.
    """
    d_nom, d_real, d_be = E.ust30y_nominal_chg20, E.ust30y_real_chg20, E.be30y_chg20
    d_curve, d_tp, d_move = E.s2s30_chg20, E.term_premium_chg20, E.move_chg20
    d_vix, d_credit = E.vix_chg20, E.credit_ig_chg20
    r_spy, r_gold, r_dxy = E.SPY_ret20, E.gold_usd_ret20, E.dxy_ret20

    F = pd.DataFrame(index=E.index)
    F["REAL_RATE_SHOCK"] = (d_real >= 15) & (d_be.abs() <= 10)
    F["INFLATION_SHOCK"] = (d_nom >= 15) & (d_be >= 0.5 * d_nom)
    F["FISCAL_LONG_DURATION"] = ((d_real >= 10) & (d_curve >= 10)
                                 & ((d_tp >= 0) | (d_move >= 0)) & ((r_dxy <= 0) | (r_gold >= 0)))
    F["RISK_OFF"] = (r_spy <= -3) & (d_vix >= 0) & (d_nom <= 0)
    F["GROWTH_REFLATION"] = (d_nom >= 10) & (r_spy >= 2) & (d_credit <= 0)

    n = F.sum(axis=1)
    lab = pd.Series("UNCLASSIFIED", index=E.index, dtype=object)
    lab[n == 1] = F[n == 1].idxmax(axis=1)
    lab[n > 1] = ["MIXED:" + "+".join(sorted(r[r].index)) for _, r in F[n > 1].iterrows()]
    return lab, F


# ------------------------------------------------------------------ unsupervised (exploratory)
CLUST = ["ust30y_real_chg20", "be30y_chg20", "s2s30_chg20", "gold_usd_ret20", "dxy_ret20",
         "term_premium_chg20", "move_chg20", "vix_chg20", "credit_ig_chg20", "wti_ret20",
         "commodity_ret20", "SPY_ret20", "spy_rvol20"]


def standardize(X):
    return (X - X.mean()) / X.std(ddof=0)


def run_pca(Z):
    from sklearn.decomposition import PCA
    p = PCA().fit(Z.values)
    ev = pd.Series(p.explained_variance_ratio_, index=[f"PC{i+1}" for i in range(len(p.components_))])
    load = pd.DataFrame(p.components_[:4].T, index=Z.columns, columns=[f"PC{i+1}" for i in range(4)])
    return p, ev, load


def cluster_scan(Z, ks=(2, 3, 4), seed=0):
    """K-means (silhouette) and GMM (BIC). No forward return enters this step."""
    from sklearn.cluster import KMeans
    from sklearn.mixture import GaussianMixture
    from sklearn.metrics import silhouette_score, adjusted_rand_score
    rows, labs = [], {}
    for k in ks:
        km = KMeans(k, n_init=50, random_state=seed).fit(Z.values)
        gm = GaussianMixture(k, covariance_type="diag", n_init=20, random_state=seed,
                             reg_covar=1e-4).fit(Z.values)
        gl = gm.predict(Z.values)
        labs[("kmeans", k)] = pd.Series(km.labels_, index=Z.index)
        labs[("gmm", k)] = pd.Series(gl, index=Z.index)
        rows.append({"k": k,
                     "kmeans_silhouette": silhouette_score(Z.values, km.labels_),
                     "gmm_silhouette": silhouette_score(Z.values, gl) if len(set(gl)) > 1 else np.nan,
                     "gmm_BIC": gm.bic(Z.values),
                     "ARI_kmeans_vs_gmm": adjusted_rand_score(km.labels_, gl),
                     "kmeans_sizes": np.bincount(km.labels_, minlength=k).tolist(),
                     "gmm_sizes": np.bincount(gl, minlength=k).tolist()})
    return pd.DataFrame(rows), labs


def stability(Z, k, base, B=300, seed=0):
    """Bootstrap-resample episodes, refit, and score agreement with the base labelling."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score
    rng = np.random.default_rng(seed)
    n = len(Z)
    aris = []
    for _ in range(B):
        idx = rng.integers(0, n, n)
        km = KMeans(k, n_init=20, random_state=0).fit(Z.values[idx])
        aris.append(adjusted_rand_score(base.values, km.predict(Z.values)))
    drop = {}
    for c in Z.columns:
        km = KMeans(k, n_init=20, random_state=0).fit(Z.drop(columns=c).values)
        drop[c] = adjusted_rand_score(base.values, km.labels_)
    return np.mean(aris), np.percentile(aris, [5, 95]), pd.Series(drop).sort_values()


# ------------------------------------------------------------------ outcome attachment
def boot_ci(x, B=4000, seed=1):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 3:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    m = x[rng.integers(0, len(x), (B, len(x)))].mean(axis=1)
    return tuple(np.percentile(m, [2.5, 97.5]))


def outcomes_by_group(F, groups, assets, horizons=(5, 20, 60)):
    """Attached ONLY after clusters are frozen. Labels for evaluation, never for fitting."""
    rows = []
    for g, dates in groups.items():
        for h in horizons:
            for a in assets:
                x = F[h][a].reindex(dates).dropna()
                if len(x) < 2:
                    continue
                lo, hi = boot_ci(x)
                rows.append({"group": g, "h": h, "asset": a, "n": len(x),
                             "mean_%": x.mean() * 100, "median_%": x.median() * 100,
                             "hit_%": (x > 0).mean() * 100,
                             "ci_lo_%": lo * 100, "ci_hi_%": hi * 100})
    return pd.DataFrame(rows)


def pct_rank(value, pool):
    pool = np.asarray(pool, float)
    pool = pool[~np.isnan(pool)]
    return np.nan if len(pool) == 0 or np.isnan(value) else (pool < value).mean() * 100


def verify(panel, E, Z, dates):
    assert panel.index.max() <= CUTOFF, "data past 2026-08-18 leaked into fitting"
    assert BUYBACK > CUTOFF and BUYBACK not in panel.index, "buyback date must be out of sample"
    d = dates[len(dates) // 2]
    i = panel.index.get_loc(d)
    man = np.log(panel.SPY.iloc[i] / panel.SPY.iloc[i - 20]) * 100
    assert abs(man - E.loc[d, "SPY_ret20"]) < 1e-9, "episode feature is not trailing-only"
    assert not any(k in c for c in Z.columns for k in ("fwd", "ret_f", "forward")), \
        "a forward return leaked into the clustering features"
    assert EPISODE_2026 in E.index, "2026 episode missing"
    assert Z.notna().all().all(), "NaNs in clustering matrix"
    print("verify: OK  (trailing-only features, no forward returns in clustering, "
          "nothing past 2026-08-18)")


def main():
    pd.set_option("display.width", 250, "display.max_columns", 60, "display.max_rows", 300)

    # ---- frozen Stage 2 / Stage 3 machinery, imported not redefined
    df = s2.load()
    df = df[df.index <= CUTOFF]
    f2 = s2.features(df)
    comp, sc = s2.score(s2.zscores(f2), s2.SPECS["primary"])
    pct = s2.trailing_pct(sc)
    px = s3.load_prices()
    sig = sc.dropna().index.intersection(px.index)
    F = s3.build_forwards(px, sig)

    panel = df.reindex(sig)[["ust30y_nominal", "ust30y_real", "be30y", "ust10y_real",
                             "s2s30", "s5s30", "gold_usd", "dxy"]].join(macro_panel(sig))
    panel["SPY"] = px.SPY.reindex(sig)
    auc = auctions_30y()

    ep80 = pd.DatetimeIndex([g[0] for g in s2.episodes((pct >= 80).fillna(False))]).intersection(sig)
    ep90 = pd.DatetimeIndex([g[0] for g in s2.episodes((pct >= 90).fillna(False))]).intersection(sig)
    E = episode_matrix(ep80, panel, auc)
    E.insert(0, "fiscal_score", sc.reindex(ep80))
    E.insert(1, "fiscal_pct", pct.reindex(ep80))
    E.insert(2, "is_top_decile", E.index.isin(ep90))

    print(f"\n{'='*120}\nSTAGE 3.5 - regime decomposition and 2026 diagnosis")
    print(f"fitting data ends {CUTOFF.date()}; {BUYBACK.date()} Treasury long-end buyback "
          f"expansion = live OOS, excluded from every fit\n{'='*120}")
    print(f"\n[EPISODES] {len(ep80)} independent >=80th-pctile episodes "
          f"({len(ep90)} of them >=90th). One row per episode, not per regime day.")

    print("\n[NEW VARIABLE COVERAGE] non-missing at episode starts")
    cov = pd.DataFrame({"non_missing": E[CLUST].notna().sum(), "of": len(E)})
    cov["source"] = ["FRED/Treasury"] * 3 + ["LBMA", "Yahoo", "FRED THREEFYTP10 (Kim-Wright)",
                                             "Yahoo ^MOVE", "FRED VIXCLS", "FRED BAA10Y",
                                             "FRED DCOILWTICO", "Yahoo ^SPGSCI", "Yahoo SPY", "Yahoo SPY"]
    print(cov.to_string())
    print(f"  auction bid-to-cover available for {int(E.auction_bid_to_cover.notna().sum())}/{len(E)} episodes "
          f"(TreasuryDirect caps at 250 records, ~2012+)")
    print("  UNAVAILABLE, not fabricated: ACM term premium (not on FRED; Kim-Wright used instead);")
    print("  ICE BofA IG/HY OAS (FRED licence truncates to a 3-year window - Baa-10Y used for IG,")
    print("  HYG/LQD relative return as an exploratory HY proxy from 2007); TIC foreign demand is")
    print("  monthly with a ~6-week lag and is NOT converted into a daily signal.")

    # ---------------------------------------------------- 4. economic decomposition FIRST
    lab, flags = classify(E)
    E["econ_label"] = lab
    print(f"\n{'='*120}\n[ECONOMIC DECOMPOSITION] transparent pre-specified rules, applied "
          f"before any return was attached\n{'='*120}")
    print("  REAL_RATE_SHOCK      d30Yreal>=15bp and |d30Ybreakeven|<=10bp")
    print("  INFLATION_SHOCK      d30Ynom>=15bp and d_breakeven >= 50% of d_nominal")
    print("  FISCAL_LONG_DURATION d30Yreal>=10bp and d2s30>=10bp and (d_termprem>=0 or d_MOVE>=0)")
    print("                       and (DXY down or gold up)")
    print("  RISK_OFF             SPY20D<=-3% and dVIX>=0 and d30Ynom<=0")
    print("  GROWTH_REFLATION     d30Ynom>=10bp and SPY20D>=+2% and credit spread not widening")
    print("  -> exactly one rule = that label; several = MIXED; none = UNCLASSIFIED\n")
    print(lab.value_counts().to_string())
    print(f"\n  individual rule hit counts (rules overlap by construction):\n{flags.sum().to_string()}")

    Z = standardize(E[CLUST].dropna(axis=0))
    verify(panel, E, Z, ep80)
    base, k, m, res, prof, load, ev = unsupervised(E, Z, F, lab, flags, ep80, ep90, panel, auc, sig)
    out, D, dist = diagnose_2026(E, Z, base, panel, auc, sig, lab)
    plots_35(E, Z, base, res, out, lab)
    E.round(4).to_csv(PROC / "stage35_episodes.csv")
    out.round(3).to_csv(PROC / "stage35_2026_percentiles.csv")
    print(f"\n[OOS RECORD] {BUYBACK.date()} US Treasury long-end buyback expansion announcement - "
          f"start of live out-of-sample\n  policy-intervention period. Used in NO fit above.")
    print(f"\nWrote stage35_*.csv to {PROC} and stage35_*.png to {PLOTS}")



def unsupervised(E, Z, F, lab, flags, ep80, ep90, panel, auc, sig):
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score

    # ---------------------------------------------------- 6. PCA
    p, ev, load = run_pca(Z)
    print(f"\n{'='*120}\n[PCA] standardised episode features ({Z.shape[0]} episodes x "
          f"{Z.shape[1]} features)\n{'='*120}")
    print("  explained variance ratio:")
    print("   " + "  ".join(f"{k}={v:.3f}" for k, v in ev.head(6).items()))
    print(f"   cumulative: PC1-2={ev[:2].sum():.3f}  PC1-3={ev[:3].sum():.3f}  PC1-4={ev[:4].sum():.3f}")
    print("\n  loadings (first 4 components):")
    print(load.round(3).to_string())

    # ---------------------------------------------------- 6. clustering
    scan, labs = cluster_scan(Z)
    print(f"\n{'='*120}\n[CLUSTERING] k-means (silhouette) and diagonal GMM (BIC). "
          f"No forward return is used.\n{'='*120}")
    print(scan.round(3).to_string(index=False))

    k = int(scan.loc[scan.kmeans_silhouette.idxmax(), "k"])
    base = labs[("kmeans", k)]
    print(f"\n  -> k={k} selected on SILHOUETTE alone (best={scan.kmeans_silhouette.max():.3f}); "
          f"GMM BIC prefers k={int(scan.loc[scan.gmm_BIC.idxmin(),'k'])}.")
    print("     Selection never looked at downstream returns.")

    # ---------------------------------------------------- 7. stability
    m, band, drop = stability(Z, k, base)
    print(f"\n{'='*120}\n[STABILITY]\n{'='*120}")
    print(f"  bootstrap ARI vs base labelling (300 resamples): mean={m:.3f}  90% band=[{band[0]:.3f}, {band[1]:.3f}]")
    print(f"  k-means vs GMM ARI at k={k}: {adjusted_rand_score(base, labs[('gmm', k)]):.3f}")
    print("  leave-one-feature-out ARI (lowest = most fragile to that feature):")
    print("   " + "  ".join(f"{i.replace('_chg20','').replace('_ret20','')}={v:.2f}" for i, v in drop.items()))
    verdict = ("STABLE" if m > 0.6 else "MODERATELY UNSTABLE" if m > 0.4 else "UNSTABLE")
    print(f"  -> verdict: {verdict}")

    # ---------------------------------------------------- cluster profile
    prof = E.loc[Z.index, CLUST].groupby(base).mean().T
    prof.columns = [f"C{c} (n={int((base==c).sum())})" for c in prof.columns]
    prof["ALL"] = E.loc[Z.index, CLUST].mean()
    print(f"\n{'='*120}\n[CLUSTER PROFILES] means in ORIGINAL units (bp / % / index points)\n{'='*120}")
    print(prof.round(2).to_string())
    sep = (E.loc[Z.index, CLUST].groupby(base).mean().std() / E.loc[Z.index, CLUST].std()).sort_values(ascending=False)
    print("\n  most discriminating features (between-cluster sd / overall sd):")
    print("   " + "  ".join(f"{i.replace('_chg20','').replace('_ret20','')}={v:.2f}" for i, v in sep.head(8).items()))
    print("\n  clusters vs economic labels:")
    print(pd.crosstab(base.rename("cluster"), lab.reindex(Z.index).rename("econ")).to_string())

    # ---------------------------------------------------- 8. outcomes AFTER freezing
    assets = ["GDX-SPY", "VNQ-SPY", "XHB-SPY", "XLU-SPY", "EFA-SPY", "SLV", "QQQ-SPY"]
    groups = {f"CLUSTER_C{c}": Z.index[base == c] for c in sorted(base.unique())}
    groups |= {f"ECON_{c}": E.index[flags[c]] for c in flags.columns}
    groups["ALL_EPISODES"] = E.index
    res = outcomes_by_group(F, groups, assets)
    res.to_csv(PROC / "stage35_outcomes.csv", index=False)
    print(f"\n{'='*120}\n[OUTCOMES BY SUBTYPE] attached only AFTER clusters/labels were frozen\n{'='*120}")
    for h in (5, 20, 60):
        t = res[res.h == h].pivot(index="group", columns="asset", values="mean_%")
        n = res[res.h == h].groupby("group")["n"].max()
        t.insert(0, "n", n)
        print(f"\n  --- mean {h}D forward return by subtype (%) ---")
        print(t.round(2).to_string())
    print(f"\n  --- bootstrap 95% CIs for the headline subtype cells ---")
    hl = res[(res.group.isin(["CLUSTER_C0", "CLUSTER_C1", "ECON_RISK_OFF", "ECON_GROWTH_REFLATION",
                              "ECON_FISCAL_LONG_DURATION", "ALL_EPISODES"]))
             & (res.asset.isin(["GDX-SPY", "VNQ-SPY", "SLV", "XLU-SPY"])) & (res.h.isin([20, 60]))]
    print(hl.set_index(["asset", "h", "group"])[["n", "mean_%", "median_%", "hit_%", "ci_lo_%", "ci_hi_%"]]
          .sort_index().round(2).to_string())
    return base, k, m, res, prof, load, ev


def diagnose_2026(E, Z, base, panel, auc, sig, lab):
    """Where does the 2026 episode sit? Percentiles against every relevant pool."""
    D = episode_matrix(sig, panel, auc)          # same features, every day
    d = EPISODE_2026
    e80, e90 = E, E[E.is_top_decile]
    pre, post = E[E.index < pd.Timestamp("2022-01-01")], E[E.index >= pd.Timestamp("2022-01-01")]
    VARS = CLUST + ["ust30y_real_level", "be30y_level", "s2s30_level", "move_level",
                    "vix_level", "credit_ig_level", "term_premium_level",
                    "auction_bid_to_cover", "auction_indirect_share"]
    rows = []
    for v in VARS:
        if v not in E.columns or pd.isna(E.loc[d, v]):
            continue
        cur = E.loc[d, v]
        rows.append({"variable": v, "value_2026": cur,
                     "pct_all_days": pct_rank(cur, D[v]),
                     "pct_ep80": pct_rank(cur, e80[v]), "pct_ep90": pct_rank(cur, e90[v]),
                     "pct_pre2022": pct_rank(cur, pre[v]), "pct_post2022": pct_rank(cur, post[v])})
    out = pd.DataFrame(rows).set_index("variable")
    print(f"\n{'='*120}\n[2026 EPISODE DIAGNOSIS] episode start {d.date()} - percentile of each "
          f"variable within each pool\n{'='*120}")
    print(out.round(1).to_string())
    print(f"\n  economic label: {lab.loc[d]}")
    print(f"  k-means cluster: C{base.loc[d] if d in base.index else 'n/a'} "
          f"(C0 = risk-off subtype, C1 = everything else)")
    ext = out[(out.pct_ep80 >= 90) | (out.pct_ep80 <= 10)]
    print(f"\n  MOST UNUSUAL vs the 48 high-score episodes (>=90th or <=10th pctile):")
    print(ext[["value_2026", "pct_ep80", "pct_all_days"]].round(1).to_string() if len(ext) else "   none")

    zz = standardize(E[CLUST].dropna())
    dist = np.sqrt(((zz - zz.loc[d]) ** 2).sum(axis=1)).drop(d).nsmallest(8)
    print(f"\n  CLOSEST HISTORICAL EPISODES in the enlarged {len(CLUST)}-variable space:")
    print(pd.DataFrame({"distance": dist.round(2), "econ_label": lab.reindex(dist.index),
                        "cluster": base.reindex(dist.index)}).to_string())
    return out, D, dist


def plots_35(E, Z, base, res, out, lab):
    from sklearn.decomposition import PCA
    P = PCA(2).fit_transform(Z.values)
    fig, ax = plt.subplots(figsize=(9, 6))
    for c in sorted(base.unique()):
        m = (base == c).values
        ax.scatter(P[m, 0], P[m, 1], s=55, alpha=.75, label=f"C{c} (n={m.sum()})")
    if EPISODE_2026 in Z.index:
        i = Z.index.get_loc(EPISODE_2026)
        ax.scatter(P[i, 0], P[i, 1], s=320, facecolors="none", edgecolors="red", lw=2.5,
                   label="2026-07-20")
    for i, d in enumerate(Z.index):
        ax.annotate(str(d.date())[:7], (P[i, 0], P[i, 1]), fontsize=6, alpha=.6)
    ax.set_xlabel("PC1"); ax.set_ylabel("PC2"); ax.grid(alpha=.3)
    ax.set_title("High fiscal-risk episodes in PC space (macro state only, no returns)")
    ax.legend()
    fig.tight_layout(); fig.savefig(PLOTS / "stage35_pca_clusters.png", dpi=110); plt.close(fig)

    sub = res[(res.h == 60) & (res.group.isin(["CLUSTER_C0", "CLUSTER_C1", "ALL_EPISODES"]))]
    t = sub.pivot(index="asset", columns="group", values="mean_%")
    ax = t.plot.bar(figsize=(10, 4.5), title="60D forward return by subtype (attached after freezing)")
    ax.axhline(0, color="k", lw=.8); ax.grid(alpha=.3, axis="y"); ax.set_ylabel("mean %")
    ax.figure.tight_layout(); ax.figure.savefig(PLOTS / "stage35_subtype_returns.png", dpi=110)
    plt.close(ax.figure)

if __name__ == "__main__":
    main()
