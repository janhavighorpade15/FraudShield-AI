# FraudShield AI

FraudShield AI is a financial fraud detection and investigation platform that combines machine learning, behavioral analysis and transaction monitoring to identify suspicious financial activity.

## Features

- Fraud risk prediction
- Micro-fraud detection
- Account behavioral analysis
- Transaction velocity monitoring
- Fraud network visualization
- Explainable AI using SHAP
- Interactive monitoring dashboard
- Investigation management and report generation

## Tech Stack

| Category | Technologies |
|----------|--------------|
| Programming | Python |
| Data Processing | Pandas, NumPy |
| Machine Learning | Scikit-learn, XGBoost, LightGBM |
| Explainable AI | SHAP |
| Frontend | Streamlit, Plotly |
| Backend | FastAPI |
| Database | SQLite, SQLAlchemy |
| Testing | Pytest |

## Dataset

The current version uses 14,000 synthetic financial transactions containing legitimate and suspicious transaction patterns. The project also includes support for training on the PaySim dataset.

## Model Evaluation

| Model Variant | Average Precision |
|---------------|------------------:|
| Transaction-only | 0.609 |
| Transaction + Behavioral Analysis | 0.576 |
| Transaction + Micro-Fraud and Velocity | 0.656 |
| Full Hybrid Model | 0.594 |

The hybrid model achieved 72.7% recall on the held-out synthetic test dataset. Further evaluation is required using more realistic transaction data.

## Dashboard

![FraudShield Dashboard](assets/overview-screenshot.png)

## Installation

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
python -m scripts.run --seed-demo
```

- Dashboard: http://localhost:8501
- API Documentation: http://localhost:8000/docs

## Future Improvements

- Training and evaluation using PaySim
- Reduction of false-positive alerts
- Improved risk score calibration
- Additional fraud detection experiments

## Project Status

An ongoing, AI-assisted research project developed for educational purposes. The current system operates in a simulated environment and is not intended for production banking decisions.

## Author

Janhavi Ghorpade