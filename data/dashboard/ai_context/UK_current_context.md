# UK Stage 8 analysis context

No AI API is called. This export can optionally be pasted into ChatGPT, Claude, or another model for current-news interpretation.

```json
{
  "country": "UK",
  "date": "<bound method NDFrame.asof of country                                                                      UK\nasof                                                                 2026-07-31\ncore_stress                                                                48.8\nglobal_component                                                           50.1\ncountry_specific_excess                                                    -1.3\npeer_coverage                                                                 5\norigin                                                         GLOBAL-DOMINATED\norigin_robustness                                                        ROBUST\nnearest_alternative_origin                                                     \nprimary_driver                                               Growth / reflation\nsecondary_driver                                           Monetary / real-rate\nstrongest_alternative                                              Global macro\nweakest_explanation                                         Funding / liquidity\ndynamics                                                                 STABLE\npersistence_sessions                                                          0\ntransmission                                           NO MATERIAL TRANSMISSION\nmarket_relief                                                                NO\nunderlying_resolution                                             NOT CONFIRMED\ndiagnostic_confidence                                                    MEDIUM\nconfidence_score                                                             55\nconfidence_limitations        [\"stale country inputs\", \"funding diagnostics ...\nevidence                      {\"inflation\": {\"score\": 20.0, \"support\": [\"rat...\nchange_5d                                                                  -1.8\nchange_20d                                                                 15.9\nslope_5d                                                                  -0.36\nelevated_20d                                                                  0\nelevated_60d                                                                 10\ncomparable_breadth                                                        1 / 3\nextended_breadth                                                          1 / 4\nName: 1, dtype: object>",
  "freshness": "STALE",
  "core_stress": 48.8,
  "extended_diagnostic": 43.3,
  "loo_global_component": 50.1,
  "country_specific_excess": -1.3,
  "peer_coverage": 5,
  "origin": "GLOBAL-DOMINATED",
  "origin_robustness": "ROBUST",
  "nearest_alternative_origin": "",
  "evidence_support_warning": "Overlapping deterministic diagnostic indices; not probabilities, independent evidence, or precise likelihood rankings.",
  "channel_values": {
    "RatesStress": 90.3,
    "FundingStress": NaN,
    "FXHardAssetStress": 35.6,
    "FinancialTransmissionStress": 20.5,
    "LiquidityStress": 26.8
  },
  "root_cause_evidence": {
    "inflation": {
      "score": 20.0,
      "support": [
        "rate gauge rose +24bp over 20D"
      ],
      "contradict": [],
      "unavailable": []
    },
    "monetary_real_rate": {
      "score": 60.0,
      "support": [
        "real yield rose +16bp over 20D",
        "global component exceeds country-specific excess"
      ],
      "contradict": [],
      "unavailable": []
    },
    "fiscal_term_premium": {
      "score": 45.0,
      "support": [
        "long-rate gauge rose +24bp over 20D",
        "curve slope is 1.50%"
      ],
      "contradict": [],
      "unavailable": []
    },
    "sovereign_credibility": {
      "score": 0.0,
      "support": [],
      "contradict": [
        "domestic currency was stable/stronger (+0.9% over 20D)"
      ],
      "unavailable": [
        "funding diagnostics unavailable",
        "sovereign CDS unavailable"
      ]
    },
    "funding_liquidity": {
      "score": 0.0,
      "support": [],
      "contradict": [],
      "unavailable": [
        "auction/funding diagnostics unavailable",
        "sovereign CDS unavailable"
      ]
    },
    "growth_reflation": {
      "score": 100.0,
      "support": [
        "yields rose +24bp over 20D",
        "equities rose +1.9% over 20D",
        "domestic currency was stable/stronger (+0.9% over 20D)"
      ],
      "contradict": [],
      "unavailable": []
    },
    "risk_off": {
      "score": 0.0,
      "support": [],
      "contradict": [],
      "unavailable": []
    },
    "global_macro": {
      "score": 50.0,
      "support": [
        "country-specific excess was limited (-1.3)"
      ],
      "contradict": [],
      "unavailable": []
    },
    "technical": {
      "score": 0.0,
      "support": [],
      "contradict": [],
      "unavailable": [
        "no positioning or market-depth evidence is collected"
      ]
    }
  },
  "dynamics": {
    "dynamics": "STABLE",
    "change_5d": -1.8,
    "change_20d": 15.9,
    "persistence_sessions": 0,
    "comparable_breadth": "1 / 3",
    "extended_breadth": "1 / 4"
  },
  "transmission": "NO MATERIAL TRANSMISSION",
  "market_relief": "NO",
  "underlying_resolution": "NOT CONFIRMED",
  "diagnostic_confidence": "MEDIUM",
  "confidence_limitations": [
    "stale country inputs",
    "funding diagnostics limited",
    "sovereign CDS unavailable"
  ],
  "structural_backdrop": {
    "structural_0_100": 31.2,
    "structural_range_low": 28.0,
    "structural_range_high": 34.0
  },
  "policy_events": [
    {
      "country": "UK",
      "date": "2022-09-28",
      "event_type": "central_bank_purchase",
      "description": "BoE emergency long-gilt purchases (LDI spiral)",
      "source": "Bank of England",
      "transmission": "not_scored (non-US: FC score is US-only)",
      "t0_used": NaN,
      "windows_available": NaN,
      "windows_pending": NaN
    }
  ],
  "btc_gold_diagnostics": null
}
```

Using the quantitative evidence above and only current public information you can independently verify, assess the most plausible causes of the current market stress.

Separate:

1. quantitative evidence,
2. verified external events,
3. inference.

Rank primary and alternative explanations.

Identify contradictions and unresolved evidence.

State what additional evidence would confirm or reject each hypothesis.

Do not change the quantitative scores.

Evidence Support is an overlapping deterministic diagnostic index: it is not probability, likelihood, independent evidence, or a precise ranking.

Do not treat evidence-support scores as probabilities.