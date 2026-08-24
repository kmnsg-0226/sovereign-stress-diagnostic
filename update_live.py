"""Stage 7 live updater: refresh all layers and write dashboard artefacts.

  fetch -> validate timestamps -> sovereign channels -> financial conditions
  -> BTC diagnostics -> policy-event state (fills PENDING windows automatically)
  -> write data/dashboard/*

Idempotent: re-running with unchanged inputs reproduces identical outputs.
Run:  python3 update_live.py
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

CORE_CHANNELS = ["RatesStress", "FXHardAssetStress", "FinancialTransmissionStress"]
ALL_CHANNELS = CORE_CHANNELS + ["FundingStress", "LiquidityStress"]
TODAY_D = "2026-08-20"
OFFLINE = "--offline" in sys.argv
if OFFLINE:
    os.environ["RISK_MODEL_OFFLINE"] = "1"

STRUCT_BUCKET = lambda v: "HIGH" if v >= 50 else ("MODERATE" if v >= 25 else "LOW")
DIVERGENCE_TEXT = {
    "SOV_UP_CONDITIONS_EASING": "Sovereign stress elevated while financial conditions ease",
    "BOTH_WORSENING": "Sovereign stress and financial conditions both deteriorating",
    "BOTH_IMPROVING": "Sovereign stress easing alongside easier financial conditions",
    "SOV_DOWN_CONDITIONS_TIGHTENING": "Sovereign stress easing while financial conditions tighten",
    "FLAT": "No material divergence",
}

import numpy as np
import pandas as pd

import stage5_countries as s5
import stage8_root_cause as s8
import stage7_conditions as _s7_pre
import stage6_monitor as s6
import stage7_conditions as s7

ROOT = Path(__file__).parent
PROC, DASH = ROOT / "data/processed", ROOT / "data/dashboard"
DASH.mkdir(parents=True, exist_ok=True)


def btc_checklist(d, b, sov, t):
    """Expose the ACTUAL frozen hard-asset rule, condition by condition. Thresholds unchanged."""
    sv = float(sov.reindex(d.index).ffill(limit=5).loc[t])
    conds = [
        ("BTC 20D return > 0", float(b.btc_20d.loc[t]) > 0, f"{b.btc_20d.loc[t]:+.1f}%"),
        ("Gold 20D return > 0", float(d.GLD.pct_change(20).loc[t] * 100) > 0,
         f"{d.GLD.pct_change(20).loc[t]*100:+.1f}%"),
        ("USD weaker (DXY 20D < 0)", float(d.dxy.pct_change(20).loc[t]) < 0,
         f"{d.dxy.pct_change(20).loc[t]*100:+.1f}%"),
        ("Sovereign stress >= 60", sv >= 60, f"{sv:.1f}"),
    ]
    return [{"condition": c, "met": bool(m), "value": v} for c, m, v in conds]


def main():
    now = f"{TODAY_D}T00:00:00+00:00" if OFFLINE else datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"update_live  {now}")
    if OFFLINE:
        print("  offline mode: cached local sources only")

    # ---- Layer A + B (frozen sovereign framework, unchanged)
    struct, extra = s6.structural()
    data = s6.load_all()
    states, chan_hist, panel_hist = [], {}, {}
    for c in s6.COUNTRIES:
        d = s6.country_panel(c, data)
        C = s6.channels(d, c)
        ch, n, state = s6.credibility(d, C)
        chan_hist[c] = C
        panel_hist[c] = d
        last = C.dropna(subset=["OverallMarketStress"]).index[-1]
        core = float(C.loc[last, CORE_CHANNELS].mean())
        n_used = int(C.loc[last, ALL_CHANNELS].notna().sum())
        days_stale = int((pd.Timestamp(TODAY_D) - last.normalize()).days)
        fresh = ("CURRENT" if days_stale <= 3 else
                 "DELAYED" if days_stale <= 10 else "STALE")
        states.append({"country": c, "asof": str(last.date()),
                       "core_comparable_stress": round(core, 1),
                       "extended_diagnostic": round(float(C.loc[last, "OverallMarketStress"]), 1),
                       "n_channels_used": n_used,
                       "days_stale": days_stale, "freshness_status": fresh,
                       "structural_0_100": struct.loc[c, "vulnerability_0_100"],
                       "structural_debt_only": struct.loc[c, "debt_only_0_100"],
                       "structural_deficit_only": struct.loc[c, "deficit_only_0_100"],
                       **C.loc[last].round(1).to_dict(),
                       "channels_fired": int(n.loc[last]), "monitor_state": state.loc[last],
                       "matrix_cell": s6.matrix_cell(struct.loc[c, "vulnerability_0_100"],
                                                     C.loc[last, "OverallMarketStress"])})
    CS = pd.DataFrame(states).set_index("country")
    sr = struct[["vulnerability_0_100", "debt_only_0_100", "deficit_only_0_100"]]
    CS["structural_range_low"] = sr.min(axis=1).round(0)
    CS["structural_range_high"] = sr.max(axis=1).round(0)
    CS["structural_bucket"] = sr.vulnerability_0_100.map(STRUCT_BUCKET)
    CS["structural_weight_sensitive"] = (CS.structural_range_high -
                                         CS.structural_range_low) > 30
    CS.to_csv(DASH / "current_country_states.csv")

    # ---- Layer D: financial conditions (US)
    d = s7.us_inputs()
    fc = s7.financial_conditions(d)
    b = s7.btc_diagnostics(d)
    us_sov = chan_hist["US"].OverallMarketStress
    F, regime = s7.btc_regime(d, b, us_sov)
    div = s7.divergence(us_sov, fc.FinancialConditionsScore)

    us_core = chan_hist["US"][CORE_CHANNELS].mean(axis=1)
    hist = pd.concat([fc,
                      us_sov.reindex(fc.index).ffill(limit=5).rename("SovereignStress"),
                      us_core.reindex(fc.index).ffill(limit=5).rename("SovereignStressCore")],
                     axis=1)
    hist.to_parquet(DASH / "financial_conditions_history.parquet")
    pd.concat([b, regime.rename("btc_regime")], axis=1).to_parquet(
        DASH / "btc_regime_history.parquet")

    # ---- Layer C: policy events, PENDING windows filled automatically when sessions exist
    ev_rows = []
    for e in s7.POLICY_EVENTS:
        rec = dict(e)
        if e["country"] == "US":
            w, t0 = s7.event_windows(d, fc, e["date"])
            lab, kk = s7.transmission_label(w)
            rec["t0_used"] = t0
            rec["transmission"] = lab
            rec["windows_available"] = ",".join(
                k for k in s7.WINDOWS if w.loc[k, "nom30"] != "PENDING")
            rec["windows_pending"] = ",".join(
                k for k in s7.WINDOWS if w.loc[k, "nom30"] == "PENDING")
            w.to_csv(DASH / "policy_event_us_2026_windows.csv")
        else:
            rec["transmission"] = "not_scored (non-US: FC score is US-only)"
        ev_rows.append(rec)
    pd.DataFrame(ev_rows).to_csv(DASH / "policy_events.csv", index=False)

    # ---- Stage 8: deterministic attribution only.  It consumes the frozen channels above
    # and writes separate artefacts; it never feeds any Stage 5--7 calculation.
    btc_context = {"regime": str(regime.dropna().iloc[-1]),
                   "asof": str(b.dropna(subset=["btc_20d"]).index[-1].date()),
                   "btc_20d": round(float(b.dropna(subset=["btc_20d"]).btc_20d.iloc[-1]), 1)}
    s8.build(panel_hist, chan_hist, CS, fc, pd.DataFrame(ev_rows), btc=btc_context,
             structural=struct)

    # ---- live vs confirmed
    conf_idx = fc.dropna(subset=["FinancialConditionsScore"]).index
    confirmed = conf_idx[conf_idx <= s7.CONFIRMED_CUTOFF][-1]
    live = conf_idx[-1]
    lastb = b.dropna(subset=["btc_20d"]).index[-1]

    us_state = {
        "generated_utc": now,
        "confirmed_through": str(confirmed.date()),
        "live_through": str(live.date()),
        "sovereign": {
            "monitor_state": CS.loc["US", "monitor_state"],
            "core_comparable_0_100": float(CS.loc["US", "core_comparable_stress"]),
            "extended_diagnostic_0_100": float(CS.loc["US", "extended_diagnostic"]),
            "n_channels_used": int(CS.loc["US", "n_channels_used"]),
            "days_stale": int(CS.loc["US", "days_stale"]),
            "freshness_status": CS.loc["US", "freshness_status"],
            "channels_fired": int(CS.loc["US", "channels_fired"]),
            "asof": CS.loc["US", "asof"],
            "RatesStress": float(CS.loc["US", "RatesStress"]),
            "FXHardAssetStress": float(CS.loc["US", "FXHardAssetStress"]),
            "FinancialTransmissionStress": float(CS.loc["US", "FinancialTransmissionStress"]),
        },
        "structural": {"combined": float(struct.loc["US", "vulnerability_0_100"]),
                       "debt_only": float(struct.loc["US", "debt_only_0_100"]),
                       "deficit_only": float(struct.loc["US", "deficit_only_0_100"]),
                       "range_low": float(min(struct.loc["US", ["vulnerability_0_100",
                                        "debt_only_0_100", "deficit_only_0_100"]])),
                       "range_high": float(max(struct.loc["US", ["vulnerability_0_100",
                                         "debt_only_0_100", "deficit_only_0_100"]])),
                       "bucket": STRUCT_BUCKET(float(struct.loc["US", "vulnerability_0_100"]))},
        "financial_conditions": {
            "confirmed_score": round(float(fc.FinancialConditionsScore.loc[confirmed]), 1),
            "confirmed_direction": fc.FCDirection.loc[confirmed],
            "live_score": round(float(fc.FinancialConditionsScore.loc[live]), 1),
            "live_direction": fc.FCDirection.loc[live],
            "subchannels_live": {k: round(float(fc.loc[live, k]), 1) for k in s7.FC_BLOCKS},
            "subchannels_confirmed": {k: round(float(fc.loc[confirmed, k]), 1) for k in s7.FC_BLOCKS},
        },
        "btc": {"regime": regime.loc[lastb], "asof": str(lastb.date()),
                "ret_20d": round(float(b.btc_20d.loc[lastb]), 1),
                "vs_spy_20d": round(float(b.btc_vs_spy20.loc[lastb]), 1),
                "vs_gold_20d": round(float(b.btc_vs_gold20.loc[lastb]), 1),
                "corr_spy_60": round(float(b.corr_spy_60.loc[lastb]), 2),
                "corr_gold_60": round(float(b.corr_gold_60.loc[lastb]), 2),
                "rule_checklist": btc_checklist(d, b, us_sov, lastb)},
        "divergence_code": div.iloc[-1] if len(div) else "FLAT",
        "divergence_text": DIVERGENCE_TEXT.get(div.iloc[-1] if len(div) else "FLAT", "n/a"),
        "fc_change_confirmed_to_live": round(
            float(fc.FinancialConditionsScore.loc[live] -
                  fc.FinancialConditionsScore.loc[confirmed]), 1),
        "sov_fc_correlation": round(float(hist.SovereignStress.corr(
            hist.FinancialConditionsScore)), 3),
    }
    (DASH / "us_live_state.json").write_text(json.dumps(us_state, indent=2))

    # ---- freshness
    fresh = [
        ("US Treasury / FRED rates", "daily", str(d.nom30.dropna().index[-1].date()), "1 business day", "confirmed"),
        ("Yahoo equities/FX/ETF", "daily", str(d.SPY.dropna().index[-1].date()), "same day (unofficial)", "live"),
        ("BTC-USD", "daily (7d/wk)", str(d["BTC-USD"].dropna().index[-1].date()), "same day", "live"),
        ("FRED BAA10Y credit", "daily", str(d.ig.dropna().index[-1].date()), "1 business day", "confirmed"),
        ("IMF WEO structural", "annual", "current-year IMF estimate", "annual, revised", "slow"),
        ("TreasuryDirect auctions", "event", "last 30Y auction", "per auction", "event"),
    ]
    pd.DataFrame(fresh, columns=["source", "frequency", "latest", "publication_lag", "tier"]
                 ).to_csv(DASH / "data_freshness.csv", index=False)
    print(f"  sovereign(US) {us_state['sovereign']['monitor_state']}  "
          f"core={us_state['sovereign']['core_comparable_0_100']}  "
          f"extended={us_state['sovereign']['extended_diagnostic_0_100']}")
    print(f"  FC confirmed {us_state['financial_conditions']['confirmed_score']} "
          f"({us_state['financial_conditions']['confirmed_direction']}) | live "
          f"{us_state['financial_conditions']['live_score']} "
          f"({us_state['financial_conditions']['live_direction']})")
    print(f"  BTC regime {us_state['btc']['regime']}  corr(SPY,60)={us_state['btc']['corr_spy_60']} "
          f"corr(gold,60)={us_state['btc']['corr_gold_60']}")
    print(f"  corr(SovereignStress, FC) = {us_state['sov_fc_correlation']}")
    print(f"  wrote {len(list(DASH.glob('*')))} dashboard artefacts to {DASH}")
    return us_state


if __name__ == "__main__":
    main()
