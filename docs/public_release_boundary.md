# Public release boundary

The public repository is a reproducible research snapshot. It bundles the dashboard and processed research outputs, but not third-party source caches. Categories below cover every meaningful repository path.

| Path | Category | Reason | Tracked? | Regeneration method | Licensing / provenance note |
| --- | --- | --- | --- | --- | --- |
| `dashboard.py`, `update_live.py`, `stage8_root_cause.py` | A. Track in Git | Current application and live-update entry points | Yes | Source | Project-authored code |
| `stage5_countries.py`, `stage6_monitor.py`, `stage7_conditions.py` | A. Track in Git | Production dependencies of `update_live.py` | Yes | Source | Project-authored code |
| `fetch_data.py`, `fetch_uk.py` | A. Track in Git | Public source-ingestion and provenance utilities | Yes | Source | Project-authored code; uses third-party sources at runtime |
| `stage2.py`–`stage5_audit.py` | A. Track in Git | Frozen research lineage, validation, and falsification evidence | Yes | Source | Project-authored research code |
| `tests/test_stage8_root_cause.py` | A. Track in Git | Deterministic Stage 8 regression guard | Yes | Source | Project-authored test |
| `.streamlit/config.toml`, `.python-version`, `requirements.txt` | A. Track in Git | Portable runtime configuration | Yes | Source | Project-authored configuration |
| `README.md`, `docs/`, `AGENTS.md` | A. Track in Git | Public documentation and repository guidance | Yes | Source | Project-authored documentation |
| `audit/`, `data/audit.csv` | A. Track in Git | Compact LOO, origin-sensitivity, driver-sensitivity, and source-audit evidence | Yes | Produced by Stage 8 audit workflow | Derived project output |
| `data/dashboard/` | D. Optional snapshot | Compact frozen dashboard snapshot required for offline rendering | Yes | `python update_live.py` with populated local cache | Derived data; includes no raw source archives |
| `data/processed/` | D. Optional snapshot | Research/validation outputs needed by dashboard history and reproducibility review | Yes | Stage scripts plus source cache | Derived data; review before redistribution if source licences change |
| `plots/` | A. Track in Git | Research figures referenced by existing documentation and scripts | Yes | Stage/fetch scripts | Derived figures |
| `experiments/` source, README, CSV/PNG summaries, freeze manifests | A. Track in Git | Closed forecasting branch and retained negative evidence | Yes | Experiment scripts | Project-authored/derived research output |
| `experiments/outputs/preds_*.parquet`, `transition_features.parquet` | C. Regenerable | Transient model-level predictions/features; summaries remain tracked | No | Experiment scripts | Derived scratch output, no public snapshot need |
| `data/raw/glcnominalddata.zip`, `data/raw/glcrealddata.zip` | B. Local-only / ignore | 37 MB and 24 MB BoE GLC source-cache archives | No | Existing source-fetch workflow | REVIEW: third-party archive redistribution should be confirmed |
| `data/raw/fred_*.csv` (16 files) | B. Local-only / ignore | FRED source cache | No | Existing fetch scripts | REVIEW: cite source/API terms; do not redistribute by default |
| `data/raw/treasury_yield_curve_*.csv`, `treasury_real_yield_curve_*.csv` (48 files) | B. Local-only / ignore | US Treasury source cache | No | Existing fetch scripts | Likely public-source data; bundled redistribution not assessed |
| `data/raw/treasurydirect_bonds.json` | B. Local-only / ignore | TreasuryDirect cache | No | `update_live.py` source workflow | REVIEW: source terms not audited |
| `data/raw/yahoo*.csv` (8 files) | B. Local-only / ignore | Yahoo Finance cache | No | Existing fetch scripts | REVIEW: redistribution/provenance not established |
| `data/raw/imf_*.json` (2 files) | B. Local-only / ignore | IMF WEO cache | No | Existing fetch scripts | REVIEW: cite IMF terms/version when publishing data |
| `data/raw/lbma_*.json` (2 files) | B. Local-only / ignore | LBMA cache | No | Existing fetch scripts | REVIEW: redistribution/provenance not established |
| `data/raw/ecb_*.csv` (2 files), `bbk_bund10.csv`, `jgb_all.csv` | B. Local-only / ignore | ECB, Bundesbank, and Japan bond source caches | No | Existing fetch scripts | REVIEW: source-specific redistribution terms not audited |
| `.codex/`, `graphify-out/` | B. Local-only / ignore | Local agent/knowledge-graph tooling | No | Local tooling | Contains local configuration; not public-release content |
| `__pycache__/`, `*.pyc`, `.streamlit/cache/`, editor files, `.env*` | C. Regenerable | Runtime, editor, and secret-bearing local artefacts | No | Runtime/editor | Never publish secrets |

## Raw-data policy

All 83 `data/raw/` files remain on disk and are ignored. Their source groups are BoE GLC archives (2), FRED (16), US Treasury curves (48), TreasuryDirect (1), Yahoo Finance (8), IMF WEO (2), LBMA (2), ECB (2), Bundesbank (1), and Japan government bonds (1). Existing fetch/update code is the acquisition path. The public repository does not need these bytes to render the bundled dashboard snapshot.

## Snapshot policy

Track the complete `data/dashboard/` snapshot (about 4.3 MB) and `data/processed/` research snapshot (about 9 MB). This supports dashboard rendering and historical review without network access. The public snapshot does **not** support `update_live.py --offline`, because that command deliberately requires the ignored local raw cache. See [environment.md](environment.md) for the two supported modes.

## Approved conservative exclusions

The 27 exact regenerable or redundant artifacts listed under **Option A — conservative cleanup** in [minimal_artifact_audit.md](minimal_artifact_audit.md) are retained locally and ignored. This approved boundary excludes no `data/dashboard/` file and no Page 5 processed input.

## Provenance review

Bundled datasets are derived from third-party sources and remain subject to their original providers' terms.

- **CLEAR:** project-authored code, tests, documentation, audit outputs, experiment summary outputs, and figures.
- **LIKELY OK:** transformed dashboard and processed snapshots, subject to confirming source-data terms before redistribution.
- **REVIEW:** all third-party raw source caches; none are proposed for tracking.
- **DO NOT DISTRIBUTE:** no files were positively identified in this audit, but unreviewed raw caches are excluded by default.
