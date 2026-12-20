from io import BytesIO
from html import escape
from reportlab.lib.colors import HexColor
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4

def case_pdf(record,case=None,shap=None):
    output=BytesIO();styles=getSampleStyleSheet();doc=SimpleDocTemplate(output,pagesize=A4,title="FraudShield AI investigation")
    t=record["transaction"]
    body=[Paragraph("FraudShield AI | Investigation report",styles["Title"]),
          Paragraph("SIMULATION ONLY - NOT A BANKING DECISION",styles["Heading2"]),
          Paragraph(escape(record["model_source"]),styles["Normal"]),Spacer(1,12)]
    rows=[["Transaction ID",t["transaction_id"]],["Sender",t["sender"]],["Recipient",t["recipient"]],["Amount (demo units)",f"{t['amount']:,.2f}"],["Type",t["type"]],
          ["Time (hours)",f"{t['time']:.2f}"],["Hybrid risk",f"{record['risk_score']:.2f}/100 ({record['risk_band']})"],
          ["Alert",str(record["flagged"])],["Base probability",f"{record['model_probability']:.2%}"]]
    table=Table([[Paragraph(escape(str(v)),styles["BodyText"]) for v in row] for row in rows],colWidths=[150,300])
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(0,-1),HexColor("#DCEBEA")),("GRID",(0,0),(-1,-1),.4,HexColor("#A3B7B7")),("VALIGN",(0,0),(-1,-1),"TOP")]))
    body.extend([table,Spacer(1,12),Paragraph("Investigation signals (not proof)",styles["Heading2"])])
    for s,v in record["signals"].items():body.append(Paragraph(escape(s.replace("_"," ").title())+f": {v:.3f}",styles["Normal"]))
    for text in record["rule_explanations"]:body.append(Paragraph(escape(text),styles["BodyText"]))
    if shap:
        body.append(Paragraph("SHAP | calibrated base probability",styles["Heading2"]))
        for item in shap["features"][:6]:body.append(Paragraph(escape(item["feature"])+f": {item['shap']:+.4f}",styles["BodyText"]))
    body.append(Paragraph("Analyst review",styles["Heading2"]))
    body.append(Paragraph(escape(record["recommendation"]),styles["BodyText"]))
    body.append(Paragraph("Status: "+escape(case["status"] if case else "Not opened"),styles["Normal"]))
    body.append(Paragraph(escape(case["notes"] if case else "No notes"),styles["BodyText"]))
    doc.build(body);return output.getvalue()
