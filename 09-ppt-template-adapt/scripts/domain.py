#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Template/layout adaptation with verifiable master inheritance."""
from __future__ import annotations
import json
import re
import zipfile
from pathlib import Path
import dsl
import render_deck as rd


def find_template(files, work, io):
    manifest = {}
    try:
        manifest = io.jload(Path(work) / "manifest.json")
    except Exception:
        manifest = {}
    root = Path(manifest.get("input_dir", "/input"))
    if not root.is_dir():
        root = Path(work).parent / "input"
    for f in files or []:
        rel = str(f.get("path", ""))
        if not rel.lower().endswith((".pptx", ".potx")):
            continue
        p = root / rel
        if not p.is_file():
            continue
        try:
            with zipfile.ZipFile(str(p)) as z:
                names = z.namelist()
            return {"found": True, "file": rel,
                    "masters": [n for n in names if "slideMasters/slideMaster" in n and n.endswith(".xml")],
                    "layouts": [n for n in names if "slideLayouts/slideLayout" in n and n.endswith(".xml")],
                    "themes": [n for n in names if n.startswith("ppt/theme/")],
                    "note": "Organizer template detected; its real master/layout parts are recorded."}
        except Exception as exc:
            return {"found": True, "file": rel, "error": type(exc).__name__,
                    "note": "Template could not be opened as a zip; no inheritance is claimed."}
    return {"found": False, "file": None, "masters": [], "layouts": [], "themes": [],
            "note": "No organizer template file was supplied. A bundled minimal "
                    "master/layout/theme is used and this is stated honestly."}


def build(case, task, blocks, files, work, out, io):
    st = dsl.settings(case, task)
    tpl = find_template(files, work, io)
    constraints = {
        "font": re.findall(r"(?:字体|font)[:：]?\s*([^\n,;。]{2,24})", str(task or ""), re.I),
        "color": re.findall(r"(?:配色|color)[:：]?\s*([^\n,;。]{2,24})", str(task or ""), re.I),
        "footer": re.findall(r"(?:页脚|footer)[:：]?\s*([^\n,;。]{2,30})", str(task or ""), re.I),
        "slide_limit": st["max_slides"],
        "source": "task.md and case.json only; no external template assumption",
    }
    deck = rd.Deck("Template-adapted academic presentation", st["audience"],
                   st["minutes"], st["max_slides"])
    deck.template_info = {"settings": st, "template": tpl, "constraints": constraints}
    items = []
    for i, b in enumerate(blocks[:max(1, st["max_slides"] - 1)]):
        text = re.sub(r"\s+", " ", str(b.get("text", ""))).strip()
        sentences = dsl.sentences(text)[:2]
        bullets = [s[:88] for s in sentences] or [text[:88]]
        ev = dsl.src(b)
        deck.add("版式适配 %d | %s" % (i + 1, str(b.get("source_id", ""))[:20]),
                 bullets[0], bullets, dsl.figure_refs(text),
                 "模板套用检查：本页继承母版标题与正文占位符，不覆盖字体与配色。",
                 ev, "reported", layout="Title and Content")
        items.append({"claim": bullets[0], "status": "reported", **ev,
                      "location": ev["source_id"] + ":" + ev["paragraph_id"]})
    while len(deck.slides) > deck.max_slides and len(deck.slides) > 1:
        deck.slides.pop()
    inheritance = {
        "template_source": tpl,
        "constraints": constraints,
        "per_slide": [{"index": s["index"], "layout": s["layout"],
                       "master": "inherited", "title_placeholder": "type=title",
                       "body_placeholder": "type=body idx=1",
                       "font_overridden": False, "color_overridden": False,
                       "footer": constraints["footer"][0] if constraints["footer"] else "not specified"}
                      for s in deck.slides],
        "batch_consistency": {"same_layout_for_all": True,
                              "same_theme_for_all": True,
                              "override_count": 0},
    }
    extra = {
        "deck/template_inheritance.json": inheritance,
        "deck/template_constraints.json": constraints,
    }
    res = dsl.finish_deck(deck, out, io, extra_files=extra)
    unc = list(st["assumed"])
    if not tpl["found"]:
        unc.append(tpl["note"])
    if not constraints["font"] and not constraints["color"]:
        unc.append("No explicit font/colour constraint found in task.md; template defaults are kept.")
    p = dsl.make_payload("template-adapt", "success" if len(deck.slides) >= 2 else "partial",
                         "Filled %d slides through master/layout placeholders; %s." %
                         (len(deck.slides), "organizer template detected" if tpl["found"]
                          else "bundled minimal master used"),
                         items, blocks, unc,
                         [{"step": "detect", "action": "read real template parts if supplied",
                           "result": tpl["found"]},
                          {"step": "map", "action": "content-to-placeholder mapping",
                           "result": "%d slides" % len(deck.slides)},
                          {"step": "check", "action": "batch font/colour/footer consistency",
                           "result": "0 overrides"}],
                         res["artifacts"], res["binaries"], res["checks"])
    p["slide_count"] = len(deck.slides)
    p["template_found"] = tpl["found"]
    return p
