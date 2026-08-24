# Italy Stage 8 analysis context

No AI API is called. This export can optionally be pasted into ChatGPT, Claude, or another model for current-news interpretation.

```json
{
  "country": "Italy",
  "date": "<bound method NDFrame.asof of country                                                                   Italy\nasof                                                                 2026-08-18\ncore_stress                                                                46.0\nglobal_component                                                           46.4\ncountry_specific_excess                                                    -0.4\npeer_coverage                                                                 3\norigin                                                         GLOBAL-DOMINATED\norigin_robustness                                                        ROBUST\nnearest_alternative_origin                                                     \nprimary_driver                                               NO DOMINANT DRIVER\nsecondary_driver                                                   Global macro\nstrongest_alternative                                      Monetary / real-rate\nweakest_explanation                                       Fiscal / term premium\ndynamics                                                                 STABLE\npersistence_sessions                                                          0\ntransmission                                           NO MATERIAL TRANSMISSION\nmarket_relief                                                                NO\nunderlying_resolution                                                   PARTIAL\ndiagnostic_confidence                                                    MEDIUM\nconfidence_score                                                             60\nconfidence_limitations        [\"real yield unavailable\", \"breakeven unavaila...\nevidence                      {\"inflation\": {\"score\": 15.0, \"support\": [\"USD...\nchange_5d                                                                   2.9\nchange_20d                                                                 -5.7\nslope_5d                                                                   0.58\nelevated_20d                                                                  0\nelevated_60d                                                                  8\ncomparable_breadth                                                        1 / 3\nextended_breadth                                                          1 / 4\nName: 2, dtype: object>",
  "freshness": "CURRENT",
  "core_stress": 46.0,
  "extended_diagnostic": 43.2,
  "loo_global_component": 46.4,
  "country_specific_excess": -0.4,
  "peer_coverage": 3,
  "origin": "GLOBAL-DOMINATED",
  "origin_robustness": "ROBUST",
  "nearest_alternative_origin": "",
  "evidence_support_warning": "Overlapping deterministic diagnostic indices; not probabilities, independent evidence, or precise likelihood rankings.",
  "channel_values": {
    "RatesStress": 61.6,
    "FundingStress": NaN,
    "FXHardAssetStress": 25.0,
    "FinancialTransmissionStress": 51.4,
    "LiquidityStress": 34.9
  },
  "root_cause_evidence": {
    "inflation": {
      "score": 15.0,
      "support": [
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
      "score": 0.0,
      "support": [],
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
      "score": 55.0,
      "support": [
        "equities rose +1.4% over 20D",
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
        "country-specific excess was limited (-0.4)"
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
    "change_5d": 2.9,
    "change_20d": -5.7,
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
    "structural_0_100": 33.7,
    "structural_range_low": 14.0,
    "structural_range_high": 53.0
  },
  "policy_events": [
    {
      "country": "Italy",
      "date": "2018-12-19",
      "event_type": "fiscal_reversal",
      "description": "budget revised to 2.04% after EU rejection",
      "source": "Italian government",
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