"""Live inference, transparent risk bands, model- and indicator-level explanations."""
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from .features import FeatureState,BASE,ALL,SIGNALS
from .modeling import signals,probability

def band(score,settings):
    if score>=settings.critical:return "Critical"
    if score>=settings.high:return "High"
    if score>=settings.moderate:return "Moderate"
    return "Low"

class Detector:
    def __init__(self,path):
        self.bundle=joblib.load(path)
        self.state=FeatureState(self.bundle["settings"])
        self._explainer=None
    def estimate(self,tx):
        feature=self.state.extract(tx)
        x=pd.DataFrame([feature],columns=ALL)
        s=signals(self.bundle,x)
        risk=float(probability(self.bundle["hybrid"],s)[0])
        score=risk*100
        vals={k:float(v) for k,v in s.iloc[0].items()}
        explanations=[]
        if vals["micro"]>=.35: explanations.append("Several recent small transfers accumulate in the same short window.")
        if vals["velocity"]>=.35: explanations.append("Recent outgoing activity is elevated relative to the monitoring windows.")
        if vals["behavior"]>=.35: explanations.append("This transaction differs from earlier account behavior.")
        if vals["network"]>=.35: explanations.append("Multiple recent senders or reciprocal activity contribute a network investigation signal.")
        if vals["anomaly"]>=.95: explanations.append("The transaction is unusually rare relative to the training distribution (not proof of fraud).")
        if not explanations: explanations=["No strong heuristic indicator at the current settings; model probability still contributes to risk."]
        contribution={k:float(v*c) for (k,v),c in zip(vals.items(),self.bundle["hybrid"].coef_[0])}
        return {"transaction":tx.model_dump(),"risk_score":round(score,4),"risk_band":band(score,self.bundle["settings"]),
                "flagged":bool(risk>=self.bundle["threshold"]),"model_probability":vals["model_probability"],
                "signals":vals,"hybrid_logit_contributions":contribution,"hybrid_intercept":float(self.bundle["hybrid"].intercept_[0]),
                "feature_values":{k:float(v) for k,v in feature.items()},"rule_explanations":explanations,
                "recommendation":"Review account history, compare recipient and recent activity, verify legitimate context; never automatically block based on this prototype.",
                "model_source":self.bundle["source"]}
    def explain(self,record):
        """Model-agnostic SHAP for calibrated base probability, not hybrid score."""
        import shap
        b=self.bundle
        from .modeling import calibrate
        def predict(arr):
            df=pd.DataFrame(arr,columns=BASE)
            return calibrate(b["calibrator"],probability(b["base_model"],df))
        if self._explainer is None:
            self._explainer=shap.Explainer(predict,b["background"],algorithm="permutation",seed=42)
        row=pd.DataFrame([record["feature_values"]])[BASE]
        e=self._explainer(row,max_evals=2*len(BASE)+1,silent=True)
        values=np.asarray(e.values).reshape(-1)
        return {"method":"Permutation SHAP on calibrated transaction-only probability; not hybrid or heuristic contributions.",
                "baseline_probability":float(np.asarray(e.base_values).reshape(-1)[0]),
                "features":[{"feature":key,"value":float(value),"shap":float(v)} for key,value,v in sorted(zip(BASE,row.iloc[0],values),key=lambda a:abs(a[2]),reverse=True)]}
