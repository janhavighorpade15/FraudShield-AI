"""Train/evaluate models with strictly chronological, timestamp-disjoint partitions."""
from pathlib import Path
import argparse,json,time,platform
from dataclasses import asdict
import numpy as np
import pandas as pd
import joblib
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier,IsolationForest
from sklearn.metrics import average_precision_score
from sklearn.base import clone
from imblearn.pipeline import Pipeline as ResamplePipeline
from imblearn.over_sampling import RandomOverSampler
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from .data import read_dataset,chronological_split
from .features import FeatureState,BASE,BEHAVIOR,MICRO,ALL,SIGNALS
from .modeling import probability,calibrate,logit,signals,anomaly_score,evaluate,choose_threshold,threshold_curve
from .config import Settings,SEED

def fit(args):
    settings=Settings(investigation_cost=args.investigation_cost,missed_fraction=args.missed_fraction,small_amount=args.small_amount,use_balance=not args.paysim)
    df,eda=read_dataset(args.input,args.paysim,args.max_rows)
    idx,cuts=chronological_split(df)
    train,val,tune,test=idx
    y=df.label
    if any(y.iloc[i].nunique()<2 for i in idx):
        raise ValueError("Each chronological partition must contain positive and negative examples; increase rows or choose a different time range.")
    x=FeatureState(settings).transform(df)
    print("Rows / positives:",[(len(i),int(y.iloc[i].sum())) for i in idx],flush=True)
    scale=(y.iloc[train]==0).sum()/max(1,(y.iloc[train]==1).sum())
    models={
        "Logistic Regression":make_pipeline(StandardScaler(),LogisticRegression(max_iter=500,random_state=SEED)),
        "Weighted Logistic Regression":make_pipeline(StandardScaler(),LogisticRegression(max_iter=500,class_weight="balanced",random_state=SEED)),
        "Oversampled Logistic Regression":ResamplePipeline([("scale",StandardScaler()),("sample",RandomOverSampler(random_state=SEED)),("model",LogisticRegression(max_iter=500,random_state=SEED))]),
        "Random Forest":RandomForestClassifier(n_estimators=100,max_depth=12,min_samples_leaf=4,class_weight="balanced_subsample",n_jobs=2,random_state=SEED),
        "XGBoost":XGBClassifier(n_estimators=100,max_depth=4,learning_rate=.08,scale_pos_weight=float(scale),n_jobs=2,random_state=SEED,eval_metric="logloss",tree_method="hist"),
        "LightGBM":LGBMClassifier(n_estimators=100,learning_rate=.07,num_leaves=24,class_weight="balanced",verbosity=-1,n_jobs=2,random_state=SEED),
    }
    selection={}
    for name,m in models.items():
        m.fit(x.iloc[train][BASE],y.iloc[train]); selection[name]=float(average_precision_score(y.iloc[val],probability(m,x.iloc[val][BASE])))
        print(name,"validation AP",round(selection[name],4),flush=True)
    selected=max(selection,key=selection.get)
    base=models[selected]
    calibrator=LogisticRegression(C=10,random_state=SEED).fit(logit(probability(base,x.iloc[val][BASE])),y.iloc[val])
    anomaly=IsolationForest(n_estimators=80,contamination="auto",max_samples=min(512,len(train)),n_jobs=2,random_state=SEED).fit(x.iloc[train][ALL])
    reference=np.sort(-anomaly.score_samples(x.iloc[train][ALL]))
    bundle=dict(base_model=base,base_name=selected,calibrator=calibrator,anomaly=anomaly,anomaly_reference=reference,settings=settings,
                background=x.iloc[train][BASE].sample(min(len(train),24),random_state=SEED),feature_names=ALL)
    sf=signals(bundle,x)
    hybrid=LogisticRegression(C=5,random_state=SEED).fit(sf.iloc[val],y.iloc[val])
    bundle["hybrid"]=hybrid
    source="PaySim synthetic financial transaction dataset" if args.paysim else "FraudShield synthetic demo (not PaySim)"
    report={"source":source,"dataset_mode":"paysim" if args.paysim else "demo","seed":SEED,
            "eda":eda,"splits":{"cut_hours":cuts,"train":len(train),"validation":len(val),"threshold_tuning":len(tune),"test":len(test),
                              "positives":[int(y.iloc[i].sum()) for i in idx]},
            "cost_assumptions":asdict(settings),"selected_base":selected,"validation_ap":selection,
            "models":{},"ablation":{},"test_prevalence":float(y.iloc[test].mean()),"hybrid_coefficients":dict(zip(SIGNALS,map(float,hybrid.coef_[0]))),
            "hybrid_intercept":float(hybrid.intercept_[0]),"python":platform.python_version()}
    def bench(p,name,target,latency=None,probabilistic=True):
        t=choose_threshold(y.iloc[tune],p[tune],df.amount.iloc[tune],settings)
        entry=evaluate(y.iloc[test],p[test],df.amount.iloc[test],t,settings,probabilistic)
        entry["single_inference_ms"]=latency
        target[name]=entry
        return t
    for name,m in models.items():
        p=probability(m,x[BASE])
        t0=time.perf_counter()
        for _ in range(12):probability(m,x.iloc[test[:1]][BASE])
        latency=(time.perf_counter()-t0)*1000/12
        bench(p,name,report["models"],latency)
    a=sf.anomaly.to_numpy();t0=time.perf_counter()
    for _ in range(12):anomaly_score(anomaly,reference,x.iloc[test[:1]])
    bench(a,"Isolation Forest (percentile)",report["models"],(time.perf_counter()-t0)*1000/12,False)
    base_p=sf.model_probability.to_numpy()
    bench(base_p,"Transaction only (calibrated)",report["ablation"])
    for name,cols in [("Transaction + behavior",BASE+BEHAVIOR),("Transaction + micro/velocity",BASE+MICRO)]:
        m=clone(base).fit(x.iloc[train][cols],y.iloc[train])
        cp=LogisticRegression(C=10,random_state=SEED).fit(logit(probability(m,x.iloc[val][cols])),y.iloc[val])
        p=calibrate(cp,probability(m,x[cols]));bench(p,name,report["ablation"])
    hybrid_p=probability(hybrid,sf)
    t0=time.perf_counter()
    for _ in range(12):probability(hybrid,signals(bundle,x.iloc[test[:1]]))
    threshold=bench(hybrid_p,"Full hybrid",report["ablation"],(time.perf_counter()-t0)*1000/12)
    report["hybrid_threshold"]=threshold
    if hasattr(base,"feature_importances_"):
        report["base_feature_importance"]={"method":"Model-native gain/split/impurity importance (not SHAP)", "features":dict(zip(BASE,map(float,base.feature_importances_)))}
    elif hasattr(base,"steps"):
        coeff=base.steps[-1][1].coef_[0]
        report["base_feature_importance"]={"method":"Absolute standardized logistic coefficients (not SHAP)","features":dict(zip(BASE,map(float,np.abs(coeff))))}
    report["calibrated_base_brier"]=float(report["ablation"]["Transaction only (calibrated)"]["brier"])
    report["threshold_curve_tuning"]= threshold_curve(y.iloc[tune],hybrid_p[tune],df.amount.iloc[tune],settings)
    report["scenario_results"]={}
    td=df.iloc[test].copy();td["score"]=hybrid_p[test];td["flag"]=td.score>=threshold
    for scenario,g in td.groupby("scenario"):
        report["scenario_results"][str(scenario)]={"n":len(g),"positives":int(g.label.sum()),"flagged":int(g.flag.sum()),"tp":int((g.flag&(g.label==1)).sum()),"fp":int((g.flag&(g.label==0)).sum()),"fn":int((~g.flag&(g.label==1)).sum())}
    # Reference for small-sample drift monitoring; baseline distribution from train only.
    drift={}
    for name in ["log_amount","amount_balance_ratio","count_6h","small_count_6h"]:
        v=x.iloc[train][name].to_numpy(); internal=np.unique(np.quantile(v,np.arange(.1,1,.1)))
        edges=[float(k) for k in internal if v.min()<k<v.max()]
        counts=np.histogram(v,bins=[-np.inf,*edges,np.inf])[0]
        drift[name]={"internal_edges":edges,"proportions":(counts/counts.sum()).tolist()}
    bundle.update(report=report,threshold=threshold,drift_reference=drift,source=source)
    out=Path(args.model);out.parent.mkdir(parents=True,exist_ok=True);joblib.dump(bundle,out,compress=3)
    rpt=Path(args.report);rpt.parent.mkdir(parents=True,exist_ok=True);rpt.write_text(json.dumps(report,indent=2,allow_nan=False))
    print("Selected:",selected,"hybrid threshold:",threshold,"test AP:",report["ablation"]["Full hybrid"]["pr_auc"],flush=True)
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",default="data/demo_transactions.csv")
    p.add_argument("--paysim",action="store_true")
    p.add_argument("--max-rows",type=int)
    p.add_argument("--model",default="models/demo_bundle.joblib")
    p.add_argument("--report",default="reports/demo_evaluation.json")
    p.add_argument("--investigation-cost",type=float,default=15)
    p.add_argument("--missed-fraction",type=float,default=1)
    p.add_argument("--small-amount",type=float,default=100)
    fit(p.parse_args())
if __name__=="__main__":main()
