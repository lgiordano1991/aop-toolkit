"""AOP command-line interface.  Installed as the `aop` console command."""
import argparse, json
from .adapters import REGISTRY_ADAPTERS, ingest
from .report import build_result, render_terminal, render_html, demo_batches
from .conformance import run_suite


def _load_batches(source, input_path, registry_path):
    reg = json.load(open(registry_path)) if registry_path else {}
    raw = json.load(open(input_path))
    return [(REGISTRY_ADAPTERS[source](reg), raw)]


def cmd_report(args):
    if args.demo or not args.source:
        batches = demo_batches()
    else:
        if not args.input:
            raise SystemExit("aop report --source X needs --input <events.json>")
        batches = _load_batches(args.source, args.input, args.registry)
    assessor, pairs = ingest(*batches)
    result = build_result(assessor, pairs)
    print(render_terminal(result))
    if args.html:
        open(args.html, "w").write(render_html(result))
        print("\n[wrote HTML report -> " + args.html + "]")
    if args.json_out:
        open(args.json_out, "w").write(json.dumps(result, indent=2))
        print("[wrote result JSON -> " + args.json_out + "]")


def cmd_conformance(args):
    ok = run_suite()
    raise SystemExit(0 if ok else 1)


def main(argv=None):
    p = argparse.ArgumentParser(prog="aop",
                                description="Agent Oversight Protocol - assess how people manage their AI agents.")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("report", help="score oversight and print/write a report")
    pr.add_argument("--demo", action="store_true", help="run the bundled 3-platform demo")
    pr.add_argument("--source", choices=list(REGISTRY_ADAPTERS), help="adapter for --input")
    pr.add_argument("--input", help="JSON file: raw events for that source")
    pr.add_argument("--registry", help="JSON file: agent -> {owner?, risk, autonomy}")
    pr.add_argument("--html", help="write a static HTML report to this path")
    pr.add_argument("--json", dest="json_out", help="write the raw result JSON to this path")
    pr.set_defaults(func=cmd_report)

    pc = sub.add_parser("conformance", help="run the adapter conformance suite")
    pc.set_defaults(func=cmd_conformance)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
