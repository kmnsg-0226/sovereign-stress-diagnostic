# Experimental branch — escalation early-warning feasibility

**Isolated from production.** Nothing here modifies `stage5_countries.py`,
`stage6_monitor.py`, `stage7_conditions.py`, `update_live.py` or `dashboard.py`. Verified by
`freeze_check.py`: SHA-256 digests of all production code and outputs are **identical**
before and after (`outputs/freeze_before.txt` vs `outputs/freeze_after.txt`).

## Target (uses the frozen production state machine, never redefined)

```
y_h = 1  if state_t ∈ {NORMAL, WATCH, STRESS_BUILDING}
         and max(rank) over t+1 … t+h reaches SOVEREIGN_STRESS
```
Rows already in SOVEREIGN_STRESS are dropped (at-risk set only — hazard framing).

Sample: 33,295 at-risk country-days, 6 countries. Escalations: 1,475 (h=5, 4.43%),
2,563 (h=10, 7.70%), 4,490 (h=20, 13.49%). 213 independent episodes overall.

## Evaluation

Purged walk-forward by calendar year from 2012. Any training row whose h-day label window
overlaps the test year is dropped. No random K-fold, no shuffling.

## Verdict: **B — WEAK / RESEARCH ONLY**

Ranking ability is real and generalises, but **every feature the experiment added made
prediction worse**, the central hypothesis failed, and the output is not deployable.

---

## Final conditional test — verdict: **CLOSED**

`conditional_incremental_test.py`, `conditional_loeo_holdout.py`.
Does excess stress add information *after conditioning on raw stress*?

**ΔPR-AUC (M1 = raw + excess, vs M0 = raw), identical test rows, 95% block-bootstrap CI:**

| h | M0 PR-AUC | M1 PR-AUC | ΔPR-AUC | 95% CI | ΔBrier |
|---|---|---|---|---|---|
| 5 | 0.3157 | 0.3129 | **−0.0029** | [−0.0139, +0.0056] | −0.0002 |
| 10 | 0.3402 | 0.3399 | **−0.0003** | [−0.0082, +0.0065] | −0.0005 |
| 20 | 0.3338 | 0.3362 | **+0.0024** | [−0.0021, +0.0077] | −0.0004 |

Every CI straddles zero; Brier deteriorates slightly at all three horizons. M2
(channel-level excess) is worse still. The FWL residual test reproduces the same deltas,
confirming excess is largely **repackaged raw stress**.

**Leave-one-event-out:** ΔPR = 0.0000 (UK 2022), −0.0035 (Italy 2018), 0.0000 (US 2026).
**Country holdout:** M1 beats M0 in **2 of 6** countries, all |Δ| < 0.007.
**Robustness:** sign flips between neutralisation definitions (h=20: median +0.0024 vs
rolling-residual −0.0097). **Secondary non-threshold outcome:** −0.0011 / +0.0016 / −0.0019.

**Coefficients:** `beta_excess` is positive in 100% of folds at h=5/10 but ~11× smaller than
`beta_raw` (0.149 vs 1.652 at h=5) and ≈0 at h=20 (0.015, positive in only 60% of folds).

### The one real finding, and why it does not rescue the branch

Matched raw-stress bands (h=10) — same raw stress, high vs low excess:

| raw band | low excess | high excess | diff |
|---|---|---|---|
| 40–50 | 3.50% | 2.81% | **−0.69pp** (wrong sign) |
| 50–60 | 6.04% | 6.49% | +0.45pp (within CI) |
| 60–70 | 11.71% | 14.29% | **+2.57pp** |
| 70–80 | 21.43% | 27.50% | **+6.07pp** (CIs non-overlapping) |

There **is** a genuine conditional effect at high stress: among already-stressed country-days,
higher country-specific excess escalates materially more often. But it appears only in the top
two bands (~8,200 of 21,199 observations), reverses sign in the lowest band, and is too
localised to move any aggregate OOS metric. It is economically interesting and
forecasting-irrelevant.

Per §16: ΔPR-AUC negligible, country holdout collapses, not robust to definition → **the
forecasting branch is closed.** No production integration is justified.
