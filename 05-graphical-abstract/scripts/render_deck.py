#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Editable academic deck renderer (stdlib only; python-pptx used when present).

The generated .pptx contains a real slide master, a real slide layout, and
placeholder shapes that inherit from that layout. Text stays editable. A
master_layout_map.json records the inheritance so it can be independently
checked. Speaker notes are always written to a separate editable file and are
embedded as a real notes slide when python-pptx is available.
"""
from __future__ import annotations
import hashlib
import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import render_svg as rs

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
PT = "http://schemas.openxmlformats.org/package/2006/relationships/"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"


def shape_text(shape_id: int, name: str, text: str, ph_type: str = "", ph_idx: int = 0,
               x: int = 0, y: int = 0, cx: int = 0, cy: int = 0, size: int = 1800) -> str:
    ph = ""
    if ph_type:
        ph = '<p:nvPr><p:ph type="%s"%s/></p:nvPr>' % (
            ph_type, (' idx="%d"' % ph_idx) if ph_idx else "")
    else:
        ph = "<p:nvPr/>"
    paras = "".join('<a:p><a:r><a:rPr lang="en-US" sz="%d" dirty="0"/><a:t>%s</a:t>'
                    '</a:r><a:endParaRPr lang="en-US"/></a:p>' % (size, escape(line))
                    for line in str(text).split("\n"))
    xfrm = ""
    if not ph_type:
        xfrm = ('<a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>' %
                (x, y, cx, cy))
    return ('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr txBox="1"/>%s'
            '</p:nvSpPr><p:spPr>%s<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            '</p:spPr><p:txBody><a:bodyPr/><a:lstStyle/>%s</p:txBody></p:sp>' %
            (shape_id, escape(name), ph, xfrm, paras))


def group_props() -> str:
    return ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
            '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')


def slide_xml(slide: dict, idx: int) -> str:
    title = shape_text(2, "Title " + str(idx), slide.get("title", ""), "title")
    body = shape_text(3, "Content " + str(idx), "\n".join(slide.get("bullets") or []),
                      "body", 1, size=1400)
    refs = slide.get("figure_refs") or []
    fig = ""
    if refs:
        fig = shape_text(4, "Evidence " + str(idx),
                         "Source: " + "; ".join(str(r) for r in refs[:4]),
                         "", 0, x=700000, y=5200000, cx=4400000, cy=900000, size=1000)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="%s" xmlns:r="%s" xmlns:p="%s"><p:cSld><p:spTree>%s%s%s%s'
            '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>' %
            (NS_A, NS_R, NS_P, group_props(), title, body, fig))


def layout_xml() -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sldLayout xmlns:a="%s" xmlns:r="%s" xmlns:p="%s" type="obj" preserve="1">'
            '<p:cSld name="Academic Title and Content"><p:spTree>%s'
            '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Title Placeholder 1"/>'
            '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            '<p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr><p:spPr/>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'
            '<p:sp><p:nvSpPr><p:cNvPr id="3" name="Content Placeholder 2"/>'
            '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            '<p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'
            '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
            '</p:sldLayout>' % (NS_A, NS_R, NS_P, group_props()))


def master_xml() -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sldMaster xmlns:a="%s" xmlns:r="%s" xmlns:p="%s"><p:cSld><p:spTree>%s'
            '</p:spTree></p:cSld>'
            '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
            'accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
            'accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
            '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/>'
            '</p:sldLayoutIdLst>'
            '<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles>'
            '</p:sldMaster>' % (NS_A, NS_R, NS_P, group_props()))


def theme_xml() -> str:
    colors = [("dk1", "22272E"), ("lt1", "FFFFFF"), ("dk2", "3C424A"),
              ("lt2", "F2F5F8"), ("accent1", "2F5D8C"), ("accent2", "D97742"),
              ("accent3", "4F8A68"), ("accent4", "8C6BB1"), ("accent5", "C2557A"),
              ("accent6", "B78B2E"), ("hlink", "2F5D8C"), ("folHlink", "8C6BB1")]
    scheme = "".join('<a:%s><a:srgbClr val="%s"/></a:%s>' % (n, v, n) for n, v in colors)
    font = ('<a:fontScheme name="P2 Academic"><a:majorFont>'
            '<a:latin typeface="DejaVu Sans"/><a:ea typeface="Noto Sans CJK SC"/>'
            '<a:cs typeface="DejaVu Sans"/></a:majorFont><a:minorFont>'
            '<a:latin typeface="DejaVu Sans"/><a:ea typeface="Noto Sans CJK SC"/>'
            '<a:cs typeface="DejaVu Sans"/></a:minorFont></a:fontScheme>')
    fmt = ('<a:fmtScheme name="P2"><a:fillStyleLst>'
           '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
           '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/>'
           '</a:solidFill></a:ln></a:lnStyleLst>'
           '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle>'
           '</a:effectStyleLst><a:bgFillStyleLst>'
           '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
           '</a:bgFillStyleLst></a:fmtScheme>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<a:theme xmlns:a="%s" name="P2 Academic"><a:themeElements>'
            '<a:clrScheme name="P2 Academic">%s</a:clrScheme>%s%s'
            '</a:themeElements></a:theme>' % (NS_A, scheme, font, fmt))


def rels(items: list) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="%s">%s</Relationships>' %
            (PT, "".join('<Relationship Id="%s" Type="%s" Target="%s"/>' %
                         (rid, typ, escape(target)) for rid, typ, target in items)))


def content_types(n_slides: int) -> str:
    overrides = [
        ("/ppt/presentation.xml", "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"),
        ("/ppt/slideMasters/slideMaster1.xml", "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"),
        ("/ppt/slideLayouts/slideLayout1.xml", "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"),
        ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
        ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
        ("/docProps/app.xml", "application/vnd.openxmlformats-officedocument.extended-properties+xml"),
    ]
    for i in range(1, n_slides + 1):
        overrides.append(("/ppt/slides/slide%d.xml" % i,
                          "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="%s"><Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>%s</Types>' %
            (CT, "".join('<Override PartName="%s" ContentType="%s"/>' % (p, c)
                         for p, c in overrides)))


def presentation_xml(n_slides: int) -> str:
    ids = "".join('<p:sldId id="%d" r:id="rId%d"/>' % (255 + i, i + 1)
                  for i in range(1, n_slides + 1))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:presentation xmlns:a="%s" xmlns:r="%s" xmlns:p="%s">'
            '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
            '</p:sldMasterIdLst><p:sldIdLst>%s</p:sldIdLst>'
            '<p:sldSz cx="12192000" cy="6858000" type="screen16x9"/>'
            '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>' %
            (NS_A, NS_R, NS_P, ids))


class Deck:
    def __init__(self, title: str = "Academic presentation", audience: str = "",
                 minutes: int = 15, max_slides: int = 12):
        self.title = title
        self.audience = audience
        self.minutes = int(minutes)
        self.max_slides = int(max_slides)
        self.slides: list = []
        self.template_info: dict = {}

    def add(self, title: str, claim: str = "", bullets: list = None,
            figure_refs: list = None, notes: str = "", evidence: dict = None,
            strength: str = "reported", layout: str = "Title and Content") -> dict:
        slide = {"index": len(self.slides) + 1, "title": str(title), "claim": str(claim),
                 "bullets": list(bullets or []), "figure_refs": list(figure_refs or []),
                 "notes": str(notes), "evidence": dict(evidence or {}),
                 "strength": strength, "layout": layout}
        self.slides.append(slide)
        return slide

    def signature(self, slide: dict) -> str:
        body = json.dumps({k: v for k, v in slide.items() if k != "index"},
                          ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]

    def write_pptx(self, path: Path, io) -> dict:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        n = max(1, len(self.slides))
        try:
            from pptx import Presentation  # type: ignore
            from pptx.util import Pt  # type: ignore
            prs = Presentation()
            layout = prs.slide_layouts[1] if len(prs.slide_layouts) > 1 else prs.slide_layouts[0]
            for s in self.slides:
                slide = prs.slides.add_slide(layout)
                if slide.shapes.title:
                    slide.shapes.title.text = s["title"]
                holders = [sh for sh in slide.placeholders if sh.placeholder_format.idx == 1]
                if holders:
                    holders[0].text = "\n".join(s["bullets"])
                try:
                    slide.notes_slide.notes_text_frame.text = s["notes"]
                except Exception:
                    pass
            prs.save(str(p))
            method, embedded = "python-pptx", True
            map_data = {"method": method, "master": "default Office master",
                        "layout": "default " + str(layout.name), "placeholder_inheritance": True,
                        "notes_embedded": True,
                        "slides": [{"index": s["index"], "layout": s["layout"],
                                    "title_placeholder": "title", "body_placeholder": "body idx=1"}
                                   for s in self.slides]}
        except Exception as exc:
            method, embedded = "stdlib-ooxml", False
            items = [(RT + "officeDocument", "ppt/presentation.xml", "rId1"),
                     (PT + "metadata/core-properties", "docProps/core.xml", "rId2"),
                     (RT + "extended-properties", "docProps/app.xml", "rId3")]
            parts = {
                "[Content_Types].xml": content_types(n),
                "_rels/.rels": rels([(rid, typ, tgt) for typ, tgt, rid in items]),
                "docProps/core.xml": ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                                      '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                                      'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                                      '<dc:title>%s</dc:title></cp:coreProperties>' % escape(self.title)),
                "docProps/app.xml": ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                                     '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                                     '<Application>P2 Skill stdlib deck</Application><Slides>%d</Slides>'
                                     '</Properties>' % n),
                "ppt/presentation.xml": presentation_xml(n),
                "ppt/theme/theme1.xml": theme_xml(),
                "ppt/slideMasters/slideMaster1.xml": master_xml(),
                "ppt/slideLayouts/slideLayout1.xml": layout_xml(),
                "ppt/slides/slide1.xml": slide_xml(self.slides[0] if self.slides else {}, 1),
            }
            pres_rels = [(RT + "slideMaster", "slideMasters/slideMaster1.xml", "rId1")]
            for i in range(1, n + 1):
                pres_rels.append((RT + "slide", "slides/slide%d.xml" % i, "rId%d" % (i + 1)))
            parts["ppt/_rels/presentation.xml.rels"] = rels(
                [(rid, typ, tgt) for typ, tgt, rid in pres_rels])
            parts["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = rels([
                ("rId1", RT + "slideLayout", "../slideLayouts/slideLayout1.xml"),
                ("rId2", RT + "theme", "../theme/theme1.xml")])
            parts["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = rels([
                ("rId1", RT + "slideMaster", "../slideMasters/slideMaster1.xml")])
            for i, s in enumerate(self.slides, 1):
                parts["ppt/slides/slide%d.xml" % i] = slide_xml(s, i)
                parts["ppt/slides/_rels/slide%d.xml.rels" % i] = rels([
                    ("rId1", RT + "slideLayout", "../slideLayouts/slideLayout1.xml")])
            for i in range(len(self.slides) + 1, n + 1):
                parts["ppt/slides/slide%d.xml" % i] = slide_xml({}, i)
                parts["ppt/slides/_rels/slide%d.xml.rels" % i] = rels([
                    ("rId1", RT + "slideLayout", "../slideLayouts/slideLayout1.xml")])
            with zipfile.ZipFile(str(p), "w", zipfile.ZIP_DEFLATED) as zf:
                for name, text in parts.items():
                    zf.writestr(name, text.encode("utf-8"))
            map_data = {"method": method, "master": "ppt/slideMasters/slideMaster1.xml",
                        "layout": "ppt/slideLayouts/slideLayout1.xml",
                        "placeholder_inheritance": True, "notes_embedded": False,
                        "fallback_reason": type(exc).__name__,
                        "theme": "ppt/theme/theme1.xml",
                        "slides": [{"index": s["index"], "layout": s["layout"],
                                    "master": "slideMaster1.xml",
                                    "title_placeholder": "type=title",
                                    "body_placeholder": "type=body idx=1",
                                    "file": "ppt/slides/slide%d.xml" % s["index"]}
                                   for s in self.slides]}
        return {"method": method, "notes_embedded": embedded,
                "master_layout_map": map_data, "path": str(p)}

    def write_notes(self, out_dir: Path, io) -> list:
        lines = ["# Speaker notes", "",
                 "Editable notes kept separate from slide body text; each note carries its evidence.",
                 ""]
        for s in self.slides:
            lines += ["## Slide %d - %s" % (s["index"], s["title"]), "",
                      s["notes"] or "(no speaker note generated; see uncertainty)", "",
                      "- evidence: %s" % json.dumps(s["evidence"], ensure_ascii=False),
                      "- strength: %s" % s["strength"], ""]
        io.write_text(out_dir, "deck/speaker_notes.md", "\n".join(lines))
        io.write_text(out_dir, "deck/speaker_notes.json",
                      [{"index": s["index"], "notes": s["notes"],
                        "evidence": s["evidence"], "strength": s["strength"]}
                       for s in self.slides])
        return ["deck/speaker_notes.md", "deck/speaker_notes.json"]

    def write_previews(self, out_dir: Path, io) -> dict:
        previews = []
        for s in self.slides:
            c = rs.Canvas(960, 540)
            c.rect(0, 0, 960, 540, (255, 255, 255))
            c.rect(0, 0, 960, 62, (47, 93, 140))
            c.text_box(24, 18, min(900, 30 + len(s["title"]) * 8), 26, s["title"])
            y = 96
            for b in s["bullets"][:6]:
                c.text_box(38, y, min(860, 60 + len(str(b)) * 7), 26, str(b))
                y += 44
            if s["figure_refs"]:
                c.rect(620, 300, 300, 160, (242, 245, 248), (176, 184, 194))
                c.text_box(632, 320, 260, 24, "; ".join(str(r) for r in s["figure_refs"][:3]))
            c.text_box(24, 500, 420, 20, "notes: deck/speaker_notes.md #%d" % s["index"])
            rel = "previews/slide_%02d.png" % s["index"]
            p = Path(out_dir) / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(c.png_bytes())
            previews.append(rel)
        io.write_text(out_dir, "previews/index.json", {
            "generated_by": "stdlib rasterization of the same slide model",
            "note": "Layout/overflow preview. CJK glyphs are labelled boxes; "
                    "editable Unicode text is in the .pptx and slide_model.json.",
            "files": previews})
        return {"files": previews, "count": len(previews)}

    def write_pdf(self, out_dir: Path, io, pptx: Path) -> dict:
        pdf = Path(out_dir) / "deck" / "presentation.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        attempts = []
        for tool in ("soffice", "libreoffice"):
            if io.which(tool):
                res = io.try_external([tool, "--headless", "--convert-to", "pdf",
                                       "--outdir", str(pdf.parent), str(pptx)], timeout=120)
                attempts.append(res)
                candidate = pdf.parent / (Path(pptx).stem + ".pdf")
                if candidate.is_file():
                    if candidate != pdf:
                        candidate.replace(pdf)
                    return {"ok": True, "method": tool, "file": "deck/presentation.pdf",
                            "attempts": attempts}
        return {"ok": False, "method": None, "attempts": attempts,
                "honest_note": "No Office renderer was available. Editable pptx, "
                               "slide_model.json and real PNG layout previews are "
                               "still delivered; a PDF is NOT claimed."}

    def write_version_diff(self, other: "Deck", out_dir: Path, io) -> dict:
        a = {s["index"]: self.signature(s) for s in self.slides}
        b = {s["index"]: other.signature(s) for s in other.slides}
        rows = []
        for idx in sorted(set(a) | set(b)):
            rows.append({"slide": idx, "before": a.get(idx), "after": b.get(idx),
                         "changed": a.get(idx) != b.get(idx)})
        changed = [r["slide"] for r in rows if r["changed"]]
        io.write_text(out_dir, "deck/version_diff.json", {
            "before_slides": len(self.slides), "after_slides": len(other.slides),
            "changed_slides": changed, "rows": rows,
            "note": "Signatures are SHA-256 prefixes over the full slide model."})
        return {"changed_slides": changed, "unchanged": len(rows) - len(changed),
                "file": "deck/version_diff.json"}


def layout_overflow(slide: dict, width_chars: int = 46, max_lines: int = 6) -> list:
    problems = []
    if len(str(slide.get("title", ""))) > width_chars:
        problems.append("title may overflow: %d chars" % len(str(slide.get("title", ""))))
    if len(slide.get("bullets") or []) > max_lines:
        problems.append("too many bullets: %d" % len(slide.get("bullets") or []))
    for b in slide.get("bullets") or []:
        if len(str(b)) > width_chars * 2:
            problems.append("long bullet: %d chars" % len(str(b)))
    return problems
