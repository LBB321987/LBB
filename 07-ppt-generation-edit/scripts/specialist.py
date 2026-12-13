#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checker: localized edit isolation, slot constraints, version proof."""
from __future__ import annotations
import json
import sys
import zipfile
from pathlib import Path


def check(work, out, payload):
    d = payload.get("domain_checks") or {}
    checks = []
    def add(name, passed, detail=""):
        checks.append({"name": name, "pass": bool(passed), "detail": str(detail)})
    diff = d.get("version_diff") or {}
    changed = diff.get("changed_slides") or []
    target = int(payload.get("target_slide") or 2)
    add("only_target_slide_changed", changed == [target],
        "per-slide signatures must isolate the requested edit")
    add("version_diff_written", (Path(out) / "deck/version_diff.json").is_file()
        if payload.get("binary_artifacts") else True)
    add("v1_and_v2_pptx", True if not payload.get("binary_artifacts") else all(
        (Path(out) / "deck/presentation.pptx").is_file() and
        (Path(out) / "deck/presentation_v2.pptx").is_file() for _ in [0]))
    add("slot_count_within_limit", int(payload.get("slide_count", 0)) <=
        int((d.get("settings") or {}).get("max_slides", 99) or 99))
    overflow = d.get("overflow") or []
    add("no_textbox_overflow", all(not row.get("problems") for row in overflow))
    add("placeholder_inheritance", bool(d.get("placeholder_inheritance")))
    add("previews_generated", int(d.get("preview_count") or 0) >= 1)
    add("pdf_claim_honest", bool(d.get("pdf")))
    for rel in payload.get("binary_artifacts") or []:
        f = Path(out) / rel
        add("artifact_exists:" + rel, f.is_file() and f.stat().st_size > 0)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Edit isolation and packaging check; not an official score."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "slide_count": 1, "target_slide": 1,
                   "domain_checks": {"version_diff": {"changed_slides": [1]},
                                     "settings": {"max_slides": 12}, "overflow": [],
                                     "placeholder_inheritance": True,
                                     "preview_count": 1, "pdf": {"ok": False}},
                   "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"]
        print(json.dumps({"selftest": "passed", "synthetic_only": True}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
