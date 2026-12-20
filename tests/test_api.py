from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from src.config import ROOT
from src.inference import band
from src.config import Settings

MODEL=ROOT/"models"/"demo_bundle.joblib"
def app_for(file):
    return create_app(MODEL,"sqlite:///"+str(file))
@pytest.fixture
def client(tmp_path):
    with TestClient(app_for(tmp_path/"db.sqlite")) as c:yield c

def payload(id="one",time=0,amount=49):
    return {"transaction_id":id,"sender":"A","recipient":"B","time":time,"amount":amount,"old_balance":1000,"type":"TRANSFER"}

def test_health_model(client):
    assert client.get("/health").status_code==200
    assert client.get("/model-info").json()["dataset_mode"]=="demo"
def test_invalid_data(client):
    assert client.post("/predict",json=payload(amount=-1)).status_code==422
    assert client.post("/predict",json={**payload(),"type":"INVALID"}).status_code==422
def test_prediction_case_and_reports(client):
    r=client.post("/predict",json=payload());assert r.status_code==200,r.text
    data=r.json();assert 0<=data["risk_score"]<=100 and len(data["signals"])==6
    assert client.get("/transactions/one").json()==data
    assert client.get("/accounts/A/risk").json()["outgoing"]==1
    c=client.post("/cases",json={"transaction_id":"one","notes":"Review"}).json()
    u=client.patch(f"/cases/{c['id']}",json={"status":"dismissed","notes":"Legitimate"});assert u.json()["status"]=="dismissed"
    assert client.get("/cases").json()[0]["notes"]=="Legitimate"
    e=client.get("/transactions/one/explain")
    assert e.status_code==200,e.text
    shap=e.json();assert len(shap["features"])==10
    total=shap["baseline_probability"]+sum(i["shap"] for i in shap["features"])
    assert abs(total-data["model_probability"])<1e-5
    pdf=client.get("/reports/one.pdf");assert pdf.status_code==200 and pdf.content[:4]==b"%PDF"
def test_batch_duplicate_order_atomicity(client):
    bad=client.post("/predict/batch",json={"transactions":[payload("a",1),payload("b",0)]});assert bad.status_code==400
    assert client.get("/analytics").json()["total"]==0
    r=client.post("/predict/batch",json={"transactions":[payload("a",1),payload("b",2)]});assert r.status_code==200,r.text
    assert client.post("/predict",json=payload("a",3)).status_code==400
    assert client.post("/predict",json=payload("c",0)).status_code==400
    assert client.get("/analytics").json()["total"]==2
    assert client.get("/transactions",params={"search":"a"}).status_code==200
def test_simulation_network_reset(client):
    r=client.post("/simulate",json={"scenario":"micro","count":12,"seed":42});assert r.status_code==200,r.text
    rows=r.json();assert rows[-1]["signals"]["micro"]>rows[0]["signals"]["micro"]
    assert client.get("/analytics").json()["known_labels"]==12
    graph=client.get("/network").json();assert graph["nodes"] and graph["edges"]
    assert client.post("/simulate/reset").status_code==200
    assert client.get("/analytics").json()["total"]==0
def test_persistence_recovers_history(tmp_path):
    db=tmp_path/"stored.sqlite"
    with TestClient(app_for(db)) as c:assert c.post("/predict",json=payload("a",1)).status_code==200
    with TestClient(app_for(db)) as c:
        r=c.post("/predict",json=payload("b",2));assert r.status_code==200,r.text
        assert r.json()["feature_values"]["count_6h"]==1
        assert c.get("/analytics").json()["total"]==2
def test_bands():
    s=Settings()
    assert [band(v,s) for v in (0,29.9,30,59.9,60,79.9,80,100)]==["Low","Low","Moderate","Moderate","High","High","Critical","Critical"]
