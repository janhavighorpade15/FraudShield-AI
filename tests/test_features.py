import pandas as pd
import pytest
from src.schema import Transaction
from src.features import FeatureState,indicator_frame,ALL
from src.config import Settings
from src.data import read_dataset,chronological_split
from simulation.generator import generate_scenario

def tx(i,time,amount=49,recipient="R",sender="A",typ="TRANSFER",bal=2000):
    return Transaction(transaction_id=f"T{i}",sender=sender,recipient=recipient,amount=amount,time=time,type=typ,old_balance=bal)

def test_equal_timestamp_and_future_leakage():
    s=FeatureState()
    a=s.extract(tx(1,0,50));b=s.extract(tx(2,0,900));c=s.extract(tx(3,1,40))
    assert a["history_n"]==0 and b["history_n"]==0
    assert c["count_6h"]==2 and c["same_recipient_6h"]==2
    with pytest.raises(ValueError):s.extract(tx(4,.5))
def test_micro_versus_legitimate_recurring():
    burst=FeatureState(); recurring=FeatureState()
    bf=[];rf=[]
    for i in range(10):
        bf.append(burst.extract(tx(i,i*.1)))
        rf.append(recurring.extract(tx(i,i*168,typ="PAYMENT")))
    b=indicator_frame(pd.DataFrame(bf));r=indicator_frame(pd.DataFrame(rf))
    assert b.micro.iloc[-1]>.7
    assert r.micro.max()==0
    assert b.velocity.iloc[-1]>r.velocity.iloc[-1]
def test_cold_start_and_balance_mask():
    s=FeatureState(Settings(use_balance=False))
    a=s.extract(tx(1,1,50,bal=1000))
    assert a["log_old_balance"]==0 and a["amount_balance_ratio"]==0 and a["depletion_fraction"]==0
    assert set(a)==set(ALL)
    assert a["unseen_recipient"]==0
def test_network_prior_only():
    s=FeatureState()
    for i in range(5):s.extract(tx(i,i*.1,sender=f"S{i}"))
    assert s.extract(tx(6,1,sender="T"))["recipient_senders_24h"]==5
    assert s.extract(tx(7,26,sender="T"))["recipient_senders_24h"]==0
def test_paysim_balance_and_flag_leakage(tmp_path):
    f=tmp_path/"p.csv"
    pd.DataFrame([dict(step=1,type="TRANSFER",amount=49,nameOrig="a",nameDest="b",oldbalanceOrg=100,newbalanceOrig=51,oldbalanceDest=0,newbalanceDest=49,isFraud=1,isFlaggedFraud=1)]).to_csv(f,index=False)
    data,eda=read_dataset(f,paysim=True)
    assert data.old_balance.iloc[0]==0 and "isFlaggedFraud" not in data and "newbalanceOrig" not in data
    assert eda["fraud_count"]==1
def test_split_uses_disjoint_timestamps():
    x=pd.DataFrame({"time":[i//2 for i in range(100)]})
    idx,cuts=chronological_split(x)
    for a,b in zip(idx,idx[1:]):assert x.time.iloc[a].max()<x.time.iloc[b].min()
def test_generator_reproducibility():
    assert generate_scenario("micro",10,123,unique=False)==generate_scenario("micro",10,123,unique=False)
def test_unknown_scenario_not_training():
    from simulation.generator import make_demo
    d=make_demo(1000)
    assert "unknown" not in set(d.scenario)

def test_validation_missing_and_duplicates(tmp_path):
    sample=[{"transaction_id":"A","time":1,"sender":"S","recipient":"R","amount":49,"type":"TRANSFER","old_balance":100,"label":0},
            {"transaction_id":"A","time":1,"sender":"S","recipient":"R","amount":49,"type":"TRANSFER","old_balance":100,"label":0},
            {"transaction_id":"B","time":2,"sender":"S","recipient":"R","amount":-1,"type":"TRANSFER","old_balance":100,"label":1},
            {"transaction_id":"C","time":3,"sender":"S","recipient":"R","amount":50,"type":"TRANSFER","old_balance":100,"label":0}]
    f=tmp_path/"demo.csv";pd.DataFrame(sample).to_csv(f,index=False)
    df,stats=read_dataset(f);assert len(df)==2 and stats["duplicate_ids"]==1 and stats["removed_rows"]==2

def test_cost_and_performance_drift():
    from src.modeling import costs
    from src.analytics import performance_shift
    assert costs([1,0],[.2,.9],[100,20],.5,Settings(investigation_cost=15))==115
    rows=[{"simulation_truth":1,"flagged":i<100} for i in range(200)]
    assert performance_shift(rows)["state"]=="review"
    assert performance_shift(rows[:25])["state"]=="insufficient_data"
