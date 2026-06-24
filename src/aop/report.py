"""AOP reporting layer - one result object, three renderers (terminal/html/json)."""
import datetime
from .adapters import OTelGenAIAdapter, CortexAdapter, WebhookAdapter

DIM_LABEL = {
    "delegation": "Delegation appropriateness", "span": "Span of control",
    "intervention": "Intervention quality", "escalation": "Escalation",
    "accountability": "Accountability trail", "trust": "Trust calibration (master)",
}


def build_result(assessor, pairs):
    total = len(pairs)
    no_review = sum(1 for _a, d, _s in pairs if d and d.type == "NO_REVIEW")
    hc = [(a, d) for a, d, _s in pairs if a.risk >= 2]
    hc_unsup = sum(1 for a, d in hc if d and d.type == "NO_REVIEW")
    owners = []
    for oid, st, overall, weakest, wval, trust in assessor.leaderboard():
        owners.append({"owner": oid, "overall": overall, "trust": trust, "weakest": weakest,
                       "weakest_label": DIM_LABEL.get(weakest, weakest),
                       "weakest_value": wval, "agents": st.agents})
    findings = []
    for o in owners:
        if o["overall"] < 50:
            findings.append("At-risk oversight: " + str(o["owner"]) + " scores " + str(o["overall"]) +
                            "/100 (weakest: " + o["weakest_label"] + ").")
        elif o["trust"] < 50:
            findings.append("Trust-calibration concern: " + str(o["owner"]) +
                            " may be rubber-stamping (trust " + str(o["trust"]) + ").")
    return {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "sources": sorted({s for _a, _d, s in pairs}),
        "summary": {
            "agent_actions": total, "people_supervising": len(owners),
            "no_review_pct": round(100 * no_review / max(1, total)),
            "high_risk_unsupervised_pct": round(100 * hc_unsup / max(1, len(hc))) if hc else 0,
            "mean_oversight": round(sum(o["overall"] for o in owners) / max(1, len(owners))),
        },
        "owners": owners,
        "findings": findings or ["No critical oversight gaps in this window."],
    }


def render_terminal(r):
    s, out = r["summary"], []
    out.append("AOP OVERSIGHT REPORT  (" + r["generated_at"] + ")")
    out.append("sources: " + ", ".join(r["sources"]))
    out.append("-" * 64)
    out.append("  agent actions {:>5}    people {:>3}    mean oversight {:>3}/100".format(
        s["agent_actions"], s["people_supervising"], s["mean_oversight"]))
    out.append("  no human review {:>3}%    high-risk unsupervised {:>3}%".format(
        s["no_review_pct"], s["high_risk_unsupervised_pct"]))
    out.append("-" * 64)
    out.append("  {:<16}{:>8}{:>7}   weakest signal".format("owner", "overall", "trust"))
    for o in r["owners"]:
        out.append("  {:<16}{:>5}/100{:>7}   {} ({})".format(
            o["owner"], o["overall"], o["trust"], o["weakest_label"], o["weakest_value"]))
    out.append("-" * 64)
    out.append("  FINDINGS")
    for f in r["findings"]:
        out.append("   - " + f)
    return "\n".join(out)


def _col(v):
    return "#10805D" if v >= 75 else ("#B5670A" if v >= 50 else "#9C2D0E")


def render_html(r):
    s = r["summary"]
    rows = ""
    for o in r["owners"]:
        rows += ("<tr><td class='who'>" + str(o["owner"]) + "</td>"
                 "<td style='color:" + _col(o["overall"]) + ";font-weight:800'>" + str(o["overall"]) + "</td>"
                 "<td style='color:" + _col(o["trust"]) + "'>" + str(o["trust"]) + "</td>"
                 "<td>" + o["weakest_label"] + " (" + str(o["weakest_value"]) + ")</td></tr>")
    finds = "".join("<li>" + f + "</li>" for f in r["findings"])
    m = lambda lbl, val: "<div class='m'><div class='ml'>" + lbl + "</div><div class='mv'>" + str(val) + "</div></div>"
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
            "body{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#23272F;background:#ECEAE3;margin:0;padding:22px}"
            ".card{max-width:840px;margin:0 auto;background:#fff;border-radius:12px;padding:26px 30px;box-shadow:0 4px 20px rgba(44,53,69,.12)}"
            "h1{font-size:21px;color:#2C3545;margin:0 0 2px}.sub{color:#8a8576;font-size:12px;margin:0 0 16px}"
            ".ms{display:flex;gap:10px;margin:0 0 18px;flex-wrap:wrap}.m{flex:1;min-width:130px;background:#F5F2EB;border-left:4px solid #E30B7F;border-radius:8px;padding:10px 12px}"
            ".ml{font-size:11px;color:#4A5568}.mv{font-size:22px;font-weight:800;color:#2C3545}"
            "table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:8px;border-bottom:1px solid #EEE}"
            "th{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#8B7FA3}.who{font-weight:700;color:#2C3545}"
            "h2{font-size:12px;text-transform:uppercase;letter-spacing:.1em;color:#B0075F;border-bottom:2px solid #E30B7F;padding-bottom:5px;margin:20px 0 8px}"
            "li{font-size:12.5px;margin:3px 0}</style></head><body><div class='card'>"
            "<h1>Agent Oversight Report</h1><p class='sub'>" + r["generated_at"] +
            " &nbsp;|&nbsp; sources: " + ", ".join(r["sources"]) + "</p>"
            "<div class='ms'>" + m("Agent actions", s["agent_actions"]) + m("People supervising", s["people_supervising"]) +
            m("No human review", str(s["no_review_pct"]) + "%") + m("High-risk unsupervised", str(s["high_risk_unsupervised_pct"]) + "%") +
            m("Mean oversight", str(s["mean_oversight"]) + "/100") + "</div>"
            "<h2>Oversight by accountable owner</h2><table><tr><th>Owner</th><th>Overall</th><th>Trust</th><th>Weakest signal</th></tr>" + rows + "</table>"
            "<h2>Findings</h2><ul>" + finds + "</ul>"
            "<p class='sub' style='margin-top:18px'>Agent Oversight Protocol &middot; platform-agnostic &middot; one rubric across every connected source.</p>"
            "</div></body></html>")


def demo_batches():
    reg = {"refund_agent": {"risk": "critical", "autonomy": "act_with_approval"},
           "CodingAgentRun": {"risk": "high", "autonomy": "fully_autonomous"},
           "writeback_flow": {"risk": "critical", "autonomy": "fully_autonomous"},
           "kpi_bot": {"risk": "low", "autonomy": "fully_autonomous"}}
    otel = [{"span_id": "o1", "attributes": {"gen_ai.agent.name": "refund_agent", "enduser.id": "alice"},
             "events": [{"name": "gen_ai.human.approval", "attributes": {"decision": "EDIT", "latency_ms": 60000, "edited": True}}]},
            {"span_id": "o2", "attributes": {"gen_ai.agent.name": "refund_agent", "enduser.id": "alice", "error.type": "ToolError"}}]
    cortex = [{"span_id": "c1", "name": "CodingAgentRun", "resource": {"snow.user.name": "JMARCH"},
               "attributes": {"snow.ai.observability.agent.status": "SUCCESS"}},
              {"span_id": "c2", "name": "CodingAgentRun", "resource": {"snow.user.name": "JMARCH"},
               "attributes": {"snow.ai.observability.agent.status": "ERROR"}}]
    hook = [{"action_id": "w1", "agent": "writeback_flow", "owner": "n8n.svc", "outcome": "ok"},
            {"action_id": "w2", "agent": "kpi_bot", "owner": "dana", "outcome": "ok",
             "oversight": {"type": "APPROVE", "latency_ms": 30000}}]
    return [(OTelGenAIAdapter(reg), otel), (CortexAdapter(reg), cortex), (WebhookAdapter(reg), hook)]
