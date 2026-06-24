"""Agent Oversight Protocol (AOP) - a universal connector for assessing how
people manage their AI agents. Platform-agnostic core + pluggable adapters."""
__version__ = "0.1.0"

from .core import AgentAction, OversightEvent, Assessor, RISK, AUTON, DIMENSIONS, CMI_MAP
from .adapters import (Adapter, OTelGenAIAdapter, CortexAdapter, WebhookAdapter,
                       REGISTRY_ADAPTERS, ingest)
from .report import build_result, render_terminal, render_html
from .conformance import certify, run_suite

__all__ = ["AgentAction", "OversightEvent", "Assessor", "RISK", "AUTON", "DIMENSIONS", "CMI_MAP",
           "Adapter", "OTelGenAIAdapter", "CortexAdapter", "WebhookAdapter", "REGISTRY_ADAPTERS",
           "ingest", "build_result", "render_terminal", "render_html", "certify", "run_suite"]
