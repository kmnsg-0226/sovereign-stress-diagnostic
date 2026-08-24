# Stage 8 post-fix validation

## Changes

- `GlobalComponent` is now the contemporaneous leave-one-country-out median of the three comparable channels. It is undefined below three available peers; the origin rule consequently returns `MIXED` there.
- `origin_robustness` and `nearest_alternative_origin` use the predeclared fixed ±5-point audit grid. They disclose sensitivity and do not change the origin rule.
- Evidence Support is documented and displayed as an overlapping deterministic diagnostic index, not a probability or precise likelihood ranking. The existing 10-point `NO DOMINANT DRIVER` margin remains unchanged.
- `python3 update_live.py --offline` reads only existing caches and fails loudly if one is absent. Offline output timestamps are deterministic so complete output hashes can be compared.

## Current US

Core stress remains **74.5** and Extended diagnostic **59.5**. The corrected LOO global component is **42.5** and country-specific excess is **+32.0** (three peers). Origin remains `GLOBAL-DOMINATED`, marked `BOUNDARY-SENSITIVE` versus `COUNTRY-SPECIFIC`; primary driver remains `NO DOMINANT DRIVER`, with fiscal/term premium secondary.

## Validation

- Decomposition identity: maximum absolute error **0.0** across **30,069** defined LOO rows.
- Offline updater: two complete runs produced the identical aggregate SHA-256 `3729faf7c9b6a63d70fdf695bf8c156a4d962358750b5271a6b932cc18baee67`.
- Existing contemporaneous-decomposition test and Python compilation pass.
- The LOO correction legitimately changes the US current global/excess values from 46.2/+28.3 to 42.5/+32.0; the monitor score and primary interpretation do not change.

## Remaining issues

- **MATERIAL:** Evidence blocks intentionally overlap; raw support scores remain non-independent and data availability differs by country.
- **MINOR:** Peer coverage of three is valid but less robust than broad coverage; Page 6 now discloses boundary sensitivity.
- **NONE:** No external AI/API call is introduced by Stage 8 or offline mode.

**Verdict: B — READY WITH MINOR DISCLOSURES.**
