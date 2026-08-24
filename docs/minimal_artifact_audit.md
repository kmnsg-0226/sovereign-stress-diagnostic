# Minimal-artifact audit

## Scope and index state

This analysis uses the current staged candidate set: 156 files, approximately 16.8 MB. It makes no exclusion, unstage, move, data, or `.gitignore` change. The report is retained in the approved public boundary as the record of that decision.

## Definitely keep

| Path | Size | Reason | Regenerable? | Referenced? | Research value | Recommendation |
| --- | ---: | --- | --- | --- | --- | --- |
| `data/dashboard/**` (25 files) | 4.3 MB | Complete six-page snapshot; `dashboard.py` directly loads 13 top-level artefacts and all 12 country context exports | Yes, with local raw cache | Yes, by dashboard | Current production state | KEEP — REQUIRED |
| `data/dashboard/ai_context/**` (12 files) | 96 KB | Page 6 reads both JSON and Markdown for each country and exposes them as downloads | Yes, via Stage 8 | Yes, by dashboard | Current diagnostic exports | KEEP — REQUIRED |
| `audit/*.csv` | 12 KB | LOO, origin-sensitivity, and driver-sensitivity robustness evidence | Yes | Yes, validation docs | Stage 8 credibility | KEEP — CORE EVIDENCE |
| `data/processed/stage5_{comparison,signature,windows}.csv` | small | Inputs to integrity baseline; comparison table is rendered on Page 5 | Yes | Yes | Current sovereign framework | KEEP — REQUIRED |
| `data/processed/stage6_{validation,controls,matrix,channels}.csv` | 3.5 MB | Page 5 and integrity baseline use these; channels support current Stage 8 production lineage | Yes | Yes | Production validation | KEEP — REQUIRED |
| `data/processed/{daily,features,regimes,uk_daily}.csv` | 5.0 MB | Foundational frozen research panels documented in README | Yes | Yes | Research lineage | KEEP — CORE EVIDENCE |
| `data/processed/stage4_*.csv` | 0.8 MB | Directly supports Stage 4 scope, power, and case-study documentation | Yes | Yes | Historical validation | KEEP — CORE EVIDENCE |
| Research/production Python, tests, docs, configuration | n/a | Required source and reproducibility record | n/a | Yes | Essential | KEEP — REQUIRED |

## Safe exclusion candidates

| Path | Size | Reason | Regenerable? | Referenced? | Research value | Recommendation |
| --- | ---: | --- | --- | --- | --- | --- |
| `data/processed/stage3_analogues.csv` | small | Earlier-stage intermediate; no direct dashboard or documentation consumer | Yes | No direct consumer | Low once code remains | EXCLUDE — REGENERABLE INTERMEDIATE |
| `data/processed/stage3_current_episode.csv` | small | Earlier-stage intermediate | Yes | No direct consumer | Low | EXCLUDE — REGENERABLE INTERMEDIATE |
| `data/processed/stage3_es_{80,90,indep80,indep90,strict90}.csv` | 60 KB total | Threshold variants preserved by source code; not a current dashboard input | Yes | No direct consumer | Low | EXCLUDE — REGENERABLE INTERMEDIATE |
| `data/processed/stage35_2026_percentiles.csv` | small | Diagnostic intermediate; current dashboard uses bundled Stage 8 outputs instead | Yes | No direct consumer | Low | EXCLUDE — REGENERABLE INTERMEDIATE |
| `experiments/outputs/calibration.csv` | small | Underlies retained calibration figure; not needed alongside the figure/result tables | Yes | No direct consumer | Low | EXCLUDE — REDUNDANT |
| `experiments/outputs/conditional_coefficients.csv` | small | Raw detail duplicated by retained conditional summaries | Yes | No direct consumer | Moderate | EXCLUDE — REGENERABLE INTERMEDIATE |
| `experiments/outputs/country_holdout.csv` | small | Superseded by retained conditional country-holdout result | Yes | No direct consumer | Low | EXCLUDE — REDUNDANT |
| `experiments/outputs/event_level_results.csv` | small | Detailed intermediate; verdict preserved by retained OOS and robustness tables | Yes | No direct consumer | Low | EXCLUDE — REGENERABLE INTERMEDIATE |
| `experiments/outputs/global_neutral_comparison.csv` | small | Diagnostic detail behind closed branch | Yes | No direct consumer | Moderate | EXCLUDE — REGENERABLE INTERMEDIATE |
| `experiments/outputs/leave_one_event_out.csv` | small | Detailed table; final conditional LOO table is retained | Yes | No direct consumer | Moderate | EXCLUDE — REDUNDANT |
| `experiments/outputs/matched_raw_stress.csv` | small | Retained figure presents the same high-stress finding | Yes | No direct consumer | Moderate | EXCLUDE — REPRESENTATIVE FIGURE RETAINED |
| `plots/{2s30s,30y_nominal_real_breakeven,30y_nominal_vs_real,dxy,gold,stage2_variants}.png` | under 1 MB total | Legacy exploratory figures; score/correlation figures communicate the core Stage 2 evidence more directly | Yes | No direct README link | Low | EXCLUDE — REGENERABLE INTERMEDIATE |
| `plots/stage35_subtype_returns.png` | small | Legacy exploratory visual; subtype conclusion remains in code/results | Yes | No direct README link | Low | EXCLUDE — REGENERABLE INTERMEDIATE |
| `plots/stage3_buckets_{EFA_SPY,GDX_SPY,VNQ_SPY}.png` | small | Multiple legacy return-path variants; source and final Stage 3C figure remain | Yes | No direct README link | Low | EXCLUDE — REDUNDANT |
| `plots/{stage3_current_episode,stage3_event_paths}.png` | small | Historical visual intermediates, not current public narrative | Yes | No direct README link | Low | EXCLUDE — REGENERABLE INTERMEDIATE |

## Review-required candidates

| Path | Reason for review | Recommendation |
| --- | --- | --- |
| `data/dashboard/{diagnostic_confidence.csv,stress_dynamics.parquet}` | Not directly loaded by current dashboard, but produced by Stage 8 and useful for production-output completeness | KEEP in either option |
| `data/audit.csv` | Source-audit evidence; no current dashboard dependency | KEEP conservatively; exclude only in portfolio-clean option |
| `data/processed/stage3b_*.csv`, `stage3c_*.csv`, `stage35_{episodes,outcomes}.csv` | Strong historical research lineage but not dashboard inputs; removing them reduces tabular replication detail | KEEP conservatively; portfolio-clean may exclude |
| `experiments/outputs/freeze_after2.txt` | Byte-identical to `freeze_after.txt` in the staged snapshot | Safe redundant exclusion in portfolio-clean |
| `plots/stage3b_*.png`, `plots/stage4_uk_*.png` | Useful historical illustration but not README-linked | Keep conservatively; exclude in portfolio-clean |

## Suggested representative experiment outputs

Keep these to substantiate the closed forecasting branch: `oos_metrics.csv`, `conditional_incremental_metrics.csv`, `conditional_robustness.csv`, `conditional_loeo.csv`, `conditional_country_holdout.csv`, `model_comparison.png`, `matched_raw_stress_escalation.png`, `freeze_before.txt`, and `freeze_after.txt`.

`freeze_before.txt` and `freeze_after.txt` establish the production-freeze check referenced by `experiments/README.md`; `freeze_after2.txt` adds no separate public evidence.

## Suggested representative figures

Keep: `stage2_score.png`, `stage2_gold_real_corr.png`, `stage3c_incremental.png`, `stage4_purified_scores.png`, `stage4_gilt_crisis.png`, and `stage35_pca_clusters.png`. These retain the research arc while avoiding a gallery of repeated exploratory variants.

## Proposed boundaries

### Option A — conservative cleanup

- **129 files, approximately 15.1 MB** (before staging this report).
- Exclude the 27 exact paths/pattern members listed under Safe exclusion candidates.
- Retains all other processed research tables, most experiment diagnostics, and half of the historical figures.
- Dashboard behavior, Stage 8 test, snapshot loading, production imports, and documentation links remain intact because none of the excluded files is consumed by them.

### Option B — portfolio clean

- **99 files, approximately 14.0 MB** (before staging this report).
- Includes Option A exclusions plus: `data/audit.csv`; `data/processed/stage35_{episodes,outcomes}.csv`; all `data/processed/stage3b_*.csv`; all `data/processed/stage3c_*.csv`; `experiments/outputs/{conditional_coefficient_stability,conditional_pr_auc_comparison,raw_vs_excess_events,roc_pr_calibration}.png`; `experiments/outputs/freeze_after2.txt`; and `plots/{stage3b_forward_paths_precious,stage3b_forward_paths_rates_gold,stage3b_placebo_gdx,stage4_uk_20y_breakeven,stage4_uk_20y_nominal_vs_real,stage4_uk_2s20s}.png`.
- Retains code, full dashboard snapshot, Stage 8 audits, core processed panels, final Stage 4 evidence, and a compact experimental/falsification record.
- Does not break the dashboard or Stage 8 test, but removes much of the tabular replication trail for Stages 3B/3C/3.5.

## Recommendation

Choose **conservative cleanup** for the first public commit. It removes 27 generated or duplicate artefacts while keeping the full research lineage available. No candidate should be excluded until the selected boundary is approved and then validated in a fresh clone.
