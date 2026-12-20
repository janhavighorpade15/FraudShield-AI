"""FraudShield analyst console. Start backend first, then run Streamlit."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from frontend.api import get,post,patch,BASE as API_BASE
from simulation.generator import SCENARIOS

st.set_page_config(page_title="FraudShield AI",page_icon="🛡️",layout="wide",initial_sidebar_state="expanded")
TEAL="#36D7BF";BLUE="#63A8FF";AMBER="#EFB35F";RED="#F46C7E";MUTED="#A2B4C9"
RISK={"Low":"#35C9AE","Moderate":"#E0BE6B","High":"#F09B58","Critical":"#F46C7E"}
st.markdown("""
<style>
@import url(''); 
[data-testid="stAppViewContainer"] {background:linear-gradient(160deg,#0B1423 0%,#0D1A2B 70%,#111F30 100%);}
[data-testid="stSidebar"] {background:#0A1321;border-right:1px solid #263A50;}
[data-testid="stSidebar"] [data-testid="stRadio"] label {padding:7px 9px;border-radius:8px;}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {background:#172B41;}
[data-testid="stMetric"] {background:#132338;border:1px solid #263A50;padding:17px 18px;border-radius:12px;}
[data-testid="stMetricLabel"] {color:#A6BACE;font-size:0.8rem;}
[data-testid="stMetricValue"] {font-size:1.8rem;font-weight:650;}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#263A50;border-radius:12px;background:#101E30;}
.block-container {padding-top:2rem;padding-bottom:2rem;max-width:1500px;}
h1 {letter-spacing:-.035em;font-size:2.3rem!important;}
h2,h3 {letter-spacing:-.02em;}
[data-testid="stHeader"] {background:rgba(11,20,35,.9);}
div[data-testid="stCaptionContainer"] {color:#A2B4C9;}
button[kind="primary"] {font-weight:600;color:#0B1423;}
</style>
""".replace("@import url('');",""),unsafe_allow_html=True)

def panel_title(title,caption=None):
    st.markdown("### "+title)
    if caption:st.caption(caption)
def page_title(title,description):
    st.title(title)
    st.caption(description)
def chart(fig,height=330,legend_bottom=False):
    legend=dict(orientation="h",x=0,y=-.18,yanchor="top",font=dict(size=10)) if legend_bottom else dict(orientation="h",x=0,y=1.10,yanchor="bottom",font=dict(size=11))
    fig.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(t=30 if not legend_bottom else 12,l=12,r=12,b=92 if legend_bottom else 18),
                      height=height,font=dict(color="#C6D6E5",size=12),legend=legend)
    fig.update_xaxes(gridcolor="#25384A");fig.update_yaxes(gridcolor="#25384A")
    st.plotly_chart(fig,width="stretch",config={"displaylogo":False})
def tx_df(records):
    return pd.DataFrame([{"ID":r["transaction"]["transaction_id"],"Sender":r["transaction"]["sender"],
                          "Recipient":r["transaction"]["recipient"],"Amount":r["transaction"]["amount"],
                          "Type":r["transaction"]["type"],"Hour":r["transaction"]["time"],
                          "Risk":r["risk_score"],"Band":r["risk_band"],"Alert":r["flagged"],
                          "Scenario":r.get("scenario","manual")} for r in records])
def render_table(records,height=350):
    if not records:st.info("No transactions match these filters.");return
    st.dataframe(tx_df(records),width="stretch",hide_index=True,height=height,column_config={
        "Risk":st.column_config.ProgressColumn("Risk / 100",min_value=0,max_value=100,format="%.1f"),
        "Amount":st.column_config.NumberColumn("Amount",format="%.2f"),
        "Hour":st.column_config.NumberColumn("Hour",format="%.2f")})
def safe_csv(frame):
    # Spreadsheet engines may execute formulas stored in text cells.
    clean=frame.copy()
    def protect(v):return "'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v
    for col in clean.select_dtypes(include=["object","string"]).columns:clean[col]=clean[col].map(protect)
    return clean.to_csv(index=False)

def percent(v):return "—" if v is None else f"{v:.1%}"
def do(action):
    try:return action()
    except Exception as e:st.error(str(e));st.stop()
def load_records(**params):return do(lambda:get("/transactions",params=params))

with st.sidebar:
    st.markdown("## 🛡 FraudShield AI")
    st.caption("Detect the Invisible. Protect Every Transaction.")
    st.divider()
    page=st.radio("Workspace",["Overview","Live Transaction Monitor","Micro-Fraud Intelligence","Fraud Network Explorer","AI Investigation Centre","Model Performance Lab","Fraud Simulation Lab","Reports"],label_visibility="collapsed")
    st.divider()
    try:
        health=get("/health",timeout=5);info=get("/model-info",timeout=10)
    except Exception as e:
        st.error("Backend unavailable. Start with: python -m uvicorn backend.main:app --port 8000")
        st.caption(str(e));st.stop()
    st.markdown("🟢 **API connected**")
    st.caption("Model: "+info["selected_base"]+" + hybrid")
    st.caption(f"Review threshold: {info['hybrid_threshold']*100:.0f}/100")
    st.caption("Simulation only · No real banking data")
    if st.button("Refresh data",width="stretch"):st.rerun()
    st.link_button("API documentation",os.getenv("FRAUDSHIELD_PUBLIC_API_URL",API_BASE)+"/docs",width="stretch")

if page!="Fraud Simulation Lab":st.session_state["running"]=False

st.info("SIMULATED ENVIRONMENT  •  "+info["source"]+"  •  Alerts are investigation suggestions, not confirmed fraud.",icon="ℹ️")

if page=="Overview":
    a=do(lambda:get("/analytics"))
    page_title("Transaction overview","Monitor risk signals, transaction activity and investigation volume.")
    if a["total"]==0:
        st.info("Your monitoring workspace is empty. Load a simulated transaction stream to explore the system.")
        if st.button("Load sample simulation",type="primary"):
            with st.spinner("Scoring simulated transactions…"):do(lambda:post("/simulate/demo"))
            st.rerun()
    c=st.columns(4)
    c[0].metric("Transactions monitored",f"{a['total']:,}")
    c[1].metric("Investigation alerts",f"{a['flagged']:,}")
    c[2].metric("Flagged transaction value",f"{a['flagged_value']:,.0f}",help="Sum of flagged amounts, not estimated actual losses")
    c[3].metric("Simulated fraud recall",percent(a["simulation_recall"]),help="Among observed transactions with simulated fraud labels")
    left,right=st.columns([2,1])
    with left.container(border=True):
        panel_title("Transaction activity","Last 24 active simulation hours; idle intervals omitted.")
        timeline=pd.DataFrame(a["timeline"])
        if not timeline.empty:
            timeline=timeline.tail(24)
            hours=timeline.hour.astype(str)
            fig=go.Figure([go.Bar(x=hours,y=timeline.transactions-timeline.alerts,name="Not flagged",marker_color=TEAL),
                           go.Bar(x=hours,y=timeline.alerts,name="Alerts",marker_color=AMBER)])
            fig.update_layout(xaxis_title="Active simulation hour",yaxis_title="Count",barmode="stack")
            fig.update_xaxes(type="category",tickangle=-45);chart(fig)
        else:st.caption("Awaiting transactions.")
    with right.container(border=True):
        panel_title("Risk distribution","Hybrid risk bands")
        risk=a["risk_distribution"]
        if risk:
            fig=go.Figure(go.Pie(labels=[f"{k} ({v})" for k,v in risk.items()],values=list(risk.values()),hole=.68,marker_colors=[RISK[k] for k in risk],textinfo="none"))
            fig.update_layout(annotations=[dict(text=f"{a['total']}<br>total",x=.5,y=.5,showarrow=False,font_size=18)]);chart(fig,330,legend_bottom=True)
        else:st.caption("Awaiting transactions.")
    with st.container(border=True):
        panel_title("Recent investigation alerts")
        render_table(a["recent_alerts"],300)
    with st.container(border=True):
        panel_title("Distribution drift","Population Stability Index (PSI) against training reference; changes are not proof of model failure.")
        drift=a["drift"]
        if drift["features"]:st.dataframe(pd.DataFrame(drift["features"]),hide_index=True,width="stretch")
        else:st.caption("At least 50 monitored transactions are needed for this check.")
        st.caption(f"Simulated precision: {percent(a['simulation_precision'])} · Labels available for {a['known_labels']} transactions")
        perf=a.get("performance_shift",{})
        if "recent" in perf:
            st.markdown("**Simulated performance shift**")
            frame=pd.DataFrame([{"Window":key.title(),**perf[key]} for key in ("previous","recent")])
            st.dataframe(frame,hide_index=True,width="stretch")
            if perf["state"]=="review":st.warning("Review: simulated precision or recall has fallen in the latest window.")
            st.caption(perf["note"])

elif page=="Live Transaction Monitor":
    page_title("Live transaction monitor","Inspect recent transaction scores, apply filters and send a manual test.")
    f1,f2,f3=st.columns([2,1,1])
    search=f1.text_input("Search ID, sender or recipient")
    band=f2.selectbox("Risk band",["All","Low","Moderate","High","Critical"])
    flagged=f3.selectbox("Investigation alert",["All","Flagged","Not flagged"])
    params={"limit":1000,"search":search}
    if band!="All":params["band"]=band
    if flagged!="All":params["flagged"]=flagged=="Flagged"
    records=load_records(**params)
    cases={c["transaction_id"]:c["status"] for c in do(lambda:get("/cases"))}
    st.caption(f"{len(records):,} matching recent records (up to 1,000)")
    if records:
        table=tx_df(records);table["Investigation status"]=table.ID.map(cases).fillna("Not opened")
        st.dataframe(table,width="stretch",hide_index=True,height=480,column_config={"Risk":st.column_config.ProgressColumn("Risk",min_value=0,max_value=100,format="%.1f")})
        st.download_button("Export filtered CSV",safe_csv(table),"fraudshield_transactions.csv","text/csv")
    else:st.info("No matching transactions.")
    with st.expander("Score one manual transaction"):
        last=load_records(limit=1)
        now=float(last[0]["transaction"]["time"])+.1 if last else 0.0
        with st.form("manual"):
            id=st.text_input("Transaction ID",value=f"MANUAL-{len(records)+1}")
            a,b=st.columns(2);sender=a.text_input("Sender","AC-0001");recipient=b.text_input("Recipient","MER-008")
            a,b,c=st.columns(3);amount=a.number_input("Amount",min_value=.01,value=49.0);bal=b.number_input("Pre-transaction balance",min_value=0.0,value=2000.0);t=c.number_input("Time (hours)",min_value=0.0,value=now)
            typ=st.selectbox("Type",["PAYMENT","TRANSFER","CASH_OUT","CASH_IN","DEBIT"])
            if st.form_submit_button("Score transaction",type="primary"):
                result=do(lambda:post("/predict",json={"transaction_id":id,"sender":sender,"recipient":recipient,"amount":amount,"old_balance":bal,"time":t,"type":typ}))
                st.success(f"Scored: {result['risk_score']:.1f}/100 · {result['risk_band']} · Alert: {result['flagged']}")
                st.rerun()

elif page=="Micro-Fraud Intelligence":
    page_title("Micro-fraud intelligence","Identify small-value payment clusters and behavioral context; recurring payments can be legitimate.")
    records=load_records(limit=1000)
    small_limit=info["cost_assumptions"]["small_amount"]
    small=[r for r in records if r["transaction"]["amount"]<=small_limit]
    signals=[r for r in small if r["signals"]["micro"]>=.35]
    cols=st.columns(3);cols[0].metric(f"Transactions ≤ {small_limit:g}",len(small));cols[1].metric("Elevated micro indicators",len(signals));cols[2].metric("Elevated micro value",f"{sum(r['transaction']['amount'] for r in signals):,.2f}")
    if not small:st.info("Run the repeated small transfers and recurring subscriptions simulations to compare patterns.")
    else:
        rows=pd.DataFrame([dict(sender=r["transaction"]["sender"],recipient=r["transaction"]["recipient"],amount=r["transaction"]["amount"],hour=r["transaction"]["time"],micro=r["signals"]["micro"],prior_small=r["feature_values"]["small_count_6h"],risk=r["risk_score"],scenario=r["scenario"]) for r in small])
        a,b=st.columns([1.3,1])
        with a.container(border=True):
            panel_title("Small-payment frequency","Current payment plus count of prior small transactions in six hours")
            fig=px.scatter(rows,x="hour",y="prior_small",color="micro",size="amount",hover_data=["sender","recipient","scenario"],color_continuous_scale=["#23415B",TEAL,AMBER,RED],labels={"prior_small":"Prior small payments (6h)","hour":"Simulation hour","micro":"Micro indicator"});chart(fig)
        with b.container(border=True):
            panel_title("Repeated recipients","Recent small-value totals by recipient")
            totals=rows.groupby("recipient").amount.sum().nlargest(10).sort_values()
            chart(go.Figure(go.Bar(x=totals.values,y=totals.index,orientation="h",marker_color=TEAL)))
        with st.container(border=True):
            panel_title("Account–recipient clusters","Clusters in last 1,000 transactions irrespective of label; review before deciding.")
            clusters=rows.groupby(["sender","recipient"]).agg(payments=("amount","size"),cumulative_amount=("amount","sum"),max_micro=("micro","max"),mean_risk=("risk","mean")).reset_index()
            st.dataframe(clusters.sort_values(["max_micro","payments"],ascending=False),hide_index=True,width="stretch")
        with st.container(border=True):
            panel_title("Elevated micro-fraud signals")
            render_table(signals)
elif page=="Fraud Network Explorer":
    page_title("Fraud network explorer","Explore relationships between accounts, shared recipients and short cycles.")
    network=do(lambda:get("/network"));nodes=network["nodes"];edges=network["edges"]
    cols=st.columns(3);cols[0].metric("Accounts",len(nodes));cols[1].metric("Relationships",len(edges));cols[2].metric("Shared-recipient hubs",len(network["hubs"]))
    if not nodes:st.info("Simulate a coordinated-recipient scenario to populate the graph.")
    else:
        pos={n["id"]:(n["x"],n["y"]) for n in nodes};xx=[];yy=[];mid_x=[];mid_y=[];labels=[]
        for e in edges:
            x1,y1=pos[e["source"]];x2,y2=pos[e["target"]];xx.extend([x1,x2,None]);yy.extend([y1,y2,None])
            mid_x.append((x1+x2)/2);mid_y.append((y1+y2)/2);labels.append(f"{e['source']} → {e['target']}<br>Count {e['count']} · Amount {e['amount']:.2f}")
        with st.container(border=True):
            panel_title("Account relationships",network["scope"])
            fig=go.Figure([
                go.Scatter(x=xx,y=yy,mode="lines",line=dict(width=1,color="#35516B"),hoverinfo="skip",showlegend=False),
                go.Scatter(x=mid_x,y=mid_y,mode="markers",marker=dict(size=6,color="#607F99",opacity=.35),text=labels,hoverinfo="text",showlegend=False),
                go.Scatter(x=[n["x"] for n in nodes],y=[n["y"] for n in nodes],mode="markers",marker=dict(size=[min(25,8+n["activity"]) for n in nodes],color=[n["risk"] for n in nodes],colorscale=[[0,TEAL],[.5,AMBER],[1,RED]],cmin=0,cmax=100,showscale=True,colorbar=dict(title="Risk"),line=dict(width=.5,color="#B5CFD8")),text=[f"{n['id']}<br>Incoming: {n['incoming']}<br>Outgoing: {n['outgoing']}<br>Max risk: {n['risk']:.1f}" for n in nodes],hoverinfo="text",showlegend=False)])
            fig.update_xaxes(visible=False);fig.update_yaxes(visible=False);chart(fig,520)
        a,b=st.columns(2)
        with a.container(border=True):
            panel_title("Shared recipient hubs");st.dataframe(pd.DataFrame(network["hubs"]),hide_index=True,width="stretch")
            panel_title("Short directed cycles");st.write(network["cycles"] or "No short cycles detected.")
        with b.container(border=True):
            panel_title("Connected account groups")
            st.dataframe(pd.DataFrame([{"Accounts":", ".join(c["accounts"]),"Max risk":c["max_risk"]} for c in network["clusters"][:20]]),hide_index=True,width="stretch")
        account=st.selectbox("Account details",[n["id"] for n in sorted(nodes,key=lambda n:-n["risk"])])
        a=do(lambda:get("/accounts/"+account+"/risk"))
        st.write(f"Outgoing: {a['outgoing']} · Incoming: {a['incoming']} · Max observed risk: {a['max_risk']:.1f}/100")
        render_table(a["records"])
elif page=="AI Investigation Centre":
    page_title("AI investigation centre","Review a transaction, understand the model and document a simulated analyst decision.")
    records=load_records(limit=1000)
    if not records:st.info("No transactions available.")
    else:
        records=sorted(records,key=lambda r:(r["flagged"],r["risk_score"]),reverse=True)
        lookup={r["transaction"]["transaction_id"]:r for r in records}
        id=st.selectbox("Select transaction",list(lookup),format_func=lambda k:f"{k}  ·  {lookup[k]['transaction']['sender']} → {lookup[k]['transaction']['recipient']}  ·  Risk {lookup[k]['risk_score']:.1f}")
        r=lookup[id];t=r["transaction"];cases=do(lambda:get("/cases"));case=next((c for c in cases if c["transaction_id"]==id),None)
        cols=st.columns(4);cols[0].metric("Hybrid risk",f"{r['risk_score']:.1f}/100");cols[1].metric("Risk band",r["risk_band"]);cols[2].metric("Base probability",f"{r['model_probability']:.1%}");cols[3].metric("Review alert","YES" if r["flagged"] else "NO")
        a,b=st.columns([1,1])
        with a.container(border=True):
            panel_title("Transaction details")
            st.table(pd.DataFrame({"Field":["Sender","Recipient","Type","Amount","Pre-transaction balance","Simulation hour"],"Value":[t["sender"],t["recipient"],t["type"],f"{t['amount']:,.2f}",f"{t['old_balance']:,.2f}",f"{t['time']:.2f}"]}))
            panel_title("Heuristic interpretation")
            for s in r["rule_explanations"]:st.write("• "+s)
            st.caption(r["recommendation"])
        with b.container(border=True):
            panel_title("Hybrid score signals","Normalized signal levels, not additive risk points.")
            sig=pd.DataFrame({"Signal":[k.replace("_"," ").title() for k in r["signals"]],"Value":list(r["signals"].values())}).sort_values("Value")
            chart(px.bar(sig,x="Value",y="Signal",orientation="h",range_x=[0,1],color_discrete_sequence=[TEAL]),290)
            st.caption("Learned logistic coefficients yield signed contributions to hybrid log-odds.")
            st.dataframe(pd.DataFrame({"Signal":list(r["hybrid_logit_contributions"]),"Log-odds contribution":list(r["hybrid_logit_contributions"].values())}),hide_index=True,width="stretch")
        with st.container(border=True):
            panel_title("Explainable AI · SHAP","Explains the calibrated transaction-only model, not the full hybrid score.")
            if st.button("Calculate SHAP explanation",key="shap-"+id):
                with st.spinner("Computing model-agnostic SHAP…"):
                    st.session_state["shap_"+id]=do(lambda:get("/transactions/"+id+"/explain",timeout=120))
            explanation=st.session_state.get("shap_"+id)
            if explanation:
                frame=pd.DataFrame(explanation["features"]).sort_values("shap")
                fig=go.Figure(go.Bar(x=frame.shap,y=frame.feature,orientation="h",marker_color=[RED if v>0 else TEAL for v in frame.shap]))
                chart(fig,340);st.caption(f"Baseline probability: {explanation['baseline_probability']:.2%}. {explanation['method']}")
        with st.container(border=True):
            panel_title("Causal account profile","Features available strictly before the transaction timestamp; no later activity.")
            st.dataframe(pd.DataFrame({"Feature":list(r["feature_values"]),"Value":list(r["feature_values"].values())}),hide_index=True,width="stretch",height=250)
            panel_title("Related alerts · pattern memory","Current records may include later transactions; this view does not affect the stored score.")
            related=do(lambda:get("/patterns",params={"search":t["recipient"]}));render_table([rec for rec in related if rec["transaction"]["transaction_id"]!=id],230)
        with st.container(border=True):
            panel_title("Analyst case")
            if not case:
                if st.button("Open investigation",type="primary"):do(lambda:post("/cases",json={"transaction_id":id}));st.rerun()
            else:
                with st.form("case-"+id):
                    opts=["pending","reviewed","dismissed","confirmed"]
                    status=st.selectbox("Status (simulation)",opts,index=opts.index(case["status"]))
                    notes=st.text_area("Analyst notes",case["notes"],max_chars=2000)
                    if st.form_submit_button("Save analyst feedback",type="primary"):
                        do(lambda:patch("/cases/"+str(case["id"]),json={"status":status,"notes":notes}));st.success("Saved.");st.rerun()
                st.caption("Feedback is stored for future controlled evaluation. It does not automatically retrain the model.")
elif page=="Model Performance Lab":
    page_title("Model performance lab","Held-out chronological test metrics; tuning decisions were made on earlier data.")
    modeldict=info["models"];ablation=info["ablation"]; hybrid=ablation["Full hybrid"]
    cols=st.columns(4);cols[0].metric("Hybrid PR-AUC (AP)",f"{hybrid['pr_auc']:.3f}");cols[1].metric("Recall",percent(hybrid["recall"]));cols[2].metric("Precision",percent(hybrid["precision"]));cols[3].metric("Test prevalence",percent(info["test_prevalence"]))
    metric_names={"pr_auc":"Average precision (PR-AUC/AP)","recall":"Recall","precision":"Precision","f1":"F1 score","roc_auc":"ROC-AUC","cost":"Estimated test cost","false_positive_rate":"False-positive rate","false_negative_rate":"False-negative rate","single_inference_ms":"Single-row inference (ms)"}
    metric=st.selectbox("Compare models by",list(metric_names),format_func=lambda k:metric_names[k])
    a,b=st.columns(2)
    with a.container(border=True):
        panel_title("Benchmark comparison","All supervised models use transaction-only inputs; Isolation Forest reports an anomaly percentile.")
        bar=pd.DataFrame([{"Model":k,"Value":v[metric]} for k,v in modeldict.items()]).dropna().sort_values("Value")
        chart(px.bar(bar,y="Model",x="Value",orientation="h",color_discrete_sequence=[TEAL],labels={"Value":metric_names[metric]}),390)
    with b.container(border=True):
        panel_title("Precision–recall curves","Test data; baseline equals fraud prevalence")
        fig=go.Figure()
        curve_models={**modeldict,"Full hybrid":hybrid}
        selected_curves=st.multiselect("Curves to display",list(curve_models),default=[info["selected_base"],"Random Forest","LightGBM","Full hybrid"] if info["selected_base"] not in ("Random Forest","LightGBM") else [info["selected_base"],"Logistic Regression","Full hybrid"])
        for i,k in enumerate(selected_curves):
            v=curve_models[k];arr=np.array(v["pr_curve"]);fig.add_trace(go.Scatter(x=arr[:,0],y=arr[:,1],mode="lines",name=k,line=dict(width=3 if k=="Full hybrid" else 1.7)))
        fig.add_hline(y=info["test_prevalence"],line_dash="dot",line_color=MUTED);fig.update_layout(xaxis_title="Recall",yaxis_title="Precision");chart(fig,320,legend_bottom=True)
    a,b=st.columns(2)
    with a.container(border=True):
        panel_title("Confusion matrix")
        chosen=st.selectbox("Model",list(modeldict)+["Full hybrid"],index=len(modeldict))
        result=hybrid if chosen=="Full hybrid" else modeldict[chosen]
        m=np.array(result["confusion_matrix"])
        fig=go.Figure(go.Heatmap(z=m,x=["Predicted legitimate","Predicted alert"],y=["Actual legitimate","Actual fraud"],colorscale=["#162940","#1F887E",TEAL],text=m,texttemplate="%{text}",showscale=False));fig.update_yaxes(autorange="reversed");chart(fig,270)
        st.caption(f"False-positive rate: {result['false_positive_rate']:.2%} · False-negative rate: {result['false_negative_rate']:.2%}")
    with b.container(border=True):
        panel_title("Ablation study","Same chronological test partition; compare incremental modules.")
        frame=pd.DataFrame([{"Variant":k,"PR-AUC":v["pr_auc"],"F1":v["f1"]} for k,v in ablation.items()])
        chart(px.bar(frame,y="Variant",x=["PR-AUC","F1"],orientation="h",barmode="group",color_discrete_sequence=[TEAL,BLUE]),270)
    with st.container(border=True):
        panel_title("Cost-sensitive threshold sandbox","Explore the earlier threshold-tuning split. This does not modify the deployed model or retune against test data.")
        c,d,e=st.columns(3)
        cost=c.number_input("Investigation cost / alert",min_value=0.0,value=float(info["cost_assumptions"]["investigation_cost"]))
        loss=d.slider("Missed fraud amount loss fraction",0.0,1.0,float(info["cost_assumptions"]["missed_fraction"]),.05)
        threshold=e.slider("Review threshold",0.0,1.0,float(info["hybrid_threshold"]),.01)
        curve=pd.DataFrame(info["threshold_curve_tuning"])
        curve["Estimated cost"]=curve.alerts*cost+curve.missed_amount*loss
        ix=(curve.threshold-threshold).abs().idxmin();current=curve.loc[ix];best=curve.loc[curve["Estimated cost"].idxmin()]
        cols=st.columns(3);cols[0].metric("Estimated tuning cost",f"{current['Estimated cost']:,.0f}");cols[1].metric("Tuning recall",percent(current.recall));cols[2].metric("Lowest-cost threshold",f"{best.threshold:.0%}")
        fig=px.line(curve,x="threshold",y="Estimated cost",color_discrete_sequence=[TEAL]);fig.add_vline(x=threshold,line_color=AMBER,line_dash="dash");chart(fig,280)
    with st.container(border=True):
        panel_title("Model-native feature importance")
        imp=info.get("base_feature_importance")
        if imp:
            st.caption(imp["method"]);df=pd.DataFrame({"Feature":list(imp["features"]),"Importance":list(imp["features"].values())}).sort_values("Importance")
            chart(px.bar(df,y="Feature",x="Importance",orientation="h",color_discrete_sequence=[TEAL]),290)
        panel_title("Scenario failure analysis","False alarms and missed fraud are visible, not hidden.")
        frame=pd.DataFrame(info["scenario_results"]).T.reset_index().rename(columns={"index":"Scenario"})
        st.dataframe(frame,width="stretch",hide_index=True)
        panel_title("Full numerical results")
        st.dataframe(pd.DataFrame([{ "Model":k,**{m:v[m] for m in ("pr_auc","roc_auc","precision","recall","f1","cost","single_inference_ms")}} for k,v in modeldict.items()]),hide_index=True,width="stretch")

elif page=="Fraud Simulation Lab":
    page_title("Fraud simulation lab","Generate individual transactions or streams; labels are simulated, not real legal conclusions.")
    st.session_state.setdefault("running",False);st.session_state.setdefault("tick",0)
    a,b,c=st.columns([2,1,1])
    scenario=a.selectbox("Scenario",list(SCENARIOS),format_func=lambda k:SCENARIOS[k])
    count=b.number_input("Transactions per batch",min_value=1,max_value=100,value=12,step=1)
    interval=c.selectbox("Batch interval (seconds)",[2,5,10,20],index=1)
    def simulate():
        st.session_state.tick+=1
        return do(lambda:post("/simulate",json={"scenario":scenario,"count":int(count),"seed":42+st.session_state.tick}))
    a,b,c,d=st.columns(4)
    if a.button("Run one batch",type="primary",width="stretch"):simulate()
    if b.button("Start stream",disabled=st.session_state.running,width="stretch"):st.session_state.running=True;st.rerun()
    if c.button("Pause stream",disabled=not st.session_state.running,width="stretch"):st.session_state.running=False;st.rerun()
    if d.button("Load mixed demo",width="stretch"):
        with st.spinner("Loading scenarios…"):do(lambda:post("/simulate/demo"))
    st.caption("The stream appends a new scenario batch while this lab stays open. Pause before leaving the page.")
    @st.fragment(run_every=f"{interval}s" if st.session_state.running else None)
    def live():
        if st.session_state.running:simulate()
        a=do(lambda:get("/analytics"));cols=st.columns(3);cols[0].metric("Total scored",a["total"]);cols[1].metric("Alerts",a["flagged"]);cols[2].metric("Simulated recall",percent(a["simulation_recall"]))
        render_table(load_records(limit=30),390)
    live()
    with st.expander("Reset local simulation history"):
        confirm=st.checkbox("Delete all local simulated transactions and analyst cases")
        if st.button("Reset simulation",disabled=not confirm):
            st.session_state.running=False;do(lambda:post("/simulate/reset"));st.rerun()

elif page=="Reports":
    page_title("Investigation reports","Download analysis of simulated transactions and analyst feedback.")
    records=load_records(limit=1000)
    cases=do(lambda:get("/cases"))
    if not records:st.info("No records to export yet.")
    else:
        a,b=st.columns(2)
        a.download_button("Download transaction CSV",safe_csv(tx_df(records)),"fraudshield_transactions.csv","text/csv",width="stretch")
        b.download_button("Download cases CSV",safe_csv(pd.DataFrame(cases,columns=["id","transaction_id","status","notes","created","updated"])),"fraudshield_cases.csv","text/csv",width="stretch")
        st.caption("Transaction CSV includes up to 1,000 most recent monitored records.")
        lookup={r["transaction"]["transaction_id"]:r for r in sorted(records,key=lambda r:-r["risk_score"])}
        id=st.selectbox("Generate investigation PDF",list(lookup),format_func=lambda k:f"{k} · {lookup[k]['risk_band']} · {lookup[k]['risk_score']:.1f}/100")
        if st.button("Prepare PDF report",type="primary"):
            with st.spinner("Building investigation report with SHAP…"):st.session_state["pdf_"+id]=do(lambda:get("/reports/"+id+".pdf",raw=True,timeout=120))
        if "pdf_"+id in st.session_state:
            st.download_button("Download investigation PDF",st.session_state["pdf_"+id],f"investigation-{id}.pdf","application/pdf")
        panel_title("Analyst case register")
        st.dataframe(pd.DataFrame(cases),hide_index=True,width="stretch")
        panel_title("Search flagged pattern memory")
        search=st.text_input("Search transaction, account or recipient")
        render_table(do(lambda:get("/patterns",params={"search":search})))
