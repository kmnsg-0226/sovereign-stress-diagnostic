"""Phase 3: the September 2022 UK gilt crisis - descriptive case study.

This is NOT a hypothesis test. n = 1. Its purpose is to document the one modern episode in
which fiscal policy unambiguously repriced a sovereign curve, to show the mechanism the
whole project was built to detect, and then to ask the harder question:

    the purified score DID fire before the crisis - does that make it useful?

The answer is developed by placing the crisis response inside the distribution of all other
UK episodes, where the average effect is indistinguishable from zero (Phase 2).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stage4_score as s4

ROOT = Path(__file__).parent
PROC, PLOTS = ROOT / "data/processed", ROOT / "plots"

TIMELINE = [
    ("2022-09-15", "purified fiscal score crosses its 80th percentile - episode flagged"),
    ("2022-09-22", "BoE hikes 50bp; gilt sell-off already under way"),
    ("2022-09-23", "'Growth Plan' mini-budget: ~GBP45bn unfunded tax cuts, no OBR forecast"),
    ("2022-09-26", "sterling hits an all-time low vs USD intraday"),
    ("2022-09-28", "BoE emergency long-gilt purchases to halt the LDI collateral spiral"),
    ("2022-10-11", "long-gilt yields peak; BoE widens intervention"),
    ("2022-10-14", "Chancellor Kwarteng dismissed; corporation-tax rise restored"),
    ("2022-10-17", "Hunt reverses substantially all mini-budget measures"),
    ("2022-10-20", "Prime Minister Truss resigns"),
]

WIN = ("2022-09-01", "2022-11-30")
CRISIS = ("2022-09-20", "2022-10-11")     # pre-mini-budget close -> yield peak


def main():
    pd.set_option("display.width", 230, "display.max_columns", 30)
    uk = s4.uk_panel()
    comp, sc, pct = s4.purified_score(uk.nom20, uk.real20, uk.y2, uk.y5)
    px = s4.load_assets({t for p in s4.UK_ASSETS.values() for t in p if t}, "yahoo_uk_stage4.csv")
    idx = sc.dropna().index.intersection(px.index)
    eps = s4.episodes(pct, idx)
    F = s4.forwards(px, s4.UK_ASSETS, idx)

    print(f"\n{'='*112}\nPHASE 3 - SEPTEMBER 2022 UK GILT CRISIS (descriptive; n=1, not evidence)"
          f"\n{'='*112}\n")
    for d, ev in TIMELINE:
        print(f"  {d}   {ev}")

    a, b = CRISIS
    r = uk.loc[a:b]
    be = r.nom20 - r.real20
    print(f"\n[MECHANISM] 20Y curve, {a} -> {b} ({len(r)} sessions)")
    mech = pd.DataFrame({
        "start_%": [r.nom20.iloc[0], r.real20.iloc[0], be.iloc[0], (r.nom20 - r.y2).iloc[0]],
        "end_%": [r.nom20.iloc[-1], r.real20.iloc[-1], be.iloc[-1], (r.nom20 - r.y2).iloc[-1]],
    }, index=["20Y nominal", "20Y real", "20Y breakeven", "2s20s slope"])
    mech["move_bp"] = (mech["end_%"] - mech["start_%"]) * 100
    print(mech.round(3).to_string())
    print("  -> the REAL yield did the work and the BREAKEVEN FELL: a fiscal/real-risk shock,")
    print("     not an inflation shock. This is the exact signature the project set out to find.")

    print(f"\n[DOWNSTREAM] realised asset moves over the same window")
    rows = []
    for name, (t1, t2) in s4.UK_ASSETS.items():
        w = px.loc[a:b]
        ra = w[t1].iloc[-1] / w[t1].iloc[0] - 1
        rows.append({"series": name, "ticker": t1, "abs_%": ra * 100,
                     "vs_equity_pp": (ra - (w[t2].iloc[-1] / w[t2].iloc[0] - 1)) * 100 if t2 else np.nan})
    print(pd.DataFrame(rows).round(2).to_string(index=False))

    # Did the flagged episode's forward window capture the crisis, and how extreme was it?
    ev22 = [d for d in eps if pd.Timestamp("2022-09-01") <= d <= pd.Timestamp("2022-10-31")]
    print(f"\n[THE HARD QUESTION] the score flagged {[str(d.date()) for d in ev22]} - "
          f"before the mini-budget.")
    print("  Its 20D forward window (entry t+1) therefore spans the crisis. How extreme was the")
    print("  realised outcome relative to every other UK episode?\n")
    d0 = ev22[0]
    out = []
    for h in (20, 60):
        for c in F[h].columns:
            dist = F[h][c].reindex(eps).dropna() * 100
            v = F[h][c].get(d0, np.nan) * 100
            if np.isnan(v) or len(dist) < 10:
                continue
            out.append({"asset": c, "h": h, "crisis_%": v, "episode_mean_%": dist.mean(),
                        "episode_sd_%": dist.std(), "pctile_of_episodes": (dist < v).mean() * 100,
                        "z_vs_episodes": (v - dist.mean()) / dist.std()})
    O = pd.DataFrame(out)
    print(O.round(2).to_string(index=False))
    O.round(4).to_csv(PROC / "stage4_case_study.csv", index=False)

    print(f"\n  Score percentile on {d0.date()}: {pct.get(d0):.1f}   "
          f"peak during crisis: {pct.loc['2022-09-15':'2022-10-31'].max():.1f}")

    # plot
    fig, ax = plt.subplots(3, 1, figsize=(11.5, 9), sharex=True)
    w = uk.loc[WIN[0]:WIN[1]]
    ax[0].plot(w.index, w.nom20, label="20Y nominal", lw=1.4)
    ax[0].plot(w.index, w.real20, label="20Y real", lw=1.4)
    ax[0].plot(w.index, w.nom20 - w.real20, label="20Y breakeven", lw=1.4)
    ax[0].set_ylabel("%"); ax[0].legend(fontsize=8); ax[0].set_title("UK 20Y curve through the gilt crisis")
    p2 = pct.loc[WIN[0]:WIN[1]]
    ax[1].plot(p2.index, p2, color="#444", lw=1.3)
    ax[1].axhline(80, color="orange", ls="--", lw=1); ax[1].set_ylim(0, 100)
    ax[1].set_ylabel("pctile"); ax[1].set_title("Purified fiscal score - trailing percentile")
    pw = px.loc[WIN[0]:WIN[1], ["IGLT.L", "IUKP.L", "ISF.L", "GBPUSD=X"]].dropna(how="all")
    pw = pw / pw.iloc[0] * 100
    # plain matplotlib on every panel: mixing pandas .plot with raw axes under sharex
    # switches the x-unit converter and silently blanks the other panels
    for c in pw.columns:
        ax[2].plot(pw.index, pw[c], lw=1.3, label=c)
    ax[2].legend(fontsize=8)
    ax[2].set_ylabel("=100 at 1 Sep"); ax[2].set_title("Downstream assets (normalised)")
    for a_ in ax:
        a_.grid(alpha=.3)
        for d, _ in TIMELINE[2:3] + TIMELINE[5:6]:
            a_.axvline(pd.Timestamp(d), color="red", ls="--", lw=1)
    fig.tight_layout(); fig.savefig(PLOTS / "stage4_gilt_crisis.png", dpi=110); plt.close(fig)
    print(f"\nWrote stage4_case_study.csv and stage4_gilt_crisis.png")


if __name__ == "__main__":
    main()
