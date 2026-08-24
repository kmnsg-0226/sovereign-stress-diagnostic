# Stage 4 scope — cross-country fiscal risk panel

Status: **Phase 0 PASS, Phase 1 complete.** Phases 2-6 not started. Stages 1–3C remain frozen. Written 2026-08-20.

## 1. Why this, and the honest framing

Stages 1–3C produced a clean null on US data: the Fiscal Risk Score is 87% spanned by
conventional macro variables and adds no out-of-sample information. That null rests on
**48 episodes from one country over 16 years**, with a score that contained gold and was
tested against gold miners.

The question Stage 4 answers is therefore **not** "can we find a signal we missed." It is:

> **Does the null replicate out of sample, in countries where the same construct can be built?**

Both outcomes are informative:
- **Null replicates** → a general result: broad fiscal-stress scores do not predict
  cross-asset relative returns. Much stronger than a single-country finding.
- **Null breaks in the UK/JP** → the US is special (reserve-currency status absorbs fiscal
  stress through channels other than asset repricing). That is an economically interesting
  and defensible claim.

The single most important gain is that **the canonical event is absent from the current
sample**: the UK September 2022 gilt/LDI crisis. Testing a fiscal-stress construct without
it is like testing a crash indicator on a sample excluding 2008.

## 2. What the data actually supports (all endpoints verified 2026-08-20)

I probed every source before writing this. The result changes the design, so read this first.

### Tier 1 — full replication (daily nominal **and real** curves)

| Country | Source | Coverage | Notes |
|---|---|---|---|
| US | existing Stage 1 pipeline | 2003→ (30Y real 2010→) | already built |
| **UK** | BoE `glcnominalddata.zip`, `glcrealddata.zip` | **20Y real from 2003; 30Y only from 2016** | verified: 5,959 rows, 0 missing. Sheet names and header rows vary by era workbook |

**Only the US and UK support the exact frozen construct** (real yields → breakevens →
real-rate vs inflation decomposition). The UK is the genuine replication target.

### Tier 2 — daily nominal only (no real curve → no breakevens)

| Market | Source | Coverage | Notes |
|---|---|---|---|
| Japan | MoF `jgbcm_all.csv` | 1974→2026-07-31 | 13,270 rows, 1Y–40Y; **cp932 encoding**, Japanese era dates (`S49.9.24`, `R8.7.31`) need conversion; ~3-week publication lag |
| Euro area (AAA) | ECB Data Portal API `YC` dataset | 2004-09→ daily | aggregate AAA curve, not country-level |

### Tier 3 — monthly only

| Data | Source | Coverage |
|---|---|---|
| France / Italy / Germany / Spain 10Y | ECB `IRS` convergence rates | 2004-01 → 2026-07, **monthly** |

**Country-level daily euro-area yields are not available free.** I could not retrieve them
from the ECB `FM` dataset (HTTP 400 on the keys tried), and Stooq is behind a JS challenge.
This means **France 2024 and the Italian BTP spread can only be studied at monthly
frequency** — too coarse for the 20D event framework. Do not plan daily work on them.

### Assets (Yahoo, daily, adjusted) — all verified

`GBPUSD=X` `JPY=X` `EURUSD=X` (2000–2003→), `EWU` `EWJ` `EWQ` `EWI` (2000→),
`^FTSE` `^N225` (2000→), `IGLT.L` UK gilt ETF (2008→), plus the existing US set.

## 3. Realistic power — correcting an earlier overstatement

I previously suggested pooling would give "several hundred" episodes. Grounded in the tiering
above, the honest estimate is:

| Sample | Episodes (est.) |
|---|---|
| US (actual) | 48 |
| UK, Tier 1, ~2005–2026 | ~55–65 |
| Japan + euro area, Tier 2, nominal-only variant | ~70–90 |
| **Total** | **~180–200** |

That is a **3–4× improvement, not 10×.** Enough to detect moderate effects and to run
country fixed effects; **not** enough to rescue subtype analysis with 5–11 observations per
cell. Plan a power analysis in Phase 0 and let it set the minimum detectable effect before
any modelling.

## 4. Design changes from Stages 1–3C

These are new constructs. The frozen US score stays frozen as the historical record.

1. **Purify the score.** Remove gold and DXY. Build from long real yield, curve slope, term
   premium where available, and — new — **30Y swap spread** and auction tails. Gold, FX and
   miners then become clean *outcomes* rather than half-inputs. This directly fixes the
   circularity that undermined the Stage 3.5 GDX result.
2. **Add genuinely fiscal inputs.** The current project is named "fiscal" but contains
   almost none: add issuance calendar / duration supply, deficit and CBO-equivalent
   projection revisions, debt-to-GDP path, and foreign official holdings (TIC, properly
   lagged).
3. **Change the primary dependent variable from return to risk.** Realized volatility,
   drawdown depth, and the **bond–equity correlation regime** are far more forecastable at
   20–60D than relative returns, and are what fiscal stress should plausibly move. Keep
   relative returns as a secondary target for continuity with Stage 3.
4. **Panel estimation.** Country fixed effects, standard errors clustered by country and by
   date, with the Stage 3C nested/residualization/OOS battery reused unchanged.

## 5. Phased plan

| Phase | Work | Deliverable | Gate to continue |
|---|---|---|---|
| 0 ✅ | Power analysis | [`stage4_power.md`](../validation/stage4_power.md) | **PASS** — 0.90pp at 20D, 1.81pp overall |
| 1 ✅ | UK data layer: BoE nominal + real curves, audit | `fetch_uk.py`, `uk_daily.csv`, `uk_audit.csv` | **PASS** — corr 0.9992 vs FRED OECD 10Y |
| 2 | Build purified score on UK, replicate Stage 2/3 event study | `stage4_uk.py` | — |
| 3 | **Sep-2022 gilt crisis case study** — the single highest-value output | plots + writeup | — |
| 4 | Japan + euro-area nominal-only variant | `fetch_jp_ea.py` | — |
| 5 | Pooled panel with country FE, Stage 3C battery reused | `stage4_panel.py` | — |
| 6 | Final README: does the US null replicate? | README Stage 4 | — |

Phases 1–3 alone are a complete, self-contained project. **If time is limited, stop after
Phase 3** — a UK replication plus the gilt-crisis case study is more valuable than a thin
five-country panel.

## 6. Known risks

- **BoE real curve is a fitted spline curve**, not par yields — not identical in construction
  to the US Treasury par real curve. Document; do not silently treat as equivalent.
- **Japan era-date parsing** is a genuine correctness risk (Showa/Heisei/Reiwa boundaries).
  Needs an explicit unit test.
- **Euro-area country work is monthly-capped.** Do not promise daily France/Italy analysis.
- **UK 2022 is one event.** A dramatic case study is not statistical evidence; keep the
  case study and the panel test clearly separated.
- Purifying the score means Stage 4 results are **not** directly comparable to Stages 1–3C.
  State this everywhere.
