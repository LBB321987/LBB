#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deck generation plus a real localized edit with version diff proof."""
from __future__ import annotations
import copy
import re
import dsl
import render_deck as rd


def build(case, task, blocks, files, work, out, io):
    st = dsl.settings(case, task)
    corpus = dsl.text_of(blocks)
    deck = rd.Deck("Academic presentation - editable v1", st["audience"],
                   st["minutes"], st["max_slides"])
    deck.template_info = st
    items = []
    deck.add("封面 | 生成与编辑演示", "同一材料生成 v1 与局部修订 v2",
             ["来源：" + ", ".join(f.get("path", "") for f in (files or [])[:2])],
             notes="说明本稿只做一次局部编辑，其他页保持不变。",
             evidence=dsl.src(blocks[0]) if blocks else {})
    for i, b in enumerate(blocks[:max(1, min(6, st["max_slides"] - 3))]):
        sents = dsl.sentences(str(b.get("text", "")))[:3]
        bullets = [s[:92] for s in sents] or [
            re.sub(r"\s+", " ", str(b.get("text", "")))[:92]]
        ev = dsl.src(b)
        deck.add("要点 %d | %s" % (i + 2, str(b.get("source_id", ""))[:24]),
                 bullets[0], bullets, dsl.figure_refs(str(b.get("text", ""))),
                 "讲述要点：%s；追问时回到 %s:%s。" %
                 (bullets[0][:40], ev["source_id"], ev["paragraph_id"]),
                 ev, "reported")
        items.append({"claim": bullets[0], "status": "reported", **ev,
                      "location": ev["source_id"] + ":" + ev["paragraph_id"]})
    deck.add("结论与版本说明", "本稿保留逐页版本记录",
             ["v1: 初始生成", "v2: 仅修改一页的一条要点", "diff: deck/version_diff.json"],
             notes="说明版本差异文件的位置与用途。",
             evidence=dsl.src(blocks[-1]) if blocks else {})
    while len(deck.slides) > deck.max_slides and len(deck.slides) > 2:
        deck.slides.pop(-2)
    m = re.search(r"(?:slide|页|page)\s*(\d+)", str(task or ""), re.I)
    target = int(m.group(1)) if m else 2
    target = max(1, min(target, len(deck.slides)))
    v2 = copy.deepcopy(deck)
    slide = v2.slides[target - 1]
    old = slide["bullets"][0] if slide["bullets"] else ""
    new = (old[:60] + " | 已按局部修订补充来源定位：" +
           (slide["evidence"].get("source_id", "") or "not_reported"))
    if slide["bullets"]:
        slide["bullets"][0] = new
    else:
        slide["bullets"] = [new]
    slide["notes"] = slide["notes"] + " 本页为 v2 局部修订页。"
    extra = {
        "deck/edit_instruction.json": {
            "target_slide": target, "old_bullet": old, "new_bullet": new,
            "reason": "one localized edit requested by the task; all other slides unchanged",
            "source": "task.md" if m else "default slide 2 (task did not name a slide)"},
    }
    res = dsl.finish_deck(deck, out, io, extra_files=extra, v2=v2)
    diff = res["checks"].get("version_diff") or {}
    changed = diff.get("changed_slides") or []
    unc = list(st["assumed"])
    if not m:
        unc.append("task.md did not name a slide; the edit defaults to slide 2 and is recorded.")
    if changed != [target]:
        unc.append("version diff did not isolate the target slide; inspect deck/version_diff.json.")
    status = "success" if changed == [target] else "partial"
    p = dsl.make_payload("ppt-generation-edit", status,
                         "Generated %d editable slides and applied one localized edit." % len(deck.slides),
                         items, blocks, unc,
                         [{"step": "generate", "action": "slot-constrained v1 deck",
                           "result": "%d slides" % len(deck.slides)},
                          {"step": "edit", "action": "localized edit on slide %d" % target,
                           "result": "v2 + per-slide diff"}],
                         res["artifacts"], res["binaries"], res["checks"])
    p["slide_count"] = len(deck.slides)
    p["target_slide"] = target
    return p
