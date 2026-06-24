# Changelog

## 0.1.0 — initial
- Platform-agnostic core: canonical primitives + six-signal oversight scoring mapped to CMIML standards.
- Universal connector layer: OpenTelemetry GenAI, Snowflake Cortex, and generic webhook adapters.
- `NO_REVIEW`-from-silence and accountable-owner binding in the core.
- Reporting layer: one result object rendered to terminal / HTML / JSON.
- `aop` CLI: `report` and `conformance` subcommands.
- Conformance suite to certify third-party adapters against the canonical contract.

### Not yet
- Content-quality judge (instruction + review grading) is specced and prototyped against Cortex; not yet a core, vendor-neutral component.
- CMIML mapping covers the existing management standards; the **Leading with AI** qualification units are not yet in the framework — once published, they slot into `core.CMI_MAP` so AOP scores map straight to the qual.
