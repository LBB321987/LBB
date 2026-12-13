#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Paper to academic deck: one claim per page, bound to real paper evidence."""
from __future__ import annotations
import re
import dsl
import render_deck as rd

ORDER = [("question", "研究问题", "Why this study"),
         ("methods", "方法", "What was done"),
         ("results", "结果", "What was found"),
         ("discussion", "讨论与边界", "What it means")]


def build(case, task, blocks, files, work, out, io):
    st = dsl.settings(case, task)
    sec = dsl.sections(blocks)
    corpus = dsl.text_of(blocks)
    all_refs = dsl.figure_refs(corpus)
    deck = rd.Deck("Paper to academic presentation", st["audience"],
                   st["minutes"], st["max_slides"])
    deck.template_info = st
    items, section_map = [], []
    deck.add("封面 | " + (case.get("title") or "Supplied research material"),
             "从真实论文材料生成的可讲稿", ["来源材料：" + ", ".join(
                 f.get("path", "") for f in (files or [])[:3]) or "见 /input"],
             figure_refs=[], notes="开场说明本次汇报只使用给定材料，不补充材料外结论。",
             evidence=dsl.src(blocks[0]) if blocks else {}, strength="reported")
    for key, title, cue in ORDER:
        group = sec.get(key) or []
        b = group[0] if group else (blocks[0] if blocks else None)
        if not b:
            continue
        sentences = dsl.sentences(str(b.get("text", "")))[:3]
        bullets = [s[:96] for s in sentences] or [re.sub(r"\s+", " ", str(b.get("text", "")))[:96]]
        refs = dsl.figure_refs(str(b.get("text", "")))
        evidence = dsl.src(b)
        notes = ("讲述顺序：%s。若被追问数字或图表出处，回到 %s:%s；"
                 "不补充页面以外的结论。" % (cue, evidence["source_id"], evidence["paragraph_id"]))
        deck.add(title, bullets[0], bullets, refs, notes, evidence, "reported")
        section_map.append({"section": key, "slide": len(deck.slides),
                            "source_id": evidence["source_id"],
                            "paragraph_id": evidence["paragraph_id"],
                            "figure_refs": refs})
        items.append({"claim": bullets[0], "status": "reported", **evidence,
                      "location": evidence["source_id"] + ":" + evidence["paragraph_id"]})
    if all_refs:
        deck.add("图表索引与备用页", "本材料出现的图表编号",
                 ["Figure/Table " + r for r in all_refs[:6]], all_refs,
                 "备用页：被问及具体图表时按编号回到原文定位。",
                 dsl.src(blocks[0]) if blocks else {}, "reported")
    while len(deck.slides) > deck.max_slides and len(deck.slides) > 1:
        deck.slides.pop()
    extra = {
        "deck/section_map.json": section_map,
        "deck/figure_index.json": {"references": all_refs,
                                   "source": "extracted from real material only"},
    }
    res = dsl.finish_deck(deck, out, io, extra_files=extra)
    unc = list(st["assumed"])
    if not all_refs:
        unc.append("No figure/table numbers were found in the supplied material.")
    if len(deck.slides) < 4:
        unc.append("Fewer than four source sections were identifiable; page count reduced.")
    p = dsl.make_payload("paper-to-ppt", "success" if len(deck.slides) >= 4 else "partial",
                         "Rewrote %d source sections into %d evidence-linked slides." %
                         (len(section_map), len(deck.slides)),
                         items, blocks, unc,
                         [{"step": "locate", "action": "section and figure-number indexing",
                           "result": "%d refs" % len(all_refs)},
                          {"step": "compose", "action": "page-level claim + evidence binding",
                           "result": "%d slides" % len(deck.slides)}],
                         res["artifacts"], res["binaries"], res["checks"])
    p["slide_count"] = len(deck.slides)
    return p
