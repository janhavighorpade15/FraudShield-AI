"""Synthetic scenarios for research demonstrations only; never banking evidence."""
from __future__ import annotations
import random
from uuid import uuid4
import pandas as pd
import numpy as np
from src.schema import Transaction

SCENARIOS={
    "normal":"Everyday purchases","subscription":"Legitimate recurring payments",
    "large":"Suspicious large transfer","micro":"Repeated small transfers",
    "depletion":"Gradual balance depletion","shift":"Sudden change in behavior",
    "network":"Coordinated recipient activity","unknown":"Novel anomalous pattern",
}
def generate_scenario(scenario,count=12,seed=42,start=0,prefix="SIM",unique=True,account_suffix=""):
    rng=random.Random(seed)
    if scenario not in SCENARIOS: raise ValueError("Unknown scenario")
    timestamps=[]; rows=[]
    account=f"AC-{rng.randrange(1,201):04d}{account_suffix}"
    recipient=f"MER-{rng.randrange(1,80):03d}{account_suffix}"
    balance=rng.uniform(1900,18000)
    for i in range(count):
        sender=account; dest=recipient; t=start+i*.085
        label=0
        if scenario=="normal":
            sender=f"AC-{rng.randrange(1,201):04d}{account_suffix}"
            dest=f"MER-{rng.randrange(1,80):03d}{account_suffix}"
            amount=max(2,rng.lognormvariate(4.8,.85)); typ=rng.choice(["PAYMENT","PAYMENT","DEBIT","TRANSFER","CASH_OUT"])
            bal=rng.uniform(800,30000)
        elif scenario=="subscription":
            amount=rng.choice([49,99]); t=start+i*24*7; typ="PAYMENT"; bal=balance
        elif scenario=="micro":
            amount=max(5,rng.gauss(49,7)); typ=rng.choice(["TRANSFER","PAYMENT"]); bal=balance; label=int(i>=2)
        elif scenario=="depletion":
            amount=max(8,balance*.12); typ="TRANSFER"; bal=balance; label=int(i>=2)
        elif scenario=="large":
            amount=balance*rng.uniform(.50,.97); typ=rng.choice(["TRANSFER","CASH_OUT"]); bal=balance; label=1
        elif scenario=="shift":
            amount=rng.uniform(15,150) if i<count//2 else rng.uniform(500,2100)
            typ="PAYMENT" if i<count//2 else "TRANSFER"; dest=recipient if i<count//2 else f"NEW-{rng.randrange(1,20):02d}{account_suffix}"
            bal=balance; label=int(i>=count//2)
        elif scenario=="network":
            sender=f"AC-{rng.randrange(1,201):04d}{account_suffix}"; dest=f"HUB-{seed%9}{account_suffix}"; amount=rng.uniform(45,450); typ="TRANSFER"; bal=rng.uniform(2000,25000); label=int(i>=2)
        else:
            amount=rng.uniform(10,3000); typ=rng.choice(["DEBIT","CASH_IN"]); dest=f"RARE-{i}{account_suffix}"; bal=balance; label=int(i>=count//3)
        if scenario not in ("normal","network","subscription"):
            balance=max(balance-amount,20)
        rows.append(dict(transaction_id=f"{prefix}-{uuid4().hex[:12]}" if unique else f"{prefix}-{seed:07d}-{i:03d}",sender=sender,recipient=dest,
                         amount=round(amount,2),time=round(t,6),type=typ,old_balance=round(bal,2),label=label,scenario=scenario))
    return rows

def make_demo(n=12000,seed=42):
    """Intermix known benign and fraud scenarios, with deliberate overlap and recurring activity."""
    rng=np.random.default_rng(seed)
    rows=[]
    t=0.; block=0
    # ~4% suspicious scenarios in blocks, randomized amount and genuine lookalikes.
    choices=list(SCENARIOS)
    weights=[.83,.10,.012,.021,.010,.012,.015,0.0]
    while len(rows)<n:
        scenario=rng.choice(choices,p=weights)
        n_block=min(int(rng.integers(5,17)),n-len(rows))
        batch=generate_scenario(scenario,n_block,seed+block,t,prefix="DEMO",unique=False)
        # Compress demo subscription spacing so the dataset remains dense, still spaced apart.
        if scenario=="subscription":
            for k,r in enumerate(batch):r["time"]=round(t+k*24,6)
        # Legitimate rapid batches and occasional fraudulent normal-looking transactions.
        if scenario=="micro" and rng.random()<.25:
            for r in batch:r["label"]=0; r["scenario"]="benign_small_burst"
        if scenario=="network" and rng.random()<.3:
            for r in batch:r["label"]=0; r["scenario"]="benign_shared_recipient"
        if scenario=="normal":
            for r in batch:
                if rng.random()<.009:r["label"]=1; r["scenario"]="normal_looking_fraud"
        # Spread blocks independently so the model sees interleaved history.
        rows.extend(batch); t+=float(rng.uniform(.3,2.0));block+=1
    return pd.DataFrame(rows).sort_values("time",kind="stable").reset_index(drop=True)
