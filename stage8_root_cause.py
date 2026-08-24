"""Stage 8 deterministic root-cause diagnosis; attribution, never causal proof.

This layer reads the frozen Stage 5--7 measurements.  It deliberately contains no
forecast target, fitted parameter, external API, or future observation.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
DASH = ROOT / "data/dashboard"
CORE = ["RatesStress", "FXHardAssetStress", "FinancialTransmissionStress"]
HYPOTHESES = [
    ("inflation", "Inflation"), ("monetary_real_rate", "Monetary / real-rate"),
    ("fiscal_term_premium", "Fiscal / term premium"),
    ("sovereign_credibility", "Sovereign credibility"),
    ("funding_liquidity", "Funding / liquidity"),
    ("growth_reflation", "Growth / reflation"), ("risk_off", "Risk-off"),
    ("global_macro", "Global macro"), ("technical", "Technical / positioning / liquidity"),
]


def _num(v):
    return pd.notna(v) and np.isfinite(v)


def _clamp(v):
    return round(float(np.clip(v, 0, 100)), 1)


def global_local(channels):
    """Contemporaneous leave-one-country-out medians; never a rolling or future fit."""
    wide = pd.concat({country: c[CORE] for country, c in channels.items()}, axis=1)
    rows = []
    for country, c in channels.items():
        peers = {k: wide.xs(k, axis=1, level=1).drop(columns=country) for k in CORE}
        global_channels = pd.DataFrame({k: peers[k].median(axis=1, skipna=True) for k in CORE})
        coverage = pd.DataFrame({k: peers[k].notna().sum(axis=1) for k in CORE})
        q = c[CORE].join(global_channels.add_prefix("Global"), how="left")
        q["ObservedCoreStress"] = q[CORE].mean(axis=1)
        q["CountriesAvailable"] = coverage.min(axis=1)
        q["GlobalComponent"] = global_channels.mean(axis=1).where(q["CountriesAvailable"] >= 3)
        q["CountrySpecificExcess"] = q["ObservedCoreStress"] - q["GlobalComponent"]
        q["country"] = country
        rows.append(q.reset_index(names="date"))
    return pd.concat(rows, ignore_index=True)


def _origin(global_component, excess, coverage):
    if coverage < 3:
        return "MIXED"
    if global_component >= abs(excess) + 10:
        return "GLOBAL-DOMINATED"
    if excess >= global_component * .25 and excess >= 10:
        return "COUNTRY-SPECIFIC"
    return "MIXED"


def origin_robustness(global_component, excess, coverage):
    """Fixed ±5-point audit perturbation; does not alter the production origin rule."""
    origin = _origin(global_component, excess, coverage)
    if not (_num(global_component) and _num(excess)):
        return "INSUFFICIENT-PEERS", ""
    alternatives = {_origin(global_component + dg, excess + de, coverage)
                    for dg in (-5, 0, 5) for de in (-5, 0, 5)} - {origin}
    return ("BOUNDARY-SENSITIVE", sorted(alternatives)[0]) if alternatives else ("ROBUST", "")


def _support(score):
    return "STRONG" if score >= 65 else "MODERATE" if score >= 35 else "WEAK"


def _add(items, condition, text):
    if condition:
        items.append(text)


def evidence(panel, channel, global_component, excess, origin):
    """Fixed, overlapping diagnostic support indices—not probabilities or independent evidence."""
    d = panel
    rate, fx, transmission = (channel.get(k, np.nan) for k in CORE)
    funding, liquidity = channel.get("FundingStress", np.nan), channel.get("LiquidityStress", np.nan)
    gauge, real, be, slope = (d.get(k, np.nan) for k in ["d_gauge_20", "d_real_20", "d_be_20", "slope"])
    fx20, gold_local, gold_usd = (d.get(k, np.nan) for k in ["fx_ret20", "local_gold_excess", "gold_usd_ret20"])
    equity, banks, prop, credit = (d.get(k, np.nan) for k in ["equity_ret20", "banks_rel20", "prop_rel20", "credit_ig"])
    out = {}
    def put(key, score, sup, con, un):
        out[key] = {"score": _clamp(score), "support": sup, "contradict": con, "unavailable": un}

    sup, con, un = [], [], []
    if _num(be): _add(sup, be >= 10, f"30Y breakeven rose {be:+.0f}bp over 20D"); _add(con, be <= 0, f"30Y breakeven fell {be:+.0f}bp over 20D")
    else: un.append("30Y breakeven unavailable")
    if _num(gauge): _add(sup, gauge > 10, f"rate gauge rose {gauge:+.0f}bp over 20D")
    if _num(gold_usd): _add(sup, gold_usd > 0, f"USD gold rose {gold_usd:+.1f}% over 20D")
    put("inflation", (40 if _num(be) and be >= 10 else 0) + (20 if _num(gauge) and gauge > 10 else 0) + (15 if _num(gold_usd) and gold_usd > 0 else 0), sup, con, un)

    sup, con, un = [], [], []
    if _num(real): _add(sup, real >= 10, f"real yield rose {real:+.0f}bp over 20D"); _add(con, real <= 0, f"real yield fell {real:+.0f}bp over 20D")
    else: un.append("real yield unavailable")
    if _num(be): _add(sup, be <= 5, f"breakeven was contained ({be:+.0f}bp over 20D)")
    if origin == "GLOBAL-DOMINATED": sup.append("global component exceeds country-specific excess")
    put("monetary_real_rate", (40 if _num(real) and real >= 10 else 0) + (25 if _num(be) and be <= 5 else 0) + (20 if origin == "GLOBAL-DOMINATED" else 0), sup, con, un)

    sup, con, un = [], [], []
    if _num(gauge): _add(sup, gauge >= 10, f"long-rate gauge rose {gauge:+.0f}bp over 20D")
    if _num(slope): _add(sup, slope >= 0 and _num(gauge) and gauge >= 10, f"curve slope is {slope:.2f}%")
    if _num(real) and _num(be): _add(sup, real > 0 and be <= 5, "nominal move is not primarily breakeven-led")
    _add(sup, excess >= 10, f"country-specific excess is {excess:+.1f}")
    put("fiscal_term_premium", (25 if _num(gauge) and gauge >= 10 else 0) + (20 if _num(slope) and slope >= 0 and _num(gauge) and gauge >= 10 else 0) + (20 if _num(real) and real > 0 and _num(be) and be <= 5 else 0) + (20 if excess >= 10 else 0), sup, con, un)

    sup, con, un = [], [], []
    _add(sup, excess >= 10, f"country-specific excess is elevated ({excess:+.1f})")
    if _num(fx20): _add(sup, fx20 < 0, f"domestic currency weakened {fx20:+.1f}% over 20D"); _add(con, fx20 >= 0, f"domestic currency was stable/stronger ({fx20:+.1f}% over 20D)")
    if _num(gold_local): _add(sup, gold_local > 0, f"local-currency gold excess was {gold_local:+.1f}pp")
    _add(sup, transmission >= 60, f"financial transmission stress was {transmission:.1f}")
    if _num(funding): _add(con, funding < 40, f"funding stress remained orderly ({funding:.1f})")
    else: un.append("funding diagnostics unavailable")
    un.append("sovereign CDS unavailable")
    put("sovereign_credibility", (25 if excess >= 10 else 0) + (15 if _num(fx20) and fx20 < 0 else 0) + (15 if _num(gold_local) and gold_local > 0 else 0) + (25 if transmission >= 60 else 0), sup, con, un)

    sup, con, un = [], [], []
    if _num(funding): _add(sup, funding >= 60, f"funding stress was elevated ({funding:.1f})"); _add(con, funding < 40, f"funding stress remained low ({funding:.1f})")
    else: un.append("auction/funding diagnostics unavailable")
    un.append("sovereign CDS unavailable")
    put("funding_liquidity", 60 if _num(funding) and funding >= 60 else 0, sup, con, un)

    sup, con, un = [], [], []
    if _num(gauge): _add(sup, gauge >= 10, f"yields rose {gauge:+.0f}bp over 20D")
    if _num(equity): _add(sup, equity > 0, f"equities rose {equity:+.1f}% over 20D"); _add(con, equity <= 0, f"equities fell {equity:+.1f}% over 20D")
    if _num(fx20): _add(sup, fx20 >= 0, f"domestic currency was stable/stronger ({fx20:+.1f}% over 20D)")
    put("growth_reflation", (30 if _num(gauge) and gauge >= 10 else 0) + (35 if _num(equity) and equity > 0 else 0) + (20 if _num(fx20) and fx20 >= 0 else 0) + (15 if transmission < 40 else 0), sup, con, un)

    sup, con, un = [], [], []
    if _num(equity): _add(sup, equity <= -2, f"equities fell {equity:+.1f}% over 20D")
    if _num(liquidity): _add(sup, liquidity >= 60, f"liquidity stress was elevated ({liquidity:.1f})")
    if _num(gauge): _add(sup, gauge < 0, f"safe-sovereign gauge fell {gauge:+.0f}bp over 20D")
    put("risk_off", (35 if _num(equity) and equity <= -2 else 0) + (30 if _num(liquidity) and liquidity >= 60 else 0) + (35 if _num(gauge) and gauge < 0 else 0), sup, con, un)

    sup, con, un = [], [], []
    _add(sup, global_component >= 60, f"global comparable-stress component was {global_component:.1f}")
    _add(sup, abs(excess) <= 10, f"country-specific excess was limited ({excess:+.1f})")
    put("global_macro", (50 if global_component >= 60 else 0) + (30 if abs(excess) <= 10 else 0) + (20 if origin == "GLOBAL-DOMINATED" else 0), sup, con, un)
    put("technical", 0, [], [], ["no positioning or market-depth evidence is collected"])
    return out


def dynamics(core, channels):
    v = core.dropna()
    now = float(v.iloc[-1]); d5 = float(v.diff(5).iloc[-1]); d20 = float(v.diff(20).iloc[-1])
    label = "ACCELERATING FAST" if d5 >= 10 else "ACCELERATING" if d5 >= 3 else "MODERATING FAST" if d5 <= -10 else "MODERATING" if d5 <= -3 else "STABLE"
    elevated = v >= 60
    episode = int(elevated.iloc[::-1].cumprod().sum()) if elevated.iloc[-1] else 0
    return {"core_stress": round(now, 1), "change_5d": round(d5, 1), "change_20d": round(d20, 1),
            "slope_5d": round(d5 / 5, 2), "dynamics": label, "persistence_sessions": episode,
            "elevated_20d": int(elevated.tail(20).sum()), "elevated_60d": int(elevated.tail(60).sum()),
            "comparable_breadth": f"{int((channels.loc[v.index[-1], CORE] >= 60).sum())} / 3",
            "extended_breadth": f"{int((channels.loc[v.index[-1], CORE + ['FundingStress', 'LiquidityStress']].dropna() >= 60).sum())} / {int(channels.loc[v.index[-1], CORE + ['FundingStress', 'LiquidityStress']].notna().sum())}"}


def transmission(panel, channel):
    hits = []
    if _num(panel.get("banks_rel20")) and panel["banks_rel20"] <= -3: hits.append("BANKING")
    if _num(panel.get("prop_rel20")) and panel["prop_rel20"] <= -3: hits.append("PROPERTY / REIT")
    if _num(panel.get("credit_ig")) and _num(panel.get("d_gauge_20")) and channel.get("FinancialTransmissionStress", 0) >= 60: hits.append("CREDIT")
    if channel.get("LiquidityStress", 0) >= 75: hits.append("BOND LIQUIDITY")
    return "MULTI-CHANNEL" if len(hits) >= 2 else hits[0] if hits else "NO MATERIAL TRANSMISSION"


def confidence(country, state, panel, coverage):
    score, reasons = 100, []
    if state["freshness_status"] != "CURRENT": score -= 25; reasons.append(f"{state['freshness_status'].lower()} country inputs")
    if not _num(panel.get("real")): score -= 10; reasons.append("real yield unavailable")
    if not _num(panel.get("breakeven")): score -= 10; reasons.append("breakeven unavailable")
    if not _num(panel.get("auction_btc")): score -= 10; reasons.append("funding diagnostics limited")
    score -= 10; reasons.append("sovereign CDS unavailable")
    if coverage < 3: score -= 20; reasons.append("too few countries for a precise global median")
    bucket = "HIGH" if score >= 95 else "MEDIUM-HIGH" if score >= 70 else "MEDIUM" if score >= 50 else "LOW"
    return bucket, score, reasons


def _rank(e):
    ranked = sorted(((v["score"], key) for key, v in e.items() if key != "technical"), reverse=True)
    labels = {k: n for k, n in HYPOTHESES}
    primary = "NO DOMINANT DRIVER" if len(ranked) < 2 or ranked[0][0] - ranked[1][0] < 10 else labels[ranked[0][1]]
    return primary, labels[ranked[1][1]], labels[ranked[2][1]], labels[ranked[-1][1]]


def build(panels, channels, states, financial_conditions=None, policy_events=None, btc=None, structural=None):
    """Build all Stage 8 artefacts from contemporaneous Stage 5--7 inputs."""
    DASH.mkdir(parents=True, exist_ok=True)
    decomp = global_local(channels)
    decomp.to_parquet(DASH / "global_local_decomposition.parquet", index=False)
    current, dyn_rows, hist_rows, conf_rows = [], [], [], []
    history_cases = {"US": [("US 2026", "2026-08-17"), ("Taper Tantrum 2013", "2013-05-22"), ("Inflation 2022", "2022-01-03"), ("Reflation 2016", "2016-11-09"), ("COVID 2020", "2020-02-19")], "UK": [("UK 2022", "2022-10-12")], "Italy": [("Italy 2018", "2018-10-24")], "France": [("France 2024", "2024-08-05")], "Germany": [("Germany control", "2025-03-12")], "Japan": [("Japan 2025–26", "2025-05-22")]}
    for country, C in channels.items():
        core = C[CORE].mean(axis=1)
        dm = dynamics(core, C); dyn_rows.append({"country": country, **dm})
        t = core.dropna().index[-1]
        row = decomp[(decomp.country == country) & (decomp.date == t)].iloc[-1]
        p = panels[country].loc[t]
        origin = _origin(row.GlobalComponent, row.CountrySpecificExcess, int(row.CountriesAvailable))
        robustness, alternative_origin = origin_robustness(row.GlobalComponent, row.CountrySpecificExcess, int(row.CountriesAvailable))
        ev = evidence(p, C.loc[t], row.GlobalComponent, row.CountrySpecificExcess, origin)
        primary, secondary, alternative, weakest = _rank(ev)
        relief = "NO"
        if country == "US" and financial_conditions is not None:
            f = financial_conditions.dropna(subset=["FinancialConditionsScore"])
            change = float(f.FinancialConditionsScore.iloc[-1] - f.FinancialConditionsScore.iloc[-3])
            relief = "YES" if change <= -10 else "PARTIAL" if change < -3 else "NO"
        resolution = "CONFIRMED" if dm["core_stress"] < 40 and dm["change_20d"] < 0 else "PARTIAL" if dm["core_stress"] < 60 and dm["change_20d"] < 0 and row.CountrySpecificExcess < 10 else "NOT CONFIRMED"
        bucket, conf_score, reasons = confidence(country, states.loc[country], p, int(row.CountriesAvailable))
        rec = {"country": country, "asof": str(t.date()), "core_stress": dm["core_stress"], "global_component": round(float(row.GlobalComponent), 1), "country_specific_excess": round(float(row.CountrySpecificExcess), 1), "peer_coverage": int(row.CountriesAvailable), "origin": origin, "origin_robustness": robustness, "nearest_alternative_origin": alternative_origin, "primary_driver": primary, "secondary_driver": secondary, "strongest_alternative": alternative, "weakest_explanation": weakest, "dynamics": dm["dynamics"], "persistence_sessions": dm["persistence_sessions"], "transmission": transmission(p, C.loc[t]), "market_relief": relief, "underlying_resolution": resolution, "diagnostic_confidence": bucket, "confidence_score": conf_score, "confidence_limitations": json.dumps(reasons), "evidence": json.dumps(ev), **dm}
        current.append(rec); conf_rows.append({"country": country, "asof": str(t.date()), "diagnostic_confidence": bucket, "coverage_score": conf_score, "reasons": json.dumps(reasons)})
        for case, date in history_cases[country]:
            ti = core.index[core.index <= pd.Timestamp(date)][-1]
            rr = decomp[(decomp.country == country) & (decomp.date == ti)].iloc[-1]
            pp = panels[country].loc[ti]
            oo = _origin(rr.GlobalComponent, rr.CountrySpecificExcess, int(rr.CountriesAvailable))
            robustness, alternative_origin = origin_robustness(rr.GlobalComponent, rr.CountrySpecificExcess, int(rr.CountriesAvailable))
            ee = evidence(pp, C.loc[ti], rr.GlobalComponent, rr.CountrySpecificExcess, oo)
            hist_rows.append({"case": case, "country": country, "date": str(ti.date()), "origin": oo, "origin_robustness": robustness, "nearest_alternative_origin": alternative_origin, "peer_coverage": int(rr.CountriesAvailable), "core_stress": round(float(core.loc[ti]), 1), "global_component": round(float(rr.GlobalComponent), 1), "country_specific_excess": round(float(rr.CountrySpecificExcess), 1), **{k: v["score"] for k, v in ee.items()}})
    pd.DataFrame(current).to_csv(DASH / "root_cause_current.csv", index=False)
    pd.DataFrame(dyn_rows).to_parquet(DASH / "stress_dynamics.parquet", index=False)
    pd.DataFrame(hist_rows).to_parquet(DASH / "root_cause_history.parquet", index=False)
    pd.DataFrame(conf_rows).to_csv(DASH / "diagnostic_confidence.csv", index=False)
    _contexts(pd.DataFrame(current), states, policy_events, btc, structural)
    return pd.DataFrame(current)


def _contexts(current, states, policy_events, btc, structural):
    target = DASH / "ai_context"; target.mkdir(exist_ok=True)
    prompt = """Using the quantitative evidence above and only current public information you can independently verify, assess the most plausible causes of the current market stress.

Separate:

1. quantitative evidence,
2. verified external events,
3. inference.

Rank primary and alternative explanations.

Identify contradictions and unresolved evidence.

State what additional evidence would confirm or reject each hypothesis.

Do not change the quantitative scores.

Evidence Support is an overlapping deterministic diagnostic index: it is not probability, likelihood, independent evidence, or a precise ranking.

Do not treat evidence-support scores as probabilities."""
    for _, r in current.iterrows():
        country = r.country
        payload = {"country": country, "date": r.asof, "freshness": states.loc[country, "freshness_status"], "core_stress": r.core_stress, "extended_diagnostic": states.loc[country, "extended_diagnostic"], "loo_global_component": r.global_component, "country_specific_excess": r.country_specific_excess, "peer_coverage": r.peer_coverage, "origin": r.origin, "origin_robustness": r.origin_robustness, "nearest_alternative_origin": r.nearest_alternative_origin, "evidence_support_warning": "Overlapping deterministic diagnostic indices; not probabilities, independent evidence, or precise likelihood rankings.", "channel_values": states.loc[country, ["RatesStress", "FundingStress", "FXHardAssetStress", "FinancialTransmissionStress", "LiquidityStress"]].to_dict(), "root_cause_evidence": json.loads(r.evidence), "dynamics": {k: r[k] for k in ["dynamics", "change_5d", "change_20d", "persistence_sessions", "comparable_breadth", "extended_breadth"]}, "transmission": r.transmission, "market_relief": r.market_relief, "underlying_resolution": r.underlying_resolution, "diagnostic_confidence": r.diagnostic_confidence, "confidence_limitations": json.loads(r.confidence_limitations), "structural_backdrop": states.loc[country, ["structural_0_100", "structural_range_low", "structural_range_high"]].to_dict(), "policy_events": [] if policy_events is None else policy_events[policy_events.country == country].to_dict("records"), "btc_gold_diagnostics": btc if country == "US" else None}
        (target / f"{country}_current_context.json").write_text(json.dumps(payload, indent=2, default=str))
        lines = [f"# {country} Stage 8 analysis context", "", "No AI API is called. This export can optionally be pasted into ChatGPT, Claude, or another model for current-news interpretation.", "", "```json", json.dumps(payload, indent=2, default=str), "```", "", prompt]
        (target / f"{country}_current_context.md").write_text("\n".join(lines))
