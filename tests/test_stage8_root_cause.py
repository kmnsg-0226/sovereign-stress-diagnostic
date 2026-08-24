"""Small deterministic guard for Stage 8's contemporaneous global decomposition."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stage8_root_cause as s8


def test_global_factor_uses_same_date_observations():
    idx = pd.to_datetime(["2026-01-01", "2026-01-02"])
    a = pd.DataFrame({k: [10, 90] for k in s8.CORE}, index=idx)
    b = pd.DataFrame({k: [30, 10] for k in s8.CORE}, index=idx)
    c = pd.DataFrame({k: [50, 30] for k in s8.CORE}, index=idx)
    d = pd.DataFrame({k: [70, 50] for k in s8.CORE}, index=idx)
    out = s8.global_local({"A": a, "B": b, "C": c, "D": d})
    got = out.query("country == 'A'")
    assert got.GlobalComponent.tolist() == [50.0, 30.0]
    assert got.CountrySpecificExcess.tolist() == [-40.0, 60.0]
    assert (got.ObservedCoreStress - got.GlobalComponent - got.CountrySpecificExcess).abs().max() == 0


if __name__ == "__main__":
    test_global_factor_uses_same_date_observations()
    print("stage8 deterministic decomposition: OK")
