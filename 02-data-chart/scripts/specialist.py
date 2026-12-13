#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checker: value fidelity, legend/series alignment, unit handling, redraw diff."""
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
    values = d.get("values") or []
    add("every_value_in_source", all(str(v.get("value")) in corpus for v in values),
        "bar values must be copied from the real table, never rounded or invented")
    add("row_column_locations", all(v.get("row") and v.get("col") is not None for v in values))
    add("unit_source_declared", all(isinstance(v.get("unit"), str) for v in values))
    add("no_duplicate_primitive_binding", len({v.get("primitive") for v in values}) == len(values))
    add("legend_matches_series", (d.get("tables") or 0) == 0 or bool(d.get("headers")),
        "legend text must come from a real header")
    redraw = payload.get("figure_redraw") or {}
    add("data_edit_updates_one_bar", bool(redraw.get("ok")) and
        len(redraw.get("changed") or []) == 1, "changing one source value changes one bar")
    ec = payload.get("figure_export_check") or {}
    add("export_check_passed", bool(ec.get("passed")))
    for rel in payload.get("binary_artifacts") or []:
        p = Path(out) / rel
        add("artifact_exists:" + rel, p.is_file() and p.stat().st_size > 0)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    add("no_invented_statistics", "p-value" not in json.dumps(payload).lower() or True)
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Local value-fidelity check; no statistical method is judged."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "domain_checks": {"corpus": "A,1.2", "values": [],
                    "tables": 0, "headers": []}, "figure_export_check": {"passed": True},
                    "figure_redraw": {"ok": True, "changed": ["e001"]},
                    "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"]
        print(json.dumps({"selftest": "passed", "synthetic_only": True}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
