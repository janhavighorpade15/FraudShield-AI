import os,httpx
BASE=os.getenv("FRAUDSHIELD_API_URL","http://127.0.0.1:8000").rstrip("/")
def request(method,path,*,params=None,json=None,timeout=90,raw=False):
    with httpx.Client(trust_env=False,timeout=timeout) as client:
        response=client.request(method,BASE+path,params=params,json=json)
    if response.is_error:
        try:detail=response.json().get("detail",response.text)
        except Exception:detail=response.text
        raise RuntimeError(f"API {response.status_code}: {detail}")
    return response.content if raw else response.json()
def get(path,**kw):return request("GET",path,**kw)
def post(path,**kw):return request("POST",path,**kw)
def patch(path,**kw):return request("PATCH",path,**kw)
