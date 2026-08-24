# Systematic macro: US fiscal / long-duration risk regime

**Stage 1 only — data collection and audit.** No regime score, no event studies, no
forecasting, no strategy.

## Run

```bash
pip install pandas matplotlib yfinance     # everything else is stdlib
python3 fetch_data.py                      # add --refresh to bypass the raw cache
```

Outputs:

| Path | Contents |
|---|---|
| `data/processed/daily.csv` | clean aligned daily panel, 13 variables |
| `data/audit.csv` | per-variable source, identifier, coverage, missing counts |
| `data/raw/` | verbatim source downloads (cache, gitignored) |
| `plots/*.png` | the five required charts |

`fetch_data.py` ends with `verify()`, a set of assertions over the built panel
(index monotonic/unique, derived variables reproduce from their inputs, no value
outside plausible bounds, no non-trading day in the calendar, no lookahead in
alignment). It raises if the build logic breaks.

## Data sources

| Variable | Source | Identifier | Notes |
|---|---|---|---|
| `ust30y_nominal` | US Treasury | par yield curve, `30 Yr` | official |
| `ust30y_real` | US Treasury | real yield curve, `30 YR` | official |
| `ust10y_nominal` | US Treasury | par yield curve, `10 Yr` | official |
| `ust10y_real` | US Treasury | real yield curve, `10 YR` | official |
| `ust5y_nominal` | US Treasury | par yield curve, `5 Yr` | official |
| `ust2y_nominal` | US Treasury | par yield curve, `2 Yr` | official |
| `gold_usd` | LBMA | `gold_pm.json`, PM auction USD/oz | official benchmark |
| `dxy` | Yahoo Finance | `DX-Y.NYB` | ICE DXY, unofficial API |
| `usd_broad` | FRED | `DTWEXBGS` | official, broad USD — cross-check |

Derived: `be30y = ust30y_nominal - ust30y_real`, `be10y = ust10y_nominal - ust10y_real`,
`s2s30 = ust30y_nominal - ust2y_nominal`, `s5s30 = ust30y_nominal - ust5y_nominal`.

Yields and spreads are in percent / percentage points, gold in USD per troy ounce,
DXY and `usd_broad` in index points.

Treasury values are cross-checked against FRED's republication (`DGS30`, `DFII30`,
`DGS10`, `DFII10`, `DGS5`, `DGS2`) on every run. Current agreement: max absolute
difference 0.0000pp on all six series.

## Coverage

Panel runs 2003-01-02 → 2026-08-18, 5,911 rows, on the US bond-market trading
calendar. **The sample where every variable is simultaneously present is
2010-02-22 → 2026-08-18 (4,126 rows)**, bound by the 30Y TIPS series.

## Limitations

1. **30Y real yields start 2010-02-22.** Treasury suspended 30Y TIPS issuance in 2001
   and only reintroduced it in February 2010, so no 30Y real yield or 30Y breakeven
   exists before that date. This is a hard limit of the instrument, not of the source —
   the requested 2004/2005 start is unattainable for `ust30y_real` / `be30y`.
2. **30Y nominal has a structural gap 2002-02-18 → 2006-02-08.** The 30Y bond was
   discontinued over that window, so `ust30y_nominal`, `s2s30` and `s5s30` are empty
   from the panel start until 2006-02-09. The gap is left as `NaN`, not interpolated.
3. **Breakevens are par-yield differences,** not zero-coupon breakevens. Treasury
   publishes a par real curve; the difference of two par yields approximates but does
   not equal true zero-coupon inflation compensation. For coupon-effect-free series,
   Stage 2 would need the Fed's TIPS zero-coupon dataset (Gürkaynak–Sack–Wright).
4. **Observation times are not synchronous.** Treasury par yields are struck around
   15:30 ET; the LBMA gold PM auction is ~15:00 London (10:00 ET); the DXY daily bar
   closes later still. Same-day cross-asset moves therefore span different windows —
   material for any event study, and something Stage 2 must handle explicitly.
5. **DXY comes from an unofficial API.** ICE licenses the real DXY, so no free official
   feed exists. Yahoo's `DX-Y.NYB` is the true index but the endpoint is unsupported and
   can break. `usd_broad` (FRED `DTWEXBGS`, official, Fed-published) is carried alongside
   as a documented fallback; it is a *different* index — broad trade-weighted against 26
   currencies vs DXY's 6 developed-market currencies, and it starts 2006-01-03.
6. **Short forward-fill on price series.** Gold, DXY and `usd_broad` are reindexed onto
   the US bond-market calendar with a forward-fill capped at 3 business days, covering
   days when London or the Fed did not publish but the Treasury market traded. Carried
   values: gold 196, DXY 83, `usd_broad` 33 of 5,911 rows. The fill is strictly
   backward-looking and asserted as such; longer gaps stay `NaN`.
7. **`usd_broad` has one gap inside its span** (2010-02-11) exceeding the 3-day fill
   limit. Left as `NaN`.
8. **FRED's LBMA gold series was withdrawn** (`GOLDAMGBD228NLBM`/`GOLDPMGBD228NLBM` now
   return 404), which is why gold is pulled from LBMA directly.
9. Data is as-published, i.e. the current vintage. These series are essentially never
   revised, but the panel is not a point-in-time snapshot.

---

# Stage 2 — features, transparent regimes, historical diagnostics

`stage2.py` reads `data/processed/daily.csv` and writes `data/processed/features.csv`,
`data/processed/regimes.csv` and `plots/stage2_*.png`. Diagnostics only: no ML, no
forward returns, no event study, no backtest, no weight or threshold optimisation.

## Timing convention (anti-leakage)

Every feature, z-score, score and regime flag dated `t` is built from information up to
and including the close of day `t`, and is treated as **known only after day `t` is
complete**. The earliest usable forward return for a signal at `t` therefore **starts at
`t+1`** — never same-day close-to-close. All transforms are backward-looking (trailing
diffs, `rolling(252)` moments, `expanding().rank(pct=True)`), and `verify()` proves this by
rebuilding the score on truncated history at three dates and asserting the values are
unchanged to 1e-9.

## Features

Trailing 5/20/60-day changes for 30Y nominal, 30Y real, 30Y breakeven, 10Y real, 10Y
breakeven, 2s30s, 5s30s, 2s10s (basis points) and gold, DXY, broad USD (log returns, %).
Each is z-scored on a trailing 252-day window with a 126-observation minimum. **No
full-sample normalisation is used anywhere.**

Caveat: 252 overlapping 20-day changes contain only ~12 independent observations, so the
z-scores are noisier than the window length implies.

## Fiscal Risk Score

Equal weight, no optimisation:

```
FRS = z(Δ 30Y real) + z(gold return) − z(DXY return) + z(Δ 2s30s)
```

`NaN` unless all four components exist (no partial sums), then mapped to a trailing
**expanding** percentile with a 252-observation minimum. Variants: `v_5s30s`,
`v_broadusd`, `v_10yreal`, and `v_longhist` (10Y real + 2s10s), which is the genuine
2003-start robustness sample — `2s30s` needs the 30Y nominal that does not exist
2002-02 → 2006-02.

## Rule-based regimes

Directional: all four signed components positive. Stricter gates require each component
to exceed its own **expanding** 60/70/80/90th percentile, so every day is judged only
against history available at that date.

## Inflation vs real-risk decomposition

Because `be30y ≡ ust30y_nominal − ust30y_real`, over any horizon
`Δnominal ≡ Δreal + Δbreakeven` **exactly, with no residual**. Among days where
`Δnominal ≥ min_rise_bp`, a day is `real_driven` if `Δreal/Δnominal ≥ θ`,
`inflation_driven` if `Δbe/Δnominal ≥ θ`, else `mixed`. The full θ × `min_rise_bp`
sensitivity grid is printed rather than a single chosen threshold.

## Stale-data handling

A 20-day change is a function of exactly two observations, `t` and `t−20`, so a
carried-forward value in the middle of the window cannot affect it. Staleness is
therefore tested at the endpoints; the window-based figure is reported alongside only to
show how misleading it is.

---

# Stage 3 — downstream asset event study

`stage3.py` imports `stage2.py` unchanged, so the score weights, windows and thresholds
cannot drift. Diagnostics only: no ML, no portfolio, no threshold or weight optimisation.

## Data

Yahoo Finance daily closes, auto-adjusted for splits and dividends (`auto_adjust=True`) —
dividend adjustment matters because VNQ and XLU yield far more than SPY, so unadjusted
relative returns would be biased. Cached in `data/raw/yahoo_assets.csv`.

| Asset | Inception | Note |
|---|---|---|
| SPY, QQQ, EFA, XLU | 1993–2001 | full coverage of the score sample |
| VNQ, XHB, ITB, GDX, SLV | 2004-09 – 2006-05 | full coverage |
| **XLRE** | 2015-10-08 | **no pre-2015 history** — VNQ carries the REIT record |
| **BTC-USD** | 2014-09-17 | secondary; excluded from the common sample |

All assets are sampled on **SPY's trading calendar**. BTC trades 7 days a week, and leaving
its weekend rows in the union index made `shift(-h)` count calendar rows instead of trading
days — a bug caught by the coverage check (SPY had only 3,223 of 3,974 valid 20D forwards
instead of 3,953). BTC weekend moves are embedded in the next session's observation.

7 signal days are dropped because the bond market was open while the equity market was not.

## Timing

`fwd_h(t) = P(t+1+h) / P(t+1) − 1`. Entry is the close *after* the signal day; no same-day
close-to-close return is used. `verify()` reproduces a forward return by hand from the raw
price array and separately asserts that a same-day return does **not** match it.

## Sample censoring

All data is truncated at **2026-08-18**. The 2026-08-19 Treasury buyback announcement and
everything after it is excluded and reserved as a live out-of-sample policy period.

## Inference

Overlapping windows are never treated as independent. Three layers are reported:

1. **Independent events (primary)** — one event per episode, episodes ≥20 trading days
   apart, plus a strict variant spaced ≥ h+1 days so 60D windows cannot overlap either.
2. **Newey–West** t-statistics and **circular block bootstrap** CIs for the full
   overlapping regime samples, which are labelled as such.
3. **Permutation test vs unconditional** (`p_vs_uncond`) — the event mean against random
   draws of the same number of dates from the same forward series. This is the column that
   matters: several relative series drift negative on their own (VNQ-SPY averages −1.35% at
   60D unconditionally), so a significantly negative event mean proves nothing by itself.

Multiple testing: roughly 220 asset × horizon × regime cells are examined, so ~11 cells
would clear p<0.05 by chance alone. No result here is treated as significant on its own.

---

# Stage 3.5 — regime decomposition and 2026 diagnosis

`stage35.py` imports Stages 2 and 3 unchanged. It asks whether the broad high-score regime
contains economically distinct subtypes, and where the 2026 episode sits. No supervised
model is fitted; forward returns are attached only *after* subtypes are frozen.

**Hard cutoff:** all fitting data ends 2026-08-18. The **2026-08-19 US Treasury long-end
buyback expansion** is recorded as the start of a live out-of-sample policy-intervention
period and enters no feature, episode, cluster or classification.

## New explanatory variables

| Variable | Source | Note |
|---|---|---|
| Term premium | FRED `THREEFYTP10` | Kim-Wright 10Y. **ACM is not on FRED** |
| MOVE | Yahoo `^MOVE` | Treasury implied vol, from 2002-11 |
| VIX | FRED `VIXCLS` | |
| IG credit spread | FRED `BAA10Y` | Moody's Baa − 10Y UST |
| WTI | FRED `DCOILWTICO` | |
| Broad commodity | Yahoo `^SPGSCI` | |
| Silver | LBMA `silver.json` | official benchmark |
| 30Y auction demand | TreasuryDirect | bid-to-cover, indirect share; 46/48 episodes |

**Not available, not fabricated:** ICE BofA IG/HY OAS — FRED's licence truncates these to a
rolling 3-year window (they start 2023-08-21), so `BAA10Y` is used for IG and HYG/LQD
relative return as an exploratory HY proxy from 2007. ACM term premium is not on FRED, so
Kim-Wright is used. TIC foreign Treasury demand is monthly with a ~6-week publication lag
and is deliberately **not** converted into a daily signal.

## Method order (deliberate)

1. Economic classification first, with rules written before any return was attached.
2. PCA and clustering on macro state only — 13 standardised 20D features, one row per
   independent episode.
3. Stability testing.
4. **Only then** attach Stage 3 forward returns as evaluation labels.

Five pre-specified rules (real-rate shock, inflation shock, fiscal/long-duration, risk-off,
growth/reflation). An episode is labelled only if exactly one rule fires; otherwise it is
MIXED or UNCLASSIFIED — nothing is forced into a category.

## Known limitation

Episode features are standardised across the whole episode sample, so cluster membership is
descriptive, not a live signal. A real-time application would need trailing standardisation.
This is a prerequisite for any Stage 4.

---

# Stage 3B — ex-ante reconstruction, robustness, and the incremental-information test

`stage3b.py`. Central question: **does fiscal stress carry information beyond ordinary
contemporaneous macro regimes?** A null is a valid result and is reported as one.

## What survived and what did not

| Test | Result |
|---|---|
| Ex-ante feature rebuild | **Survived.** ARI = 1.000, zero episodes reclassified |
| Leave-one-episode-out | **Mixed.** GDX sign-stable 100%; SLV risk-off flips sign (57–71%) |
| Pre-event placebo | **Failed.** GDX-SPY was +12.48% *before* risk-off episodes vs +5.66% after |
| Incremental fiscal test | **Decisive null.** ΔR² ≈ 0.000–0.007, permutation p = 0.22–0.99 |
| Matched controls | **Partly survived**, but only after fixing a fatal design flaw (below) |
| Threshold sensitivity | **Failed** for the headline. Risk-off GDX 60D: +15.98% (thr 75) → +0.65% (thr 90) |
| BH FDR (70 tests) | Growth/reflation effects survive; **risk-off effects do not** (q = 0.16, 0.25) |

## The matched-control design flaw

The natural design — exclude ±60 trading days around every episode, then match — **excludes
87.2% of the sample** and leaves a control pool of **292 days drawn from only four calendar
years (2013, 2014, 2018, 2021)**. Under time-matching, 27 of 48 episodes had *zero* eligible
controls. Any "effect" measured that way is period composition, not fiscal information.

Four specifications are therefore reported side by side with pool diagnostics printed above
the results. Only `wide_pool_excl20` (±20-day buffer, 1,830 control days, all 16 years, all
48 episodes matched) is interpretable. Under it the large `VNQ-SPY` (−4.62pp) and `TLT-SPY`
(−5.60pp) effects **disappear** (p = 0.36, 0.43); a modest 20D precious-metals effect
survives (GDX +4.47pp, SLV +4.34pp, GLD +2.61pp).

## Research questions

**1. What was the initial hypothesis?** That episodes of elevated US fiscal / long-duration
stress predict cross-asset relative returns — REITs and long duration weak, gold complex and
ex-US strong.

**2. Why did pooled event averages appear weak?** Partly genuine cancellation: `GDX-SPY` 60D
is +10.90% in risk-off episodes and −8.47% in growth/reflation, averaging to +1.59%. Partly
because most of the apparent effect was never there — pooled relative series like `VNQ-SPY`
drift negative unconditionally, which flatters any negative event mean.

**3. Did macro-regime decomposition explain the weakness?** Yes for the precious-metal
complex. The k=2 split (risk-off vs everything else) is ex-ante robust and reproduces the
economic rule exactly.

**4. Were subtype differences robust?** **Asymmetrically.** The growth/reflation *negative*
effects survive leave-one-out (100% sign stability), FDR (q = 0.016–0.036) and the
sensitivity grid. The risk-off *positive* effects — the Stage 3.5 headline — do not: they
fail FDR, collapse at a 90th-percentile threshold, and are preceded by a larger pre-event
move than the post-event move they claim.

**5. Did fiscal risk add anything beyond conventional macro variables?** **No.** This is the
central test and it is a clean null. Adding `FiscalRiskScore` to risk-off, duration-stress
and growth-reflation controls changes R² by ≤0.007 with permutation p = 0.22–0.99, and not
one incremental test survives FDR. The score correlates 0.35 with duration stress and only
0.07 with risk-off — it is largely a duration-stress proxy, while the subtype that carries
the return variation is risk-off, which the score barely measures.

**6. What does the 2026 episode tell us?** Under ex-ante measures at episode start it is
elevated but not extreme among episodes: risk-off intensity 79th percentile, duration stress
63rd, growth/reflation 25th, fiscal score 65th. Its distinction is the *level* combination —
highest 30Y real yield and term premium in the sample with the tightest credit spreads —
rather than the size of any move.

**7. What would be required before treating this as tradable?** (a) An incremental test that
is not null; (b) subtype assignment from trailing information with out-of-sample validation;
(c) effects that survive the placebo test, i.e. post-event returns exceeding pre-event drift;
(d) far more than 48 episodes with 5–11 per subtype; (e) transaction costs and capacity. None
of these is currently met.

## Conclusion

**Outcome B — regime decomposition effect.** Fiscal episodes act mainly as a container for
heterogeneous macro regimes. The cross-asset variation is explained by risk-off / reflation /
duration conditions, and the Fiscal Risk Score adds nothing measurable on top of them. This
is a successful falsification, not a failed project.

---

# Stage 3C — incremental-information test and final conclusion

`stage3c.py`. The narrow, final question: **does the Fiscal Risk Score add anything once
conventional macro state is known?**

```
H0: no incremental information        H1: economically and statistically meaningful increment
```

## Baseline controls

All 14 candidates from the brief were retained — maximum VIF 5.5, so no severe
multicollinearity required pruning: `SPY_ret20`, `spy_rvol20`, `vix_chg20`, `vix_level`,
`credit_ig_chg20`, `credit_ig_level`, `hy_vs_ig_ret20`, `ust30y_real_chg20`,
`ust30y_real_level`, `be30y_chg20`, `term_premium_chg20`, `s2s30_chg20`, `dxy_ret20`,
`gold_usd_ret20`. Risk-off state is the **frozen** Stage 3.5 rule (258 days, 6.5%), not
re-optimised.

## Results

| Test | Result |
|---|---|
| Nested γ (21 asset × horizon) | 2 with raw p<0.05, **0 survive BH FDR** (min q = 0.335) |
| In-sample ΔR² | 0.0000 – 0.0176 |
| ΔBIC from adding Fiscal | **worse in 13 of 21** cases |
| **OOS walk-forward (OLS)** | **ΔOOS R² = −0.0157; improved in only 2 of 14** |
| OOS (Ridge / ElasticNet) | −0.0157 (2/14) / −0.0010 (1/14) |
| **Residualization** | **R²(Fiscal on macro) = 0.872**; residual predicts nothing |
| Risk-off interaction | GDX-SPY t = 3.36 — **collapses to 1.49** when score inputs are also interacted |
| Pre-2022 (n=2,801) | uniformly null |
| Post-2022 (n=1,132) | larger γ but no FDR survivor |

Every out-of-sample R² is **negative for both models** — neither the macro baseline nor the
baseline-plus-fiscal beats the training-set mean. Training folds are purged by h+1
observations so overlapping forward windows cannot leak into the test year.

## Verdict: Outcome B — redundant macro recombination

The Fiscal Risk Score is 87% spanned by conventional macro variables; its orthogonal
component carries no return information; adding it degrades out-of-sample accuracy; and the
one interaction that looked genuinely fiscal is not separable from the score's own
ingredients. **The predictive-model branch of this project is closed. No further model
complexity is recommended.**

---

# Stage 4 (in progress) — cross-country panel

Scope: [`docs/methodology/stage4_scope.md`](docs/methodology/stage4_scope.md). Stages 1–3C remain frozen; Stage 4 builds new constructs and its
results are **not** directly comparable to them.

## Phase 0 — power analysis (gate: PASS)

`stage4_power.py` → [`docs/validation/stage4_power.md`](docs/validation/stage4_power.md), `data/processed/stage4_power.csv`.

Minimum detectable effect, measured on the real dispersion of the 48 US episodes with
overlap inflation h/20: **0.90pp at 20D** and **1.81pp overall** under the realistic
~190-episode panel, against a gate of 2pp.

Two findings that reshape the rest of Stage 4:

1. **The original study was underpowered for its own headline.** US-only MDE for `GDX-SPY`
   60D is **12.23pp**; the Stage 3.5 result was **+10.90pp** — below the detection threshold
   of its own design. The Stage 3C null is what an honest test had to return.
2. **20D is the only well-powered horizon.** At 60D, GDX (6.15pp) and SLV (4.89pp) stay
   undetectable even pooled. Stage 4 treats 20D as primary and reports 60D descriptively.

## Phase 1 — UK data layer (complete)

`fetch_uk.py` → `data/processed/uk_daily.csv`, `uk_audit.csv`, `plots/stage4_uk_*.png`.

Bank of England Government Liability Curve: daily nominal and index-linked (real) spot
curves, 2003-01-02 → 2026-07-31, **5,959 rows, zero missing within span**.

**Construction difference — do not equate with the US series.** The BoE GLC is a *fitted
spline zero-coupon* curve; the US Stage 1 data are *constant-maturity par* yields. Levels
are not comparable across countries; changes and z-scores are.

**Two constraints found, both handled rather than papered over:**

- **BoE 30Y exists only from 2016-01-04** (pre-2016 workbooks stop at 25y). The UK long-end
  anchor is therefore **20Y**, which has full nominal *and real* coverage from 2003. This
  gives the UK a **longer real-yield history than the US**, whose 30Y TIPS start 2010-02-22.
  30Y series are retained as secondary from 2016.
- **UK nominal yields were negative on 186 days** in 2020–21 and real yields reached −4.1%,
  so the US positive-only sanity bounds had to be widened. This was caught by the bounds
  assertion, not assumed.

**Independent reconciliation:** BoE 10Y vs FRED `IRLTLT01GBM156N` (OECD monthly UK 10Y) over
282 months — **corr 0.9992**, mean difference +0.0032pp, max 0.159pp. The small persistent
gap is the expected zero-coupon-vs-par wedge, not an error.

### The September 2022 gilt crisis

The event absent from the entire US sample, now in the data:

| | 20Y nominal | 20Y real | 20Y breakeven |
|---|---|---|---|
| 2022-09-20 (pre mini-budget) | 3.69% | −0.15% | 3.85% |
| 2022-10-11 (peak stress) | 4.96% | **+1.69%** | **3.25%** |
| move | +127bp | **+184bp** | **−60bp** |

**The real yield did all the work and the breakeven *fell*.** That is the exact signature the
US framework was built to detect — a pure fiscal/real-risk shock rather than an inflation
shock — and no US episode in 2010–2026 displays it at this magnitude. It is direct support
for the scope's argument that the US sample was missing the canonical event.

**Not yet done:** Phases 2–6 (purified score on UK, gilt-crisis case study, Japan/euro-area
tiers, pooled panel). No conclusions about fiscal-risk predictability are drawn from UK data
yet — Phase 1 is a data layer only.

## Phase 2 — purified score, US vs UK (complete)

`stage4_score.py` → `data/processed/stage4_{us_score,uk_score,event_study}.csv`,
`plots/stage4_purified_scores.png`.

### The purified score

Built identically for both countries, from the **sovereign curve only**:

```
FiscalScore = z(Δ 20Y real yield, 20D)          long-end real borrowing cost rising
            + z(Δ 2s20s slope, 20D)             long end cheapening vs the front end
            − z(Δ 20Y breakeven, 20D)           real-driven, NOT inflation-driven
            + z(20D realised vol of Δ20Y nominal)  long-end instability
```

**No gold, no FX, no equities.** Those become clean outcomes, which removes the circularity
that made the Stage 3.5 GDX result uninterpretable. 20Y is the longest common anchor (UK 30Y
starts 2016, US 30Y TIPS 2010, US `DFII20` 2004-07).

This is genuinely a different construct, not a relabelling: **corr with the frozen Stage 2
score is 0.379** over 3,981 common days.

| | sample | episodes |
|---|---|---|
| US purified (20Y) | 2005-02-24 → 2026-08-18 | 51 |
| UK purified (20Y) | 2003-07-30 → 2026-07-31 | 60 |
| *(frozen Stage 2 US, 30Y)* | *2010-09-16 →* | *48* |

111 episodes across the two countries — matching the scope's Tier-1 estimate of ~110.

Sanity: the UK score flags an episode on **2022-09-15**, eight days *before* the mini-budget,
consistent with gilt stress already building in early September.

### Result: the US null replicates in the UK

Excess return over unconditional, permutation-tested, BH-corrected across all 30 tests:

| Asset (20D) | UK excess | UK q | US excess | US q |
|---|---|---|---|---|
| REITs vs equity | −0.00pp | 0.99 | −0.21pp | 0.87 |
| Duration vs equity | +0.91pp | 0.71 | +0.29pp | 0.87 |
| Gold vs equity | −0.00pp | 0.99 | +0.69pp | 0.76 |
| Equity | −0.76pp | 0.71 | −0.27pp | 0.87 |
| GBPUSD | −0.52pp | 0.71 | — | — |

**0 of 30 tests survive FDR** (minimum q = 0.706). Three results looked significant on raw
means — UK FX 20D (p=0.03), UK equity 60D (p=0.00), US REITs 60D (p=0.05) — and **all three
collapse when tested as excess over the unconditional drift** (p = 0.102, 0.551, 0.183).
That is the Stage 3B lesson reproducing exactly.

This null is substantially stronger than Stage 3C's, because every obvious objection to that
result has now been removed and the answer did not change:

| Objection to Stage 3C | Addressed in Phase 2 |
|---|---|
| Score contained gold, tested on gold miners | Score is curve-only |
| Missing the canonical fiscal event | UK Sep-2022 included, and the score fires |
| US-specific / reserve-currency artefact | Replicated in the UK |
| Only 48 episodes from 2010 | 111 episodes from 2003/2005 |

### Honest limits

- Countries are tested **separately** (n = 40–59 per test), so per-test power sits nearer the
  Tier-1 MDE of ~1–2.7pp than the pooled 0.90pp. This bounds any effect at roughly **<1–2pp
  at 20D**; it does not prove zero.
- Pooling (Phase 5) would add power, but the measured excesses are near zero **and
  inconsistent in sign across countries** (e.g. gold-vs-equity: UK −0.00pp, US +0.69pp), so
  there is no coherent cross-country effect for pooling to sharpen.

## Phase 3 — September 2022 gilt crisis (complete)

`stage4_case_study.py` → `data/processed/stage4_case_study.csv`,
`plots/stage4_gilt_crisis.png`. **Descriptive. n = 1. Not evidence.**

### The mechanism the project was built to detect

20Y gilt curve, 2022-09-20 (pre mini-budget) → 2022-10-11 (yield peak), 16 sessions:

| | start | end | move |
|---|---|---|---|
| 20Y nominal | 3.69% | 4.96% | **+126bp** |
| 20Y real | −0.15% | 1.69% | **+184bp** |
| 20Y breakeven | 3.85% | 3.27% | **−57bp** |
| 2s20s | 0.40% | 0.65% | +25bp |

**The real yield did more than all the work and the breakeven fell.** A fiscal/real-risk
shock, not an inflation shock — the exact signature the whole project set out to identify,
and one no US episode in 2010–2026 displays at this magnitude.

Downstream, over the same window: UK REITs **−16.1%** (−12.0pp vs equity), gilts −9.7%
(−5.5pp), equity −4.1%, sterling −3.2%, gold +3.1% (+7.2pp).

### The hard question

The purified score crossed its 80th percentile on **2022-09-15, eight days before the
mini-budget**, so its 20D forward window spans the crisis. How extreme was the outcome
against all 45 other UK episodes?

| Asset (20D fwd) | crisis | episode mean | percentile | z |
|---|---|---|---|---|
| REITs vs equity | **−12.54%** | −0.11% | **0.0** | **−2.60** |
| Duration vs equity | −5.39% | +0.58% | 4.4 | −1.18 |
| Equity | −5.11% | −0.28% | 8.9 | −1.06 |
| Gold vs equity | +5.36% | +0.27% | 82.5 | +0.66 |
| GBPUSD | −1.30% | −0.58% | 32.2 | −0.33 |

The REIT response was **the single worst of 45 episodes** and directionally exactly what the
fiscal thesis predicts: a real-yield shock crushes long-duration real assets. Two details cut
against over-reading it. Sterling — the most headlined casualty — sits at only the **32nd
percentile**, unremarkable against other episodes. And the score reached the 91st percentile
*before* the mini-budget and 99.9 during it, which means it was largely **reading the gilt
sell-off already in progress** rather than anticipating the policy.

**This is the crux of the entire project.** The score correctly flagged the one genuine
fiscal crisis in the sample. It also crosses the same threshold **60 times in the UK alone**,
and Phase 2 shows the other 59 produced an average effect indistinguishable from zero. A
trigger that fires on every real event and on 59 non-events has no discriminating power,
however vivid the one true positive looks in hindsight.

---

# Final conclusion

**The fiscal construct does not survive as a predictive signal — and this was established
under progressively harder tests rather than assumed.**

| Stage | Test | Result |
|---|---|---|
| 1–2 | Build frozen score, anti-leakage enforced and tested | 48 US episodes |
| 3 | Event study on 11 assets | No effect survives independent-event filtering |
| 3.5 | Regime decomposition, PCA/clustering | Subtypes cancel; clustering rediscovers risk-off |
| 3B | Ex-ante rebuild, LOO, placebo, matched controls | Headline fails placebo and sensitivity |
| 3C | Incremental test vs macro controls | **87% spanned; ΔOOS R² −0.016; 0/21 survive FDR** |
| 4.0 | Power analysis | Original study was underpowered for its own headline |
| 4.1–4.2 | Purified curve-only score, US + UK, 111 episodes | **0/30 survive FDR** |
| 4.3 | Gilt-crisis case study | Mechanism confirmed; discrimination absent |

Every objection to the original null was addressed — the circular gold input removed, the
canonical event included, a second country added, the sample extended by five years, the
episode count more than doubled — and **the answer did not change**.

**What the construct is good for.** It is a legitimate *contemporaneous stress thermometer*:
it reached its 99.9th percentile during the gilt crisis and correctly decomposed it as
real-rate rather than inflation driven. That is a descriptive instrument, not a forecast, and
the honest use is monitoring and attribution — not positioning.

**What would change the conclusion.** An incremental test that is not null; effects that
survive the placebo check; consistent signs across countries; and a sample far larger than
111 episodes. None currently holds.

**Open branch.** The 2026-08-19 US Treasury long-end buyback expansion remains excluded from
every fit across all stages, preserved as a live out-of-sample policy-intervention period.

---

# Stage 5 — cross-country sovereign-stress mechanism study

Objective: do genuine sovereign/fiscal stress episodes share a common market mechanism, and
can they be distinguished from inflation, growth or ordinary real-rate shocks? **This is a
classification/diagnostic exercise, not return prediction.** The rejected return-prediction
branch is not reopened.

## Phase 1 — UK 2022 timing audit: **PASS**, with a material correction

`stage5_audit.py`. Four independent attempts to break the 2022-09-15 signal:

| Check | Result |
|---|---|
| Date provenance | max source date used = **2022-09-15**; z window 2021-09-16→2022-09-15; percentile expanding from 2003 |
| Trailing vs forward | manual recomputation matches pipeline to **0.0**; forward variant (t+20−t) = 182.7bp vs pipeline 76.8bp — clearly different |
| **Truncation** (5 histories: 09-15, 09-20, 09-22, 09-23, 09-30) | score **3.190463672182**, pct **91.004963** — identical, **diff = 0.0** in every case |
| **Poison** (all post-signal data overwritten with 999) | score and percentile **bit-identical, diff = 0.00e+00** |
| Calendar / fills | 0 duplicated dates; 0 exactly-unchanged values (no ffill fingerprint); `fetch_uk.py` applies no forward-fill or resample; 2022-09-19 state-funeral holiday correctly **absent** |

**Verdict: a genuine, leakage-free pre-budget signal.** Not an alignment bug. The gap is 8
calendar days but only **4 gilt trading sessions** — the earlier "eight days" was calendar
days and should have been stated in sessions.

### But the interpretation was wrong

The audit shows what the signal was actually reading:

| window | nominal | real | **breakeven** |
|---|---|---|---|
| 2022-08-17 → 09-15 (pre-signal) | +82bp | +77bp | **+5bp** |
| 09-15 → 09-23 (signal → budget) | +52bp | +48bp | **+3bp** |
| 09-23 → 10-11 (budget → peak) | +87bp | +137bp | **−50bp** |

Before the mini-budget, breakevens were **rising**. The score's `not_inflation` component was
**−0.251** on 2022-09-15 — the score fired *despite* that leg, carried by `real_yield`
(z = +2.15). The fiscal-credibility signature (real yields up, breakevens collapsing) appears
**only after 2022-09-23**.

So the earlier claim that the score "correctly flagged the one genuine fiscal crisis" was
**overstated**. It flagged the global 2022 real-rate shock, which happened to precede a fiscal
crisis in the UK. That is a materially weaker claim, and it is the correct one.

**Consequence for the rest of Stage 5:** the breakeven is the discriminating variable, and it
turns *at* the fiscal event, not before it. Sovereign-credibility shocks therefore look
identifiable **contemporaneously** but not in advance — which is consistent with the whole
project's null on prediction, and is precisely why Stage 5 is framed as classification.

## Data feasibility for Phases 2–8 (verified, not assumed)

| Need | Status |
|---|---|
| UK nominal + real curve, daily | ✅ BoE GLC, 2003→ |
| US nominal + real curve, daily | ✅ Treasury/FRED, existing |
| German Bund curve, daily | ✅ **Bundesbank API** (Svensson 10Y) |
| Euro-area AAA and **all-bonds** curves, daily | ✅ ECB `YC` `G_N_A` / `G_N_C`, 2004-09→ |
| Japan JGB curve, daily | ✅ MoF `jgbcm_all.csv`, 1974→ (cp932, era dates) |
| **Italy BTP / France OAT yields, daily** | ❌ **not freely available** — ECB `YC` country keys 404, ECB `IRS` is monthly only, Stooq blocked |
| Equities, banks, FX, gold (all countries) | ✅ Yahoo: `EWI` `EWQ` `EWG` `ISP.MI` `UCG.MI` `BNP.PA` `GLE.PA` `FTSEMIB.MI` `^FCHI` `^GDAXI` `^N225` `8306.T` `1343.T` `EURUSD=X` `JPY=X` `SGLD.L` |

**Documented substitute for Italy/France**, per the brief's allowance: the **ECB all-bonds
minus AAA 10Y spread** is a daily euro-area sovereign risk premium (periphery-weighted), used
alongside domestic bank equity and EURUSD. It is *not* a country-specific spread and will be
labelled as an aggregate proxy wherever it appears — Italy-2018 and France-2024 conclusions
inherit that limitation.

## Phases 2–6 — cross-country mechanism study

`stage5_countries.py` → `data/processed/stage5_{comparison,windows,signature}.csv`.

### Method notes (three bugs caught, all in-file)

- **France 2024-06-09 was a Sunday.** Announcement dates are now snapped *forward* to the
  next session (never backward, which would pre-date the news).
- **Fixed +20D endpoints badly understate spike-and-reverse events.** The UK had retraced
  almost entirely by +20D (Hunt reversed the budget 10-17, Truss resigned 10-20), showing
  only +15.6bp. Everything is therefore measured to each episode's **own peak-stress date**
  (argmax of its stress gauge within +60D); the +20D/+60D endpoints remain in the Phase 4
  tables.
- **A floating-point threshold failure.** `5.31 − 5.11` is `0.19999999999999996`, so the US
  `19.99999999999993bp` silently failed a `≥ 20bp` rule and mis-classified. Window values are
  now rounded at source.

### Comparison, event → peak stress

| Episode | peak (sessions) | long yield | real | b/e | FX | gold local | gold USD | equity | rate-sensitive |
|---|---|---|---|---|---|---|---|---|---|
| **UK 2022** | 13 | +95bp | **+127bp** | **−32bp** | −2.6% | +4.4% | +1.6% | −2.7% | prop **−10.6%** |
| **Italy 2018** | 19 | spread +18bp | n/a | n/a | −2.3% | +6.3% | +3.8% | −14.1% | banks **−21.5%** |
| France 2024 | 40 | nom −35bp, spread +15bp | n/a | n/a | +1.2% | +2.6% | +3.9% | −9.4% | banks −9.9% |
| Japan 2025-26 | 30 | +72bp | n/a | n/a | +1.2% | +7.7% | +8.9% | **+18.8%** | banks **+30.1%** |
| US 2026 | 20 | +20bp | +15bp | +5bp | −1.3% | +11.5% | +10.0% | +4.1% | prop −1.5% |
| **Germany (control)** | 5 | +24bp | n/a | n/a | **+2.7%** | **−2.2%** | +0.4% | −1.8% | banks −1.1% |

| Episode | classification | channels ≥90th pctile | mean pctile |
|---|---|---|---|
| UK 2022 | MIXED: FISCAL_SOVEREIGN + REAL_RATE_SHOCK | **3 / 4** | **93.7** |
| Italy 2018 | UNCLASSIFIED *(proxy artefact — see below)* | 2 / 4 | **92.4** |
| France 2024 | ORDINARY_RISK_OFF | 1 / 4 | 67.6 |
| Japan 2025-26 | GROWTH_REFLATION | 1 / 4 | 59.1 |
| US 2026 | FISCAL_SOVEREIGN *(borderline)* | 1 / 4 | 81.5 |
| Germany (control) | UNCLASSIFIED | 1 / 4 | 43.0 |

### Findings

**The Germany control validates the whole design.** Bund yields rose +24bp in five sessions
(98.3rd percentile) on an explicit debt-brake reform — yet the euro **strengthened** (+2.7%,
1.7th percentile on the stress channel) and local-currency gold **fell** (−2.2%, 11.2th).
Mean stress percentile 43.0. **A large fiscal expansion produced a yield rise with none of
the credibility signature.** Yield rise alone is emphatically not sovereign stress.

**A common signature exists, in two of six episodes.** UK 2022 and Italy 2018 both show all
four channels moving together — yields/spread up, currency down, local gold up, rate-sensitive
equity down — at mean percentiles of 93.7 and 92.4. No other episode comes close.

**Local-currency gold is the more informative measure.** It exceeds USD gold precisely in the
currency-weakening episodes (UK +4.4 vs +1.6, Italy +6.3 vs +3.8) and falls short where the
currency strengthened (France, Japan, Germany). Currency depreciation amplifies the domestic
safe-haven bid — the mechanism the brief anticipated.

**Banks and REITs are not interchangeable.** Banks were the violent channel in euro-area
sovereign events (Italy −21.5%, the sovereign-bank doom loop: banks hold the bonds), REITs in
the UK duration event (−10.6%). The right stress asset depends on the transmission channel.

### Limitations, stated plainly

- **Italy's UNCLASSIFIED label is an artefact of the data, not evidence.** The rule needs
  ≥20bp and the ECB *aggregate* euro-area spread moved only +18.1bp. The country-specific
  BTP-Bund spread moved several times that. No free daily BTP or OAT series exists, so
  **Italy and France conclusions inherit an aggregate, periphery-weighted proxy** and no
  country-specific spread claim is made. Italy's channel percentiles (86–97th) are the
  reliable evidence; its label is not.
- **The US 2026 classification is borderline** — its long-yield move is +20.0bp against a
  ≥20bp rule. It flips on rounding. Treat it as suggestive, not settled.
- **The inflation-vs-real-rate split is only evaluable for the UK and US.** Italy, France,
  Japan and Germany have no free daily real yield or breakeven; those cells are reported as
  not evaluable, never guessed.
- **Japan's event date (2025-04-07) coincides with the April-2025 global tariff shock**, so
  its episode may be contaminated by a global risk event rather than being a clean domestic
  supply story.
- n = 6 episodes. Nothing here is a statistical test.

---

# Stage 6 — sovereign-stress diagnostic monitor

### Stage 8 root-cause safeguards

Stage 8 uses a same-date **leave-one-country-out** peer median for its global component.
`origin_robustness` applies a fixed ±5-point boundary check but does not change the origin rule.
Evidence Support is an overlapping deterministic diagnostic index: it is not probability,
independent evidence, or a precise likelihood ranking.

`stage6_monitor.py` → `data/processed/stage6_{validation,controls,matrix,channels}.csv`.
Three layers, deliberately never merged: **A structural** (annual), **B live market stress**
(daily, five channels), **C policy state** (discrete labels). All normalisation is
country-relative; weights are equal and fixed; nothing is tuned to historical crises.

## Validation and false-positive controls

| Episode | Rates | FX/HardAsset | Transmission | Overall | fired | state |
|---|---|---|---|---|---|---|
| **UK 2022** | 100 | 98 | 99 | 90 | **5/5** | SOVEREIGN_STRESS |
| **Italy 2018** | 97 | 85 | 91 | 83 | **4/5** | SOVEREIGN_STRESS |
| **US 2026** | 83 | 77 | 78 | 62 | **4/5** | SOVEREIGN_STRESS |
| France 2024 | 94 | 36 | 68 | 64 | 1/5 | NORMAL |
| Japan 2025-26 | 99 | 69 | 50 | 59 | 2/5 | WATCH |
| **Germany (control)** | **98** | **2** | **9** | 49 | 1/5 | **NORMAL** |

| Control (pre-specified) | Rates | fired | state |
|---|---|---|---|
| Taper tantrum 2013 | 93 | 2/5 | WATCH |
| Inflation selloff 2022 | 95 | 1/5 | NORMAL |
| COVID risk-off 2020 | 14 | 0/5 | NORMAL |
| Reflation 2016 | 96 | 2/5 | WATCH |

**The controls are the strongest result.** Three of four sat at RatesStress 93–96, and
Germany at 98 — a rates-only monitor fires false positives on all of them. **None reached
SOVEREIGN_STRESS**, because FX and transmission stayed quiet (Germany 2 and 9). The
discrimination comes entirely from the non-rates channels.

## Data audit (§14)

| Tier | Source | Identifier | Coverage | Frequency | Publication lag |
|---|---|---|---|---|---|
| daily market | US Treasury / FRED | DGS/DFII, BAA10Y, VIXCLS | 2003→ | daily | ~1 business day |
| daily market | BoE GLC | glcnominal/glcreal | 2003→ | daily | ~1 day |
| daily market | Bundesbank | BBSIS Svensson 10Y | 1997→ | daily | ~1 day |
| daily market | ECB `YC` | G_N_A / G_N_C 10Y | 2004-09→ | daily | ~1 day |
| daily market | Japan MoF | jgbcm_all.csv | 1974→ | daily | **~3 weeks** |
| daily market | Yahoo | equities, banks, FX, ETFs, ^MOVE | 2000→ | daily | same day (unofficial) |
| event | TreasuryDirect | 30Y auctions | ~2012→ | per auction | per auction |
| structural | IMF WEO DataMapper | GGXWDG_NGDP, GGXCNL_NGDP | annual | annual | current year = **estimate** |

**Omitted rather than fabricated:** sovereign CDS (not free); average debt maturity, gross
financing requirement, foreign ownership ex-US, linker share, central-bank holdings ex-US
(no reliable free API); IMF primary balance (endpoint returned no data); local volatility
indices outside the US (`^VSTOXX`, `^VXJ` not on Yahoo); **swap spreads** — FRED `DSWP10/30`
end **2016-10-28**, inadequate for live monitoring, so omitted per the brief.

## Stage 6 answers

1. **Yes** — the expanded framework discriminates far better than rates alone; the four
   controls prove it.
2. **FX/hard-asset and financial-transmission channels** carry nearly all incremental value.
3. **Funding/auction data is US-only and was not informative in advance** (FundingStress 25/100
   during the current episode) — it reflects stress rather than anticipating it.
4. **Banks** dominate in euro-area sovereign events (Italy −21.5%); **property** in the UK
   duration event (−10.6%). Not interchangeable.
5. **Yes** — local-currency gold exceeds USD gold precisely where the currency weakened.
6. Credit adds little for US 2026 (IG unchanged); it mattered more in Italy 2018.
7. **Yes, decisively** — Germany is the proof: 98th-percentile rates with 2nd-percentile FX.
8. **Japan** (structural 50, market calm) and **Italy/France** are vulnerable-but-calm.
9. **STRESS_BUILDING**, 3/5 channels live (see Stage 7).
10. Yes, subject to the limitations above — built in Stage 7.

**Layer A caveat:** the structural ranking is highly weight-sensitive. Debt-only puts Japan
at 100 and the US at 44; deficit-only reverses it (US 100, Japan 0). Read all three columns.
**FundingStress is US-only**, so cross-country "Overall" averages different channel counts.

---

# Stage 7 — live financial conditions, policy transmission, Bitcoin

`stage7_conditions.py`, `update_live.py`, `dashboard.py` →
`data/dashboard/{current_country_states.csv, us_live_state.json,
financial_conditions_history.parquet, btc_regime_history.parquet, policy_events.csv,
data_freshness.csv, policy_event_us_2026_windows.csv}`.

**Launch:** `python3 -m streamlit run dashboard.py`
(use `python3 -m` — the bare `streamlit` binary resolves to a different interpreter.)

## FinancialConditionsScore — 0 easy / 50 neutral / 100 tight

Correlations were computed **before** weighting, as required. They justify block grouping:
`nom30↔real30 = 0.82`, `vix↔spy_down = 0.80`. Variables are equal-weighted **within** blocks
and blocks equal-weighted **across**, so no channel dominates through correlated proxies.

Blocks: Rates, Credit, Risk, Dollar, Liquidity.

**A genuine tension, reported not hidden:** `nom30_chg20 ↔ hy_tighten20 = −0.76`. Rising
yields coincide with HY *outperformance* — the reflation channel. So "yields up = tighter"
and "HY underperforming = tighter" partly cancel, muting the score. That is economically
real, and it means the FC score understates rate-driven tightening.

## Double counting (§17)

Sovereign `FinancialTransmissionStress` and FC `CreditConditions`/`RiskConditions` share
inputs. **corr(SovereignStress, FinancialConditionsScore) = 0.231** over the common sample —
related, not orthogonal, and the dashboard states this on the US page.

## Policy transmission — US 2026-08-19

Baseline is the **last pre-announcement close (2026-08-18)**; measuring from the T0 close
would exclude the announcement-day reaction itself.

| window | 30Y nom | 30Y real | DXY | GLD | SPY | IG | VIX | BTC | FC score |
|---|---|---|---|---|---|---|---|---|---|
| T0 (08-19) | −9bp | −9bp | −0.82% | +3.84% | +0.21% | 0bp | −6.0 | +7.09% | −10.3 |
| T+1 (08-20) | −9bp | −9bp | −0.75% | +3.77% | −0.54% | 0bp | +0.19 | +12.19% | −16.3 |
| **T+5, T+20** | **PENDING** | | | | | | | | |

`transmission = NO_MATERIAL_RESPONSE (on T+1, 2/5 easing conditions met)`. PENDING windows
are never extrapolated; `update_live.py` fills them automatically once the sessions print.
Wording throughout is *"conditions evolved as follows following the announcement"* — never
causal. A Treasury buyback is a **debt-management operation, not QE**.

## Stage 7a — dashboard semantic-consistency pass (presentation only)

No threshold, score construction, classification or rule was changed. Verified: all six
historical monitor states and every mechanism label are byte-identical to the frozen values.

**What `59.5` actually was.** `OverallMarketStress` is the mean of **all five** channels —
Rates 76.7, **Funding 25.4**, FX 79.9, Transmission 66.9, **Liquidity 48.8** = 59.54. The
channel cards showed only the three *comparable* channels, whose mean is 74.5. Both are
correct; they were never the same quantity. Worse, the US averages 5 channels while every
other country averages 4, so the extended score was never cross-country comparable.

Now exposed as two explicitly named metrics:

| Metric | Value (US) | Use |
|---|---|---|
| **Core Comparable Sovereign Stress** | **74.5** | cross-country comparison (3 shared channels) |
| **Extended Diagnostic** | **59.5** | US-only detail (5 channels); **not** comparable |

Other fixes: `monitor_state` vs `economic_mechanism_label` renamed throughout with an
explanation that they answer different questions; CURRENT state separated from HISTORICAL
PEAK (US current STRESS_BUILDING vs 2026-08-17 peak SOVEREIGN_STRESS); freshness
(CURRENT/DELAYED/STALE) added — UK and Japan are **STALE** at 20 days; "Live market stress"
relabelled "Latest confirmed market stress"; financial conditions displayed as
`49.4 → 33.2 (−16.3, easing)` with inverted delta colour so falling = green; misleading green
arrows removed from sovereign stress; structural vulnerability shown as bucket + range
(US **HIGH**, 44–100) rather than a false-precision point estimate; BTC shown with its actual
rule checklist; internal codes replaced with readable text; all `use_container_width`
replaced with `width="stretch"` (0 deprecation warnings in the server log).
