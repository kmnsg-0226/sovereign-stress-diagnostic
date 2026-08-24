"""Phase A: does global-neutralisation separate country-specific sovereign stress from
global macro shocks? Descriptive comparison only — no tuning against crisis labels."""
import numpy as np
import pandas as pd

from common import CORE, COUNTRIES, KNOWN_EVENTS, OUT, global_factor, load_panels, rolling_residual


def build(panels):
    G = global_factor(panels)
    feats = {}
    for c, p in panels.items():
        f = pd.DataFrame(index=p.index)
        f["raw_core"] = p["core"]
        f["excess_median"] = p["core"] - G["core"].reindex(p.index)
        f["excess_resid"] = rolling_residual(p["core"], G["core"].reindex(p.index)).reindex(p.index)
        for ch in CORE:
            f[f"excess_{ch}"] = p[ch] - G[ch].reindex(p.index)
        f["channels_fired"] = p.channels_fired
        f["rank"] = p["rank"]
        feats[c] = f
    return feats, G


def around(feats, country, date, pre=20, post=20):
    f = feats[country]
    idx = f.index
    t = idx[idx <= pd.Timestamp(date)]
    if len(t) == 0:
        return None
    i = idx.get_loc(t[-1])
    a, b = max(0, i - pre), min(len(idx) - 1, i + post)
    seg = f.iloc[a:b + 1]
    return {"pre_raw": seg.raw_core.iloc[:pre + 1].max(),
            "post_raw": seg.raw_core.iloc[pre:].max(),
            "pre_excess_med": seg.excess_median.iloc[:pre + 1].max(),
            "post_excess_med": seg.excess_median.iloc[pre:].max(),
            "pre_excess_res": seg.excess_resid.iloc[:pre + 1].max(),
            "post_excess_res": seg.excess_resid.iloc[pre:].max()}


def main():
    pd.set_option("display.width", 220, "display.max_columns", 30)
    panels = load_panels()
    feats, G = build(panels)
    rows = []
    for name, (c, dte) in KNOWN_EVENTS.items():
        r = around(feats, c, dte)
        if r:
            rows.append({"event": name, "country": c, "date": dte, **{k: round(v, 1) for k, v in r.items()}})
    T = pd.DataFrame(rows).set_index("event")
    T["raw_lift"] = (T.post_raw - T.pre_raw).round(1)
    T["excess_med_lift"] = (T.post_excess_med - T.pre_excess_med).round(1)
    T["excess_res_lift"] = (T.post_excess_res - T.pre_excess_res).round(1)
    T.to_csv(OUT / "global_neutral_comparison.csv")
    print("PHASE A — 20 sessions BEFORE vs 20 sessions AFTER each known date (max of window)\n")
    print(T[["country", "pre_raw", "post_raw", "raw_lift", "pre_excess_med", "post_excess_med",
             "excess_med_lift", "pre_excess_res", "post_excess_res", "excess_res_lift"]].to_string())
    print("\nStability (std of daily change, pooled across countries):")
    st = {k: float(np.nanmean([feats[c][k].diff().std() for c in COUNTRIES]))
          for k in ["raw_core", "excess_median", "excess_resid"]}
    print("  " + "  ".join(f"{k}={v:.2f}" for k, v in st.items()))
    print("\nCoverage (non-null share):")
    cov = {k: float(np.nanmean([feats[c][k].notna().mean() for c in COUNTRIES]))
           for k in ["raw_core", "excess_median", "excess_resid"]}
    print("  " + "  ".join(f"{k}={v:.1%}" for k, v in cov.items()))
    return feats, G


if __name__ == "__main__":
    main()
