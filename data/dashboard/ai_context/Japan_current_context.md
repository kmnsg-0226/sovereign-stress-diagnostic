# Japan Stage 8 analysis context

No AI API is called. This export can optionally be pasted into ChatGPT, Claude, or another model for current-news interpretation.

```json
{
  "country": "Japan",
  "date": "<bound method NDFrame.asof of country                                                                   Japan\nasof                                                                 2026-07-31\ncore_stress                                                                33.0\nglobal_component                                                           53.6\ncountry_specific_excess                                                   -20.6\npeer_coverage                                                                 5\norigin                                                         GLOBAL-DOMINATED\norigin_robustness                                                        ROBUST\nnearest_alternative_origin                                                     \nprimary_driver                                                         Risk-off\nsecondary_driver                                             Growth / reflation\nstrongest_alternative                                      Monetary / real-rate\nweakest_explanation                                       Fiscal / term premium\ndynamics                                                        MODERATING FAST\npersistence_sessions                                                          0\ntransmission                                                     BOND LIQUIDITY\nmarket_relief                                                                NO\nunderlying_resolution                                                 CONFIRMED\ndiagnostic_confidence                                                       LOW\nconfidence_score                                                             35\nconfidence_limitations        [\"stale country inputs\", \"real yield unavailab...\nevidence                      {\"inflation\": {\"score\": 0.0, \"support\": [], \"c...\nchange_5d                                                                 -21.6\nchange_20d                                                                -30.9\nslope_5d                                                                  -4.32\nelevated_20d                                                                  6\nelevated_60d                                                                 33\ncomparable_breadth                                                        1 / 3\nextended_breadth                                                          2 / 4\nName: 5, dtype: object>",
  "freshness": "STALE",
  "core_stress": 33.0,
  "extended_diagnostic": 48.2,
  "loo_global_component": 53.6,
  "country_specific_excess": -20.6,
  "peer_coverage": 5,
  "origin": "GLOBAL-DOMINATED",
  "origin_robustness": "ROBUST",
  "nearest_alternative_origin": "",
  "evidence_support_warning": "Overlapping deterministic diagnostic indices; not probabilities, independent evidence, or precise likelihood rankings.",
  "channel_values": {
    "RatesStress": 70.4,
    "FundingStress": NaN,
    "FXHardAssetStress": 25.8,
    "FinancialTransmissionStress": 2.9,
    "LiquidityStress": 93.6
  },
  "root_cause_evidence": {
    "inflation": {
      "score": 0.0,
      "support": [],
      "contradict": [],
      "unavailable": [
        "30Y breakeven unavailable"
      ]
    },
    "monetary_real_rate": {
      "score": 20.0,
      "support": [
        "global component exceeds country-specific excess"
      ],
      "contradict": [],
      "unavailable": [
        "real yield unavailable"
      ]
    },
    "fiscal_term_premium": {
      "score": 0.0,
      "support": [],
      "contradict": [],
      "unavailable": []
    },
    "sovereign_credibility": {
      "score": 0.0,
      "support": [],
      "contradict": [
        "domestic currency was stable/stronger (+1.5% over 20D)"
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
      "score": 35.0,
      "support": [
        "domestic currency was stable/stronger (+1.5% over 20D)"
      ],
      "contradict": [
        "equities fell -6.4% over 20D"
      ],
      "unavailable": []
    },
    "risk_off": {
      "score": 65.0,
      "support": [
        "equities fell -6.4% over 20D",
        "liquidity stress was elevated (93.6)"
      ],
      "contradict": [],
      "unavailable": []
    },
    "global_macro": {
      "score": 20.0,
      "support": [],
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
    "dynamics": "MODERATING FAST",
    "change_5d": -21.6,
    "change_20d": -30.9,
    "persistence_sessions": 0,
    "comparable_breadth": "1 / 3",
    "extended_breadth": "2 / 4"
  },
  "transmission": "BOND LIQUIDITY",
  "market_relief": "NO",
  "underlying_resolution": "CONFIRMED",
  "diagnostic_confidence": "LOW",
  "confidence_limitations": [
    "stale country inputs",
    "real yield unavailable",
    "breakeven unavailable",
    "funding diagnostics limited",
    "sovereign CDS unavailable"
  ],
  "structural_backdrop": {
    "structural_0_100": 50.0,
    "structural_range_low": 0.0,
    "structural_range_high": 100.0
  },
  "policy_events": [],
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