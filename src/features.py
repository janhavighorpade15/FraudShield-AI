"""Causal feature state. Rows at identical timestamps never inform each other."""
from collections import defaultdict, deque, Counter
from dataclasses import dataclass, field
from itertools import groupby
import math
import numpy as np
import pandas as pd
from .schema import Transaction, TYPES
from .config import Settings

BASE = ["log_amount","log_old_balance","amount_balance_ratio","hour_sin","hour_cos"] + ["type_"+t for t in TYPES]
BEHAVIOR = ["history_n","log_avg_amount","log_amount_deviation","unseen_recipient","unusual_type","log_spend_std"]
MICRO = ["count_1h","count_6h","count_24h","small_count_6h","log_small_sum_6h","same_recipient_6h","log_sum_24h","depletion_fraction"]
NETWORK = ["recipient_senders_24h","reciprocal_24h"]
ALL = BASE + BEHAVIOR + MICRO + NETWORK
SIGNALS = ["model_probability","behavior","micro","velocity","network","anomaly"]

@dataclass
class Profile:
    n: int = 0
    mean: float = 0.0
    m2: float = 0.0
    types: Counter = field(default_factory=Counter)
    recipients: set = field(default_factory=set)
    recent: deque = field(default_factory=deque)
    def add(self, tx):
        self.n += 1
        delta = tx.amount-self.mean
        self.mean += delta/self.n
        self.m2 += delta*(tx.amount-self.mean)
        self.types[tx.type] += 1
        self.recipients.add(tx.recipient)
        self.recent.append(tx)
    @property
    def std(self): return math.sqrt(self.m2/max(1,self.n-1))

class FeatureState:
    def __init__(self, settings=Settings()):
        self.settings=settings
        self.profiles=defaultdict(Profile)
        self.incoming=defaultdict(deque)
        self.time=-1.0
        self.pending=[]
    def _advance(self, timestamp):
        if timestamp < self.time: raise ValueError("Transactions must be chronological")
        if timestamp > self.time:
            for tx in self.pending:
                self.profiles[tx.sender].add(tx)
                self.incoming[tx.recipient].append(tx)
            self.pending=[]
            self.time=timestamp
    def extract(self, tx: Transaction):
        self._advance(tx.time)
        s=self.settings
        p=self.profiles[tx.sender]
        while p.recent and p.recent[0].time < tx.time-s.long_hours: p.recent.popleft()
        inc=self.incoming[tx.recipient]
        while inc and inc[0].time < tx.time-s.long_hours: inc.popleft()
        six=[r for r in p.recent if r.time>=tx.time-s.medium_hours]
        small=[r for r in six if r.amount<=s.small_amount]
        prior_sum=sum(r.amount for r in p.recent if r.type in ("PAYMENT","TRANSFER","CASH_OUT","DEBIT"))
        h=tx.time%24*math.pi/12
        features={
           "log_amount":math.log1p(tx.amount), "log_old_balance":math.log1p(tx.old_balance) if s.use_balance else 0.0,
           "amount_balance_ratio":min(tx.amount/max(tx.old_balance,1),100) if s.use_balance else 0.0,
           "hour_sin":math.sin(h),"hour_cos":math.cos(h),
           **{"type_"+t:int(tx.type==t) for t in TYPES},
           "history_n":math.log1p(p.n),"log_avg_amount":math.log1p(p.mean),
           "log_amount_deviation":math.log1p(abs(tx.amount-p.mean)/max(p.std,p.mean*.15,1)) if p.n>=3 else 0,
           "unseen_recipient":int(p.n>=3 and tx.recipient not in p.recipients),
           "unusual_type":1-p.types[tx.type]/p.n if p.n>=3 else 0,
           "log_spend_std":math.log1p(p.std),
           "count_1h":sum(r.time>=tx.time-s.short_hours for r in p.recent),
           "count_6h":len(six),"count_24h":len(p.recent),
           "small_count_6h":len(small),"log_small_sum_6h":math.log1p(sum(r.amount for r in small)),
           "same_recipient_6h":sum(r.recipient==tx.recipient for r in six),
           "log_sum_24h":math.log1p(prior_sum),
           "depletion_fraction":prior_sum/max(tx.old_balance+prior_sum,1) if s.use_balance else 0.0,
           "recipient_senders_24h":len({r.sender for r in inc}),
           "reciprocal_24h":int(any(r.sender==tx.recipient and r.recipient==tx.sender for r in self.incoming[tx.sender] if r.time>=tx.time-s.long_hours)),
        }
        self.pending.append(tx)
        return features
    def transform(self, frame):
        rows=[]
        for i,row in enumerate(frame.itertuples(index=False)):
            tx=Transaction(transaction_id=str(row.transaction_id),sender=str(row.sender),recipient=str(row.recipient),
                           amount=row.amount,time=row.time,type=row.type,old_balance=row.old_balance)
            rows.append(self.extract(tx))
        return pd.DataFrame(rows,columns=ALL,index=frame.index)

def indicator_frame(x, settings=Settings()):
    """Interpretable bounded heuristic indicators. Not fraud labels."""
    out=pd.DataFrame(index=x.index)
    out["behavior"]=np.clip((x.log_amount_deviation/3)*.6 + x.unseen_recipient*.2 + x.unusual_type*.2,0,1)
    small=(x.log_amount<=math.log1p(settings.small_amount)).astype(float)
    # Same small payment alone is insufficient; require accumulation and bursts.
    out["micro"]=np.clip(small*(.45*x.small_count_6h/8+.25*x.same_recipient_6h/5+.30*x.log_small_sum_6h/math.log1p(settings.small_amount*8)),0,1)
    out["velocity"]=np.clip(.5*x.count_1h/6+.3*x.count_6h/12+.2*x.depletion_fraction,0,1)
    out["network"]=np.clip(.85*x.recipient_senders_24h/8+.15*x.reciprocal_24h,0,1)
    return out
