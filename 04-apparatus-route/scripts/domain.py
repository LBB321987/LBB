#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apparatus and technical route: entity-connection-step-flow IR."""
from __future__ import annotations
import re
import dsl
import render_svg as rs

STEP = re.compile(r"(?:step|步骤|第)\s*(\d+|一|二|三|四|五|六)\b|^\s*(\d+)[\.、)]\s*", re.I)
FLOW = re.compile(r"(连接|流入|经过|输出|进入|注入|收集|流向|connect|feed|pump|flow|collect|transfer)", re.I)
CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6}


def build(case, task, blocks, files, work, out, io):
    items, steps, connections, entities = [], [], [], []
    seen = set()
    for b in blocks:
        for sent in dsl.sentences(str(b.get("text", ""))):
            if not FLOW.search(sent):
                continue
            m = STEP.search(sent)
            raw = m.group(1) or m.group(2) if m else None
            order = CN.get(raw, None) or (int(raw) if raw and raw.isdigit() else len(steps) + 1)
            parts = re.split(r"\s*(?:连接|流入|经过|输出|进入|注入|收集|流向|connect|feed|pump|flow|collect|transfer|到|至|->|→)\s*",
                             sent, flags=re.I)
            names = [re.sub(r"^[^\w\u4e00-\u9fff]+|[^\w\u4e00-\u9fff]+$", "", p)[:18]
                     for p in parts if len(p.strip()) > 1][:3]
            if len(names) < 2:
                continue
            for n in names[:2]:
                if n and n not in seen:
                    seen.add(n)
                    entities.append({"name": n, "source_id": b.get("source_id", ""),
                                     "quote": sent[:160]})
            conn = {"step": order, "from": names[0], "to": names[1],
                    "flow": FLOW.search(sent).group(1),
                    "source_id": b.get("source_id", ""),
                    "paragraph_id": b.get("paragraph_id", ""),
                    "quote": sent[:160], "status": "reported",
                    "location": b.get("source_id", "") + ":" + b.get("paragraph_id", "")}
            connections.append(conn)
            steps.append({"step": order, "text": sent[:160],
                          "source_id": b.get("source_id", ""),
                          "paragraph_id": b.get("paragraph_id", "")})
            items.append({"claim": sent[:120], "status": "reported", **dsl.src(b),
                          "location": conn["location"], "quote": conn["quote"]})
    steps = sorted(steps, key=lambda s: s["step"])
    fig = rs.Figure("Experimental apparatus and technical route (source-bound)")
    pos = {}
    for i, ent in enumerate(entities[:12]):
        x, y = 60 + (i % 4) * 285, 130 + (i // 4) * 150
        pos[ent["name"]] = (x, y)
        fig.rect("apparatus", x, y, 220, 66, ent["name"],
                 fill=rs.PALETTE[i % len(rs.PALETTE)], stroke="#243B55",
                 source={"source_id": ent["source_id"], "quote": ent["quote"],
                         "paragraph_id": ""})
    for i, c in enumerate(sorted(connections, key=lambda c: c["step"])[:14]):
        a, b = pos.get(c["from"]), pos.get(c["to"])
        if not a or not b:
            continue
        fig.line("flow", a[0] + 220, a[1] + 33, b[0], b[1] + 33,
                 "step %s: %s" % (c["step"], c["flow"]),
                 color=rs.PALETTE[i % len(rs.PALETTE)], end="arrow",
                 source={"source_id": c["source_id"], "paragraph_id": c["paragraph_id"],
                         "quote": c["quote"]})
    flows = sorted({c["flow"] for c in connections}) or ["flow"]
    for i, f in enumerate(flows):
        fig.legend_item(f, rs.PALETTE[i % len(rs.PALETTE)], "material/step flow")
    fig.text("labels", 30, 70, "Stages are ordered by step numbers found in the material.", 13)
    fig.note("workorder=apparatus_and_technical_route | no invented connectors")
    unc = []
    if not connections:
        unc.append("No explicit connection/flow statements found; stage boxes only.")
    first = next((p["id"] for p in fig.primitives if p["layer"] == "apparatus"), None)
    res = dsl.finish_figure(fig, out, io, edit_pid=first,
                            checks={"steps": steps, "connections": connections,
                                    "entities": entities, "corpus": dsl.text_of(blocks),
                                    "flow_kinds": flows})
    p = dsl.make_payload("apparatus-route", "success" if connections else "partial",
                         "Parsed %d flow connections over %d ordered steps." %
                         (len(connections), len(steps)),
                         items or [{"claim": "no flow statement", "status": "not_reported",
                                    "source_id": "", "paragraph_id": "", "quote": ""}],
                         blocks, unc,
                         [{"step": "parse", "action": "entity-connection-step-flow IR",
                           "result": "%d connections" % len(connections)},
                          {"step": "render", "action": "ordered stages and flow arrows",
                           "result": "written"}],
                         res["artifacts"], res["binaries"], res["checks"])
    return p
