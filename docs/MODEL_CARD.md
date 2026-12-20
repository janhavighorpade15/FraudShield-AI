# Model card | FraudShield AI demo bundle

**Version:** 1.0 research prototype  
**Intended use:** Learn transaction classification, causal account history, and risk investigation using simulated data.  
**Out of scope:** Real banking decisions, account freezes, law enforcement judgments, payment authorizations, real customer profiling.

## Model selection and calibration

Logistic regression baseline; weighted logistic regression; training-only random oversampling; random forest; XGBoost; LightGBM. Isolation Forest trained on earlier transactions without labels produces a percentile based on training scores, not a fraud probability. Random oversampling is preferred to SMOTE because interpolating one-hot categorical fields can create invalid transaction types.

The base model selected by validation AP is XGBoost. Platt-style calibration maps raw log odds to base probability using validation labels. The hybrid logistic model combines base probability and bounded indicators; fitting both calibration and meta-model on the validation partition is an acknowledged small-data choice. A larger experiment should reserve separate calibration/meta-model splits. The later tuning partition selects the threshold minimizing illustrative alert plus missed-fraud cost. Test is reporting-only.

Risk bands 0–29.99 low, 30–59.99 moderate, 60–79.99 high, 80–100 critical are default descriptive bands, not validated cutoffs. The separate cost-optimized alert threshold can be below moderate. Change Settings defaults and retrain to change bands. Hybrid score is 100 times the probability-like learned output. The deployed hybrid is an experimental combination, not asserted optimal.

## Features and explainability

Log amount, demo-only balance and ratio, cyclic hour and type flags; prior account count, mean/spread/deviation, recipient and type novelty; 1/6/24h counts, six-hour small-count/value/same-recipient frequency, 24h spending and demo depletion; recipient sender diversity and reciprocity. Cold starts use neutral defaults for novelty until enough prior events. Small amount defaults to 100 units and is configurable at training time. The bounded indicator constants are inspectable and tested in ablation, but are not globally optimized.

Hybrid contributions are learned signed log-odds terms, not additive risk points. Permutation SHAP explains calibrated base probability using a fixed training background. Rule statements and hybrid explanations remain separately labeled.

## Evaluation

See reports/demo_evaluation.json and reports/RESEARCH_RESULTS.md. Synthetic test prevalence 4.19% (88 of 2,100). Hybrid recall 72.7%, precision 53.3%, AP 0.594, F1 0.615. The micro/velocity variant had lower illustrative cost and higher AP than full hybrid. Test outcomes are not used to retrospectively select a winner.

## Limitations

- Actual PaySim not available: schema-compatible leakage-aware pipeline but no full-data evaluation.
- Synthetic labels and simplified scenarios do not validate real banking performance.
- Demo-only old balance can amplify label correlations. Masked in PaySim.
- Legitimate repeat payments and shared-recipient hubs can trigger indicators.
- Single API process; account state grows with account and distinct recipient counts; full PaySim may exceed laptop RAM.
- Drift PSI is descriptive, not proof of model failure.
- No authentication, production SLAs or access controls; use localhost only.
- Load only trusted Joblib artifacts.
