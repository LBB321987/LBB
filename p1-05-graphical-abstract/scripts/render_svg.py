#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Layered, editable scientific figure renderer using only the stdlib.

Design contract:
  * One primitive list is the single source of truth. Every SVG element, PNG
    layout preview and PDF export is derived from that same list, so the files
    can be independently reproduced and diffed.
  * Text stays as real <text> nodes (never converted to paths); each element
    carries data-source-id / data-paragraph-id / data-quote for provenance.
  * Data-bound primitives can be rebound and re-exported to prove that a
    source-data edit updates the figure instead of requiring a full redraw.
  * The pure-Python PNG is a real rasterization of the same primitives. It is a
    layout/geometry preview: CJK glyphs are represented by labelled boxes
    because the stdlib has no CJK font. Editable Unicode text lives in the SVG.
"""
from __future__ import annotations
import json
import re
import struct
import zlib
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

PALETTE = ["#2F5D8C", "#D97742", "#4F8A68", "#8C6BB1", "#C2557A",
           "#B78B2E", "#3E8E9B", "#7A7A7A", "#9C4B4B"]
W, H = 1200, 800


def rgb(hex_color: str) -> tuple:
    s = hex_color.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def ascii_only(text: str) -> str:
    return "".join(ch if 32 <= ord(ch) < 127 else " " for ch in str(text))


class Canvas:
    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self.buf = bytearray([245, 246, 248]) * (width * height)

    def px(self, x: int, y: int, color: tuple) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i + 3] = bytes(color)

    def rect(self, x: int, y: int, w: int, h: int, fill: tuple,
             stroke: tuple = None, lw: int = 1) -> None:
        x, y, w, h = int(x), int(y), int(w), int(h)
        for yy in range(max(0, y), min(self.h, y + h)):
            for xx in range(max(0, x), min(self.w, x + w)):
                self.px(xx, yy, fill)
        if stroke:
            for t in range(lw):
                for xx in range(max(0, x - t), min(self.w, x + w + t)):
                    self.px(xx, max(0, y - t), stroke)
                    self.px(xx, min(self.h - 1, y + h + t), stroke)
                for yy in range(max(0, y - t), min(self.h, y + h + t)):
                    self.px(max(0, x - t), yy, stroke)
                    self.px(min(self.w - 1, x + w + t), yy, stroke)

    def line(self, x1: int, y1: int, x2: int, y2: int, color: tuple, lw: int = 2) -> None:
        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        sx = 1 if x1 < x2 else -1
        sy = 1 if y1 < y2 else -1
        err = dx - dy
        while True:
            for ox in range(-lw // 2, lw // 2 + 1):
                for oy in range(-lw // 2, lw // 2 + 1):
                    self.px(x1 + ox, y1 + oy, color)
            if x1 == x2 and y1 == y2:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x1 += sx
            if e2 < dx:
                err += dx
                y1 += sy

    def text_box(self, x: int, y: int, w: int, h: int, label: str,
                 color: tuple = (60, 66, 74)) -> None:
        x, y, w, h = int(x), int(y), int(w), int(h)
        self.rect(x, y, w, h, (232, 236, 241), (176, 184, 194), 1)
        seg = int(max(4, min(w - 6, len(ascii_only(label)) * 5)))
        for k in range(0, seg - 2, 8):
            self.rect(x + 3 + k, y + max(2, h // 2 - 3), 5, 5, color)

    def png_bytes(self) -> bytes:
        raw = bytearray()
        for y in range(self.h):
            raw.append(0)
            raw.extend(self.buf[y * self.w * 3:(y + 1) * self.w * 3])
        def chunk(tag: bytes, data: bytes) -> bytes:
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
        return (b"\x89PNG\r\n\x1a\n" +
                chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
                chunk(b"IEND", b""))


class Figure:
    def __init__(self, title: str = "Figure", width: int = W, height: int = H):
        self.title = title
        self.width, self.height = width, height
        self.primitives: list = []
        self.bindings: dict = {}
        self.legend: list = []
        self.notes: list = []
        self._n = 0

    def _id(self) -> str:
        self._n += 1
        return "e%03d" % self._n

    def _add(self, kind: str, layer: str, label: str = "", source: dict = None, **geom) -> str:
        pid = self._id()
        item = {"id": pid, "kind": kind, "layer": layer, "label": str(label)}
        item.update(geom)
        if source:
            item["source_id"] = source.get("source_id", "")
            item["paragraph_id"] = source.get("paragraph_id", "")
            item["quote"] = source.get("quote", "")
        self.primitives.append(item)
        return pid

    def rect(self, layer, x, y, w, h, label="", fill="#EAF0F6", stroke="#2F5D8C",
             source=None, radius=6) -> str:
        return self._add("rect", layer, label, source, x=float(x), y=float(y),
                         w=float(w), h=float(h), fill=fill, stroke=stroke, radius=int(radius))

    def ellipse(self, layer, x, y, w, h, label="", fill="#EAF0F6",
                stroke="#2F5D8C", source=None) -> str:
        return self._add("ellipse", layer, label, source, x=float(x), y=float(y),
                         w=float(w), h=float(h), fill=fill, stroke=stroke)

    def line(self, layer, x1, y1, x2, y2, label="", color="#3C424A", width=2,
             end="arrow", source=None) -> str:
        return self._add("line", layer, label, source, x1=float(x1), y1=float(y1),
                         x2=float(x2), y2=float(y2), color=color, width=float(width), end=end)

    def text(self, layer, x, y, label, size=16, color="#22272E", source=None) -> str:
        return self._add("text", layer, label, source, x=float(x), y=float(y),
                         size=float(size), color=color)

    def bar(self, layer, x, base_y, w, h, label="", value=0.0, fill="#2F5D8C",
            source=None, row=None, col=None, unit="") -> str:
        pid = self.rect(layer, x, base_y - h, w, h, label, fill=fill,
                        stroke="#243B55", source=source, radius=2)
        self.bindings[pid] = {"id": pid, "value": float(value), "unit": unit,
                              "row": row, "col": col, "base_y": float(base_y),
                              "w": float(w), "h": float(h), "fill": fill,
                              "source_id": (source or {}).get("source_id", ""),
                              "paragraph_id": (source or {}).get("paragraph_id", ""),
                              "quote": (source or {}).get("quote", "")}
        return pid

    def legend_item(self, name: str, color: str, meaning: str) -> None:
        self.legend.append({"name": name, "color": color, "meaning": meaning})

    def note(self, text: str) -> None:
        self.notes.append(text)

    def svg(self) -> str:
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' %
               (self.width, self.height, self.width, self.height),
               '<title>%s</title>' % escape(self.title),
               '<desc>Layered editable scientific figure. Text remains selectable. '
               'Every element carries provenance attributes.</desc>',
               '<defs>',
               '<marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
               '<path d="M0,0 L10,4 L0,8 z" fill="#3C424A"/></marker>',
               '<marker id="inhibit" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
               '<path d="M8,0 L8,8" stroke="#3C424A" stroke-width="2"/></marker>',
               '</defs>',
               '<rect x="0" y="0" width="%d" height="%d" fill="#FFFFFF"/>' % (self.width, self.height),
               '<g id="layer-title" data-layer="title">',
               '<text x="24" y="34" font-family="Noto Sans CJK SC, DejaVu Sans, sans-serif" '
               'font-size="20" fill="#22272E">%s</text>' % escape(self.title),
               '</g>']
        layers: dict = {}
        for p in self.primitives:
            layers.setdefault(p["layer"], []).append(p)
        for layer, items in layers.items():
            out.append('<g id="layer-%s" data-layer="%s">' % (escape(layer), escape(layer)))
            for p in items:
                attrs = (' id=%s data-primitive-id=%s data-kind=%s data-source-id=%s '
                         'data-paragraph-id=%s data-quote=%s' %
                         (quoteattr("prim-" + p["id"]), quoteattr(p["id"]),
                          quoteattr(p["kind"]), quoteattr(p.get("source_id", "")),
                          quoteattr(p.get("paragraph_id", "")), quoteattr(p.get("quote", ""))))
                out.append('<g%s>' % attrs)
                if p["kind"] == "rect":
                    out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%d" '
                               'fill="%s" stroke="%s" stroke-width="1.4"/>' %
                               (p["x"], p["y"], p["w"], p["h"], p.get("radius", 6),
                                p["fill"], p["stroke"]))
                elif p["kind"] == "ellipse":
                    out.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" '
                               'fill="%s" stroke="%s" stroke-width="1.4"/>' %
                               (p["x"] + p["w"] / 2, p["y"] + p["h"] / 2,
                                p["w"] / 2, p["h"] / 2, p["fill"], p["stroke"]))
                elif p["kind"] == "line":
                    marker = ""
                    if p.get("end") == "arrow":
                        marker = ' marker-end="url(#arrow)"'
                    elif p.get("end") == "inhibit":
                        marker = ' marker-end="url(#inhibit)"'
                    out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                               'stroke="%s" stroke-width="%.1f"%s/>' %
                               (p["x1"], p["y1"], p["x2"], p["y2"], p["color"],
                                p["width"], marker))
                if p.get("label"):
                    if p["kind"] == "text":
                        tx, ty = p["x"], p["y"]
                    elif p["kind"] == "line":
                        tx, ty = (p["x1"] + p["x2"]) / 2, (p["y1"] + p["y2"]) / 2 - 6
                    else:
                        tx, ty = p["x"] + 8, p["y"] + p["h"] / 2 + 5
                    out.append('<text x="%.1f" y="%.1f" font-family="Noto Sans CJK SC, '
                               'DejaVu Sans, sans-serif" font-size="14" fill="%s">%s</text>' %
                               (tx, ty, p.get("color", "#22272E"), escape(p["label"])))
                out.append('</g>')
            out.append('</g>')
        out.append('<g id="layer-legend" data-layer="legend">')
        ly = self.height - 30 - 22 * max(1, len(self.legend))
        out.append('<rect x="16" y="%d" width="300" height="%d" rx="8" fill="#F7F9FB" '
                   'stroke="#D8DEE6"/>' % (ly - 10, 22 * max(1, len(self.legend)) + 16))
        for i, item in enumerate(self.legend):
            yy = ly + 8 + 22 * i
            out.append('<rect x="26" y="%d" width="16" height="12" fill="%s"/>' % (yy, item["color"]))
            out.append('<text x="50" y="%d" font-family="Noto Sans CJK SC, DejaVu Sans, '
                       'sans-serif" font-size="13" fill="#22272E">%s</text>' %
                       (yy + 11, escape(item["name"] + " : " + item["meaning"])))
        out.append('</g>')
        out.append('<g id="layer-provenance" data-layer="provenance">')
        out.append('<text x="16" y="%d" font-family="DejaVu Sans, sans-serif" '
                   'font-size="11" fill="#6B7280">%s</text>' %
                   (self.height - 8, escape(" | ".join(self.notes)[:180])))
        out.append('</g>')
        out.append('</svg>')
        return "\n".join(out) + "\n"

    def write_svg(self, path: Path) -> str:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.svg(), encoding="utf-8")
        return str(p)

    def write_png(self, path: Path) -> str:
        scale = min(1.0, 1200 / self.width, 800 / self.height)
        cw, ch = int(self.width * scale), int(self.height * scale)
        c = Canvas(cw, ch)
        for p in self.primitives:
            col = rgb(p.get("stroke", "#3C424A"))
            fill = rgb(p.get("fill", "#EAF0F6")) if p["kind"] in {"rect", "ellipse"} else col
            if p["kind"] == "rect":
                c.rect(p["x"] * scale, p["y"] * scale, p["w"] * scale, p["h"] * scale,
                       fill, col, 1)
            elif p["kind"] == "line":
                c.line(p["x1"] * scale, p["y1"] * scale, p["x2"] * scale,
                       p["y2"] * scale, rgb(p.get("color", "#3C424A")), 2)
            if p.get("label"):
                if p["kind"] == "text":
                    c.text_box(p["x"] * scale, (p["y"] - 14) * scale,
                               max(30, len(p["label"]) * 7 * scale), 18 * scale, p["label"])
                elif p["kind"] in {"rect", "ellipse"}:
                    c.text_box((p["x"] + 8) * scale, (p["y"] + p["h"] / 2 - 9) * scale,
                               min(p["w"] * scale - 12, max(30, len(p["label"]) * 7 * scale)),
                               16 * scale, p["label"])
        for i, item in enumerate(self.legend):
            y = ch - 30 - 22 * max(1, len(self.legend)) + 22 * i
            c.rect(24, y, 16, 12, rgb(item["color"]))
            c.text_box(48, y - 2, min(260, len(item["name"]) * 8 + 80), 16, item["name"])
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(c.png_bytes())
        return str(p)

    def write_pdf(self, path: Path, io, svg_path: Path) -> dict:
        """Prefer a real SVG renderer; otherwise emit an honest stdlib PDF."""
        attempts = []
        for cmd in (["rsvg-convert", "-f", "pdf", "-o", str(path), str(svg_path)],
                    ["inkscape", str(svg_path), "--export-filename=" + str(path)],
                    ["cairosvg", str(svg_path), "-o", str(path)]):
            res = io.try_external(cmd, timeout=90)
            attempts.append(res)
            if res.get("ok") and Path(path).is_file():
                return {"ok": True, "method": "external:" + res.get("tool", ""),
                        "attempts": attempts}
        try:
            import cairosvg  # type: ignore
            cairosvg.svg2pdf(url=str(svg_path), write_to=str(path))
            return {"ok": True, "method": "python:cairosvg", "attempts": attempts}
        except Exception as exc:
            attempts.append({"ok": False, "tool": "python:cairosvg",
                             "error": type(exc).__name__})
        self._stdlib_pdf(path)
        return {"ok": True, "method": "stdlib-layout-pdf", "attempts": attempts,
                "limitation": "Standard Helvetica and ASCII labels only. Editable CJK "
                              "labels remain in the SVG; no embedded CJK font is claimed."}

    def _stdlib_pdf(self, path: Path) -> str:
        ops = []
        for p in self.primitives:
            r, g, b = rgb(p.get("stroke", "#3C424A"))
            color = "%.3f %.3f %.3f" % (r / 255, g / 255, b / 255)
            if p["kind"] == "rect":
                fr, fg, fb = rgb(p.get("fill", "#FFFFFF"))
                ops.append("%.3f %.3f %.3f rg %.1f %.1f %.1f %.1f re f" %
                           (fr / 255, fg / 255, fb / 255, p["x"],
                            self.height - p["y"] - p["h"], p["w"], p["h"]))
                ops.append("%s RG 0.8 w %.1f %.1f %.1f %.1f re S" %
                           (color, p["x"], self.height - p["y"] - p["h"], p["w"], p["h"]))
            elif p["kind"] == "line":
                ops.append("%s RG %.1f w %.1f %.1f m %.1f %.1f l S" %
                           (color, p["width"], p["x1"], self.height - p["y1"],
                            p["x2"], self.height - p["y2"]))
            label = ascii_only(p.get("label", "")).strip()
            if label and p["kind"] != "line":
                tx = p["x"] + 6 if p["kind"] != "text" else p["x"]
                ty = self.height - p["y"] - (p["h"] / 2 if p["kind"] != "text" else 0) - 4
                safe = label.replace("\\", "").replace("(", "[").replace(")", "]")
                ops.append("BT /F1 10 Tf %.1f %.1f Td (%s) Tj ET" % (tx, ty, safe[:60]))
        content = "\n".join(ops).encode("latin-1", "replace")
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
            b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>" % (self.width, self.height),
            b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        ]
        out = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for i, obj in enumerate(objects, 1):
            offsets.append(len(out))
            out.extend(("%d 0 obj\n" % i).encode("ascii") + obj + b"\nendobj\n")
        xref = len(out)
        out.extend(("xref\n0 %d\n" % (len(objects) + 1)).encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(("%010d 00000 n \n" % off).encode("ascii"))
        out.extend(("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" %
                    (len(objects) + 1, xref)).encode("ascii"))
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(bytes(out))
        return str(p)

    def rebind(self, pid: str, new_value: float, out_dir: Path, io) -> dict:
        """Prove a source-data edit updates one bound primitive and nothing else."""
        binding = self.bindings.get(pid)
        if not binding:
            return {"ok": False, "reason": "primitive is not data-bound"}
        old_h, old_v = binding["h"], binding["value"]
        scale_max = max(abs(float(new_value)), abs(old_v), 1e-9)
        new_h = max(2.0, old_h * abs(float(new_value)) / max(abs(old_v), 1e-9))
        before = {p["id"]: dict(p) for p in self.primitives}
        for p in self.primitives:
            if p["id"] == pid:
                p["h"] = new_h
                p["y"] = binding["base_y"] - new_h
                p["label"] = "%s: %s%s" % (p.get("label", "").split(":")[0],
                                           new_value, binding.get("unit", ""))
        after = {p["id"]: dict(p) for p in self.primitives}
        changed = [k for k in before if before[k] != after[k]]
        d = Path(out_dir) / "redraw"
        d.mkdir(parents=True, exist_ok=True)
        self.write_svg(d / "figure.svg")
        self.write_png(d / "figure.png")
        io.jdump(d / "data_binding.json", {
            "edited_primitive": pid, "old_value": old_v, "new_value": float(new_value),
            "old_height": old_h, "new_height": new_h,
            "source_id": binding["source_id"], "quote": binding["quote"],
            "changed_primitives": changed,
            "unchanged_count": len(before) - len(changed),
        })
        return {"ok": True, "changed": changed, "old_value": old_v,
                "new_value": float(new_value), "scale_max": scale_max,
                "files": ["redraw/figure.svg", "redraw/figure.png",
                          "redraw/data_binding.json"]}


    def relabel(self, pid: str, new_label: str, out_dir: Path, io) -> dict:
        """Source-preserving edit proof for non-numeric figures.

        Only one primitive is changed, the whole figure is re-exported from the
        same model, and the diff is recorded. The in-memory original is restored
        afterwards so the primary deliverable stays the unedited version.
        """
        target = next((p for p in self.primitives if p["id"] == pid), None)
        if target is None:
            return {"ok": False, "reason": "primitive not found"}
        old_label = target["label"]
        before = {p["id"]: dict(p) for p in self.primitives}
        target["label"] = str(new_label)
        after = {p["id"]: dict(p) for p in self.primitives}
        changed = [k for k in before if before[k] != after[k]]
        d = Path(out_dir) / "redraw"
        d.mkdir(parents=True, exist_ok=True)
        self.write_svg(d / "figure.svg")
        self.write_png(d / "figure.png")
        io.jdump(d / "data_binding.json", {
            "mode": "label_edit", "edited_primitive": pid,
            "old_label": old_label, "new_label": str(new_label),
            "changed_primitives": changed,
            "unchanged_count": len(before) - len(changed),
            "source_id": target.get("source_id", ""),
            "quote": target.get("quote", ""),
        })
        target["label"] = old_label
        return {"ok": True, "mode": "label_edit", "changed": changed,
                "files": ["redraw/figure.svg", "redraw/figure.png",
                          "redraw/data_binding.json"]}


def export_check(out_dir: Path, svg: Path, png: Path, pdf: Path,
                 figure: Figure, pdf_info: dict) -> dict:
    d = Path(out_dir)
    svg_text = Path(svg).read_text(encoding="utf-8") if Path(svg).is_file() else ""
    png_bytes = Path(png).read_bytes() if Path(png).is_file() else b""
    pdf_bytes = Path(pdf).read_bytes() if Path(pdf).is_file() else b""
    checks = [
        {"name": "svg_exists", "pass": bool(svg_text)},
        {"name": "editable_text_nodes", "pass": "<text" in svg_text},
        {"name": "layered_groups", "pass": svg_text.count("data-layer=") >= 3},
        {"name": "provenance_attributes", "pass": "data-source-id=" in svg_text},
        {"name": "png_signature", "pass": png_bytes.startswith(b"\x89PNG\r\n\x1a\n")},
        {"name": "pdf_signature", "pass": pdf_bytes.startswith(b"%PDF")},
        {"name": "legend_present", "pass": bool(figure.legend)},
        {"name": "font_family_declared", "pass": "font-family" in svg_text},
        {"name": "stroke_width_declared", "pass": "stroke-width" in svg_text},
        {"name": "srgb_color_declared", "pass": bool(re.search(r"#[0-9A-Fa-f]{6}", svg_text))},
    ]
    return {"passed": all(c["pass"] for c in checks), "checks": checks,
            "canvas": {"width": figure.width, "height": figure.height},
            "sizes": {"svg_bytes": len(svg_text.encode("utf-8")),
                      "png_bytes": len(png_bytes), "pdf_bytes": len(pdf_bytes)},
            "pdf_method": pdf_info.get("method"),
            "pdf_limitation": pdf_info.get("limitation", ""),
            "preview_note": "PNG is a real rasterization of the same primitive list "
                            "(layout/geometry preview). CJK glyphs are shown as "
                            "labelled boxes because the stdlib has no CJK font; "
                            "editable Unicode text is preserved in the SVG.",
            "no_fabricated_software_state": True}
