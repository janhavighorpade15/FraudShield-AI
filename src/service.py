"""Stateful service with serial access and restart recovery from transactional storage."""
import hashlib
from threading import RLock
from .inference import Detector
from .features import FeatureState
from .analytics import summarize,drift_report,graph_summary,account_summary,performance_shift
from .schema import Transaction
from database.store import Store
from simulation.generator import generate_scenario

class Service:
    def __init__(self,model_path,db_url):
        self.model_path=model_path;self.detector=Detector(model_path);self.store=Store(db_url);self.lock=RLock()
        with open(model_path,"rb") as f: sha=hashlib.file_digest(f,"sha256").hexdigest()
        self.store.model_metadata({"artifact_sha256":sha,"source":self.detector.bundle["source"],"base":self.detector.bundle["base_name"]})
        self.recover()
    def recover(self):
        self.detector.state=FeatureState(self.detector.bundle["settings"])
        records=self.store.records()
        for r in records:self.detector.state.extract(Transaction(**r["transaction"]))
        self.ids={r["transaction"]["transaction_id"] for r in records}
    def score(self,txs,truths=None):
        with self.lock:
            ids=[t.transaction_id for t in txs]
            if len(ids)!=len(set(ids)) or any(i in self.ids for i in ids):raise ValueError("Duplicate transaction ID")
            times=[t.time for t in txs]
            if times!=sorted(times) or (times and times[0]<self.detector.state.time):raise ValueError("Transactions must be chronological, including existing history")
            try:
                records=[]
                for i,t in enumerate(txs):
                    r=self.detector.estimate(t)
                    r["simulation_truth"]=truths[i][0] if truths else None
                    r["scenario"]=truths[i][1] if truths else "manual"
                    records.append(r)
                self.store.add_records(records);self.ids.update(ids)
                return records
            except Exception:
                self.recover();raise
    def simulate(self,scenario,count,seed):
        with self.lock:
            rows=generate_scenario(scenario,count,seed,start=max(0,self.detector.state.time+.2))
            truths=[(r.pop("label"),r.pop("scenario")) for r in rows]
            return self.score([Transaction(**r) for r in rows],truths)
    def seed_demo(self):
        with self.lock:
            for i,(scenario,n) in enumerate([("normal",45),("normal",35),("subscription",6),("micro",12),("normal",30),("depletion",10),("large",4),("network",18),("shift",12),("normal",40),("unknown",12)]):
                self.simulate(scenario,n,42+i)
            return self.analytics()
    def analytics(self):
        records=self.store.records()
        overview=summarize(records);overview["drift"]=drift_report(records,self.detector.bundle["drift_reference"]);overview["performance_shift"]=performance_shift(records)
        return overview
    def network(self):return graph_summary(self.store.records())
    def account(self,identifier):return account_summary(self.store.records(),identifier)
    def reset(self):
        with self.lock:self.store.reset();self.recover()
    def explain(self,id):
        with self.lock:
            record=self.store.get(id)
            if not record:raise KeyError("Transaction not found")
            return self.detector.explain(record)
