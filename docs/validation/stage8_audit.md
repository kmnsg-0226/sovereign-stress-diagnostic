# Stage 8 adversarial audit

**Verdict: B — SOUND BUT NEEDS SPECIFIC FIXES.** No production result was changed.

## Critical methodological errors

None found. The production identity holds exactly for all 34,651 complete decomposition rows:
`ObservedCoreStress = GlobalComponent + CountrySpecificExcess`. The global component is contemporaneous; the implementation does not fit a rolling or future-derived factor. Stage 8 consumes Stage 5–7 outputs and does not feed them back.

## Material weaknesses

1. **Origin labels include the country being diagnosed in the global median.** The current leave-one-out calculation does not flip any current-country label, including the US (46.2 including the US vs 42.5 excluding it; both global-dominated), but the benchmark is mechanically self-influenced. See `audit/stage8_loo_current.csv`.
2. **The current US origin is borderline.** A bounded ±5-point perturbation can change it from `GLOBAL-DOMINATED` to `COUNTRY-SPECIFIC`; the same is true for US 2026, France 2024, and the Germany control. It should be reported as a boundary-sensitive descriptive label, not a robust fact. See `audit/stage8_origin_sensitivity.csv`.
3. **Evidence scores double-count shared constructs.** Rate-gauge movement appears in inflation, fiscal/term premium, and growth/reflation; real-rate/breakeven logic appears in monetary and fiscal; origin/global/excess enters monetary, fiscal, sovereign credibility, and global macro. Scores are therefore rule-consistency summaries, not independent hypothesis likelihoods.
4. **Information content is not comparable across hypotheses.** Funding/liquidity has one 60-point trigger and sovereign CDS is always unavailable; technical is permanently zero; global macro and monetary obtain points directly from the origin label. Missing inputs usually suppress scores rather than normalize their denominator, so countries with sparse data can have lower attainable support. Confidence partially discloses this but does not make evidence scores comparable.

## Minor weaknesses

- Coverage changes materially through history (complete-row country coverage ranges from 0 to 6). The code safely returns `MIXED` below three countries, but values at coverage 3 remain fragile.
- `Market relief` is US-only and is driven by a short financial-conditions change, while `Underlying resolution` uses core-stress level/change and country excess. They are conceptually distinct, but both are downstream market measures; no historical intervention validation is implemented.
- Dynamics uses observations, not calendar sessions. A holiday/missing-data gap can make 5D/20D changes and persistence hard to compare across countries; breadth denominators explicitly vary for extended channels.
- The dashboard correctly says “Evidence support — not probability” and “not causal proof,” but `GLOBAL-DOMINATED` is shown as a card without its self-inclusion caveat or boundary sensitivity.

## Sensitivity and historical challenge

Single-score ±10% perturbations leave the current US `NO DOMINANT DRIVER` result unchanged, although US-2026 historical peak can switch to fiscal/term premium. The analysis is constrained because the engine defines threshold points rather than separable fitted weights. See `audit/stage8_driver_sensitivity.csv`.

| Case | Stage 8 diagnosis | Adversarial reading |
|---|---|---|
| UK 2022 | Tied/no dominant; monetary, fiscal and credibility support | Economically plausible but global-dominated conflicts with the familiar country-specific gilt episode; origin is a median-relative label, not causality. |
| Italy 2018 | Sovereign credibility | Plausible; 10-point top gap is fragile and aggregate ECB proxies limit confirmation. |
| France 2024 | Tied/no dominant | Plausible ambiguity; origin is boundary-sensitive. |
| Germany control | Growth/reflation | Useful negative control; origin is boundary-sensitive and should not be overread. |
| Japan 2025–26 | Tied/no dominant | Low confidence because inputs are stale/missing. |
| US 2026 | Historical peak: fiscal/term premium can win; current: no dominant driver | Quantitatively defensible ambiguity, but ordinary real-rate, fiscal-term-premium, and credibility narratives remain live. |
| Taper Tantrum | Tied monetary/growth | Plausible; no independent monetary-vs-growth identification. |
| Inflation 2022 | Growth/reflation | A reasonable researcher may call this inflation/real-rate repricing; score reuse makes the winner descriptive only. |
| Reflation 2016 | Growth/reflation | Plausible and robust enough for the fixed rules. |
| COVID risk-off | Risk-off | Plausible but the score is threshold-sensitive. |

## Current US challenge

The observed quantitative state supports a high and accelerating core score (74.5), a non-trivial country excess (+28.3), easing financial conditions, and unresolved underlying stress. The engine is right to avoid a dominant-cause claim. A fiscal/term-premium interpretation is supported by the historical peak and the 85 support score; it is contradicted by the same global component that supports a global real-rate shock. A credibility interpretation is supported by country excess/transmission but lacks sovereign CDS and funding stress. A benign growth/reflation interpretation has no decisive advantage. `Market relief = YES` and `Underlying resolution = NOT CONFIRMED` are substantively possible because the former reflects near-term US financial conditions and the latter still requires lower core stress.

## Reproducibility, leakage, and UI

- The code contains no external AI/API call in Stage 8. Context files are exports only.
- The contemporaneous decomposition test passes by inspection and the arithmetic audit found zero identity error.
- The requested live-pipeline double run could not be completed in this sandbox: `stage6_monitor.load_all()` forces a TreasuryDirect network refresh and DNS/network access is unavailable. No production data were changed.
- Dashboard semantic QA was performed on Page 6 at narrow width. It visibly states both major caveats (non-causal attribution and non-probability evidence); no unambiguously misleading presentation change was made.

## Recommended fixes before final packaging

1. Add a leave-one-out robustness field/display and label origin as borderline where it flips under the predeclared perturbation.
2. Publish an evidence-input map and normalize/qualify support by available evidence; do not compare raw 0–100 values across sparse and rich hypotheses.
3. Add deterministic tests for stale/missing inputs, holiday gaps, self-inclusion, and frozen-input idempotency using local fixtures so they do not require network.
4. Keep the current US conclusion: **no dominant driver; fiscal/term premium and monetary/real-rate are co-leading explanations, with credibility unresolved.**
