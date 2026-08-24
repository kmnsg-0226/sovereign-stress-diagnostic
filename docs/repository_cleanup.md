# Repository cleanup report

## Final directory structure

```text
risk-model/
├── dashboard.py, update_live.py, stage8_root_cause.py
├── fetch_data.py, fetch_uk.py, stage5_countries.py, stage6_monitor.py, stage7_conditions.py
├── tests/
│   └── test_stage8_root_cause.py
├── data/
│   ├── raw/        # local source cache; intentionally retained and ignored
│   ├── processed/  # historical/research outputs
│   └── dashboard/  # current runtime artefacts and offline deterministic inputs
├── audit/          # compact machine-readable Stage 8 checks
├── experiments/    # closed forecasting/falsification branch and retained evidence
├── docs/
│   ├── methodology/
│   ├── validation/
│   └── repository_cleanup.md
└── plots/          # retained research figures; existing scripts write here
```

## File classification

| Category | Files/directories |
| --- | --- |
| Production | `dashboard.py`, `update_live.py`, `stage8_root_cause.py`, `stage5_countries.py`, `stage6_monitor.py`, `stage7_conditions.py`, `.streamlit/config.toml`, `data/dashboard/` |
| Tests | `tests/test_stage8_root_cause.py` |
| Research / historical | `stage2.py`, `stage3.py`, `stage35.py`, `stage3b.py`, `stage3c.py`, `stage4_case_study.py`, `stage4_power.py`, `stage4_score.py`, `stage5_audit.py`, `fetch_data.py`, `fetch_uk.py`, `data/processed/` |
| Audit | `audit/`, `data/audit.csv`, `data/processed/*audit*.csv`, `data/processed/stage6_{validation,controls,matrix}.csv` |
| Experiments | `experiments/`, including all closed forecasting outputs and freeze manifests |
| Documentation | `README.md`, `docs/`, `AGENTS.md` |
| Generated data / cache | `data/dashboard/`, local `data/raw/`, ignored `graphify-out/` and `.codex/` tooling outputs |
| Figures / assets | `plots/` |
| Delete candidate | regenerated `graphify-out/` and `.codex/` are ignored rather than deleted; they are local tooling, not public-release content |

## Files moved

| Old path | New path |
| --- | --- |
| `STAGE4_SCOPE.md` | `docs/methodology/stage4_scope.md` |
| `stage4_power.md` | `docs/validation/stage4_power.md` |
| `stage8_audit.md` | `docs/validation/stage8_audit.md` |
| `stage8_postfix_validation.md` | `docs/validation/stage8_postfix_validation.md` |
| `test_stage8_root_cause.py` | `tests/test_stage8_root_cause.py` |

References in `README.md` and the Stage 4 scope document were updated. The moved test adds only the repository root to `sys.path`; production code is unchanged.

## Files deleted

- Root, `experiments/`, and `tests/` Python bytecode caches (`__pycache__/` and `*.pyc`).

## Files intentionally retained

- All Stage 1–8 research scripts and processed outputs, including negative and falsification evidence.
- `experiments/` and its closed forecasting outputs, including freeze manifests.
- `audit/` Stage 8 sensitivity, leave-one-out, and origin-check artefacts.
- `data/raw/`, because deterministic offline operation depends on local cached inputs.
- `plots/`, because existing research scripts write there and documentation references that path.

## Public-release concerns

- `data/raw/` contains source-cache material, including BoE GLC zip archives. It remains local and ignored; confirm source licences and provide acquisition instructions before a public release.
- `data/dashboard/` is generated but retained because the dashboard and deterministic offline updater depend on it. Decide deliberately whether to version these artefacts for a runnable public snapshot.
- The largest files are raw-data caches: `glcnominalddata.zip` (37 MB), `glcrealddata.zip` (24 MB), `stage6_channels.csv` (3.5 MB), `features.csv` (3.3 MB), and the two ECB CSVs (3.0 MB each).
- A user-specific absolute path remains only in ignored local `.codex/hooks.json`; it is not public-release content.
- No `.env` files, credentials, API keys, or private tokens were found in the reviewed public candidate files.

## Remaining delete candidates

- `graphify-out/` and `.codex/` are regenerated local tooling and are now ignored. They were retained for the active development environment.
- No research, historical, audit, experiment, raw-data, or figure files were deleted on judgment grounds.
