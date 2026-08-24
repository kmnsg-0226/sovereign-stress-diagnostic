"""Shared loaders for the experimental branch. READ-ONLY with respect to production."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(parents=True, exist_ok=True)

import stage6_monitor as s6            # noqa: E402  (read-only import)

CORE = ["RatesStress", "FXHardAssetStress", "FinancialTransmissionStress"]
RANK = {"NORMAL": 0, "WATCH": 1, "STRESS_BUILDING": 2, "SOVEREIGN_STRESS": 3}
COUNTRIES = s6.COUNTRIES

KNOWN_EVENTS = {
    "UK 2022 mini-budget": ("UK", "2022-09-23"),
    "Italy 2018 budget": ("Italy", "2018-09-27"),
    "France 2024 snap election": ("France", "2024-06-10"),
    "Germany 2025 fiscal package (control)": ("Germany", "2025-03-05"),
    "US 2026 episode": ("US", "2026-07-20"),
    "US taper tantrum 2013": ("US", "2013-05-22"),
    "US inflation selloff 2022": ("US", "2022-01-03"),
    "US COVID risk-off 2020": ("US", "2020-02-19"),
    "US reflation 2016": ("US", "2016-11-09"),
}


def load_panels():
    """Per-country frozen channel scores + monitor state. Nothing is recomputed or retuned."""
    data = s6.load_all()
    panels = {}
    for c in COUNTRIES:
        d = s6.country_panel(c, data)
        C = s6.channels(d, c)
        ch, n, st = s6.credibility(d, C)
        keep = C.OverallMarketStress.notna()
        df = C.loc[keep, CORE].copy()
        df["core"] = df[CORE].mean(axis=1)
        df["channels_fired"] = n.loc[keep]
        df["state"] = st.loc[keep]
        df["rank"] = df.state.map(RANK)
        panels[c] = df
    return panels


def global_factor(panels, cols=CORE + ["core"], how="median"):
    """Cross-country median/mean per channel per day. Contemporaneous by construction —
    it uses no future information, only other countries on the same date."""
    out = {}
    for col in cols:
        wide = pd.DataFrame({c: p[col] for c, p in panels.items()})
        out[col] = wide.median(axis=1) if how == "median" else wide.mean(axis=1)
    return pd.DataFrame(out)


def rolling_residual(y, g, win=504, minp=252):
    """Trailing-only OLS residual of y on g: y_t - (a_t + b_t * g_t), where a_t, b_t are
    estimated on the PAST `win` observations up to t-1. No full-sample fit anywhere."""
    j = pd.concat([y.rename("y"), g.rename("g")], axis=1).dropna()
    yv, gv = j.y.values, j.g.values
    n = len(j)
    res = np.full(n, np.nan)
    for i in range(minp, n):
        lo = max(0, i - win)
        ys, gs = yv[lo:i], gv[lo:i]          # strictly past
        gm, ym = gs.mean(), ys.mean()
        var = ((gs - gm) ** 2).sum()
        if var <= 0:
            continue
        b = ((gs - gm) * (ys - ym)).sum() / var
        a = ym - b * gm
        res[i] = yv[i] - (a + b * gv[i])
    return pd.Series(res, index=j.index)
