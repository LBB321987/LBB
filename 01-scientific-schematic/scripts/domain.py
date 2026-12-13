#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Editable relationship schematic: source-bound entities, edges and layers."""
from __future__ import annotations
import re
import dsl
import render_svg as rs

REL = {
    "激活": "activation", "促进": "activation", "导致": "causal", "调控": "regulation",
    "包含": "containment", "连接": "connection", "结合": "binding",
    "activates": "activation", "promotes": "activation", "causes": "causal",
    "regulates": "regulation", "contains": "containment", "binds": "binding",
    "inhibits": "inhibition", "suppresses": "inhibition", "抑制": "inhibition",
}
RX = re.compile(r"([\w\u4e00-\u9fff\-]{2,18})\s*(" + "|".join(REL) +
                r")\s*([\w\u4e00-\u9fff\-]{2,18})", re.I)


def build(case, task, blocks, files, work, out, io):
    items, edges = [], []
    seen = set()
    for b in blocks:
        for m in RX.finditer(str(b.get("text", ""))):
            a, rel, c = m.group(1).strip(), m.group(2), m.group(3).strip()
            if len(a) < 2 or len(c) < 2:
                continue
            kind = REL.get(rel.lower(), REL.get(rel, "connection"))
            e = {"source": a, "target": c, "relation": rel, "kind": kind,
                 "source_id": b.get("source_id", ""),
                 "paragraph_id": b.get("paragraph_id", ""),
                 "quote": m.group(0)[:160], "location": b.get("source_id", "") +
                 ":" + b.get("paragraph_id", ""), "status": "reported"}
            edges.append(e)
            for name in (a, c):
                if name not in seen:
                    seen.add(name)
                    items.append({"claim": "entity: " + name, "status": "reported", **dsl.src(b),
                                  "location": e["location"]})
            items.append({"claim": "%s %s %s" % (a, rel, c), "status": "reported",
                          **dsl.src(b), "location": e["location"], "quote": e["quote"]})
    fig = rs.Figure("Relationship schematic (source-bound)")
    positions = {}
    for i, name in enumerate(list(seen)[:12]):
        col, row = i % 4, i // 4
        x, y = 70 + col * 285, 110 + row * 170
        positions[name] = (x, y)
        e = next((it for it in items if it["claim"] == "entity: " + name), {})
        fig.rect("entities", x, y, 210, 68, name,
                 fill=rs.PALETTE[i % len(rs.PALETTE)], stroke="#243B55",
                 source={"source_id": e.get("source_id", ""),
                         "paragraph_id": e.get("paragraph_id", ""),
                         "quote": e.get("quote", "")})
    for i, e in enumerate(edges[:16]):
        a, c = positions.get(e["source"]), positions.get(e["target"])
        if not a or not c:
            continue
        x1, y1, x2, y2 = a[0] + 210, a[1] + 34, c[0], c[1] + 34
        end = "arrow" if e["kind"] in {"activation", "causal"} else (
            "inhibit" if e["kind"] == "inhibition" else "none")
        fig.line("relations", x1, y1, x2, y2, e["relation"],
                 color=rs.PALETTE[i % len(rs.PALETTE)], width=2.0, end=end,
                 source={"source_id": e["source_id"],
                         "paragraph_id": e["paragraph_id"], "quote": e["quote"]})
    kinds = sorted({e["kind"] for e in edges}) or ["activation"]
    for i, k in enumerate(kinds):
        fig.legend_item(k, rs.PALETTE[i % len(rs.PALETTE)],
                        "arrow" if k in {"activation", "causal"} else
                        ("T-bar" if k == "inhibition" else "plain line"))
    fig.text("labels", 30, 70, "Entities and relations are taken verbatim from the supplied material.", 13)
    fig.note("workorder=editable_relationship_schematic | source-bound | no invented entities")
    unc = []
    if not edges:
        unc.append("No explicit relation statements were found; only entity-level structure is shown.")
    first = next((p["id"] for p in fig.primitives if p["kind"] == "rect"), None)
    res = dsl.finish_figure(fig, out, io, edit_pid=first,
                            checks={"entities": list(seen), "edges": edges,
                                    "relation_kinds": kinds,
                                    "corpus": dsl.text_of(blocks)})
    p = dsl.make_payload("scientific-schematic",
                         "success" if edges else "partial",
                         "Built a layered editable schematic from %d source statements." % len(edges),
                         items or [{"claim": "no relation found", "status": "not_reported",
                                    "source_id": "", "paragraph_id": "", "quote": ""}],
                         blocks, unc,
                         [{"step": "extract", "action": "relation-verb entity/edge extraction",
                           "result": "%d edges" % len(edges)},
                          {"step": "render", "action": "layered SVG + PNG + PDF + redraw",
                           "result": "written"}],
                         res["artifacts"], res["binaries"], res["checks"])
    return p
