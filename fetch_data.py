"""Stage 1: collect + audit daily US rates, gold and USD data.

Run: python3 fetch_data.py [--refresh]
Writes data/processed/daily.csv, data/audit.csv, plots/*.png
"""
import io
import json
import os
import time
import urllib.request
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).parent
RAW, PROC, PLOTS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "plots"
START = "2003-01-02"          # first date of the Treasury real yield curve
TODAY = pd.Timestamp.today().normalize()
REFRESH = "--refresh" in sys.argv

TSY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv"

# variable -> (source, identifier)
SOURCES = {
    "ust30y_nominal": ("US Treasury (par yield curve)", "daily_treasury_yield_curve:30 Yr"),
    "ust30y_real":    ("US Treasury (real yield curve)", "daily_treasury_real_yield_curve:30 YR"),
    "ust10y_nominal": ("US Treasury (par yield curve)", "daily_treasury_yield_curve:10 Yr"),
    "ust10y_real":    ("US Treasury (real yield curve)", "daily_treasury_real_yield_curve:10 YR"),
    "ust5y_nominal":  ("US Treasury (par yield curve)", "daily_treasury_yield_curve:5 Yr"),
    "ust2y_nominal":  ("US Treasury (par yield curve)", "daily_treasury_yield_curve:2 Yr"),
    "gold_usd":       ("LBMA via prices.lbma.org.uk", "gold_pm.json (PM auction, USD/oz)"),
    "dxy":            ("Yahoo Finance", "DX-Y.NYB (ICE US Dollar Index)"),
    "usd_broad":      ("FRED", "DTWEXBGS (Broad USD index, proxy/cross-check)"),
    "gold_stale":     ("derived flag", "gold_usd carried forward, not observed that day"),
    "dxy_stale":       ("derived flag", "dxy carried forward, not observed that day"),
    "usd_broad_stale": ("derived flag", "usd_broad carried forward, not observed that day"),
    "be30y":          ("derived", "ust30y_nominal - ust30y_real"),
    "be10y":          ("derived", "ust10y_nominal - ust10y_real"),
    "s2s30":          ("derived", "ust30y_nominal - ust2y_nominal"),
    "s5s30":          ("derived", "ust30y_nominal - ust5y_nominal"),
}


def _get(url, cache, refresh=False):
    """Fetch bytes, caching to disk. Current-year/live series always refetch."""
    if os.getenv("RISK_MODEL_OFFLINE"):
        if not cache.exists():
            raise FileNotFoundError(f"offline mode requires cached source: {cache}")
        return cache.read_bytes()
    if cache.exists() and not (refresh or REFRESH):
        return cache.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (risk-model/0.1)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read()
            break
        except OSError:                      # URLError/HTTPError/timeout all subclass OSError
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(body)
    return body


def treasury(kind, cols):
    """Official Treasury daily curve. kind: yield_curve | real_yield_curve."""
    frames = []
    for y in range(2003, TODAY.year + 1):
        url = f"{TSY}/{y}/all?type=daily_treasury_{kind}&field_tdr_date_value={y}&page&_format=csv"
        raw = _get(url, RAW / f"treasury_{kind}_{y}.csv", refresh=(y == TODAY.year))
        df = pd.read_csv(io.BytesIO(raw))
        df.index = pd.to_datetime(df.pop("Date"), format="%m/%d/%Y")
        keep = {c: n for c, n in cols.items() if c in df.columns}   # early years lack 30Y
        frames.append(df[list(keep)].rename(columns=keep).apply(pd.to_numeric, errors="coerce"))
    out = pd.concat(frames).sort_index().dropna(how="all")   # blank rows = market holidays
    return out[~out.index.duplicated(keep="last")]


def fred(sid):
    raw = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", RAW / f"fred_{sid}.csv", refresh=True)
    df = pd.read_csv(io.BytesIO(raw), parse_dates=["observation_date"], index_col="observation_date")
    return pd.to_numeric(df[sid], errors="coerce").dropna()


def lbma_gold():
    raw = _get("https://prices.lbma.org.uk/json/gold_pm.json", RAW / "lbma_gold_pm.json", refresh=True)
    rows = {pd.Timestamp(r["d"]): r["v"][0] for r in json.loads(raw) if r.get("v") and r["v"][0]}
    return pd.Series(rows, name="gold_usd").sort_index()


def dxy_yahoo():
    import yfinance as yf
    cache = RAW / "yahoo_DX-Y.NYB.csv"
    if cache.exists() and not REFRESH:
        s = pd.read_csv(cache, parse_dates=["Date"], index_col="Date")["dxy"]
    else:
        d = yf.download("DX-Y.NYB", start="2000-01-01", progress=False, auto_adjust=False)
        s = d["Close"].squeeze().rename("dxy").dropna()
        s.index.name = "Date"
        cache.parent.mkdir(parents=True, exist_ok=True)
        s.to_frame().to_csv(cache)
    return s[s.index < TODAY]      # drop today's partial bar


def align(s, idx, limit=3):
    """Put a price series on the master calendar. Short ffill only (foreign holidays)."""
    out = s.reindex(s.index.union(idx)).ffill(limit=limit).reindex(idx)
    # ffill is strictly backward-looking; a bfill/interpolate would break this
    assert out.first_valid_index() >= s.first_valid_index(), f"{s.name}: lookahead in alignment"
    stale = out.notna() & ~out.index.isin(s.dropna().index)   # carried forward, not observed
    return out, stale


def build():
    nom = treasury("yield_curve", {"30 Yr": "ust30y_nominal", "10 Yr": "ust10y_nominal",
                                   "5 Yr": "ust5y_nominal", "2 Yr": "ust2y_nominal"})
    real = treasury("real_yield_curve", {"30 YR": "ust30y_real", "10 YR": "ust10y_real"})

    idx = nom.loc[START:].index                      # master calendar = US bond trading days
    df = nom.reindex(idx).join(real.reindex(idx))
    df["gold_usd"], df["gold_stale"] = align(lbma_gold(), idx)
    df["dxy"], df["dxy_stale"] = align(dxy_yahoo(), idx)
    df["usd_broad"], df["usd_broad_stale"] = align(fred("DTWEXBGS"), idx)

    df["be30y"] = df.ust30y_nominal - df.ust30y_real
    df["be10y"] = df.ust10y_nominal - df.ust10y_real
    df["s2s30"] = df.ust30y_nominal - df.ust2y_nominal
    df["s5s30"] = df.ust30y_nominal - df.ust5y_nominal
    return df[list(SOURCES)]


def audit(df):
    rows = []
    for c in df.columns:
        s = df[c]
        v = s.dropna()
        src, tid = SOURCES[c]
        inner = s.loc[v.index[0]:v.index[-1]] if len(v) else s
        rows.append({
            "variable": c, "source": src, "identifier": tid,
            "first_valid": v.index[0].date() if len(v) else None,
            "last_valid": v.index[-1].date() if len(v) else None,
            "n_obs": len(v), "n_missing_within_span": int(inner.isna().sum()),
            "max_abs_1d_change": (round(v.diff().abs().max(), 4)
                                  if len(v) > 1 and v.dtype != bool else None),
            "frequency": "daily (US bond market trading days)",
        })
    return pd.DataFrame(rows)


# plausible ranges; anything outside is a data error, not a market move
BOUNDS = {"ust30y_nominal": (0, 20), "ust30y_real": (-5, 10), "ust10y_nominal": (0, 20),
          "ust10y_real": (-5, 10), "ust5y_nominal": (0, 20), "ust2y_nominal": (0, 20),
          "gold_usd": (100, 20000), "dxy": (50, 200), "usd_broad": (50, 200),
          "be30y": (-2, 6), "be10y": (-3, 6), "s2s30": (-4, 6), "s5s30": (-4, 6)}
# max believable 1-day move
JUMPS = {"gold_usd": 0.15, "dxy": 0.05, "usd_broad": 0.05}


def checks(df):
    out = []
    gaps = df.index.to_series().diff().dt.days
    for d, g in gaps[gaps > 5].items():
        out.append(f"CALENDAR gap of {int(g)} days ending {d.date()}")
    for c, (lo, hi) in BOUNDS.items():
        bad = df[c].dropna()
        bad = bad[(bad < lo) | (bad > hi)]
        if len(bad):
            out.append(f"RANGE {c}: {len(bad)} obs outside [{lo},{hi}], e.g. {bad.iloc[0]} on {bad.index[0].date()}")
    for c in df.columns:
        s = df[c].dropna()
        if s.dtype == bool:
            continue
        if c in JUMPS:
            j = s.pct_change().abs()
            lim, unit = JUMPS[c], "%"
        else:
            j = s.diff().abs()
            lim, unit = 1.0, "pp"
        big = j[j > lim]
        if len(big):
            out.append(f"JUMP {c}: {len(big)} moves > {lim}{unit}, largest {big.max():.3f} on {big.idxmax().date()}")
    for c in ["gold_usd", "dxy", "usd_broad"]:
        n = int(df[f"{c}_stale" if c != "gold_usd" else "gold_stale"].sum())
        out.append(f"STALE {c}: {n} carried-forward obs of {len(df)} ({n / len(df):.2%}), ffill limit 3d")
    return out


def plots(df):
    PLOTS.mkdir(parents=True, exist_ok=True)
    specs = [
        ("30y_nominal_vs_real", ["ust30y_nominal", "ust30y_real"], "US 30Y nominal vs real yield (%)"),
        ("30y_nominal_real_breakeven", ["ust30y_nominal", "ust30y_real", "be30y"], "US 30Y nominal / real / breakeven (%)"),
        ("gold", ["gold_usd"], "Gold, LBMA PM auction (USD/oz)"),
        ("dxy", ["dxy"], "US Dollar Index (DXY)"),
        ("2s30s", ["s2s30"], "US 2s30s slope (pp)"),
    ]
    for name, cols, title in specs:
        ax = df[cols].plot(figsize=(11, 4.5), title=title, lw=0.9)
        ax.grid(alpha=0.3)
        ax.set_xlabel("")
        if name == "2s30s":
            ax.axhline(0, color="k", lw=0.8)
        ax.figure.tight_layout()
        ax.figure.savefig(PLOTS / f"{name}.png", dpi=110)
        plt.close(ax.figure)


def cross_check(df):
    """Treasury official vs FRED republication - should be near-identical."""
    out = []
    for col, sid in [("ust30y_nominal", "DGS30"), ("ust30y_real", "DFII30"), ("ust10y_nominal", "DGS10"),
                     ("ust10y_real", "DFII10"), ("ust5y_nominal", "DGS5"), ("ust2y_nominal", "DGS2")]:
        d = (df[col] - fred(sid).reindex(df.index)).abs().dropna()
        out.append(f"{col} vs FRED {sid}: n={len(d)} max|diff|={d.max():.4f}pp mean={d.mean():.5f}")
    return out


def verify(df):
    """Self-check: fails loudly if the build logic breaks."""
    assert df.index.is_monotonic_increasing and df.index.is_unique, "bad index"
    assert not df.index.duplicated().any(), "duplicate dates"
    r = df.dropna(subset=["ust30y_nominal", "ust30y_real"])
    assert ((r.ust30y_nominal - r.ust30y_real - r.be30y).abs() < 1e-9).all(), "be30y mismatch"
    assert ((r.ust30y_nominal - df.loc[r.index, "ust2y_nominal"] - r.s2s30).abs() < 1e-9).all(), "s2s30 mismatch"
    assert df.ust30y_real.first_valid_index() >= pd.Timestamp("2010-01-01"), "30Y TIPS predates reintroduction"
    assert df.loc["2003":"2005", "ust30y_nominal"].notna().sum() == 0, "30Y nominal present during 2002-06 gap"
    for c, (lo, hi) in BOUNDS.items():
        s = df[c].dropna()
        assert s.between(lo, hi).all(), f"{c} out of bounds"
    assert df.index.to_series().diff().dt.days.max() <= 10, "suspiciously long calendar gap"
    rates = ["ust10y_nominal", "ust5y_nominal", "ust2y_nominal"]
    assert df[rates].notna().all(axis=1).all(), "non-trading day in master calendar"
    for c in ["gold_usd", "dxy", "usd_broad"]:
        f = df["gold_stale" if c == "gold_usd" else f"{c}_stale"]
        assert (df[c].notna() | ~f).all(), f"{c}: stale flag set on a missing value"
    print("verify: OK")


if __name__ == "__main__":
    df = build()
    PROC.mkdir(parents=True, exist_ok=True)
    df.round(6).to_csv(PROC / "daily.csv")
    a = audit(df)
    a.to_csv(ROOT / "data/audit.csv", index=False)
    plots(df)
    verify(df)

    print(f"\n=== PANEL {df.index[0].date()} -> {df.index[-1].date()}  rows={len(df)} cols={df.shape[1]}")
    print("\n=== AUDIT")
    print(a.to_string(index=False))
    print("\n=== FULL-PANEL COMMON SAMPLE")
    common = df.dropna()
    print(f"all variables non-missing: {common.index[0].date()} -> {common.index[-1].date()} ({len(common)} rows)")
    print("\n=== TREASURY vs FRED CROSS-CHECK")
    print("\n".join(cross_check(df)))
    print("\n=== DATA QUALITY FLAGS")
    print("\n".join(checks(df)) or "none")
