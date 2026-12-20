from pathlib import Path
import argparse
from simulation.generator import make_demo
def main():
    p=argparse.ArgumentParser();p.add_argument("--rows",type=int,default=12000);p.add_argument("--seed",type=int,default=42);p.add_argument("--output",default="data/demo_transactions.csv");a=p.parse_args()
    path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True)
    df=make_demo(a.rows,a.seed);df.to_csv(path,index=False)
    print(f"Wrote {len(df):,} synthetic rows to {path}; fraud labels: {df.label.sum():,}")
if __name__=="__main__":main()
