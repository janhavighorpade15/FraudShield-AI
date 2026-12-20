"""Read/validate PaySim without using post-transaction balances or fraud flags."""
import pandas as pd
import numpy as np
from .schema import TYPES

PAY = {"step":"time","nameOrig":"sender","nameDest":"recipient","oldbalanceOrg":"old_balance","isFraud":"label"}
REQUIRED = ["transaction_id","time","sender","recipient","amount","type","old_balance","label"]

def read_dataset(path, paysim=False, max_rows=None):
    df=pd.read_csv(path,nrows=max_rows)
    if paysim:
        df=df.rename(columns=PAY)
        df["transaction_id"]=["PS-"+str(i) for i in range(len(df))]
        df["scenario"]="PaySim"
        # Dataset author warns that canceled fraud affects every balance column.
        df["old_balance"]=0.0
    missing=set(REQUIRED)-set(df)
    if missing: raise ValueError(f"Missing fields: {sorted(missing)}")
    stats={"input_rows":len(df),"missing":{k:int(v) for k,v in df[REQUIRED].isna().sum().items()},
           "duplicate_ids":int(df.transaction_id.duplicated().sum()),
           "duplicate_rows":int(df.drop(columns=["transaction_id"]).duplicated().sum())}
    df=df.drop_duplicates("transaction_id",keep="first").dropna(subset=REQUIRED)
    for f in ["amount","old_balance","time","label"]: df[f]=pd.to_numeric(df[f],errors="coerce")
    valid=np.isfinite(df[["amount","old_balance","time","label"]]).all(axis=1)
    valid &= (df.amount>0)&(df.amount<=1e12)&(df.old_balance>=0)&(df.old_balance<=1e15)&(df.time>=0)&(df.time<=1e12)&df.label.isin([0,1])&df.type.isin(TYPES)
    df=df[valid].copy()
    df=df.sort_values("time",kind="stable").reset_index(drop=True)
    df["label"]=df.label.astype(int)
    if "scenario" not in df: df["scenario"]="unspecified"
    # Explicitly whitelist: no post-transaction balance or isFlaggedFraud.
    df=df[REQUIRED+["scenario"]]
    stats.update({"valid_rows":len(df),"removed_rows":stats["input_rows"]-len(df),"fraud_count":int(df.label.sum()),
                  "fraud_prevalence":float(df.label.mean()),"types":df.type.value_counts().to_dict(),
                  "fraud_by_type":df.groupby("type").label.agg(["sum","count"]).to_dict("index"),
                  "amount_quantiles":{str(k):float(v) for k,v in df.amount.quantile([.1,.5,.9,.99]).items()}})
    if df.empty: raise ValueError("No valid transactions")
    return df,stats

def chronological_split(df):
    times=np.sort(df.time.unique())
    if len(times)<20: raise ValueError("Need at least 20 unique timestamps")
    cuts=[times[int(len(times)*f)] for f in (.60,.75,.85)]
    masks=[df.time<cuts[0],(df.time>=cuts[0])&(df.time<cuts[1]),
           (df.time>=cuts[1])&(df.time<cuts[2]),df.time>=cuts[2]]
    return [np.flatnonzero(m) for m in masks], [float(c) for c in cuts]
