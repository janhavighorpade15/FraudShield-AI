"""Local analytical summaries; descriptive signals are not proof of fraud."""
from collections import Counter,defaultdict
import numpy as np
import networkx as nx

def summarize(records):
    flagged=[r for r in records if r["flagged"]]
    known=[r for r in records if r.get("simulation_truth") is not None]
    positives=[r for r in known if r["simulation_truth"]==1]
    fp=sum(r["flagged"] and r["simulation_truth"]==0 for r in known)
    tp=sum(r["flagged"] for r in positives)
    ticks=defaultdict(lambda:{"transactions":0,"alerts":0,"value":0.0})
    for r in records:
        t=r["transaction"]; tick=ticks[int(t["time"])]
        tick["transactions"]+=1;tick["alerts"]+=int(r["flagged"]);tick["value"]+=t["amount"]
    return {"total":len(records),"flagged":len(flagged),"flagged_value":sum(r["transaction"]["amount"] for r in flagged),
            "risk_distribution":dict(Counter(r["risk_band"] for r in records)),"known_labels":len(known),"known_positives":len(positives),
            "simulation_recall":tp/len(positives) if positives else None,"simulation_precision":tp/(tp+fp) if tp+fp else None,
            "timeline":[dict(hour=k,**v) for k,v in sorted(ticks.items())],"recent_alerts":flagged[-10:][::-1]}
def performance_shift(records):
    known=[r for r in records if r.get("simulation_truth") is not None]
    def stats(group):
        positive=sum(r["simulation_truth"]==1 for r in group)
        flagged=sum(r["flagged"] for r in group)
        tp=sum(r["flagged"] and r["simulation_truth"]==1 for r in group)
        return {"n":len(group),"positives":positive,"recall":tp/positive if positive>=5 else None,"precision":tp/flagged if flagged>=5 else None}
    if len(known)<200:return {"state":"insufficient_data","n":len(known)}
    previous=stats(known[-200:-100]);recent=stats(known[-100:])
    drop=[previous[k]-recent[k] for k in ("precision","recall") if previous[k] is not None and recent[k] is not None]
    return {"state":"review" if any(v>=.15 for v in drop) else "monitoring", "previous":previous,"recent":recent,
            "note":"Two 100-label simulated windows; warning if precision or recall drops by 15 percentage points. Descriptive only."}

def drift_report(records,reference):
    recent=records[-250:]
    if len(recent)<50:return {"state":"insufficient_data","n":len(recent),"features":[]}
    results=[]
    for key,ref in reference.items():
        vals=[r["feature_values"][key] for r in recent]
        counts=np.histogram(vals,bins=[-np.inf,*ref["internal_edges"],np.inf])[0]
        p=np.maximum(np.array(ref["proportions"]),1e-5);q=np.maximum(counts/counts.sum(),1e-5)
        psi=float(((q-p)*np.log(q/p)).sum())
        results.append({"feature":key,"psi":psi,"state":"review" if psi>=.25 else "watch" if psi>=.10 else "stable"})
    return {"state":"review" if any(r["state"]=="review" for r in results) else "monitoring","n":len(recent),"features":results}
def graph_summary(records,max_edges=250):
    # Limit displayed history; use actual aggregated relationships, not fabricated nodes.
    records=records[-max_edges:]
    g=nx.DiGraph()
    for r in records:
        t=r["transaction"];a,b=t["sender"],t["recipient"]
        for node in (a,b):
            if node not in g:g.add_node(node,risk=0.0,activity=0)
            g.nodes[node]["risk"]=max(g.nodes[node]["risk"],r["risk_score"]);g.nodes[node]["activity"]+=1
        existing=g.get_edge_data(a,b,default={"count":0,"amount":0.0,"max_risk":0.0})
        g.add_edge(a,b,count=existing["count"]+1,amount=existing["amount"]+t["amount"],max_risk=max(existing["max_risk"],r["risk_score"]))
    pos=nx.spring_layout(g,seed=42,k=None,iterations=35) if g else {}
    hubs=[{"account":n,"distinct_senders":g.in_degree(n),"risk":g.nodes[n]["risk"]} for n in g if g.in_degree(n)>=3]
    components=[{"accounts":sorted(c),"max_risk":max(g.nodes[n]["risk"] for n in c)} for c in nx.weakly_connected_components(g) if len(c)>=3]
    from itertools import islice
    cycles=list(islice(nx.simple_cycles(g,length_bound=4),20))
    return {"nodes":[{"id":n,"x":float(pos[n][0]),"y":float(pos[n][1]),**g.nodes[n],"incoming":g.in_degree(n),"outgoing":g.out_degree(n)} for n in g],
            "edges":[{"source":a,"target":b,**v} for a,b,v in g.edges(data=True)],
            "hubs":sorted(hubs,key=lambda x:-x["distinct_senders"]),"clusters":sorted(components,key=lambda x:-x["max_risk"]),"cycles":cycles,
            "scope":f"Last {len(records)} monitored transactions (investigation view, not criminal evidence)"}
def account_summary(records,identifier):
    own=[r for r in records if r["transaction"]["sender"]==identifier]
    incoming=[r for r in records if r["transaction"]["recipient"]==identifier]
    both=own+incoming
    amounts=[r["transaction"]["amount"] for r in own]
    return {"account":identifier,"outgoing":len(own),"incoming":len(incoming),
            "total_outgoing":sum(amounts),"mean_amount":float(np.mean(amounts)) if amounts else 0,
            "std_amount":float(np.std(amounts)) if amounts else 0,
            "max_risk":max([r["risk_score"] for r in both],default=0),
            "usual_types":dict(Counter(r["transaction"]["type"] for r in own)),
            "recipients":dict(Counter(r["transaction"]["recipient"] for r in own).most_common(10)),
            "records":sorted(both,key=lambda r:r["transaction"]["time"],reverse=True)[:50]}
