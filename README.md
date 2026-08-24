# Cross-Country Sovereign Stress & Root-Cause Diagnostic System

A multi-country macro-market stress monitor with leave-one-out global versus country-specific decomposition, deterministic root-cause evidence, and a Streamlit research dashboard.

This project documents the evolution of a sovereign-stress hypothesis from predictive testing to a deterministic cross-country diagnostic framework.

## Why I built this

The project began from the unusual coexistence of rising long real yields, strong gold, and a weaker US dollar. That configuration can plausibly reflect very different mechanisms: inflation, monetary tightening, growth, duration supply and term premium, fiscal concerns, or sovereign credibility. I initially asked whether these signals could be combined into a measurable sovereign/fiscal-risk state containing information beyond standard macro factors, and tested that question as a predictive trading hypothesis.

After incremental-information and out-of-sample falsification, I deliberately reframed the work rather than tuning it to manufacture alpha. The final question is diagnostic: how much observed stress is global versus country-specific, which mechanisms are consistent with it, how it transmits through markets, and whether subsequent relief represents true resolution.

## What it does

- Monitors comparable sovereign stress across the US, UK, Italy, France, Germany, and Japan.
- Separates same-date global macro stress from country-specific excess with a leave-one-out peer median.
- Uses fixed rules for root-cause evidence, dynamics, persistence, breadth, transmission, relief, resolution, and confidence.
- Keeps adversarial historical controls and ambiguous cases visible.
- Renders from a bundled reproducible dashboard snapshot without network access.

## Frozen US diagnostic example

The repository includes a frozen US snapshot for reproducible inspection.

| Diagnostic | Value |
| --- | --- |
| Core comparable stress | **74.5** |
| Extended US diagnostic | 59.5 |
| LOO global component | 42.5 |
| Country-specific excess | **+32.0** |
| Origin | `GLOBAL-DOMINATED`, `BOUNDARY-SENSITIVE` |
| Primary attribution | `NO DOMINANT DRIVER` |
| Co-leading explanations | Monetary / real-rate; Fiscal / term premium |
| Transmission | `MULTI-CHANNEL` |
| Market relief / underlying resolution | `YES` / `NOT CONFIRMED` |
| Confidence | `MEDIUM-HIGH` |

Root-cause scores are overlapping deterministic diagnostic indices—not probabilities, independent evidence, likelihood rankings, or proof of causality. The current reading deliberately retains competition: monetary/real-rate and fiscal/term-premium each have support of 85, while sovereign credibility has 80 but is contradicted by orderly funding and lacks sovereign-CDS input.

## Research path: hypothesis → falsification → diagnostic system

1. **Initial fiscal-risk score.** A transparent US measure combining long real-yield changes, gold, US-dollar weakness, and curve structure, using backward-looking transformations and point-in-time checks.
2. **Asset-return event study.** Tested with independent-event construction, permutation tests, overlapping-window-aware inference, and multiple-testing discipline.
3. **Incremental-information falsification.** The score added little beyond known macro information: incremental \(\Delta R^2\) was about 0.000–0.007 with permutation p-values of 0.22–0.99, and no incremental result survived FDR control.
4. **Cross-country pivot.** The research moved to comparable monitoring across six countries plus non-sovereign controls, with coverage and proxy limits disclosed.
5. **Sovereign monitor.** Current evidence is organized into comparable Rates, FX/hard-asset, and financial-transmission channels, with structural vulnerability as context.
6. **Root-cause engine.** Stage 8 adds contemporaneous global/local decomposition, evidence attribution, stress dynamics, transmission, relief versus resolution, confidence, and deterministic context exports. It does not alter the frozen monitor score or feed back into it.

## Forecasting falsification: branch closed

An isolated sovereign-state transition forecasting branch tested whether country-specific excess improved escalation prediction. It used purged walk-forward evaluation, country holdouts, and leave-one-event-out checks. Raw-stress persistence dominated results; global-neutral and country-specific-excess features added no robust incremental forecasting value, calibration was poor, and false-alarm burden was high.

The final conditional test found \(\Delta\)PR-AUC of −0.0029, −0.0003, and +0.0024 at 5-, 10-, and 20-session horizons; every confidence interval crossed zero and Brier scores deteriorated slightly. **Economic diagnosis is not forecasting.** See the [experimental record](experiments/README.md) and [post-fix validation](docs/validation/stage8_postfix_validation.md).

## Methodology architecture

```mermaid
flowchart TD
    A[Market and macro data] --> B[Core comparable sovereign stress]
    B --> C[LOO global macro component]
    C --> D[Country-specific excess]
    D --> E[Deterministic root-cause evidence engine]
    E --> F[Stress dynamics, breadth, and persistence]
    F --> G[Transmission]
    G --> H[Market relief versus underlying resolution]
    H --> I[Diagnostic confidence]
    I --> J[Streamlit dashboard and AI-context export]
    V[Structural vulnerability] -. contextual backdrop, not a probabilistic signal .-> E
```

## Historical validation and adversarial controls

The table uses the bundled Stage 8 historical matrix. Labels are descriptive fixed-rule outputs, not retrospective causal claims.

| Case | Core | Reading | Important qualification |
| --- | ---: | --- | --- |
| UK mini-budget stress | 98.8 | Global-dominated; monetary, fiscal, and credibility overlap | A familiar gilt episode is not reduced to one cause. |
| Italy budget conflict | 90.8 | Global-dominated; sovereign credibility | Aggregate euro-area proxies limit confirmation. |
| France election-period stress | 65.9 | Country-specific; ambiguous mix | The engine does not force a dominant label. |
| Germany fiscal-expansion control | 36.6 | Country-specific; growth / reflation | Not mechanically sovereign-credibility stress. |
| Japan normalisation stress (2025–26) | 72.7 | Global-dominated; fiscal and growth overlap | Coverage and freshness constrain interpretation. |
| US stress peak (2026) | 79.3 | Country-specific; fiscal / term premium with credibility overlap | Current diagnosis separately remains `NO DOMINANT DRIVER`. |
| Taper Tantrum | 53.5 | Global-dominated; monetary and growth tie | Shared rate evidence prevents independent identification. |
| Inflation selloff (2022) | 64.0 | Boundary-sensitive global; growth / reflation | Known difficult case; real-rate/inflation repricing remains plausible. |
| Reflation episode (2016) | 63.3 | Global-dominated; growth / reflation | Fixed-rule historical benchmark. |
| COVID risk-off | 29.2 | Global-dominated; risk-off | Stress score and causal narrative are not interchangeable. |

See the [Stage 8 adversarial audit](docs/validation/stage8_audit.md) for the overlap, coverage, and boundary-sensitivity caveats.

## Dashboard

1. **Global Sovereign Monitor** — cross-country comparison and data freshness.
2. **US Live Monitor** — confirmed sovereign state relative to live financial conditions.
3. **Financial Conditions & Policy Transmission** — whether conditions transmit or ease around sovereign stress.
4. **Bitcoin / Gold / Liquidity** — alternative-market and liquidity diagnostics.
5. **Historical Episodes** — comparisons, false positives, and controls.
6. **Root-Cause Diagnosis** — global/local origin, competing evidence, and unresolved limitations.

<p align="center">
  <img src="assets/dashboard/global-monitor.jpg" alt="Global Sovereign Monitor" width="31%" />
  <img src="assets/dashboard/us-live-monitor.jpg" alt="US Live Monitor" width="31%" />
  <img src="assets/dashboard/root-cause-diagnosis.jpg" alt="Root-Cause Diagnosis" width="31%" />
</p>

## Repository structure

```text
.
├── dashboard.py                 # six-page Streamlit research interface
├── update_live.py               # snapshot-refresh entry point
├── stage2.py … stage7_conditions.py
├── stage8_root_cause.py         # current deterministic diagnostic layer
├── tests/                       # deterministic Stage 8 regression guard
├── experiments/                 # intentionally closed forecasting research
├── audit/                       # Stage 8 robustness evidence
├── data/{processed,dashboard}/  # research tables and offline snapshot
├── docs/                        # methodology, validation, environment, provenance
├── assets/dashboard/            # rendered dashboard screenshots
└── plots/                       # selected research figures
```

The numbered scripts preserve research lineage. The production diagnostic is the Stage 5–8/dashboard path; `experiments/` is deliberately isolated so closed forecasting work cannot affect the monitor.

## Quick start

Requires Python 3.11.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run dashboard.py
```

The bundled `data/dashboard/` and `data/processed/` snapshots render the dashboard without network access; they are frozen, not a live feed. `python update_live.py --offline` is full downstream regeneration and requires the intentionally excluded local raw-source cache. In a fresh public clone it should fail clearly rather than fetch or fabricate data. See [environment and data modes](docs/environment.md).

## Data sources and provenance

Raw source archives remain local and excluded. Bundled dashboard and processed outputs are derived data subject to their original providers’ terms.

| Data family | Main source(s) | Use and caveat |
| --- | --- | --- |
| US nominal and real yields | US Treasury, cross-checked against FRED | Par-yield differences approximate breakevens, not zero-coupon measures. |
| US macro, rates, credit, volatility | FRED | Source-specific revision and availability conventions apply. |
| Gold and silver | LBMA | Local-currency gold is a constructed diagnostic, not a local traded series. |
| US dollar | Yahoo Finance ICE DXY feed; FRED broad-dollar fallback | DXY feed is unofficial; the fallback is a different index. |
| UK curves | Bank of England | Real curve is fitted-spline data, not identical to US par real yields. |
| Japan and euro-area proxies | Japan MoF; ECB / aggregate euro-area data | Country coverage and release lags vary. |
| Equity, FX, ETF market proxies | Yahoo Finance | Adjusted daily proxies; availability differs by instrument and country. |

Italy, France, and Germany use available aggregate or proxy inputs where daily country-specific sovereign data are unavailable. Sovereign CDS is unavailable for the current US confidence assessment. See [public release boundary](docs/public_release_boundary.md) and [Stage 4 scope](docs/methodology/stage4_scope.md).

## Research integrity and limitations

- Features/regimes are backward-looking and use truncated-history and future-data-poisoning checks.
- The global component is contemporaneous leave-one-out; it is not a fitted forward-looking factor.
- Frozen-input updates are deterministic; FDR, OOS, and incremental-information failures remain reported.
- This is diagnostic, not causal proof or a validated trading signal.
- Evidence blocks reuse correlated market information; support indices are not probabilities.
- Country channels use proxies unevenly, structural-vulnerability readings are weight-sensitive context, and the public snapshot may be stale.
- Raw-data redistribution is intentionally limited; provider terms still apply.

## AI-context export

Stage 8 writes deterministic JSON and Markdown context exports. No external AI/API call is part of scoring or attribution. An external model may be used manually for verified-news interpretation, but exported instructions require separation of market evidence, verified events, and inference; scores remain deterministic.

## Further documentation

- [Stage 8 adversarial audit](docs/validation/stage8_audit.md)
- [Stage 8 post-fix validation](docs/validation/stage8_postfix_validation.md)
- [Experimental forecasting branch](experiments/README.md)
- [Environment and data modes](docs/environment.md)
- [Public release boundary and provenance](docs/public_release_boundary.md)
