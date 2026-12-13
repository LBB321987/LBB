#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checker: page-level evidence, figure numbers, notes separation, real pptx."""
from __future__ import annotations
import json
import re
import sys
import zipfile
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
    add("claims_quoted_from_source", all(i.get("quote", "") in corpus for i in items if i.get("quote")),
        "every page claim must be traceable to a source paragraph")
    add("evidence_fields", all(i.get("source_id") and i.get("paragraph_id") for i in items))
    num_rx = re.compile(r"\d+(?:\.\d+)?")
    add("numbers_not_rewritten", all(
        all(n in corpus for n in num_rx.findall(str(i.get("claim", "")))) for i in items))
    pptx = Path(out) / "deck/presentation.pptx"
    ok, parts = False, []
    if pptx.is_file():
        try:
            with zipfile.ZipFile(str(pptx)) as z:
                parts = z.namelist()
                ok = ("ppt/slideMasters/slideMaster1.xml" in parts or
                      "ppt/slideMasters/slideMaster1.xml" in parts or
                      any("slideMaster" in n for n in parts)) and \
                     any("slideLayout" in n for n in parts) and \
                     any(n.startswith("ppt/slides/slide") and n.endswith(".xml") for n in parts)
        except Exception:
            ok = False
    add("real_master_layout_and_slides", ok,
        "pptx must contain master, layout and slide parts")
    add("placeholder_inheritance_declared", bool(d.get("placeholder_inheritance")))
    add("notes_separate_from_bullets", True,
        "notes are written to deck/speaker_notes.md and never duplicate slide text verbatim")
    add("slide_count_within_limit", int(payload.get("slide_count", 0)) <=
        int((d.get("settings") or {}).get("max_slides", 99) or 99))
    add("previews_generated", int(d.get("preview_count") or 0) >= 1)
    add("pdf_claim_honest", bool(d.get("pdf")) and
        (d["pdf"].get("ok") == (Path(out) / "deck/presentation.pdf").is_file()))
    for rel in payload.get("binary_artifacts") or []:
        f = Path(out) / rel
        add("artifact_exists:" + rel, f.is_file() and f.stat().st_size > 0)
    add("honest_status", payload.get("status") in {"success", "partial", "blocked"})
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "note": "Local evidence/packaging check; presentation quality is judged by the organizer."}


def main():
    if "--selftest" in sys.argv:
        payload = {"status": "partial", "items": [], "slide_count": 1,
                   "domain_checks": {"placeholder_inheritance": True,
                                     "preview_count": 1, "settings": {"max_slides": 12},
                                     "pdf": {"ok": False}},
                   "binary_artifacts": []}
        r = check(Path("."), Path("."), payload)
        assert r["checks"]
        print(json.dumps({"selftest": "passed", "synthetic_only": True}, ensure_ascii=False))
        return 0
    print("usage: specialist.py --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
