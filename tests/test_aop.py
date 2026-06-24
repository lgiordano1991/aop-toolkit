"""AOP test suite - wraps the conformance suite and sanity-checks scoring."""
from aop.conformance import run_suite, certify, BrokenAdapter
from aop.adapters import WebhookAdapter, ingest
from aop.report import build_result, demo_batches


def test_conformance_suite_passes():
    assert run_suite(verbose=False) is True


def test_broken_adapter_is_rejected():
    rep = certify(BrokenAdapter(), [{}])
    assert rep["passed"] is False
    assert any("accountable owner" in i for i in rep["issues"])


def test_demo_report_shape():
    assessor, pairs = ingest(*demo_batches())
    r = build_result(assessor, pairs)
    assert r["summary"]["agent_actions"] == 6
    assert {o["owner"] for o in r["owners"]} == {"alice", "JMARCH", "n8n.svc", "dana"}
    for o in r["owners"]:
        assert 0 <= o["overall"] <= 100
        assert 0 <= o["trust"] <= 100


def test_rubber_stamping_tanks_trust():
    # critical action, silent failure, approved in 0.5s with no edit -> complacency
    hook = WebhookAdapter({"refund": {"risk": "critical", "autonomy": "act_then_notify"}})
    payloads = [{"action_id": "a", "agent": "refund", "owner": "bob", "outcome": "silent",
                 "oversight": {"type": "APPROVE", "latency_ms": 500}}]
    assessor, pairs = ingest((hook, payloads))
    bob = build_result(assessor, pairs)["owners"][0]
    assert bob["trust"] < 60


def test_unsupervised_critical_is_flagged():
    hook = WebhookAdapter({"deploy": {"risk": "critical", "autonomy": "fully_autonomous"}})
    payloads = [{"action_id": "d1", "agent": "deploy", "owner": "svc", "outcome": "ok"}]
    assessor, pairs = ingest((hook, payloads))
    r = build_result(assessor, pairs)
    assert r["summary"]["high_risk_unsupervised_pct"] == 100
