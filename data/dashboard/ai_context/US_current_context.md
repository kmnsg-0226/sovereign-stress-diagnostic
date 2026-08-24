# US Stage 8 analysis context

No AI API is called. This export can optionally be pasted into ChatGPT, Claude, or another model for current-news interpretation.

```json
{
  "country": "US",
  "date": "<bound method NDFrame.asof of country                                                                      US\nasof                                                                 2026-08-18\ncore_stress                                                                74.5\nglobal_component                                                           42.5\ncountry_specific_excess                                                    32.0\npeer_coverage                                                                 3\norigin                                                         GLOBAL-DOMINATED\norigin_robustness                                            BOUNDARY-SENSITIVE\nnearest_alternative_origin                                     COUNTRY-SPECIFIC\nprimary_driver                                               NO DOMINANT DRIVER\nsecondary_driver                                          Fiscal / term premium\nstrongest_alternative                                     Sovereign credibility\nweakest_explanation                                         Funding / liquidity\ndynamics                                                           ACCELERATING\npersistence_sessions                                                         14\ntransmission                                                      MULTI-CHANNEL\nmarket_relief                                                               YES\nunderlying_resolution                                             NOT CONFIRMED\ndiagnostic_confidence                                               MEDIUM-HIGH\nconfidence_score                                                             90\nconfidence_limitations                            [\"sovereign CDS unavailable\"]\nevidence                      {\"inflation\": {\"score\": 35.0, \"support\": [\"rat...\nchange_5d                                                                   3.4\nchange_20d                                                                 20.4\nslope_5d                                                                   0.68\nelevated_20d                                                                 16\nelevated_60d                                                                 16\ncomparable_breadth                                                        3 / 3\nextended_breadth                                                          3 / 5\nName: 0, dtype: object>",
  "freshness": "CURRENT",
  "core_stress": 74.5,
  "extended_diagnostic": 59.5,
  "loo_global_component": 42.5,
  "country_specific_excess": 32.0,
  "peer_coverage": 3,
  "origin": "GLOBAL-DOMINATED",
  "origin_robustness": "BOUNDARY-SENSITIVE",
  "nearest_alternative_origin": "COUNTRY-SPECIFIC",
  "evidence_support_warning": "Overlapping deterministic diagnostic indices; not probabilities, independent evidence, or precise likelihood rankings.",
  "channel_values": {
    "RatesStress": 76.7,
    "FundingStress": 25.4,
    "FXHardAssetStress": 79.9,
    "FinancialTransmissionStress": 66.9,
    "LiquidityStress": 48.8
  },
  "root_cause_evidence": {
    "inflation": {
      "score": 35.0,
      "support": [
        "rate gauge rose +15bp over 20D",
        "USD gold rose +8.7% over 20D"
      ],
      "contradict": [],
      "unavailable": []
    },
    "monetary_real_rate": {
      "score": 85.0,
      "support": [
        "real yield rose +12bp over 20D",
        "breakeven was contained (+3bp over 20D)",
        "global component exceeds country-specific excess"
      ],
      "contradict": [],
      "unavailable": []
    },
    "fiscal_term_premium": {
      "score": 85.0,
      "support": [
        "long-rate gauge rose +15bp over 20D",
        "curve slope is 1.09%",
        "nominal move is not primarily breakeven-led",
        "country-specific excess is +32.0"
      ],
      "contradict": [],
      "unavailable": []
    },
    "sovereign_credibility": {
      "score": 80.0,
      "support": [
        "country-specific excess is elevated (+32.0)",
        "domestic currency weakened -1.5% over 20D",
        "local-currency gold excess was +1.7pp",
        "financial transmission stress was 66.9"
      ],
      "contradict": [
        "funding stress remained orderly (25.4)"
      ],
      "unavailable": [
        "sovereign CDS unavailable"
      ]
    },
    "funding_liquidity": {
      "score": 0.0,
      "support": [],
      "contradict": [
        "funding stress remained low (25.4)"
      ],
      "unavailable": [
        "sovereign CDS unavailable"
      ]
    },
    "growth_reflation": {
      "score": 65.0,
      "support": [
        "yields rose +15bp over 20D",
        "equities rose +2.6% over 20D"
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
    "dynamics": "ACCELERATING",
    "change_5d": 3.4,
    "change_20d": 20.4,
    "persistence_sessions": 14,
    "comparable_breadth": "3 / 3",
    "extended_breadth": "3 / 5"
  },
  "transmission": "MULTI-CHANNEL",
  "market_relief": "YES",
  "underlying_resolution": "NOT CONFIRMED",
  "diagnostic_confidence": "MEDIUM-HIGH",
  "confidence_limitations": [
    "sovereign CDS unavailable"
  ],
  "structural_backdrop": {
    "structural_0_100": 71.9,
    "structural_range_low": 44.0,
    "structural_range_high": 100.0
  },
  "policy_events": [
    {
      "country": "US",
      "date": "2026-08-19",
      "event_type": "debt_management_buyback",
      "description": "Treasury long-end buyback expansion (a debt-management operation, NOT QE and not a monetary-policy easing)",
      "source": "US Treasury",
      "transmission": "NO_MATERIAL_RESPONSE (on T+1, 2/5 easing conditions met)",
      "t0_used": "2026-08-19",
      "windows_available": "T-20,T-5,T0,T+1",
      "windows_pending": "T+5,T+20"
    }
  ],
  "btc_gold_diagnostics": {
    "regime": "UNCLASSIFIED",
    "asof": "2026-08-20",
    "btc_20d": 11.6
  }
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