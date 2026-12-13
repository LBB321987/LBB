#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Source-value chart: every bar is bound to a real table row and column."""
from __future__ import annotations
import re
import dsl
import render_svg as rs


def build(case, task, blocks, files, work, out, io):
    tables = dsl.parse_tables(blocks)
    items, values = [], []
    fig = rs.Figure("Source-value chart (data-bound)")
    first_pid, first_val = None, None
    if tables:
        t = tables[0]
        col, vals = t["numeric_columns"][0]
        headers = t["headers"]
        unit = re.search(r"\(([^)]{1,12})\)|\[([^\]]{1,12})\]", " ".join(headers))
        unit_text = (unit.group(1) or unit.group(2)) if unit else ""
        labels = [r[0] if r else "row%d" % (i + 1) for i, r in enumerate(t["rows"])]
        series = headers[col] if col < len(headers) else "value"
        maxv = max([abs(v) for v in vals] + [1.0])
        base_y, chart_h = 620, 400
        fig.line("axes", 90, base_y, 1120, base_y, "x axis", color="#3C424A", width=1.5, end="none")
        fig.line("axes", 90, base_y, 90, 180, "y axis", color="#3C424A", width=1.5, end="none")
        for i, (label, v) in enumerate(zip(labels[:12], vals[:12])):
            x = 120 + i * (940 / max(1, min(12, len(vals))))
            h = chart_h * abs(v) / maxv
            quote = ", ".join(t["rows"][i])[:160]
            evidence = {"source_id": t["source_id"], "paragraph_id": t["paragraph_id"],
                        "quote": quote}
            pid = fig.bar("bars", x, base_y, min(70, 900 / max(1, min(12, len(vals))) - 12),
                          h, "%s: %s%s" % (label, v, unit_text), value=v,
                          fill=rs.PALETTE[i % len(rs.PALETTE)], source=evidence,
                          row=i + 1, col=col, unit=unit_text)
            fig.text("labels", x, base_y + 24, str(label)[:16], 12)
            items.append({"claim": "%s = %s%s" % (label, v, unit_text), "status": "reported",
                          "source_id": t["source_id"], "paragraph_id": t["paragraph_id"],
                          "location": "%s:row%d:col%d" % (t["source_id"], i + 1, col),
                          "quote": quote})
            values.append({"primitive": pid, "value": v, "row": i + 1, "col": col,
                           "unit": unit_text, "source_id": t["source_id"],
                           "quote": quote})
            if first_pid is None:
                first_pid, first_val = pid, v
        fig.text("axes", 100, 150, "y: %s%s | x: %s | source rows: %d" %
                 (series, (" (" + unit_text + ")") if unit_text else "", labels[0], len(vals)), 14)
        fig.legend_item(series, rs.PALETTE[0], "bar height encodes source value")
        fig.note("workorder=source_value_chart | value-to-primitive binding | no computed statistics")
    else:
        fig.text("labels", 60, 120, "No numeric source table found in the supplied material.", 18)
        fig.note("workorder=source_value_chart | honest partial: no source table")
    unc = []
    if not tables:
        unc.append("No CSV/TSV-style numeric table was found; no chart values were invented.")
    new_value = (first_val * 1.2) if first_val is not None else None
    res = dsl.finish_figure(fig, out, io, edit_pid=first_pid, edit_value=new_value,
                            checks={"tables": len(tables), "values": values,
                                    "corpus": dsl.text_of(blocks),
                                    "headers": tables[0]["headers"] if tables else []})
    p = dsl.make_payload("data-chart", "success" if tables else "partial",
                         "Mapped %d source values to editable bars." % len(values),
                         items or [{"claim": "no numeric table", "status": "not_reported",
                                    "source_id": "", "paragraph_id": "", "quote": ""}],
                         blocks, unc,
                         [{"step": "parse", "action": "identify numeric columns in real tables",
                           "result": "%d tables" % len(tables)},
                          {"step": "bind", "action": "bind each value to one bar primitive",
                           "result": "%d bars" % len(values)}],
                         res["artifacts"], res["binaries"], res["checks"])
    return p
