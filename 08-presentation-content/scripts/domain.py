#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audience-aware content organization with Q&A and timing plan."""
from __future__ import annotations
import re
import dsl
import render_deck as rd

ORDER_BY_AUDIENCE = [
    (r"评委|答辩|defense|committee", ["question", "methods", "results", "discussion"],
     "创新点与边界优先"),
    (r"组会|进度|progress|lab", ["methods", "results", "question", "discussion"],
     "方法与进度风险优先"),
    (r"评审|review|panel|基金", ["question", "results", "methods", "discussion"],
     "结论与证据强度优先"),
]


def strength_of(text: str) -> str:
    return "inferred" if re.search(r"可能|推测|或许|may|might|suggest|likely", text, re.I) else "reported"


def build(case, task, blocks, files, work, out, io):
    st = dsl.settings(case, task)
    audience = st["audience"]
    order, rationale = ["question", "methods", "results", "discussion"], "问题—方法—结果—结论主骨架"
    for pattern, seq, why in ORDER_BY_AUDIENCE:
        if re.search(pattern, audience, re.I):
            order, rationale = seq, why
            break
    sec = dsl.sections(blocks)
    corpus = dsl.text_of(blocks)
    deck = rd.Deck("Audience-organized academic presentation", audience,
                   st["minutes"], st["max_slides"])
    deck.template_info = st
    items, plan, timing, used_claims = [], [], [], set()
    for i, key in enumerate(order, 1):
        group = sec.get(key) or []
        b = group[0] if group else (blocks[min(i - 1, len(blocks) - 1)] if blocks else None)
        if not b:
            continue
        text = re.sub(r"\s+", " ", str(b.get("text", ""))).strip()
        sentences = dsl.sentences(text)
        claim = sentences[0][:96] if sentences else text[:96]
        used = [c for c in sentences[1:] if c[:96] not in used_claims]
        if claim in used_claims and used:
            claim = used[0][:96]
        if claim in used_claims:
            claim = "[%s] %s" % (key, claim[:88])
        used_claims.add(claim)
        ev = dsl.src(b)
        strength = strength_of(text)
        bullets = [claim, "证据定位：" + ev["source_id"] + ":" + ev["paragraph_id"],
                   "结论强度：" + strength]
        notes = ("本页只讲一个主张。开场点明与听众的关系；若被追问，回到 %s:%s 的原文短引，"
                 "不把推断当作者结论。" % (ev["source_id"], ev["paragraph_id"]))
        deck.add("第 %d 页 | %s" % (i, key), claim, bullets,
                 dsl.figure_refs(text), notes, ev, strength)
        plan.append({"slide": len(deck.slides), "section": key, "claim": claim,
                     "strength": strength, "evidence": ev,
                     "reason": rationale})
        timing.append({"slide": len(deck.slides),
                       "minutes": round(st["minutes"] / max(1, len(order)), 1)})
        items.append({"claim": claim, "status": strength, **ev,
                      "location": ev["source_id"] + ":" + ev["paragraph_id"]})
    qa = []
    qa_specs = [
        ("methods", "方法是否可复现？需要补充哪些条件？"),
        ("results", "这个数值的样本量与误差范围是什么？"),
        ("discussion", "结论的适用边界与局限是什么？"),
    ]
    for key, q in qa_specs:
        b = (sec.get(key) or [blocks[0] if blocks else None])[0]
        ev = dsl.src(b) if b else {}
        qa.append({"question": q, "backing_slide": next(
            (p["slide"] for p in plan if p["section"] == key), 1),
            "evidence": ev, "answer_scope": "only repeat what the source states; "
                                            "otherwise mark not_reported"})
    while len(deck.slides) > deck.max_slides and len(deck.slides) > 1:
        deck.slides.pop()
    extra = {
        "deck/narrative_plan.json": {"audience": audience, "rationale": rationale,
                                     "order": order, "plan": plan},
        "deck/timing_plan.json": {"minutes": st["minutes"], "slides": len(deck.slides),
                                  "rows": timing},
        "deck/qa_prep.json": {"questions": qa,
                              "coverage": ["methods", "results", "limitations"]},
    }
    res = dsl.finish_deck(deck, out, io, extra_files=extra)
    unc = list(st["assumed"])
    ideal = round(st["minutes"] / 1.5)
    if abs(len(deck.slides) - ideal) > 4:
        unc.append("Slide count and duration differ from the 1.5 min/slide heuristic; "
                   "organizer-frozen constraint takes precedence.")
    p = dsl.make_payload("presentation-content",
                         "success" if len(deck.slides) >= 4 and qa else "partial",
                         "Organized %d evidence-backed slides for audience '%s' with %d Q&A items." %
                         (len(deck.slides), audience, len(qa)),
                         items, blocks, unc,
                         [{"step": "plan", "action": "audience-adapted narrative order",
                           "result": rationale},
                          {"step": "bind", "action": "one claim + one evidence per slide",
                           "result": "%d slides" % len(deck.slides)},
                          {"step": "prepare", "action": "Q&A with backing slides",
                           "result": "%d questions" % len(qa)}],
                         res["artifacts"], res["binaries"], res["checks"])
    p["slide_count"] = len(deck.slides)
    p["audience"] = audience
    return p
