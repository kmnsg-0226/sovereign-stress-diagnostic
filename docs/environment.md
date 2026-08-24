# Environment and data modes

Use Python 3.11 and install dependencies with:

```bash
python -m pip install -r requirements.txt
```

## Bundled snapshot mode

The tracked `data/dashboard/` and `data/processed/` snapshots allow the dashboard to render without network access:

```bash
streamlit run dashboard.py
```

The snapshot is a fixed research artefact, not a live feed.

## Full refresh mode

`data/raw/` is an ignored local source cache. Populate it with the existing fetch/update scripts and source data before running a full refresh:

```bash
python update_live.py
```

`python update_live.py --offline` is intentionally a local-cache mode. It requires the ignored raw cache and is expected to fail clearly in a public snapshot-only clone rather than access the network.
