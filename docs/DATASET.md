# Dataset documentation

## Sources

1. Planned primary benchmark: Edgar Lopez-Rojas's [PaySim simulator](https://github.com/EdgarLopezPhD/PaySim) and [Kaggle data](https://www.kaggle.com/datasets/ealaxi/paysim1). PaySim simulates mobile money activity, not raw bank customer records. Dataset guidance warns that balance columns may reflect canceled fraudulent transfers.
2. Included training/evaluation data: FraudShield's separate generated synthetic demo (seed 42, 14,000 rows, 803 simulated positives).
3. Independent stress suite: 18 transactions per scenario, different seeds; includes a novel unknown pattern excluded from demo training.

## Internal schema

| Field | Meaning | Used in prediction? |
|---|---|---|
| transaction_id | Unique ID | No; deduplication and audit |
| time | Hours from start; PaySim step | Cyclic time and strict causal windows |
| sender, recipient | Synthetic account references | Historical relationships, not one-hot identities |
| amount | Simulated units | Yes |
| type | Payment, transfer, cash out/in, debit | Yes |
| old_balance | Pre-transaction balance in demo | Demo only, masked in PaySim |
| label | Synthetic ground truth 0/1 | Training/evaluation only |
| scenario | Generator category | Evaluation only |

PaySim's nameOrig/nameDest/step/isFraud map to sender/recipient/time/label. All PaySim balances and fraud flag excluded from model features. Do not redistribute the external data without checking its terms.

EDA records missing fields, duplicate IDs/content, fraud prevalence, distributions by type, fraud by type and amount quantiles. Duplicate IDs are dropped, invalid amounts/types/time rejected. Content-identical payments are counted but retained if IDs differ because identical legitimate payments can occur.

Chronological splits keep same timestamp groups together. A transaction sees only features from strictly earlier timestamps, with no labels, target encoding or future information.

Demo positives include large transfers, behavioral change, micro-bursts, depletion, coordinated transfers and normal-looking fraud. Legitimate subscriptions, small bursts and shared-recipient activity include hard negatives. Labels are constructed and not actual criminal activity. The demo is not a representative model of real banking traffic.
