# Germany Stage 8 analysis context

No AI API is called. This export can optionally be pasted into ChatGPT, Claude, or another model for current-news interpretation.

```json
{
  "country": "Germany",
  "date": "<bound method NDFrame.asof of country                                                                 Germany\nasof                                                                 2026-08-18\ncore_stress                                                                46.4\nglobal_component                                                           46.0\ncountry_specific_excess                                                     0.4\npeer_coverage                                                                 3\norigin                                                         GLOBAL-DOMINATED\norigin_robustness                                                        ROBUST\nnearest_alternative_origin                                                     \nprimary_driver                                               Growth / reflation\nsecondary_driver                                                   Global macro\nstrongest_alternative                                                 Inflation\nweakest_explanation                                         Funding / liquidity\ndynamics                                                                 STABLE\npersistence_sessions                                                          0\ntransmission                                           NO MATERIAL TRANSMISSION\nmarket_relief                                                                NO\nunderlying_resolution                                                   PARTIAL\ndiagnostic_confidence                                                    MEDIUM\nconfidence_score                                                             60\nconfidence_limitations        [\"real yield unavailable\", \"breakeven unavaila...\nevidence                      {\"inflation\": {\"score\": 35.0, \"support\": [\"rat...\nchange_5d                                                                   0.3\nchange_20d                                                                -15.6\nslope_5d                                                                   0.06\nelevated_20d                                                                  1\nelevated_60d                                                                  7\ncomparable_breadth                                                        1 / 3\nextended_breadth                                                          1 / 4\nName: 4, dtype: object>",
  "freshness": "CURRENT",
  "core_stress": 46.4,
  "extended_diagnostic": 39.2,
  "loo_global_component": 46.0,
  "country_specific_excess": 0.4,
  "peer_coverage": 3,
  "origin": "GLOBAL-DOMINATED",
  "origin_robustness": "ROBUST",
  "nearest_alternative_origin": "",
  "evidence_support_warning": "Overlapping deterministic diagnostic indices; not probabilities, independent evidence, or precise likelihood rankings.",
  "channel_values": {
    "RatesStress": 73.2,
    "FundingStress": NaN,
    "FXHardAssetStress": 25.0,
    "FinancialTransmissionStress": 41.0,
    "LiquidityStress": 17.6
  },
  "root_cause_evidence": {
    "inflation": {
      "score": 35.0,
      "support": [
        "rate gauge rose +11bp over 20D",
        "USD gold rose +8.7% over 20D"
      ],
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
      "score": 25.0,
      "support": [
        "long-rate gauge rose +11bp over 20D"
      ],
      "contradict": [],
      "unavailable": []
    },
    "sovereign_credibility": {
      "score": 0.0,
      "support": [],
      "contradict": [
        "domestic currency was stable/stronger (+1.4% over 20D)"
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
      "score": 85.0,
      "support": [
        "yields rose +11bp over 20D",
        "equities rose +4.5% over 20D",
        "domestic currency was stable/stronger (+1.4% over 20D)"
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
        "country-specific excess was limited (+0.4)"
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
    "change_5d": 0.3,
    "change_20d": -15.6,
    "persistence_sessions": 0,
    "comparable_breadth": "1 / 3",
    "extended_breadth": "1 / 4"
  },
  "transmission": "NO MATERIAL TRANSMISSION",
  "market_relief": "NO",
  "underlying_resolution": "PARTIAL",
  "diagnostic_confidence": "MEDIUM",
  "confidence_limitations": [
    "real yield unavailable",
    "breakeven unavailable",
    "funding diagnostics limited",
    "sovereign CDS unavailable"
  ],
  "structural_backdrop": {
    "structural_0_100": 16.4,
    "structural_range_low": 0.0,
    "structural_range_high": 33.0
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