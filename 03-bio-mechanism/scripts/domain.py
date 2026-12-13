#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Biological mechanism/pathway diagram with semantic arrow ends."""
from __future__ import annotations
import re
import dsl
import render_svg as rs

ACT = {"激活": "activation", "磷酸化": "modification", "修饰": "modification",
       "结合": "binding", "转运": "transport", "诱导": "activation",
       "activates": "activation", "phosphorylates": "modification",
       "binds": "binding", "translocates": "transport"}
INH = {"抑制": "inhibition", "阻断": "inhibition", "inhibits": "inhibition",
       "suppresses": "inhibition", "blocks": "inhibition"}
ENTITY = re.compile(r"([A-Za-z][A-Za-z0-9\-]{1,14}|[\u4e00-\u9fff]{2,10}(?:蛋白|基因|受体|酶|复合物|细胞|通路))")
COMPART = [("extracellular", r"胞外|extracellular|outside"),
           ("membrane", r"跨膜|膜|membrane|receptor"),
           ("cytoplasm", r"胞质|细胞质|cytoplasm|cytosol"),
           ("nucleus", r"细胞核|核内|nucleus|nuclear")]


def build(case, task, blocks, files, work, out, io):
    items, edges, entities = [], [], []
    seen = set()
    for b in blocks:
        text = str(b.get("text", ""))
        for sent in dsl.sentences(text):
            rel = None
            for k, v in list(ACT.items()) + list(INH.items()):
                if k.lower() in sent.lower():
                    rel = (k, v, "inhibition" if v == "inhibition" else "activation")
                    break
            if not rel:
                continue
            names = [n for n in ENTITY.findall(sent) if len(n) > 1][:3]
            if len(names) < 2:
                continue
            comp = "cytoplasm"
            for cname, pattern in COMPART:
                if re.search(pattern, sent, re.I):
                    comp = cname
                    break
            for n in names[:2]:
                if n not in seen:
                    seen.add(n)
                    entities.append({"name": n, "compartment": comp,
                                     "source_id": b.get("source_id", ""),
                                     "paragraph_id": b.get("paragraph_id", ""),
                                     "quote": sent[:160]})
            edges.append({"source": names[0], "target": names[1], "relation": rel[0],
                          "kind": rel[1], "semantic": rel[2], "compartment": comp,
                          "source_id": b.get("source_id", ""),
                          "paragraph_id": b.get("paragraph_id", ""),
                          "quote": sent[:160],
                          "location": b.get("source_id", "") + ":" + b.get("paragraph_id", ""),
                          "status": "reported"})
            items.append({"claim": sent[:120], "status": "reported", **dsl.src(b),
                          "location": edges[-1]["location"], "quote": sent[:160]})
    fig = rs.Figure("Biological mechanism / pathway (source-bound)")
    band_y = {"extracellular": 120, "membrane": 250, "cytoplasm": 380, "nucleus": 510}
    for name, y in band_y.items():
        fig.rect("compartments", 30, y, 1140, 100, name, fill="#F4F7FA",
                 stroke="#D8DEE6", radius=10)
    pos = {}
    for i, ent in enumerate(entities[:12]):
        y = band_y.get(ent["compartment"], 380)
        x = 70 + (i % 5) * 225
        pos[ent["name"]] = (x, y + 22)
        fig.rect("entities", x, y + 22, 180, 56, ent["name"],
                 fill=rs.PALETTE[i % len(rs.PALETTE)], stroke="#243B55",
                 source={"source_id": ent["source_id"],
                         "paragraph_id": ent["paragraph_id"], "quote": ent["quote"]})
    for i, e in enumerate(edges[:14]):
        a, c = pos.get(e["source"]), pos.get(e["target"])
        if not a or not c:
            continue
        end = "inhibit" if e["kind"] == "inhibition" else "arrow"
        fig.line("interactions", a[0] + 180, a[1] + 28, c[0], c[1] + 28,
                 e["relation"], color="#9C4B4B" if end == "inhibit" else "#2F5D8C",
                 end=end, source={"source_id": e["source_id"],
                                  "paragraph_id": e["paragraph_id"], "quote": e["quote"]})
    kinds = sorted({e["kind"] for e in edges}) or ["activation"]
    for i, k in enumerate(kinds):
        fig.legend_item(k, "#9C4B4B" if k == "inhibition" else rs.PALETTE[i],
                        "T-bar" if k == "inhibition" else "arrow")
    fig.note("workorder=biological_mechanism_pathway | entity types kept distinct")
    unc = []
    if not edges:
        unc.append("No explicit interaction sentences found; entity/compartment bands only.")
    first = next((p["id"] for p in fig.primitives if p["kind"] == "rect" and p["layer"] == "entities"), None)
    res = dsl.finish_figure(fig, out, io, edit_pid=first,
                            checks={"edges": edges, "entities": entities,
                                    "corpus": dsl.text_of(blocks),
                                    "relation_kinds": kinds})
    p = dsl.make_payload("bio-mechanism", "success" if edges else "partial",
                         "Drew %d source-bound interactions across %d compartments." %
                         (len(edges), len({e["compartment"] for e in edges})),
                         items or [{"claim": "no interaction found", "status": "not_reported",
                                    "source_id": "", "paragraph_id": "", "quote": ""}],
                         blocks, unc,
                         [{"step": "extract", "action": "entity/relation/compartment parsing",
                           "result": "%d interactions" % len(edges)},
                          {"step": "render", "action": "semantic arrow ends and legend",
                           "result": "written"}],
                         res["artifacts"], res["binaries"], res["checks"])
    return p
