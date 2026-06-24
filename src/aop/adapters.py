"""AOP adapters - the universal connector layer.

The core never changes; each platform contributes one normalize() that maps its
telemetry onto canonical (AgentAction, OversightEvent | None). Add a platform =
add one adapter, exactly like adding an MCP server.
"""
from .core import AgentAction, OversightEvent, Assessor, RISK, AUTON


class Adapter:
    source = "base"

    def __init__(self, registry=None, default_risk="medium", default_autonomy="act_then_notify"):
        self.registry = registry or {}
        self.default_risk = default_risk
        self.default_autonomy = default_autonomy

    def _bind(self, agent, trace_owner=None):
        reg = self.registry.get(agent, {})
        owner = trace_owner or reg.get("owner") or "unknown"
        risk = reg.get("risk", self.default_risk)
        autonomy = reg.get("autonomy", self.default_autonomy)
        return owner, RISK[risk], AUTON[autonomy]

    def normalize(self, raw):
        raise NotImplementedError


class OTelGenAIAdapter(Adapter):
    """OpenTelemetry GenAI conventions: LangChain, CrewAI, AutoGen, OpenAI/Anthropic/Bedrock."""
    source = "otel-genai"

    def normalize(self, spans):
        out = []
        for s in spans:
            a = s.get("attributes", {})
            agent = a.get("gen_ai.agent.name") or a.get("gen_ai.request.model") or s.get("name", "agent")
            owner, ri, ai = self._bind(agent, a.get("enduser.id") or a.get("user.id"))
            outcome = "fail" if a.get("error.type") else "ok"
            disp = None
            for ev in s.get("events", []):
                if ev.get("name", "").startswith("gen_ai.human"):
                    ea = ev.get("attributes", {})
                    disp = OversightEvent(s["span_id"], owner, ea.get("decision", "APPROVE").upper(),
                                          ea.get("latency_ms"), ea.get("edited", False))
            out.append((AgentAction(s["span_id"], owner, ri, ai, outcome, s.get("ts", 0.0)), disp))
        return out


class CortexAdapter(Adapter):
    """Snowflake Cortex AI_OBSERVABILITY_EVENTS record-root rows (Cortex Code + Intelligence)."""
    source = "snowflake-cortex"

    def normalize(self, rows):
        out = []
        for r in rows:
            agent = r.get("name", "agent")
            owner, ri, ai = self._bind(agent, (r.get("resource", {}) or {}).get("snow.user.name"))
            status = (r.get("attributes", {}) or {}).get("snow.ai.observability.agent.status", "SUCCESS")
            outcome = "ok" if str(status).upper() == "SUCCESS" else "fail"
            out.append((AgentAction(r["span_id"], owner, ri, ai, outcome, r.get("ts", 0.0)), None))
        return out


class WebhookAdapter(Adapter):
    """Generic JSON for n8n, Zapier and bespoke orchestration."""
    source = "webhook"

    def normalize(self, payloads):
        out = []
        for p in payloads:
            owner, ri, ai = self._bind(p.get("agent", "agent"), p.get("owner"))
            ri = RISK.get(p.get("risk"), ri)
            ai = AUTON.get(p.get("autonomy"), ai)
            disp = None
            o = p.get("oversight")
            if o:
                disp = OversightEvent(p["action_id"], owner, o["type"].upper(),
                                      o.get("latency_ms"), o.get("edited", False))
            out.append((AgentAction(p["action_id"], owner, ri, ai, p.get("outcome", "ok"), 0.0), disp))
        return out


REGISTRY_ADAPTERS = {"otel": OTelGenAIAdapter, "cortex": CortexAdapter, "webhook": WebhookAdapter}


def ingest(*adapter_batches):
    """(adapter, raw_events) tuples in -> (Assessor, list of (action, disp, source))."""
    assessor = Assessor()
    seen = {}
    pairs = []
    for adapter, raw in adapter_batches:
        for action, disp in adapter.normalize(raw):
            if disp is None and action.risk >= 1:
                disp = OversightEvent(action.action_id, action.owner_id, "NO_REVIEW")
            pairs.append((action, disp, adapter.source))
            seen.setdefault(action.owner_id, set()).add(action.action_id)
    for owner, acts in seen.items():
        assessor.set_profile(owner, 5, len(acts))
    for a, d, _s in pairs:
        assessor.record(a, d)
    return assessor, pairs
