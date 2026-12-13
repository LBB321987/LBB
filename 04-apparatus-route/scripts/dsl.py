#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Domain helpers shared by the ZZU P2 Skills.

These helpers only READ real discovered source blocks. Any value placed into a
figure or a slide is traceable to a (source_id, paragraph_id, quote) triple.
"""
from __future__ import annotations
import json
import re
import zipfile
from pathlib import Path

import render_svg as rs
import render_deck as rd


def text_of(blocks) -> str:
    return "\n".join(str(b.get("text", "")) for b in blocks)


def src(b, quote_len: int = 160) -> dict:
    # Keep the quote verbatim (including internal whitespace) so that a
    # deterministic checker can prove it appears in the real source block.
    text = str(b.get("text", ""))
    return {"source_id": b.get("source_id", ""),
            "paragraph_id": b.get("paragraph_id", ""),
            "quote": text[:quote_len],
            "page": b.get("page", 1)}


def find(blocks, pattern: str, limit: int = 60) -> list:
    rx = re.compile(pattern, re.I)
    return [b for b in blocks if rx.search(str(b.get("text", "")))][:limit]


def sentences(text: str) -> list:
    parts = re.split(r"(?<=[。！？；;.!?])\s*|\n+", str(text))
    return [p.strip() for p in parts if len(p.strip()) > 6]


def numbers(text: str) -> list:
    return re.findall(r"[-+]?\d+(?:\.\d+)?\s*(?:%|mg|mL|ml|mm|um|uM|nM|kg|s|min|h|fold|倍|个|组)?",
                      str(text))


def figure_refs(text: str) -> list:
    refs = re.findall(r"(?:Figure|Fig\.?|Table|图|表)\s*(\d+[A-Za-z]?)", str(text), re.I)
    seen, out = set(), []
    for r in refs:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def parse_tables(blocks) -> list:
    tables = []
    for b in blocks:
        lines = [l.strip() for l in str(b.get("text", "")).splitlines() if l.strip()]
        rows = []
        for line in lines:
            sep = "\t" if "\t" in line else ("," if "," in line else "")
            if not sep:
                continue
            cells = [c.strip() for c in line.split(sep)]
            if len(cells) >= 2:
                rows.append(cells)
        if len(rows) < 2:
            continue
        numeric_cols = []
        for col in range(1, len(rows[0])):
            vals = []
            for r in rows[1:]:
                if col < len(r):
                    try:
                        vals.append(float(re.sub(r"[^\d.\-+]", "", r[col])))
                    except Exception:
                        pass
            if len(vals) >= max(1, len(rows) - 2):
                numeric_cols.append((col, vals))
        if not numeric_cols:
            continue
        tables.append({"headers": rows[0], "rows": rows[1:],
                       "numeric_columns": numeric_cols, "source": src(b),
                       "source_id": b.get("source_id", ""),
                       "paragraph_id": b.get("paragraph_id", "")})
    return tables


def sections(blocks) -> dict:
    keys = [
        ("question", r"(abstract|introduction|background|objective|aim|摘要|引言|背景|研究问题|目的)"),
        ("methods", r"(methods?|methodology|experimental|approach|方法|实验|流程|设计)"),
        ("results", r"(results?|findings|结果|发现|数据)"),
        ("discussion", r"(discussion|conclusion|limitation|讨论|结论|局限|不足)"),
    ]
    out = {k: [] for k, _ in keys}
    for b in blocks:
        text = str(b.get("text", ""))
        head = text[:120]
        for key, pattern in keys:
            if re.search(pattern, head, re.I):
                out[key].append(b)
                break
        else:
            out["question"].append(b)
    return out


def settings(case: dict, task: str) -> dict:
    text = json.dumps(case, ensure_ascii=False) + "\n" + str(task or "")
    assumed = []
    m = re.search(r"(?:audience|听众|汇报对象|对象)[:：]?\s*([^\n,;。]{2,30})", text, re.I)
    audience = m.group(1).strip() if m else "academic committee"
    if not m:
        assumed.append("audience defaulted to 'academic committee' (not stated in case/task)")
    m = re.search(r"(\d{1,3})\s*(?:minutes|minute|min|分钟)", text, re.I)
    minutes = int(m.group(1)) if m else 15
    if not m:
        assumed.append("duration defaulted to 15 minutes (not stated in case/task)")
    m = re.search(r"(?:slide count|slides?|页数|页)[:：]?\s*(\d{1,3})", text, re.I)
    max_slides = int(m.group(1)) if m else max(6, min(14, int(minutes / 1.5)))
    if not m:
        assumed.append("slide count derived from duration at 1.5 min/slide")
    m = re.search(r"(?:template|模板)[:：]?\s*([^\n,;。]{2,40})", text, re.I)
    template = m.group(1).strip() if m else "bundled minimal academic master"
    if not m:
        assumed.append("no organizer template path found in case/task")
    return {"audience": audience, "minutes": minutes, "max_slides": max_slides,
            "template": template, "assumed": assumed}


def make_payload(domain: str, status: str, summary: str, items: list, blocks: list,
                 uncertainty: list, changes: list, artifacts: dict, binaries: list,
                 checks: dict = None) -> dict:
    sources, seen = [], set()
    for item in items:
        key = (item.get("source_id"), item.get("paragraph_id"))
        if key in seen or not item.get("source_id"):
            continue
        seen.add(key)
        sources.append({"source_id": item.get("source_id"),
                        "paragraph_id": item.get("paragraph_id"),
                        "location": item.get("location", ""),
                        "quote": item.get("quote", "")})
    ck = checks or {}
    p = {"status": status, "summary": summary, "items": items,
         "sources": sources, "uncertainty": sorted(set(uncertainty)),
         "change_records": changes, "artifacts": artifacts,
         "binary_artifacts": binaries, "domain_checks": ck}
    p["figure_export_check"] = ck.get("export_check", {})
    p["figure_redraw"] = ck.get("redraw", {})
    p["deck_export_check"] = ck
    return p


def finish_figure(fig, out, io, edit_pid=None, edit_value=None, checks=None) -> dict:
    """Write the editable source, real previews, export checks and a redraw proof."""
    out = Path(out)
    fdir = out / "figure"
    fdir.mkdir(parents=True, exist_ok=True)
    svg = Path(fig.write_svg(fdir / "figure.svg"))
    png = Path(fig.write_png(fdir / "figure.png"))
    pdf_info = fig.write_pdf(fdir / "figure.pdf", io, svg)
    io.write_text(out, "figure/primitive_model.json", fig.primitives)
    io.write_text(out, "figure/data_binding.json", fig.bindings)
    io.write_text(out, "figure/legend.json", fig.legend)
    io.write_text(out, "figure/provenance.md", "\n".join(
        ["# Figure provenance", "", "Every primitive below is derived from a real source block.", ""]
        + ["- `%s` [%s] layer=%s source=%s quote=%s" %
           (p["id"], p.get("label", ""), p["layer"], p.get("source_id", ""),
            p.get("quote", "")[:80]) for p in fig.primitives]))
    check = rs.export_check(out, svg, png, fdir / "figure.pdf", fig, pdf_info)
    io.write_text(out, "figure/export_check.json", check)
    if edit_pid and edit_pid in fig.bindings:
        redraw = fig.rebind(edit_pid, float(edit_value), fdir, io)
    elif edit_pid:
        redraw = fig.relabel(edit_pid, "edited label - source preserved", fdir, io)
    else:
        redraw = {"ok": False, "reason": "no editable primitive available"}
    if redraw.get("ok"):
        redraw["files"] = ["figure/redraw/figure.svg", "figure/redraw/figure.png",
                           "figure/redraw/data_binding.json"]
    io.write_text(out, "figure/redraw_check.json", redraw)
    binaries = ["figure/figure.svg", "figure/figure.png", "figure/figure.pdf"]
    if redraw.get("ok"):
        binaries += ["figure/redraw/figure.svg", "figure/redraw/figure.png"]
    return {"artifacts": {}, "binaries": binaries, "checks": dict(checks or {},
            **{"export_check": check, "redraw": redraw, "pdf_info": pdf_info})}


def finish_deck(deck, out, io, extra_files=None, v2=None) -> dict:
    out = Path(out)
    ddir = out / "deck"
    ddir.mkdir(parents=True, exist_ok=True)
    pptx = ddir / "presentation.pptx"
    info = deck.write_pptx(pptx, io)
    notes = deck.write_notes(out, io)
    previews = deck.write_previews(out, io)
    pdf = deck.write_pdf(out, io, pptx)
    io.write_text(out, "deck/slide_model.json", deck.slides)
    io.write_text(out, "deck/master_layout_map.json", info["master_layout_map"])
    io.write_text(out, "deck/evidence_map.json", [
        {"index": s["index"], "claim": s["claim"], "evidence": s["evidence"],
         "figure_refs": s["figure_refs"], "strength": s["strength"]}
        for s in deck.slides])
    io.write_text(out, "deck/settings.json", {
        "title": deck.title, "audience": deck.audience,
        "minutes": deck.minutes, "max_slides": deck.max_slides,
        "template": deck.template_info})
    binaries = ["deck/presentation.pptx"] + list(previews["files"])
    if pdf.get("ok"):
        binaries.append("deck/presentation.pdf")
    checks = {"pptx_method": info["method"], "notes_embedded": info["notes_embedded"],
              "preview_count": previews["count"], "pdf": pdf,
              "master": info["master_layout_map"].get("master"),
              "layout": info["master_layout_map"].get("layout"),
              "placeholder_inheritance": info["master_layout_map"].get("placeholder_inheritance"),
              "overflow": [{"slide": s["index"], "problems": rd.layout_overflow(s)}
                           for s in deck.slides]}
    io.write_text(out, "deck/export_check.json", checks)
    artifacts = {}
    if extra_files:
        for rel, data in extra_files.items():
            io.write_text(out, rel, data)
    if v2 is not None:
        p2path = ddir / "presentation_v2.pptx"
        deck2 = v2
        deck2.write_pptx(p2path, io)
        diff = deck.write_version_diff(deck2, out, io)
        binaries.append("deck/presentation_v2.pptx")
        checks["version_diff"] = diff
        io.write_text(out, "deck/export_check.json", checks)
    return {"artifacts": artifacts, "binaries": binaries, "checks": checks,
            "notes": notes, "previews": previews}
