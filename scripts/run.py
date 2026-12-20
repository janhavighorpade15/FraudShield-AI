"""Launch both services locally and clean them up on exit."""
import argparse,subprocess,sys,os,time
from pathlib import Path
import httpx
def main():
    p=argparse.ArgumentParser();p.add_argument("--seed-demo",action="store_true");p.add_argument("--api-port",type=int,default=8000);p.add_argument("--ui-port",type=int,default=8501);args=p.parse_args()
    root=Path(__file__).resolve().parents[1];env=os.environ.copy()
    env["FRAUDSHIELD_API_URL"]=f"http://127.0.0.1:{args.api_port}"
    if args.seed_demo:env["FRAUDSHIELD_SEED_DEMO"]="1"
    env.setdefault("OPENBLAS_NUM_THREADS","2");env.setdefault("OMP_NUM_THREADS","2")
    processes=[]
    try:
        api=subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port",str(args.api_port)],cwd=root,env=env);processes.append(api)
        for _ in range(200):
            if api.poll() is not None:raise RuntimeError("API failed to start. Check logs.")
            try:
                if httpx.get(env["FRAUDSHIELD_API_URL"]+"/health",timeout=1,trust_env=False).is_success:break
            except httpx.HTTPError:pass
            time.sleep(.5)
        else:raise RuntimeError("API did not become healthy.")
        ui=subprocess.Popen([sys.executable,"-m","streamlit","run","frontend/app.py","--server.address","127.0.0.1","--server.port",str(args.ui_port)],cwd=root,env=env);processes.append(ui)
        print(f"Dashboard: http://127.0.0.1:{args.ui_port}\nAPI docs: {env['FRAUDSHIELD_API_URL']}/docs\nCtrl+C to stop both.",flush=True)
        while all(p.poll() is None for p in processes):time.sleep(1)
    except KeyboardInterrupt:print("Stopping FraudShield AI…")
    finally:
        for process in processes:
            if process.poll() is None:process.terminate()
        for process in processes:
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill()
if __name__=="__main__":main()
