"""Phase 1: UK data layer for the Stage 4 cross-country panel.

Source: Bank of England Government Liability Curve (GLC), the UK analogue of the US
Treasury par/real curves used in Stage 1.
  nominal: glcnominalddata.zip   real (index-linked): glcrealddata.zip

IMPORTANT CONSTRUCTION DIFFERENCE (do not silently equate with the US data):
  The BoE GLC is a FITTED SPLINE ZERO-COUPON curve (Variable Roughness Penalty method).
  The US Stage 1 series are Treasury CONSTANT-MATURITY PAR yields. Levels are therefore not
  directly comparable across countries; changes and z-scores are the comparable quantities.
  The UK real curve starts at 2.5 years, so there is no 2Y real yield.
  BoE GLC 30Y exists only from 2016-01-04 (pre-2016 workbooks stop at 25y). The UK LONG-END
  ANCHOR IS THEREFORE 20Y, which has full nominal AND real coverage from 2003 - giving the
  UK a longer usable real-yield history than the US (whose 30Y TIPS start 2010-02-22).
  30Y series are retained as secondary, from 2016.

Run: python3 fetch_uk.py [--refresh]
"""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
RAW, PROC, PLOTS = ROOT / "data/raw", ROOT / "data/processed", ROOT / "plots"
REFRESH = "--refresh" in sys.argv
BOE = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves"
START = "2003-01-02"          # align with the US Stage 1 panel start

# BoE GLC spot maturities (years) -> our column names
NOMINAL_MATS = {2.0: "uk2y_nominal", 5.0: "uk5y_nominal", 10.0: "uk10y_nominal",
                20.0: "uk20y_nominal", 30.0: "uk30y_nominal"}
REAL_MATS = {5.0: "uk5y_real", 10.0: "uk10y_real", 20.0: "uk20y_real", 30.0: "uk30y_real"}

SOURCES = {
    "uk30y_nominal": ("BoE GLC nominal spot", "glcnominalddata.zip 30y"),
    "uk30y_real":    ("BoE GLC real spot", "glcrealddata.zip 30y"),
    "uk10y_nominal": ("BoE GLC nominal spot", "glcnominalddata.zip 10y"),
    "uk10y_real":    ("BoE GLC real spot", "glcrealddata.zip 10y"),
    "uk20y_nominal": ("BoE GLC nominal spot", "glcnominalddata.zip 20y"),
    "uk20y_real":    ("BoE GLC real spot", "glcrealddata.zip 20y"),
    "uk5y_nominal":  ("BoE GLC nominal spot", "glcnominalddata.zip 5y"),
    "uk5y_real":     ("BoE GLC real spot", "glcrealddata.zip 5y"),
    "uk2y_nominal":  ("BoE GLC nominal spot", "glcnominalddata.zip 2y"),
    "uk_be20y":      ("derived, PRIMARY", "uk20y_nominal - uk20y_real"),
    "uk_2s20s":      ("derived, PRIMARY", "uk20y_nominal - uk2y_nominal"),
    "uk_5s20s":      ("derived, PRIMARY", "uk20y_nominal - uk5y_nominal"),
    "uk_be30y":      ("derived, secondary (2016+)", "uk30y_nominal - uk30y_real"),
    "uk_be10y":      ("derived", "uk10y_nominal - uk10y_real"),
    "uk_2s30s":      ("derived, secondary (2016+)", "uk30y_nominal - uk2y_nominal"),
    "uk_5s30s":      ("derived, secondary (2016+)", "uk30y_nominal - uk5y_nominal"),
}


def _get(url, cache):
    if cache.exists() and not REFRESH:
        return cache.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (risk-model/0.1)"})
    with urllib.request.urlopen(req, timeout=300) as r:
        body = r.read()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(body)
    return body


def read_glc(kind, mats):
    """Parse every era workbook in a BoE GLC zip and stack the spot curve.

    Layout varies by era workbook, so nothing is hard-coded:
      * the spot-curve sheet is the one whose name starts with '4.' (older files call it
        '4. nominal spot curve' / '4.  real spot curve', newer ones '4. spot curve');
      * the maturity row is located by finding 'years' in column 0;
      * data starts at the first row after that whose column 0 parses as a date.
    """
    raw = _get(f"{BOE}/glc{kind}ddata.zip", RAW / f"glc{kind}ddata.zip")
    z = zipfile.ZipFile(io.BytesIO(raw))
    frames = []
    for name in sorted(n for n in z.namelist() if n.endswith(".xlsx")):
        blob = io.BytesIO(z.read(name))
        sheet = next(s for s in pd.ExcelFile(blob).sheet_names if s.strip().startswith("4."))
        sh = pd.read_excel(blob, sheet_name=sheet, header=None)
        hdr = next(i for i in range(12) if "year" in str(sh.iloc[i, 0]).lower())
        head = pd.to_numeric(sh.iloc[hdr, 1:], errors="coerce")
        body = sh.iloc[hdr + 1:].copy()
        idx = pd.to_datetime(body.iloc[:, 0], errors="coerce")
        body = body[idx.notna()]
        body.index = idx[idx.notna()]
        keep = {}
        for m, col in mats.items():
            hit = head.index[(head - m).abs() < 1e-6]
            if len(hit):
                keep[col] = pd.to_numeric(body[hit[0]], errors="coerce")
        if keep:
            frames.append(pd.DataFrame(keep))
    out = pd.concat(frames).sort_index()
    out = out[~out.index.duplicated(keep="last")]
    return out.dropna(how="all")


def build():
    nom = read_glc("nominal", NOMINAL_MATS)
    real = read_glc("real", REAL_MATS)
    idx = nom.loc[START:].index                       # UK gilt trading calendar
    df = nom.reindex(idx).join(real.reindex(idx))
    df["uk_be20y"] = df.uk20y_nominal - df.uk20y_real
    df["uk_2s20s"] = df.uk20y_nominal - df.uk2y_nominal
    df["uk_5s20s"] = df.uk20y_nominal - df.uk5y_nominal
    df["uk_be30y"] = df.uk30y_nominal - df.uk30y_real
    df["uk_be10y"] = df.uk10y_nominal - df.uk10y_real
    df["uk_2s30s"] = df.uk30y_nominal - df.uk2y_nominal
    df["uk_5s30s"] = df.uk30y_nominal - df.uk5y_nominal
    return df[list(SOURCES)]


def audit(df):
    rows = []
    for c in df.columns:
        v = df[c].dropna()
        src, tid = SOURCES[c]
        inner = df[c].loc[v.index[0]:v.index[-1]] if len(v) else df[c]
        rows.append({"variable": c, "source": src, "identifier": tid,
                     "first_valid": v.index[0].date() if len(v) else None,
                     "last_valid": v.index[-1].date() if len(v) else None,
                     "n_obs": len(v), "n_missing_within_span": int(inner.isna().sum()),
                     "max_abs_1d_change": round(v.diff().abs().max(), 4) if len(v) > 1 else None,
                     "frequency": "daily (UK gilt trading days)"})
    return pd.DataFrame(rows)


# UK nominal gilt yields were NEGATIVE on 186 days in 2020-21 and real yields reached
# -4.1%, so US-style positive-only bounds do not apply here.
BOUNDS = {"uk30y_nominal": (-2, 20), "uk30y_real": (-6, 10), "uk10y_nominal": (-2, 20),
          "uk10y_real": (-6, 10), "uk20y_nominal": (-2, 20), "uk20y_real": (-6, 10),
          "uk5y_nominal": (-2, 20), "uk5y_real": (-6, 10), "uk2y_nominal": (-2, 20),
          "uk_be20y": (0, 8), "uk_be30y": (0, 8), "uk_be10y": (0, 8),
          "uk_2s20s": (-5, 6), "uk_5s20s": (-5, 6), "uk_2s30s": (-5, 6), "uk_5s30s": (-5, 6)}


def cross_check(df):
    """Reconcile against an independent public source: FRED's monthly UK long-term rate."""
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=IRLTLT01GBM156N&cosd=2003-01-01"
    raw = _get(url, RAW / "fred_IRLTLT01GBM156N.csv")
    f = pd.read_csv(io.BytesIO(raw), parse_dates=["observation_date"], index_col="observation_date")
    f = pd.to_numeric(f.iloc[:, 0], errors="coerce").dropna()
    boe_m = df.uk10y_nominal.resample("MS").mean()
    j = pd.concat([boe_m.rename("boe_10y"), f.rename("fred_10y")], axis=1).dropna()
    d = (j.boe_10y - j.fred_10y)
    return {"n_months": len(j), "corr": j.boe_10y.corr(j.fred_10y),
            "mean_diff_pp": d.mean(), "max_abs_diff_pp": d.abs().max()}


def verify(df, xc):
    assert df.index.is_monotonic_increasing and df.index.is_unique, "bad index"
    r = df.dropna(subset=["uk20y_nominal", "uk20y_real"])
    assert ((r.uk20y_nominal - r.uk20y_real - r.uk_be20y).abs() < 1e-9).all(), "be20y mismatch"
    assert df.uk30y_nominal.first_valid_index() >= pd.Timestamp("2016-01-01"), \
        "BoE 30Y should not predate 2016"
    assert df.uk20y_real.first_valid_index() <= pd.Timestamp("2003-01-31"), \
        "UK 20Y real should cover the full sample"
    for c, (lo, hi) in BOUNDS.items():
        s = df[c].dropna()
        assert s.between(lo, hi).all(), f"{c} outside [{lo},{hi}]"
    assert df.index.to_series().diff().dt.days.max() <= 12, "suspicious calendar gap"
    assert "uk2y_real" not in df.columns, "UK real curve starts at 2.5y - no 2Y real exists"
    # the gilt crisis must be present and visible
    sep22 = df.loc["2022-09-01":"2022-10-31", "uk20y_nominal"]
    assert sep22.max() - sep22.min() > 1.0, "Sep-2022 gilt crisis missing from the data"
    assert xc["corr"] > 0.98, f"BoE vs FRED reconciliation failed (corr={xc['corr']:.3f})"
    print("verify: OK  (identities hold, bounds clean, Sep-2022 present, FRED reconciled)")


def plots(df):
    PLOTS.mkdir(parents=True, exist_ok=True)
    specs = [("uk_20y_nominal_vs_real", ["uk20y_nominal", "uk20y_real"],
              "UK 20Y nominal vs real (%)  [20Y = UK long anchor; 30Y only from 2016]"),
             ("uk_20y_breakeven", ["uk20y_nominal", "uk20y_real", "uk_be20y"],
              "UK 20Y nominal / real / breakeven (%)"),
             ("uk_2s20s", ["uk_2s20s"], "UK 2s20s slope (pp)")]
    for name, cols, title in specs:
        ax = df[cols].plot(figsize=(11, 4.4), lw=.9, title=title)
        ax.grid(alpha=.3); ax.set_xlabel("")
        ax.axvline(pd.Timestamp("2022-09-23"), color="red", ls="--", lw=1)
        ax.annotate("mini-budget", (pd.Timestamp("2022-09-23"), ax.get_ylim()[1] * .92),
                    color="red", fontsize=8, rotation=90, va="top")
        ax.figure.tight_layout(); ax.figure.savefig(PLOTS / f"stage4_{name}.png", dpi=110)
        plt.close(ax.figure)


if __name__ == "__main__":
    df = build()
    PROC.mkdir(parents=True, exist_ok=True)
    df.round(6).to_csv(PROC / "uk_daily.csv")
    a = audit(df)
    a.to_csv(PROC / "uk_audit.csv", index=False)
    xc = cross_check(df)
    plots(df)
    verify(df, xc)
    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(f"\n=== UK PANEL {df.index[0].date()} -> {df.index[-1].date()}  rows={len(df)}")
    print("\n=== AUDIT")
    print(a.to_string(index=False))
    print(f"\n=== RECONCILIATION vs FRED IRLTLT01GBM156N (monthly UK 10Y)")
    print(f"  n={xc['n_months']} months  corr={xc['corr']:.4f}  "
          f"mean diff={xc['mean_diff_pp']:+.4f}pp  max|diff|={xc['max_abs_diff_pp']:.4f}pp")
    print("  (BoE is a fitted zero-coupon spline; FRED/OECD is a par benchmark yield -")
    print("   a small persistent level gap is expected and is NOT an error.)")
    print("\n=== SEP-2022 GILT CRISIS")
    w = df.loc["2022-09-19":"2022-10-14", ["uk20y_nominal", "uk20y_real", "uk_be20y", "uk_2s20s"]]
    print(w.round(2).to_string())
