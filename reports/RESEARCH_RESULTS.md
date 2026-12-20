# FraudShield AI — Synthetic research evaluation

**Source:** FraudShield synthetic demo (not PaySim). Results describe only a synthetic dataset; not real-world banking evidence.

Rows: 14,000; positive labels: 803; prevalence: 5.74%. Chronological splits: {'cut_hours': [938.860931, 1183.058448, 1333.632748], 'train': 8400, 'validation': 2100, 'threshold_tuning': 1400, 'test': 2100, 'positives': [512, 105, 98, 88]}.

Selected supervised model: **XGBoost**, based on validation average precision. The alert threshold for each model minimized estimated cost on a later tuning partition, not test. The hybrid score remains the investigation prototype; this is not a claim that it is best on every metric.

Assumed cost: 15 currency units per alert, plus 100% of each missed fraud amount. These are illustrative assumptions; not financial forecasts.

## Held-out chronological test

| Model | PR-AUC (AP) | ROC-AUC | Precision | Recall | F1 | Est. cost | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.550 | 0.884 | 0.318 | 0.716 | 0.441 | 7,453.25 | 0.13 |
| Weighted Logistic Regression | 0.546 | 0.879 | 0.229 | 0.761 | 0.353 | 7,950.12 | 0.65 |
| Oversampled Logistic Regression | 0.552 | 0.878 | 0.244 | 0.739 | 0.367 | 8,150.60 | 0.67 |
| Random Forest | 0.630 | 0.885 | 0.578 | 0.591 | 0.584 | 7,576.45 | 0.54 |
| XGBoost | 0.609 | 0.900 | 0.573 | 0.580 | 0.576 | 7,380.34 | 0.76 |
| LightGBM | 0.635 | 0.865 | 0.957 | 0.500 | 0.657 | 8,660.15 | 0.93 |
| Isolation Forest (percentile) | 0.504 | 0.858 | 0.577 | 0.636 | 0.605 | 8,839.59 | 0.92 |

## Ablation

| Variant | PR-AUC (AP) | ROC-AUC | Precision | Recall | F1 | Est. cost | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Transaction only (calibrated) | 0.609 | 0.900 | 0.600 | 0.580 | 0.590 | 7,320.34 | 0.24 |
| Transaction + behavior | 0.576 | 0.883 | 0.425 | 0.545 | 0.478 | 8,754.80 | 0.21 |
| Transaction + micro/velocity | 0.656 | 0.884 | 0.480 | 0.670 | 0.559 | 5,971.08 | 0.13 |
| Full hybrid | 0.594 | 0.907 | 0.533 | 0.727 | 0.615 | 6,300.08 | 0.07 |

The micro/velocity variant achieved a higher AP and lower estimated test cost than the full hybrid in this experiment. The full hybrid recovered more positives at its separately tuned threshold; its AP is lower than transaction-only. The result is mixed and supports further research, not a claim of universal improvement. The test is reserved for reporting, not retroactively choosing a deployment.

## Scenario-specific failures

| Scenario | Count | Positives | Alerts | FP | FN |
|---|---:|---:|---:|---:|---:|
| benign_shared_recipient | 8 | 0 | 1 | 1 | 0 |
| benign_small_burst | 25 | 0 | 22 | 22 | 0 |
| depletion | 28 | 24 | 28 | 4 | 0 |
| large | 13 | 13 | 13 | 0 | 0 |
| micro | 18 | 12 | 11 | 0 | 1 |
| network | 21 | 17 | 9 | 0 | 8 |
| normal | 1676 | 0 | 23 | 23 | 0 |
| normal_looking_fraud | 15 | 15 | 0 | 0 | 15 |
| shift | 14 | 7 | 11 | 4 | 0 |
| subscription | 282 | 0 | 2 | 2 | 0 |

## Independent stress suite

18 cold-start transactions per simulated scenario; small, intentionally artificial samples. Novel unknown scenario was excluded from demo training. A scored alert is not proof of fraud.

| Scenario | Count | Positives | Alerts | FP | FN | Max micro indicator | Mean anomaly percentile |
|---|---:|---:|---:|---:|---:|---:|---:|
| normal | 18 | 0 | 0 | 0 | 0 | 0.211 | 0.938 |
| subscription | 18 | 0 | 0 | 0 | 0 | 0.000 | 0.782 |
| large | 18 | 18 | 18 | 0 | 0 | 1.000 | 0.994 |
| micro | 18 | 16 | 15 | 0 | 1 | 1.000 | 0.980 |
| depletion | 18 | 16 | 18 | 2 | 0 | 0.000 | 0.983 |
| shift | 18 | 9 | 14 | 5 | 0 | 0.835 | 0.976 |
| network | 18 | 16 | 11 | 0 | 5 | 0.000 | 0.955 |
| unknown | 18 | 12 | 15 | 3 | 0 | 0.000 | 0.992 |
| benign_micro | 18 | 0 | 15 | 15 | 0 | 1.000 | 0.982 |

See demo_evaluation.json for complete confusion matrices, precision–recall and ROC curves, false-positive/negative rates, latency measurements, learned hybrid coefficients, calibration and tuning cost curves. Single-row inference latency is measured on the current CPU, excluding API, feature history and SHAP.

## Limitations
- PaySim was not available in this environment, so no PaySim metrics are reported. Its reproducible acquisition and training flow is provided.
- Demo distribution and labels are constructed; synthetic scenarios intentionally overlap, but real fraud is more complex.
- Low prevalence makes AP more informative than accuracy; results can fluctuate with other seeds or cost assumptions.
- No real payment integrations, no blocking, no authentication; do not use for banking decisions.
