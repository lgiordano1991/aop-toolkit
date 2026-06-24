# AOP — Agent Oversight Protocol

A universal connector for assessing **how people manage their AI agents** — we
score the manager, not the model. Platform-agnostic core, pluggable adapters,
mapped to CMI management standards.

> MCP gives models one way to reach any data source. AOP gives any agent platform
> one way to expose the human oversight layer, so a manager's judgement becomes
> portable, auditable and scorable — whatever technology runs the agents.

## Install

```bash
pip install -e .          # from this directory (editable)
# or once published:  pip install aop-toolkit
```

This installs the `aop` command.

## Use it from the terminal

```bash
aop report --demo                                   # 3-platform demo, one ranking
aop report --source otel    --input runs.json       # score LangChain/CrewAI/OpenAI traces
aop report --source cortex  --input runs.json       # Snowflake Cortex
aop report --source webhook --input runs.json       # n8n / Zapier / bespoke
aop report --source otel    --input runs.json --html report.html --json result.json
aop conformance                                     # certify the adapters
```

## Use it as a library

```python
from aop import OTelGenAIAdapter, ingest, build_result, render_terminal

registry = {"refund_agent": {"risk": "critical", "autonomy": "act_with_approval"}}
spans = [...]                                        # your OTel GenAI spans
assessor, pairs = ingest((OTelGenAIAdapter(registry), spans))
print(render_terminal(build_result(assessor, pairs)))
```

## Architecture

```
 platform telemetry ──> ADAPTER.normalize() ──> canonical records ──┐
   (OTel / Cortex / webhook / your own)                             │
                                                                     v
                              CORE: owner binding · NO_REVIEW-from-silence ·
                                    six-signal scoring (mapped to CMIML)
                                                                     │
                                                                     v
                              RESULT object ──> renderers: terminal · html · json
                                                          (+ live console)
```

- **Core** never changes. **Adapters** are the only place platform specifics live —
  add a platform by writing one `normalize()` (see `aop/adapters.py`).
- **Conformance** (`aop conformance`) validates an adapter's output against the
  canonical contract, so third-party adapters can be certified.
- **Reporting** is a thin layer over one result object: a terminal report for
  engineers/CI, a static HTML report for a board pack, JSON to pipe anywhere, and
  the separate live console for ongoing monitoring.

## The six oversight signals (mapped to CMI standards)

| Signal | Plain meaning | CMIML |
|---|---|---|
| Delegation appropriateness | autonomy matched to risk | 301 / 303 |
| Span of control | review scales with risk & load | 601 |
| Intervention quality | catching agent failures | 605 |
| Escalation | raising beyond authority | 504 / 703 |
| Accountability trail | who authorised what | 602 / 603 |
| Trust calibration *(master)* | engaged, not rubber-stamping | 606 / 504 |

Snowflake Cortex is included as one adapter — a proof case, not a dependency.
