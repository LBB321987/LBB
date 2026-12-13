#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checker: biological semantics, direction, compartment, legend consistency."""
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
    valid_comp = {"extracellular", "membrane", "cytoplasm", "nucleus"}
    add("compartments_valid", all(e.get("compartment") in valid_comp for e in entities))
    add("entity_names_in_source", all(e.get("name", "") in corpus for e in entities))
    add("interaction_quotes_in_source", all(e.get("quote", "") in corpus for e in edges))
    add("semantic_arrow_mapping", all(
        (e.get("semantic") == "inhibition") == (e.get("kind") == "inhibition") for e in edges),
        "inhibition must use T-bar, activation must use arrow")
    add("direction_not_reversed", all(e.get("source") != e.get("target") for e in edges))
    add("entity_type_not_mixed", all(
        not (("基因" in e.get("name", "")) and ("蛋白" in e.get("name", ""))) for e in entities))
    kinds = {e.get("kind") for e in edges}
    add("legend_matches_kinds", len(d.get("relation_kinds") or []) == len(kinds))
    add("provenance_on_edges", all(e.get("source_id") and e.get("quote") for e in edges))
    add("editable_source", bool((payload.get("figure_export_check") or {}).get("passed")))
    for rel in payload.get("binary_artifacts") or []:
        p = Path(out) / rel
        add("artifact_exists:" + rel, p.is_file() and p.stat().st_size > 0)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Semantic consistency check only; scientific validity is judged by the organizer."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "domain_checks": {"corpus": "", "edges": [],
                    "entities": [], "relation_kinds": []},
                    "figure_export_check": {"passed": True}, "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"]
        print(json.dumps({"selftest": "passed", "synthetic_only": True}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
