#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checker: step monotonicity, connection provenance, no invented parts."""
from __future__ import annotations
import json
import sys
from pathlib import Path


def check(work, out, payload):
    d = payload.get("domain_checks") or {}
    checks = []
    def add(name, passed, detail=""):
        checks.append({"name": name, "pass": bool(passed), "detail": str(detail)})
    corpus = d.get("corpus", "")
    conns = d.get("connections") or []
    steps = d.get("steps") or []
    entities = d.get("entities") or []
    order = [s.get("step", 0) for s in steps]
    add("step_order_monotonic", order == sorted(order), "steps must follow source numbering")
    add("parts_from_source", all(e.get("name", "") in corpus for e in entities),
        "no component may be invented")
    add("connections_quoted", all(c.get("quote", "") in corpus for c in conns))
    add("connection_endpoints_declared", all(c.get("from") and c.get("to") for c in conns))
    add("flow_direction_declared", all(c.get("flow") for c in conns))
    add("legend_matches_flows", len(d.get("flow_kinds") or []) == len({c.get("flow") for c in conns}))
    add("provenance_fields", all(c.get("source_id") and c.get("paragraph_id") for c in conns))
    add("editable_source", bool((payload.get("figure_export_check") or {}).get("passed")))
    for rel in payload.get("binary_artifacts") or []:
        p = Path(out) / rel
        add("artifact_exists:" + rel, p.is_file() and p.stat().st_size > 0)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Local structural check; experimental validity is not judged here."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "domain_checks": {"corpus": "", "connections": [],
                    "steps": [], "entities": [], "flow_kinds": []},
                    "figure_export_check": {"passed": True}, "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"]
        print(json.dumps({"selftest": "passed", "synthetic_only": True}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
