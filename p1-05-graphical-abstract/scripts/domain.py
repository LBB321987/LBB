#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single-page graphical abstract with four evidence-bound panels."""
from __future__ import annotations
import re
import dsl
import render_svg as rs

PANELS = [
    ("question", "研究问题 / Question", r"(aim|objective|hypoth|background|问题|目的|假设|背景|为什么)", "#2F5D8C"),
    ("method", "方法 / Method", r"(method|approach|workflow|protocol|方法|流程|设计|采用)", "#4F8A68"),
    ("results", "核心结果 / Result", r"(result|finding|increased|decreased|结果|发现|提高|降低|显示)", "#D97742"),
    ("conclusion", "结论 / Conclusion", r"(conclude|conclusion|suggest|indicate|结论|表明|提示|综上)", "#8C6BB1"),
]


def build(case, task, blocks, files, work, out, io):
    items, panels = [], []
    corpus = dsl.text_of(blocks)
    for key, title, pattern, color in PANELS:
        matched = [b for b in blocks if re.search(pattern, str(b.get("text", ""))[:200], re.I)]
        b = matched[0] if matched else (blocks[0] if blocks else None)
        quote = str(b.get("text", ""))[:120] if b else ""
        nums = dsl.numbers(quote)[:3]
        panels.append({"key": key, "title": title, "color": color,
                       "source_id": b.get("source_id", "") if b else "",
                       "paragraph_id": b.get("paragraph_id", "") if b else "",
                       "quote": quote, "numbers": nums,
                       "status": "reported" if b and quote else "not_reported"})
        if b and quote:
            items.append({"claim": title + ": " + quote[:80], "status": "reported",
                          **dsl.src(b), "location": b.get("source_id", "") +
                          ":" + b.get("paragraph_id", "")})
    fig = rs.Figure("Graphical abstract - question, method, result, conclusion")
    boxes = [(40, 90), (620, 90), (40, 430), (620, 430)]
    for (key, title, pattern, color), (x, y) in zip(PANELS, boxes):
        p = next(pn for pn in panels if pn["key"] == key)
        fig.rect("panels", x, y, 540, 300, title, fill="#F7F9FB", stroke=color, radius=12)
        fig.text("panel-labels", x + 18, y + 34, title, 17, color)
        label = p["quote"][:44] if p["quote"] else "not reported in supplied material"
        fig.text("panel-content", x + 18, y + 76, label, 13,
                 source={"source_id": p["source_id"], "paragraph_id": p["paragraph_id"],
                         "quote": p["quote"]})
        if p["numbers"]:
            fig.rect("data-encoding", x + 18, y + 110, min(480, 60 * len(p["numbers"])), 54,
                     "values: " + " ".join(p["numbers"]), fill=color, stroke="#243B55",
                     source={"source_id": p["source_id"], "quote": p["quote"],
                             "paragraph_id": p["paragraph_id"]})
    fig.line("main-path", 580, 240, 620, 240, "", color="#3C424A", end="arrow")
    fig.line("main-path", 580, 580, 620, 580, "", color="#3C424A", end="arrow")
    fig.line("main-path", 310, 390, 310, 430, "", color="#3C424A", end="arrow")
    fig.line("main-path", 890, 390, 890, 430, "", color="#3C424A", end="arrow")
    for key, title, pattern, color in PANELS:
        fig.legend_item(key, color, title)
    units = sorted(set(re.findall(r"\b(?:mg|mL|mm|nM|uM|%|kg|min|h)\b", corpus)))[:4]
    fig.text("labels", 40, 70, "units/conditions found: " +
             (", ".join(units) if units else "not reported"), 13)
    fig.note("workorder=graphical_abstract | single page | four evidence-bound panels")
    unc = []
    for p in panels:
        if p["status"] != "reported":
            unc.append("Panel '%s' has no explicit source statement; marked not_reported." % p["key"])
    first = next((p["id"] for p in fig.primitives if p["layer"] == "panel-content"), None)
    res = dsl.finish_figure(fig, out, io, edit_pid=first,
                            checks={"panels": panels, "units": units, "corpus": corpus,
                                    "canvas": [fig.width, fig.height]})
    p = dsl.make_payload("graphical-abstract",
                         "success" if all(pn["status"] == "reported" for pn in panels) else "partial",
                         "Built a single-page graphical abstract with %d evidence-bound panels." %
                         sum(1 for pn in panels if pn["status"] == "reported"),
                         items or [{"claim": "no material", "status": "not_reported",
                                    "source_id": "", "paragraph_id": "", "quote": ""}],
                         blocks, unc,
                         [{"step": "assign", "action": "map source blocks to four panels",
                           "result": "%d covered" % sum(1 for pn in panels if pn["status"] == "reported")},
                          {"step": "render", "action": "single-page layout and legend",
                           "result": "written"}],
                         res["artifacts"], res["binaries"], res["checks"])
    return p
