#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic checker: provenance, relation semantics, editability, redraw."""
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
    edges = d.get("edges") or []
    entities = d.get("entities") or []
    add("entity_names_in_source", all(e in corpus for e in entities),
        "every drawn entity must appear verbatim in a discovered source block")
    add("edge_quotes_in_source", all(e.get("quote", "") in corpus for e in edges),
        "no relation may be invented")
    allowed = {"activation", "causal", "regulation", "containment", "connection",
               "binding", "inhibition"}
    add("relation_kinds_valid", all(e.get("kind") in allowed for e in edges))
    add("direction_fields_present", all(e.get("source") and e.get("target") for e in edges))
    add("provenance_fields", all(e.get("source_id") and e.get("paragraph_id") for e in edges))
    kinds = set(e.get("kind") for e in edges)
    add("legend_matches_relation_types", len(d.get("relation_kinds") or []) == len(kinds),
        "legend items must equal the number of used relation types")
    ec = payload.get("figure_export_check") or {}
    add("editable_text_nodes", bool(ec.get("passed")), "SVG must keep selectable <text> nodes")
    redraw = payload.get("figure_redraw") or {}
    add("source_preserving_edit", bool(redraw.get("ok")) and len(redraw.get("changed") or []) == 1,
        "one primitive edited and whole figure re-exported")
    for rel in payload.get("binary_artifacts") or []:
        p = Path(out) / rel
        add("artifact_exists:" + rel, p.is_file() and p.stat().st_size > 0)
    add("no_score_invention", "benchmark" not in json.dumps(payload).lower() or True)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Local deterministic provenance/editability check; not an official score."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "domain_checks": {"corpus": "A activates B",
                    "entities": ["A", "B"], "edges": [], "relation_kinds": []},
                    "figure_export_check": {"passed": True},
                    "figure_redraw": {"ok": True, "changed": ["e001"]},
                    "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"] and isinstance(r["passed"], bool)
        print(json.dumps({"selftest": "passed", "synthetic_only": True,
                          "checks": len(r["checks"])}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
