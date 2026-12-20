"""Run one local ASGI process; a multiworker deployment requires shared feature state."""
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI,HTTPException,Query,Request
from fastapi.responses import Response,JSONResponse
from pydantic import BaseModel
from src.config import MODEL_PATH,DATABASE_URL
from src.schema import Transaction,Batch,CaseCreate,CaseUpdate,SimulateRequest
from src.service import Service
from src.reporting import case_pdf
import os

logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
log=logging.getLogger("fraudshield")

class Prediction(BaseModel):
    transaction:Transaction
    risk_score:float
    risk_band:str
    flagged:bool
    model_probability:float
    signals:dict[str,float]
    hybrid_logit_contributions:dict[str,float]
    hybrid_intercept:float
    feature_values:dict[str,float]
    rule_explanations:list[str]
    recommendation:str
    model_source:str
    simulation_truth:int|None=None
    scenario:str="manual"

def create_app(model_path=MODEL_PATH,database_url=DATABASE_URL):
    @asynccontextmanager
    async def lifespan(app):
        app.state.service=Service(model_path,database_url)
        if os.getenv("FRAUDSHIELD_SEED_DEMO")=="1" and not app.state.service.ids:app.state.service.seed_demo()
        log.info("Model loaded: %s",app.state.service.detector.bundle["source"])
        yield
        app.state.service.store.engine.dispose()
    app=FastAPI(title="FraudShield AI",description="Research prototype • synthetic transactions only • no authentication",version="1.0.0",lifespan=lifespan)
    @app.exception_handler(ValueError)
    async def invalid(request:Request,exc:ValueError):return JSONResponse(status_code=400,content={"detail":str(exc)})
    @app.exception_handler(KeyError)
    async def missing(request:Request,exc:KeyError):return JSONResponse(status_code=404,content={"detail":str(exc).strip("'")})
    @app.exception_handler(Exception)
    async def failure(request:Request,exc:Exception):
        log.exception("Unhandled error on %s",request.url.path)
        return JSONResponse(status_code=500,content={"detail":"Internal error; consult local API logs."})
    def service():return app.state.service
    @app.get("/health")
    def health():return {"status":"ok","mode":"simulation only","model":service().detector.bundle["source"]}
    @app.get("/model-info")
    def model_info():return service().detector.bundle["report"]
    @app.post("/predict",response_model=Prediction)
    def predict(tx:Transaction):return service().score([tx])[0]
    @app.post("/predict/batch",response_model=list[Prediction])
    def batch(payload:Batch):return service().score(payload.transactions)
    @app.get("/transactions",response_model=list[Prediction])
    def transactions(limit:int=Query(100,ge=1,le=1000),offset:int=Query(0,ge=0),flagged:bool|None=None,search:str=Query("",max_length=100),band:str|None=None):
        return service().store.query(limit,offset,flagged,search,band)
    @app.get("/transactions/{id}",response_model=Prediction)
    def transaction(id:str):
        r=service().store.get(id)
        if not r:raise HTTPException(404,"Transaction not found")
        return r
    @app.get("/transactions/{id}/explain")
    def explain(id:str):return service().explain(id)
    @app.get("/accounts/{id}/risk")
    def account(id:str):return service().account(id)
    @app.get("/alerts",response_model=list[Prediction])
    def alerts(limit:int=Query(100,ge=1,le=1000)):return service().store.query(limit=limit,flagged=True)
    @app.get("/analytics")
    def analytics():return service().analytics()
    @app.get("/network")
    def network():return service().network()
    @app.get("/patterns",response_model=list[Prediction])
    def patterns(search:str=Query("",max_length=100)):return service().store.query(limit=100,flagged=True,search=search)
    @app.post("/simulate",response_model=list[Prediction])
    def simulate(req:SimulateRequest):return service().simulate(req.scenario,req.count,req.seed)
    @app.post("/simulate/demo")
    def demo():return service().seed_demo()
    @app.post("/simulate/reset")
    def reset():service().reset();return {"status":"reset"}
    @app.get("/cases")
    def cases():return service().store.cases()
    @app.post("/cases")
    def case_create(payload:CaseCreate):return service().store.create_case(payload.transaction_id,payload.notes)
    @app.patch("/cases/{id}")
    def case_update(id:int,payload:CaseUpdate):return service().store.update_case(id,payload.status,payload.notes)
    @app.get("/reports/{id}.pdf")
    def report(id:str):
        s=service();r=s.store.get(id)
        if not r:raise HTTPException(404,"Transaction not found")
        c=next((c for c in s.store.cases() if c["transaction_id"]==id),None)
        return Response(case_pdf(r,c,s.explain(id)),media_type="application/pdf",headers={"Content-Disposition":'attachment; filename="investigation.pdf"'})
    return app

app=create_app()
