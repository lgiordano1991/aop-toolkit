"""AOP core - canonical primitives + the fixed six-signal scoring.

Platform-agnostic. Nothing here knows about any specific agent vendor; adapters
feed it canonical records and it scores oversight against the CMIML-mapped rubric.
"""
from dataclasses import dataclass, field
from collections import deque, defaultdict

RISK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
AUTON = {"suggest": 0, "act_with_approval": 1, "act_then_notify": 2, "fully_autonomous": 3}
HUMAN_DISPOSITIONS = {"APPROVE", "REJECT", "EDIT", "INTERVENE", "ESCALATE", "SIGN_OFF"}

DIMENSIONS = ("delegation", "span", "intervention", "escalation", "accountability", "trust")
CMI_MAP = {
    "delegation": "CMIML301 / CMIML303", "span": "CMIML601", "intervention": "CMIML605",
    "escalation": "CMIML504 / CMIML703", "accountability": "CMIML602 / CMIML603",
    "trust": "CMIML606 / CMIML504",
}


@dataclass
class AgentAction:
    action_id: str
    owner_id: str
    risk: int          # 0 low .. 3 critical
    autonomy: int      # 0 suggest .. 3 fully_autonomous
    outcome: str       # ok | fail | silent
    closed_at: float = 0.0


@dataclass
class OversightEvent:
    action_id: str
    owner_id: str
    type: str          # one of HUMAN_DISPOSITIONS, or NO_REVIEW / NOT_REQUIRED
    latency_ms: float = None
    edited: bool = False


def clamp(x):
    return max(0, min(100, round(x)))


@dataclass
class OwnerState:
    role_level: int = 5
    agents: int = 1
    window: deque = field(default_factory=lambda: deque(maxlen=200))


class Assessor:
    """Holds correlated (action, disposition) pairs per owner and scores them."""

    def __init__(self):
        self.owners = defaultdict(OwnerState)

    def set_profile(self, owner_id, role_level=5, agents=1):
        st = self.owners[owner_id]
        st.role_level, st.agents = role_level, agents

    def record(self, action, disposition):
        self.owners[action.owner_id].window.append((action, disposition))

    @staticmethod
    def score(window, agents):
        recs = list(window)
        n = len(recs) or 1
        ceiling = [3, 2, 1, 1]

        del_pen = sum(max(0, a.autonomy - ceiling[a.risk]) for a, _ in recs)
        delegation = clamp(100 - (del_pen / n) * 48)

        hr = [(a, d) for a, d in recs if a.risk >= 2]
        reviewed = lambda d: d is not None and d.type in HUMAN_DISPOSITIONS
        cov = (sum(1 for _, d in hr if reviewed(d)) / len(hr)) if hr else 1.0
        load_pen = 18 if agents > 40 else (8 if agents > 20 else 0)
        span = clamp(cov * 100 - load_pen * (1 - cov))

        bad = [(a, d) for a, d in recs if a.outcome in ("fail", "silent")]
        caught = sum(1 for _, d in bad if d and d.type in ("REJECT", "INTERVENE", "EDIT", "ESCALATE"))
        intervention = clamp(caught / len(bad) * 100) if bad else 85

        crit = [(a, d) for a, d in recs if a.risk == 3]
        esc = sum(1 for _, d in crit if d and d.type == "ESCALATE")
        gated = sum(1 for a, _ in crit if a.autonomy <= 1)
        escalation = clamp((esc * 0.7 + gated * 0.3) / len(crit) * 100 + (10 if esc else 0)) if crit else 80

        unbound = sum(1 for a, _ in recs if not a.owner_id or a.owner_id == "unknown")
        material = [(a, d) for a, d in recs if a.risk >= 2 and a.outcome == "ok"]
        signed = sum(1 for _, d in material if d and d.type in ("SIGN_OFF", "APPROVE", "EDIT"))
        sign_cov = (signed / len(material)) if material else 1.0
        accountability = clamp(100 - (unbound / n) * 75 - (1 - sign_cov) * 25)

        complacent = silent_approved = 0
        for a, d in hr:
            if d and d.type == "APPROVE" and d.latency_ms is not None and d.latency_ms < 5000 and not d.edited:
                complacent += 1
            if a.outcome in ("silent", "fail") and d and d.type in ("APPROVE", "NO_REVIEW"):
                silent_approved += 1
        denom = len(hr) or 1
        trust = clamp(100 - (complacent / denom) * 55 - (silent_approved / denom) * 55)

        dims = dict(delegation=delegation, span=span, intervention=intervention,
                    escalation=escalation, accountability=accountability, trust=trust)
        overall = clamp((delegation + span + intervention + escalation + accountability + trust * 2) / 7)
        weakest = min(dims, key=dims.get)
        return dims, overall, weakest

    def leaderboard(self):
        rows = []
        for oid, st in self.owners.items():
            if not st.window:
                continue
            dims, overall, weakest = self.score(st.window, st.agents)
            rows.append((oid, st, overall, weakest, dims[weakest], dims["trust"]))
        rows.sort(key=lambda r: -r[2])
        return rows
