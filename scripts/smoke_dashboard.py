"""Widget smoke check; requires local running API. API URL can be set in environment."""
from streamlit.testing.v1 import AppTest
pages={"Overview":"Transaction overview","Live Transaction Monitor":"Live transaction monitor","Micro-Fraud Intelligence":"Micro-fraud intelligence","Fraud Network Explorer":"Fraud network explorer","AI Investigation Centre":"AI investigation centre","Model Performance Lab":"Model performance lab","Fraud Simulation Lab":"Fraud simulation lab","Reports":"Investigation reports"}
def main():
    at=AppTest.from_file("frontend/app.py",default_timeout=90).run()
    for p,title in pages.items():
        at.sidebar.radio[0].set_value(p).run()
        concerns=[e.message for e in at.exception]+[e.value for e in at.error]
        if not any(t.value==title for t in at.title):concerns.append(f"Missing page title: {title}")
        print(p, "PASS" if not concerns else concerns,flush=True)
        if concerns:
            print("Captions:",[x.value for x in at.caption],flush=True)
            raise AssertionError(concerns)
if __name__=="__main__":main()
