"""Independent cold-start simulation suite; separate from training and test."""
import json
from pathlib import Path
from src.inference import Detector
from src.schema import Transaction
from simulation.generator import generate_scenario,SCENARIOS
from src.config import MODEL_PATH
def main():
    results={}
    for i,scenario in enumerate([*SCENARIOS,"benign_micro"]):
        actual="micro" if scenario=="benign_micro" else scenario
        d=Detector(MODEL_PATH);samples=[]
        rows=generate_scenario(actual,18,1000+i,unique=False)
        for r in rows:
            label=r.pop("label");r.pop("scenario")
            if scenario=="benign_micro":label=0
            estimate=d.estimate(Transaction(**r));samples.append((label,estimate["flagged"],estimate))
        results[scenario]={"n":len(samples),"positives":sum(s[0] for s in samples),"alerts":sum(s[1] for s in samples),
                           "fp":sum(s[1] and not s[0] for s in samples),"fn":sum(not s[1] and s[0] for s in samples),
                           "max_micro":max(s[2]["signals"]["micro"] for s in samples),"mean_anomaly":sum(s[2]["signals"]["anomaly"] for s in samples)/len(samples)}
    Path("reports/stress_test.json").write_text(json.dumps({"dataset":"Independent simulated scenario stress suite; 18 transactions/scenario, cold start; not a generalization estimate", "scenarios":results},indent=2))
    for k,v in results.items():print(k,v)
if __name__=="__main__":main()
