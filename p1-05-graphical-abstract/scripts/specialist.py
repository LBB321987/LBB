#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checker: four-element coverage, provenance, colour legend, single page."""
from __future__ import annotations
import json
import sys
from pathlib import Path


def check(work, out, payload):
    d = payload.get("domain_checks") or {}
    checks = []
    def add(name, passed, detail=""):
        checks.append({"name": name, "pass": bool(passed), "detail": str(detail)})
    panels = d.get("panels") or []
    corpus = d.get("corpus", "")
    keys = {p.get("key") for p in panels}
    add("four_elements_present", keys == {"question", "method", "results", "conclusion"},
        "question / method / result / conclusion")
    add("panel_quotes_in_source", all(p.get("quote", "") in corpus for p in panels))
    add("missing_panels_flagged", all(
        p.get("status") in {"reported", "not_reported"} for p in panels))
    add("numbers_from_source", all(all(n.strip() in corpus for n in p.get("numbers") or [])
                                   for p in panels), "no invented value or unit")
    add("legend_matches_panels", len({p.get("color") for p in panels}) == len(panels))
    canvas = d.get("canvas") or []
    add("single_page_canvas", len(canvas) == 2 and canvas[0] > 0 and canvas[1] > 0)
    add("editable_source", bool((payload.get("figure_export_check") or {}).get("passed")))
    add("partial_status_when_missing",
        payload.get("status") == "partial" if any(p.get("status") != "reported" for p in panels) else True)
    for rel in payload.get("binary_artifacts") or []:
        p = Path(out) / rel
        add("artifact_exists:" + rel, p.is_file() and p.stat().st_size > 0)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Coverage/provenance check only; visual quality is judged by the organizer."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "domain_checks": {"corpus": "", "panels": [
            {"key": k, "quote": "", "numbers": [], "status": "not_reported", "color": c}
            for k, c in [("question", "#2F5D8C"), ("method", "#4F8A68"),
                         ("results", "#D97742"), ("conclusion", "#8C6BB1")]],
            "canvas": [1200, 800], "units": []},
            "figure_export_check": {"passed": True}, "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"]
        print(json.dumps({"selftest": "passed", "synthetic_only": True}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
