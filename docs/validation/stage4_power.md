# Phase 0 — power analysis (Stage 4 gate)

`stage4_power.py` → `data/processed/stage4_power.csv`. Run 2026-08-20.

Dispersion is measured on the **48 real US episodes**, not an assumed sigma. Overlap
inflation = h / 20 (episodes are spaced 20 trading days, so 60D windows overlap ~3×).
α = 0.05, power = 0.80, two-sided.

## Minimum detectable effect (pp)

| Target | US only (48) | US+UK (110) | All tiers (190) |
|---|---|---|---|
| GDX-SPY 20D | 4.03 | 2.66 | **2.02** |
| GDX-SPY 60D | 12.23 | 8.08 | 6.15 |
| SLV-SPY 20D | 3.91 | 2.58 | 1.96 |
| VNQ-SPY 20D | 1.53 | 1.01 | **0.77** |
| VNQ-SPY 60D | 4.18 | 2.76 | 2.10 |
| EFA-SPY 20D | 1.09 | 0.72 | 0.55 |
| QQQ-SPY 20D | 0.82 | 0.54 | 0.41 |

Median MDE, realistic panel: **1.81pp** across horizons, **0.90pp** at 20D.

## Gate: PASS

Scope required MDE < 2pp. The panel achieves 0.90pp at 20D and 1.81pp overall.

## Two findings that reshape Phase 1+

1. **The original study was underpowered for its own headline.** US-only MDE for `GDX-SPY`
   60D is **12.23pp**; the Stage 3.5 result was **+10.90pp**. It sat *below the detection
   threshold of its own design* — so the Stage 3C null is what an honest test had to
   return, and this corroborates it independently of the FDR and OOS evidence.
2. **Power is a horizon problem, not only a sample-size problem.** At 20D the panel is
   well-powered (0.41–2.02pp). At 60D the precious metals remain hopeless even pooled
   (GDX 6.15pp, SLV 4.89pp) because their dispersion is enormous.

**Design consequence:** make **20D the primary horizon** for Stage 4. Report 60D
descriptively but do not draw conclusions about GDX/SLV at 60D — no achievable free-data
sample supports them. This also favours the scope's recommendation to target **risk
(volatility, correlation regime)** rather than returns, since those have far lower
dispersion and correspondingly better power.
