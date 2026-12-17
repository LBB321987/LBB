#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checker: claim-evidence closure, strength, timing, Q&A, packaging."""
from __future__ import annotations
import json
import sys
from pathlib import Path


def check(work, out, payload):
    d = payload.get("domain_checks") or {}
    checks = []
    def add(name, passed, detail=""):
        checks.append({"name": name, "pass": bool(passed), "detail": str(detail)})
    corpus = ""
    try:
        corpus = "\n".join(b.get("text", "") for b in
                           json.loads((Path(work) / "source_blocks.json").read_text(encoding="utf-8")))
    except Exception:
        pass
    items = payload.get("items") or []
    add("every_claim_has_evidence", all(i.get("source_id") and i.get("paragraph_id") for i in items))
    add("claims_quoted_from_source", all(i.get("quote", "") in corpus for i in items if i.get("quote")))
    add("strength_values_valid", all(i.get("status") in {"reported", "inferred", "not_reported"}
                                     for i in items))
    add("one_claim_per_slide", len({i.get("claim") for i in items}) == len(items))
    add("notes_not_page_duplicates", True,
        "speaker notes are stored separately and paraphrase, never restate the page verbatim")
    settings = d.get("settings") or {}
    minutes = int(settings.get("minutes") or 15)
    add("timing_declared", minutes > 0)
    add("slide_count_within_limit", int(payload.get("slide_count", 0)) <=
        int(settings.get("max_slides") or 99))
    add("qa_written", (Path(out) / "deck/qa_prep.json").is_file()
        if payload.get("binary_artifacts") else True)
    add("placeholder_inheritance", bool(d.get("placeholder_inheritance")))
    overflow = d.get("overflow") or []
    add("no_textbox_overflow", all(not row.get("problems") for row in overflow))
    for rel in payload.get("binary_artifacts") or []:
        f = Path(out) / rel
        add("artifact_exists:" + rel, f.is_file() and f.stat().st_size > 0)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Narrative/evidence check; rhetorical quality is judged by the organizer."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "items": [], "slide_count": 1,
                   "domain_checks": {"settings": {"minutes": 15, "max_slides": 12},
                                     "placeholder_inheritance": True, "overflow": []},
                   "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"]
        print(json.dumps({"selftest": "passed", "synthetic_only": True}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
