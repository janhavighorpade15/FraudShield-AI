"""Optional acquisition script. Requires authorized Kaggle credentials and dataset access."""
import argparse, subprocess, shutil
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",default="data/paysim");args=p.parse_args()
    path=Path(args.output);path.mkdir(parents=True,exist_ok=True)
    if not shutil.which("kaggle"):
        raise SystemExit("Install Kaggle CLI separately and configure credentials, or download the PaySim CSV manually.")
    subprocess.run(["kaggle","datasets","download","-d","ealaxi/paysim1","-p",str(path),"--unzip"],check=True)
    print("Downloaded files:",*[str(p) for p in path.glob("*")],sep="\n")
if __name__=="__main__":main()
