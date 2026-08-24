"""Phase 0: power analysis. Gate for the Stage 4 cross-country panel.

Question: with the episode counts a cross-country panel can realistically deliver, what is
the smallest effect we could actually detect? If the minimum detectable effect (MDE) is
larger than plausible effect sizes, the panel cannot answer the question and we stop.

This uses the REAL dispersion of forward returns at real episode dates - no assumed sigma.
"""
import numpy as np
import pandas as pd
from scipy.stats import norm

import stage2 as s2
import stage3 as s3
import stage3b as s3b

ALPHA, POWER = 0.05, 0.80
ASSETS = ["GDX-SPY", "SLV-SPY", "VNQ-SPY", "XHB-SPY", "XLU-SPY", "EFA-SPY", "QQQ-SPY"]
SPACING = 20            # frozen Stage 2 episode separation, in trading days
SCENARIOS = {"US only (actual)": 48, "US+UK (Tier 1)": 110,
             "US+UK+JP+EA (all tiers)": 190, "hypothetical 2x": 380}


def overlap_inflation(h, spacing=SPACING):
    """Variance inflation for h-day forward windows sampled every `spacing` days.

    Non-overlapping if h <= spacing. Otherwise adjacent events share (h - spacing) days;
    the standard Newey-West style factor for m overlapping blocks is ~m for the mean's
    variance, so effective n falls by roughly h/spacing.
    """
    return max(1.0, h / spacing)


def main():
    df = s2.load()
    df = df[df.index <= s3.CUTOFF]
    _, sc = s2.score(s2.zscores(s2.features(df)), s2.SPECS["primary"])
    pct = s2.trailing_pct(sc)
    px = s3.load_prices()
    sig = sc.dropna().index.intersection(px.index)
    F = s3b.forwards(px, sig, ASSETS)
    eps = s3b.episodes_at(pct, sig, 80, 20)

    z = norm.ppf(1 - ALPHA / 2) + norm.ppf(POWER)
    zf = norm.ppf(1 - 0.01 / 2) + norm.ppf(POWER)   # FDR-ish: alpha 0.01 stand-in

    rows = []
    for a in ASSETS:
        for h in (20, 60):
            x = F[h][a].reindex(eps).dropna() * 100
            sd = x.std(ddof=1)
            vif = overlap_inflation(h)
            for name, n in SCENARIOS.items():
                n_eff = n / vif
                rows.append({"asset": a, "h": h, "scenario": name, "n": n,
                             "n_effective": n_eff, "sd_%": sd,
                             "MDE_pp_a05": z * sd / np.sqrt(n_eff),
                             "MDE_pp_a01": zf * sd / np.sqrt(n_eff)})
    R = pd.DataFrame(rows)
    R.round(3).to_csv("data/processed/stage4_power.csv", index=False)

    pd.set_option("display.width", 220, "display.max_rows", 200)
    print(f"PHASE 0 - POWER ANALYSIS  (alpha={ALPHA}, power={POWER}, two-sided)")
    print(f"Dispersion measured on {len(eps)} real US episodes; overlap inflation = h/{SPACING}\n")
    piv = R.pivot_table(index=["asset", "h"], columns="scenario", values="MDE_pp_a05")
    piv = piv[list(SCENARIOS)]
    print("Minimum detectable effect (pp), alpha=0.05:")
    print(piv.round(2).to_string())
    print("\nSame at alpha=0.01 (crude stand-in for FDR across ~20-30 tests):")
    print(R.pivot_table(index=["asset", "h"], columns="scenario",
                        values="MDE_pp_a01")[list(SCENARIOS)].round(2).to_string())

    # Benchmarks: effect sizes actually observed in Stage 3/3.5
    obs = {("GDX-SPY", 60): 10.90, ("GDX-SPY", 20): 5.66, ("VNQ-SPY", 60): -2.17,
           ("VNQ-SPY", 20): -1.11, ("XLU-SPY", 60): -0.35, ("EFA-SPY", 60): -0.47}
    print("\nObserved Stage 3/3.5 effects vs MDE under the realistic panel (US+UK+JP+EA):")
    lines = []
    for (a, h), v in obs.items():
        m = R[(R.asset == a) & (R.h == h) & (R.scenario == "US+UK+JP+EA (all tiers)")].MDE_pp_a05.iloc[0]
        lines.append({"asset": a, "h": h, "observed_pp": v, "MDE_pp": round(m, 2),
                      "detectable": abs(v) > m})
    print(pd.DataFrame(lines).to_string(index=False))

    med = piv["US+UK+JP+EA (all tiers)"].median()
    med20 = piv.xs(20, level="h")["US+UK+JP+EA (all tiers)"].median()
    print(f"\nMedian MDE across targets, realistic panel: {med:.2f}pp (all horizons), "
          f"{med20:.2f}pp (20D only)")
    print(f"GATE (scope: proceed only if MDE < 2pp): "
          f"{'PASS at 20D' if med20 < 2 else 'FAIL at 20D'}; "
          f"{'PASS overall' if med < 2 else 'FAIL overall'}")


if __name__ == "__main__":
    main()
