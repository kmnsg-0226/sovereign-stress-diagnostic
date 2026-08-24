"""Deterministic checksum of the frozen production framework.

Run before and after any experiment. Any difference means the experiment leaked into
production and must be reverted.
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROD_CODE = ["stage5_countries.py", "stage6_monitor.py", "stage7_conditions.py",
             "update_live.py", "dashboard.py"]
PROD_OUT = ["data/processed/stage6_validation.csv", "data/processed/stage6_controls.csv",
            "data/processed/stage5_comparison.csv", "data/dashboard/current_country_states.csv",
            "data/dashboard/us_live_state.json"]


def digest():
    out = {}
    for rel in PROD_CODE + PROD_OUT:
        p = ROOT / rel
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else "MISSING"
    return out


if __name__ == "__main__":
    for k, v in digest().items():
        print(f"  {v}  {k}")
