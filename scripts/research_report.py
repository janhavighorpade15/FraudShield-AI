"""Render editable numeric report (Markdown + JSON) and actual evaluation charts."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
def main():
    r=json.loads(Path("reports/demo_evaluation.json").read_text())
    stress=json.loads(Path("reports/stress_test.json").read_text())["scenarios"] if Path("reports/stress_test.json").exists() else {}
    def fmt(k,v):
        return f"| {k} | {v['pr_auc']:.3f} | {v['roc_auc']:.3f} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1']:.3f} | {v['cost']:,.2f} | {v['threshold']:.2f} |"
    lines=["# FraudShield AI — Synthetic research evaluation","",f"**Source:** {r['source']}. Results describe only a synthetic dataset; not real-world banking evidence.","",
           f"Rows: {r['eda']['valid_rows']:,}; positive labels: {r['eda']['fraud_count']:,}; prevalence: {r['eda']['fraud_prevalence']:.2%}. Chronological splits: {r['splits']}.",
           "",f"Selected supervised model: **{r['selected_base']}**, based on validation average precision. The alert threshold for each model minimized estimated cost on a later tuning partition, not test. The hybrid score remains the investigation prototype; this is not a claim that it is best on every metric.",
           "",f"Assumed cost: {r['cost_assumptions']['investigation_cost']} currency units per alert, plus {r['cost_assumptions']['missed_fraction']:.0%} of each missed fraud amount. These are illustrative assumptions; not financial forecasts.","",
           "## Held-out chronological test","",
           "| Model | PR-AUC (AP) | ROC-AUC | Precision | Recall | F1 | Est. cost | Threshold |",
           "|---|---:|---:|---:|---:|---:|---:|---:|",*[fmt(k,v) for k,v in r["models"].items()],"",
           "## Ablation","",
           "| Variant | PR-AUC (AP) | ROC-AUC | Precision | Recall | F1 | Est. cost | Threshold |","|---|---:|---:|---:|---:|---:|---:|---:|",*[fmt(k,v) for k,v in r["ablation"].items()],"",
           "The micro/velocity variant achieved a higher AP and lower estimated test cost than the full hybrid in this experiment. The full hybrid recovered more positives at its separately tuned threshold; its AP is lower than transaction-only. The result is mixed and supports further research, not a claim of universal improvement. The test is reserved for reporting, not retroactively choosing a deployment.",
           "","## Scenario-specific failures","", "| Scenario | Count | Positives | Alerts | FP | FN |","|---|---:|---:|---:|---:|---:|",*[f"| {k} | {v['n']} | {v['positives']} | {v['flagged']} | {v['fp']} | {v['fn']} |" for k,v in r["scenario_results"].items()],"",
           "## Independent stress suite","", "18 cold-start transactions per simulated scenario; small, intentionally artificial samples. Novel unknown scenario was excluded from demo training. A scored alert is not proof of fraud.","",
           "| Scenario | Count | Positives | Alerts | FP | FN | Max micro indicator | Mean anomaly percentile |","|---|---:|---:|---:|---:|---:|---:|---:|",*[f"| {k} | {v['n']} | {v['positives']} | {v['alerts']} | {v['fp']} | {v['fn']} | {v['max_micro']:.3f} | {v['mean_anomaly']:.3f} |" for k,v in stress.items()],"",
           "See demo_evaluation.json for complete confusion matrices, precision–recall and ROC curves, false-positive/negative rates, latency measurements, learned hybrid coefficients, calibration and tuning cost curves. Single-row inference latency is measured on the current CPU, excluding API, feature history and SHAP.",
           "","## Limitations","- PaySim was not available in this environment, so no PaySim metrics are reported. Its reproducible acquisition and training flow is provided.","- Demo distribution and labels are constructed; synthetic scenarios intentionally overlap, but real fraud is more complex.","- Low prevalence makes AP more informative than accuracy; results can fluctuate with other seeds or cost assumptions.","- No real payment integrations, no blocking, no authentication; do not use for banking decisions."]
    Path("reports/RESEARCH_RESULTS.md").write_text("\n".join(lines)+"\n")
    plt.style.use("dark_background")
    fig,axes=plt.subplots(1,2,figsize=(15,6),facecolor="#0b1423")
    for a in axes:a.set_facecolor("#132338");a.grid(alpha=.12)
    colors=["#36D7BF","#63A8FF","#EFB35F","#F46C7E"]
    names=list(r["ablation"]);values=[r["ablation"][k]["pr_auc"] for k in names]
    labels=["Transaction only","+ behavior","+ micro/velocity","Full hybrid"]
    axes[0].barh(labels,values,color=colors);axes[0].set_xlim(0,1);axes[0].set_title("Held-out average precision")
    for j,v in enumerate(values):axes[0].text(v+.015,j,f"{v:.3f}",va="center")
    for k,c in zip(names,colors):
        a=np.array(r["ablation"][k]["pr_curve"]);axes[1].plot(a[:,0],a[:,1],label=k,color=c,linewidth=2)
    axes[1].axhline(r["test_prevalence"],linestyle=":",color="#A2B4C9",label="Prevalence")
    axes[1].set(title="Precision–recall curves",xlabel="Recall",ylabel="Precision",xlim=(0,1),ylim=(0,1))
    axes[1].legend(fontsize=8,frameon=False)
    fig.suptitle("FraudShield AI | synthetic demo evaluation",fontsize=17,weight="bold");fig.tight_layout()
    fig.savefig("assets/evaluation.png",dpi=150,bbox_inches="tight");plt.close(fig)
if __name__=="__main__":main()
