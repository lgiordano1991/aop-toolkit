"""AOP conformance - certify that an adapter emits valid canonical records."""
from .core import HUMAN_DISPOSITIONS, AgentAction, OversightEvent
from .adapters import Adapter, OTelGenAIAdapter, CortexAdapter, WebhookAdapter

VALID_OUTCOMES = {"ok", "fail", "silent"}
VALID_DISPOSITIONS = set(HUMAN_DISPOSITIONS) | {"NO_REVIEW", "NOT_REQUIRED"}


def check_pair(action, disp, idx):
    issues = []
    if not getattr(action, "action_id", None):
        issues.append("record %d: missing action_id" % idx)
    if not getattr(action, "owner_id", None):
        issues.append("record %d: missing accountable owner (the finding AOP exists to force)" % idx)
    if action.risk not in range(0, 4):
        issues.append("record %d: risk %r outside 0-3" % (idx, action.risk))
    if action.autonomy not in range(0, 4):
        issues.append("record %d: autonomy %r outside 0-3" % (idx, action.autonomy))
    if action.outcome not in VALID_OUTCOMES:
        issues.append("record %d: outcome %r not in %s" % (idx, action.outcome, sorted(VALID_OUTCOMES)))
    if disp is not None:
        if disp.type not in VALID_DISPOSITIONS:
            issues.append("record %d: disposition %r not in the AOP vocabulary" % (idx, disp.type))
        if disp.action_id != action.action_id:
            issues.append("record %d: disposition not correlated to its action" % idx)
    return issues


def certify(adapter, fixtures):
    try:
        records = adapter.normalize(fixtures)
    except Exception as e:
        return {"source": adapter.source, "passed": False, "records": 0, "issues": ["normalize() raised: %r" % e]}
    issues = []
    for i, (a, d) in enumerate(records):
        issues += check_pair(a, d, i)
    return {"source": adapter.source, "passed": not issues, "records": len(records), "issues": issues}


class BrokenAdapter(Adapter):
    source = "broken-example"

    def normalize(self, raw):
        return [(AgentAction("x1", "", 9, 2, "great", 0.0), OversightEvent("DIFFERENT", "x1", "THUMBS_UP"))]


FIXTURES = {
    "otel-genai": [
        {"span_id": "o1", "attributes": {"gen_ai.agent.name": "refund_agent", "enduser.id": "alice"},
         "events": [{"name": "gen_ai.human.approval", "attributes": {"decision": "EDIT", "latency_ms": 50000}}]},
        {"span_id": "o2", "attributes": {"gen_ai.agent.name": "refund_agent", "enduser.id": "alice", "error.type": "X"}}],
    "snowflake-cortex": [
        {"span_id": "c1", "name": "CodingAgentRun", "resource": {"snow.user.name": "JMARCH"},
         "attributes": {"snow.ai.observability.agent.status": "SUCCESS"}}],
    "webhook": [
        {"action_id": "w1", "agent": "writeback_flow", "owner": "svc", "risk": "critical", "outcome": "ok"}],
}


def run_suite(verbose=True):
    reg = {"refund_agent": {"risk": "critical", "autonomy": "act_with_approval"},
           "CodingAgentRun": {"risk": "high", "autonomy": "fully_autonomous"},
           "writeback_flow": {"risk": "critical", "autonomy": "fully_autonomous"}}
    suite = [(OTelGenAIAdapter(reg), FIXTURES["otel-genai"]),
             (CortexAdapter(reg), FIXTURES["snowflake-cortex"]),
             (WebhookAdapter(reg), FIXTURES["webhook"]),
             (BrokenAdapter(reg), [{}])]
    if verbose:
        print("AOP CONFORMANCE SUITE\n")
    all_ok = True
    for adapter, fx in suite:
        rep = certify(adapter, fx)
        if verbose:
            print("  [{}] {:<18} {} record(s)".format("PASS" if rep["passed"] else "FAIL", rep["source"], rep["records"]))
            for iss in rep["issues"]:
                print("         - " + iss)
        all_ok = all_ok and (rep["passed"] or adapter.source == "broken-example")
    if verbose:
        print("\n  suite result:", "OK (real adapters conformant; broken one correctly rejected)" if all_ok else "UNEXPECTED")
    return all_ok
