#!/usr/bin/env python3
"""Deterministic, source-validating academic PPT renderer.

No network access or package installation is performed. Scientific claims are
written by the calling agent in presentation_spec.json; this program validates
quotes, renders editable slides, exports real previews, and records limitations.
"""
from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from xml.etree import ElementTree as ET

VERSION = "1.0.0"
TEXT_SUFFIXES = {".md", ".txt", ".csv", ".json", ".tex", ".yaml", ".yml"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff"}


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def run(cmd: list[str], timeout: int = 120, cwd: Path | None = None, env: dict | None = None) -> dict:
    started = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        return {"command": cmd, "returncode": p.returncode, "stdout": p.stdout[-4000:],
                "stderr": p.stderr[-4000:], "seconds": round(time.time() - started, 3)}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": cmd, "returncode": None, "stdout": "", "stderr": str(exc),
                "seconds": round(time.time() - started, 3)}


def unique_source_id(relative: Path, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", relative.stem.lower()).strip("_") or "source"
    candidate, number = base, 2
    while candidate in used:
        candidate = f"{base}_{number}"
        number += 1
    used.add(candidate)
    return candidate


def pptx_text(path: Path) -> tuple[str, str | None]:
    try:
        from pptx import Presentation
        prs = Presentation(str(path))
        chunks = []
        for i, slide in enumerate(prs.slides, 1):
            chunks.append(f"--- Slide {i} ---")
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    chunks.append(shape.text)
        return "\n".join(chunks), None
    except Exception as exc:
        return "", f"PPTX text extraction failed: {exc}"


def docx_text(path: Path) -> tuple[str, str | None]:
    try:
        with zipfile.ZipFile(path) as zf:
            root = ET.fromstring(zf.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        return "\n".join("".join(t.text or "" for t in p.findall(".//w:t", ns))
                         for p in root.findall(".//w:p", ns)), None
    except Exception as exc:
        return "", f"DOCX text extraction failed: {exc}"


def prepare_inputs(input_dir: Path, work: Path) -> dict:
    """Inventory actual inputs and extract text without changing the inputs."""
    input_dir, work = input_dir.resolve(), work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    extracted = work / "extracted"
    extracted.mkdir(exist_ok=True)
    entries, used, operations = [], set(), []
    files = sorted(p for p in input_dir.rglob("*") if p.is_file() and not p.is_symlink())
    for path in files:
        rel = path.relative_to(input_dir)
        suffix = path.suffix.lower()
        entry = {
            "source_id": unique_source_id(rel, used), "path": str(path),
            "relative_path": str(rel), "sha256": sha256(path), "bytes": path.stat().st_size,
            "kind": suffix.lstrip(".") or "unknown", "extraction_status": "not_applicable",
            "text_path": None, "page_count": None, "uncertainty": None,
        }
        text_path = extracted / f"{entry['source_id']}.txt"
        text, error = None, None
        if suffix == ".pdf":
            result = run(["pdftotext", "-layout", str(path), str(text_path)], timeout=120)
            operations.append(result)
            if result["returncode"] == 0 and text_path.exists():
                text = text_path.read_text(encoding="utf-8", errors="replace")
                entry["page_count"] = len(text.split("\f")) - (1 if text.endswith("\f") else 0)
            else:
                error = "pdftotext failed; PDF may be encrypted, scanned, or damaged"
        elif suffix in TEXT_SUFFIXES:
            try:
                text = path.read_text(encoding="utf-8")
                text_path.write_text(text, encoding="utf-8")
            except UnicodeError as exc:
                error = f"Not valid UTF-8 text: {exc}"
        elif suffix == ".pptx":
            text, error = pptx_text(path)
            if text:
                text_path.write_text(text, encoding="utf-8")
        elif suffix == ".docx":
            text, error = docx_text(path)
            if text:
                text_path.write_text(text, encoding="utf-8")
        if text is not None and not error:
            entry["extraction_status"] = "ok" if norm(text) else "empty"
            entry["text_path"] = str(text_path)
            if not norm(text):
                entry["uncertainty"] = "No machine-readable text extracted; visual/OCR review is required"
        elif error:
            entry["extraction_status"] = "failed"
            entry["uncertainty"] = error
        entries.append(entry)
    case_path = input_dir / "case.json"
    task_path = input_dir / "task.md"
    inventory = {
        "inventory_version": VERSION, "input_dir": str(input_dir),
        "case_id": read_json(case_path).get("case_id") if case_path.exists() else None,
        "task_path": str(task_path) if task_path.exists() else None,
        "sources": entries, "operations": operations,
        "limitations": [e["uncertainty"] for e in entries if e.get("uncertainty")],
    }
    write_json(work / "input_inventory.json", inventory)
    write_json(work / "source_index.json", {"sources": entries})
    return inventory


def resolve_path(raw: str | None, input_dir: Path, work: Path, spec_dir: Path) -> Path | None:
    if not raw:
        return None
    p = Path(raw)
    candidates = [p] if p.is_absolute() else [spec_dir / p, input_dir / p, work / p]
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return candidates[0].resolve() if candidates else None


def all_spec_slides(spec: dict) -> list[dict]:
    return list(spec.get("slides", [])) + list(spec.get("backup_slides", []))


def evidence_by_id(slide: dict) -> dict[str, dict]:
    return {e.get("id", f"e{i}"): e for i, e in enumerate(slide.get("evidence", []), 1)}


def validate_spec(spec: dict, inventory: dict, input_dir: Path, work: Path,
                  spec_dir: Path, profile: str) -> dict:
    errors, warnings, checks, uncertainties = [], [], [], []
    sources = {s["source_id"]: s for s in inventory.get("sources", [])}
    texts = {}
    for sid, source in sources.items():
        if source.get("text_path") and Path(source["text_path"]).exists():
            texts[sid] = Path(source["text_path"]).read_text(encoding="utf-8", errors="replace")
    if not texts:
        errors.append("No usable source text was extracted; scientific claims cannot be verified")
    if not spec.get("case_id"):
        errors.append("presentation_spec.case_id is required")
    elif spec.get("case_id") != inventory.get("case_id"):
        errors.append("presentation_spec.case_id does not match input case.json")
    slides = spec.get("slides")
    if not isinstance(slides, list) or not slides:
        errors.append("slides must be a non-empty list")
        slides = []
    requirements = spec.get("requirements", {})
    expected_count = requirements.get("slide_count")
    if expected_count is not None and (not isinstance(expected_count, int) or expected_count < 1):
        errors.append("requirements.slide_count must be a positive integer or null")
    elif isinstance(expected_count, int) and len(slides) != expected_count and spec.get("mode") != "edit":
        errors.append(f"Main slide count {len(slides)} != required {expected_count}")
    total_seconds = sum(float(s.get("timing_seconds", 0) or 0) for s in slides)
    duration = requirements.get("duration_minutes")
    if isinstance(duration, (int, float)) and duration > 0:
        budget = float(duration) * 60
        if total_seconds > budget:
            errors.append(f"Planned main-slide timing {total_seconds}s exceeds {budget}s")
        elif total_seconds < budget * 0.55:
            warnings.append(f"Planned timing {total_seconds}s uses less than 55% of {budget}s")
    else:
        warnings.append("Duration is absent or non-numeric; timing compliance is uncertain")
    seen_evidence, evidence_checks = set(), []
    for slide_index, slide in enumerate(all_spec_slides(spec), 1):
        sid = slide.get("slide_id", f"slide_{slide_index}")
        if not norm(slide.get("title", "")):
            errors.append(f"{sid}: title is empty")
        substantive = slide.get("slide_type") not in {"title", "section", "closing"}
        if substantive and not norm(slide.get("claim", "")):
            errors.append(f"{sid}: substantive slide needs one explicit claim")
        evidence = slide.get("evidence", [])
        if substantive and not evidence:
            errors.append(f"{sid}: no page-level evidence")
        local_ids = set()
        for ev in evidence:
            eid = ev.get("id")
            if not eid:
                errors.append(f"{sid}: evidence id missing")
                continue
            if eid in seen_evidence:
                errors.append(f"{sid}: duplicate evidence id {eid}")
            seen_evidence.add(eid)
            local_ids.add(eid)
            source_id = ev.get("source_id")
            quote = norm(ev.get("quote", ""))
            match, detail = False, ""
            if source_id not in sources:
                errors.append(f"{sid}/{eid}: unknown source_id {source_id}")
                detail = "unknown source"
            elif source_id not in texts:
                errors.append(f"{sid}/{eid}: source {source_id} has no verifiable extracted text")
                detail = "source text unavailable"
            elif len(quote) < 6:
                errors.append(f"{sid}/{eid}: quote is missing or too short")
                detail = "short quote"
            else:
                haystack = texts[source_id]
                page = ev.get("page")
                if isinstance(page, int) and sources[source_id]["kind"] == "pdf":
                    pages = haystack.split("\f")
                    if page < 1 or page > len(pages):
                        errors.append(f"{sid}/{eid}: PDF page {page} is out of range")
                    else:
                        haystack = pages[page - 1]
                match = norm(quote) in norm(haystack)
                detail = "exact whitespace-normalized quote match" if match else "quote not found in cited source/page"
                if not match:
                    errors.append(f"{sid}/{eid}: quote not found at cited location")
            evidence_checks.append({"slide_id": sid, "evidence_id": eid, "quote_match": match, "detail": detail})
        for bullet in slide.get("bullets", []):
            if isinstance(bullet, dict):
                for ref in bullet.get("sources", []):
                    if ref not in local_ids:
                        errors.append(f"{sid}: bullet references unknown local evidence {ref}")
        notes = slide.get("notes", {})
        if substantive and not norm(notes.get("explanation", "")):
            errors.append(f"{sid}: notes.explanation is required and must add to, not repeat, the slide")
        if not isinstance(slide.get("timing_seconds"), (int, float)) or slide.get("timing_seconds", 0) <= 0:
            errors.append(f"{sid}: positive timing_seconds required")
        for visual in slide.get("visuals", []):
            path = resolve_path(visual.get("path"), input_dir, work, spec_dir)
            if not path or not path.exists():
                errors.append(f"{sid}: visual file missing: {visual.get('path')}")
            elif path.suffix.lower() not in IMAGE_SUFFIXES:
                errors.append(f"{sid}: visual must be a real raster image supported by python-pptx: {path.name}")
            for ref in visual.get("sources", []):
                if ref not in local_ids:
                    errors.append(f"{sid}: visual references unknown local evidence {ref}")
    kinds = {s.get("slide_type") for s in slides}
    if profile == "paper":
        for needed in ("problem", "method", "result", "conclusion"):
            if needed not in kinds:
                errors.append(f"Paper storyline lacks a {needed} slide")
        if "limitation" not in kinds:
            warnings.append("No dedicated limitation slide; ensure limits are stated elsewhere")
    if profile == "organization":
        audience = spec.get("audience_analysis", {})
        for field in ("goal", "prior_knowledge", "concerns"):
            if not audience.get(field):
                errors.append(f"audience_analysis.{field} is required")
        qa = spec.get("qa_plan", [])
        if len(qa) < 3:
            errors.append("At least three evidence-linked Q&A items are required")
        backup_ids = {s.get("slide_id") for s in spec.get("backup_slides", [])}
        for i, item in enumerate(qa, 1):
            if not item.get("question") or not item.get("answer_points") or not item.get("evidence_refs"):
                errors.append(f"qa_plan item {i} needs question, answer_points, and evidence_refs")
            for ref in item.get("evidence_refs", []):
                if ref not in seen_evidence:
                    errors.append(f"qa_plan item {i} references unknown evidence {ref}")
            backup = item.get("backup_slide_id")
            if backup and backup not in backup_ids:
                errors.append(f"qa_plan item {i} references unknown backup slide {backup}")
    for key in ("template", "base_deck"):
        raw = spec.get(key)
        if raw:
            path = resolve_path(raw, input_dir, work, spec_dir)
            if not path or not path.exists():
                errors.append(f"{key} not found: {raw}")
            elif path.suffix.lower() != ".pptx":
                errors.append(f"{key} must be .pptx: {raw}")
    if spec.get("mode") == "edit" and not spec.get("base_deck"):
        errors.append("Edit mode requires base_deck")
    if profile == "editing" and spec.get("mode") == "edit" and not spec.get("version", {}).get("changes"):
        errors.append("Edit mode requires version.changes with reasons")
    if profile == "template":
        if not spec.get("template"):
            errors.append("Template profile requires the actual target template")
        if not spec.get("format_rules"):
            errors.append("Template profile requires explicit batch format_rules")
    return {"valid": not errors, "errors": errors, "warnings": warnings,
            "uncertainties": uncertainties + warnings, "evidence_checks": evidence_checks,
            "main_slide_count": len(slides), "backup_slide_count": len(spec.get("backup_slides", [])),
            "planned_main_seconds": total_seconds}


def remove_all_slides(prs) -> None:
    for slide_id in list(prs.slides._sldIdLst):
        r_id = slide_id.rId
        prs.part.drop_rel(r_id)
        prs.slides._sldIdLst.remove(slide_id)


def package_signature(path: Path) -> dict:
    parts = {}
    with zipfile.ZipFile(path) as zf:
        for name in sorted(zf.namelist()):
            if name.startswith(("ppt/theme/", "ppt/slideMasters/", "ppt/slideLayouts/")) and name.endswith(".xml"):
                parts[name] = hashlib.sha256(zf.read(name)).hexdigest()
    return {"parts": parts, "theme_count": sum(n.startswith("ppt/theme/") for n in parts),
            "master_count": sum(n.startswith("ppt/slideMasters/") for n in parts),
            "layout_count": sum(n.startswith("ppt/slideLayouts/") for n in parts)}


def select_layout(prs, slide_spec: dict):
    layouts = list(prs.slide_layouts)
    requested = slide_spec.get("layout_name")
    if requested:
        for layout in layouts:
            if layout.name == requested:
                return layout
        raise ValueError(f"Template layout not found: {requested}")
    if isinstance(slide_spec.get("layout_index"), int):
        index = slide_spec["layout_index"]
        if index < 0 or index >= len(layouts):
            raise ValueError(f"layout_index out of range: {index}")
        return layouts[index]
    desired = "title" if slide_spec.get("slide_type") == "title" else "content"
    for layout in layouts:
        if desired in layout.name.lower():
            return layout
    return layouts[1 if len(layouts) > 1 and slide_spec.get("slide_type") != "title" else 0]


def set_shape_text(shape, slide_spec: dict, body_size: int) -> None:
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    claim = norm(slide_spec.get("claim", ""))
    bullets = slide_spec.get("bullets", [])
    first = True
    if claim:
        p = tf.paragraphs[0]
        p.text = claim
        p.font.bold = True
        p.font.size = __import__("pptx").util.Pt(body_size + 1)
        p.space_after = __import__("pptx").util.Pt(8)
        first = False
    for item in bullets:
        text = item.get("text", "") if isinstance(item, dict) else str(item)
        level = int(item.get("level", 0)) if isinstance(item, dict) else 0
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.text = text
        p.level = min(max(level, 0), 4)
        p.font.size = __import__("pptx").util.Pt(max(body_size - level, 14))
        p.space_after = __import__("pptx").util.Pt(5)
    if first and not claim:
        tf.paragraphs[0].text = ""


def delete_generated_shapes(slide) -> None:
    for shape in list(slide.shapes):
        if shape.name.startswith("AP_"):
            shape._element.getparent().remove(shape._element)


def find_body_placeholder(slide):
    for shape in slide.placeholders:
        if shape.placeholder_format.idx != 0 and shape != slide.shapes.title:
            return shape
    return None


def add_fitted_picture(slide, path: Path, box: tuple[int, int, int, int]):
    from PIL import Image
    from pptx.util import Inches
    x, y, w, h = box
    with Image.open(path) as im:
        iw, ih = im.size
    if iw <= 0 or ih <= 0:
        raise ValueError(f"Invalid image dimensions: {path}")
    scale = min(w / iw, h / ih)
    pw, ph = max(1, int(iw * scale)), max(1, int(ih * scale))
    px, py = x + (w - pw) // 2, y + (h - ph) // 2
    pic = slide.shapes.add_picture(str(path), px, py, width=pw, height=ph)
    pic.name = "AP_VISUAL"
    return pic


def populate_slide(slide, slide_spec: dict, input_dir: Path, work: Path, spec_dir: Path,
                   format_rules: dict, slide_number: int) -> None:
    from pptx.util import Inches, Pt
    delete_generated_shapes(slide)
    title = slide.shapes.title
    if title is None:
        title = slide.shapes.add_textbox(Inches(0.55), Inches(0.35), Inches(12.2), Inches(0.65))
        title.name = "AP_TITLE"
    title.text = slide_spec.get("title", "")
    if title.has_text_frame:
        for p in title.text_frame.paragraphs:
            p.font.size = Pt(int(format_rules.get("title_font_size", 28)))
    body_size = int(format_rules.get("body_font_size", 18))
    body_size = max(body_size, int(format_rules.get("min_body_font_size", 14)))
    body = find_body_placeholder(slide)
    if body is None:
        body = slide.shapes.add_textbox(Inches(0.65), Inches(1.35), Inches(12), Inches(4.9))
        body.name = "AP_BODY"
    set_shape_text(body, slide_spec, body_size)
    sw, sh = slide.part.package.presentation_part.presentation.slide_width, slide.part.package.presentation_part.presentation.slide_height
    # Geometry is derived from the actual target template, not a hard-coded page size.
    body.left, body.top = int(sw * 0.055), int(sh * 0.19)
    body.height = int(sh * 0.68)
    visuals = slide_spec.get("visuals", [])
    body.width = int(sw * (0.50 if visuals else 0.89))
    for i, visual in enumerate(visuals):
        path = resolve_path(visual.get("path"), input_dir, work, spec_dir)
        vx, vy = int(sw * 0.59), int(sh * (0.19 + i * 0.62 / max(len(visuals), 1)))
        vw, vh = int(sw * 0.36), int(sh * 0.52 / max(len(visuals), 1))
        add_fitted_picture(slide, path, (vx, vy, vw, vh))
        caption = visual.get("caption") or visual.get("figure") or "Source visual"
        cap = slide.shapes.add_textbox(vx, vy + vh, vw, int(sh * 0.07))
        cap.name = "AP_CAPTION"
        cap.text_frame.text = caption
        for p in cap.text_frame.paragraphs:
            p.font.size = Pt(11)
    evidence = slide_spec.get("evidence", [])
    labels = []
    for ev in evidence:
        label = str(ev.get("source_id", "source"))
        if ev.get("page") is not None:
            label += f" p.{ev['page']}"
        if ev.get("locator"):
            label += f" {ev['locator']}"
        labels.append(label)
    if labels:
        foot = slide.shapes.add_textbox(int(sw * 0.055), int(sh * 0.905), int(sw * 0.89), int(sh * 0.055))
        foot.name = "AP_SOURCE"
        foot.text_frame.text = "Sources: " + "; ".join(labels)
        for p in foot.text_frame.paragraphs:
            p.font.size = Pt(10)
    notes = slide_spec.get("notes", {})
    lines = [notes.get("opening", ""), notes.get("explanation", "")]
    if notes.get("transition"):
        lines.append("Transition: " + notes["transition"])
    for cue in notes.get("qa_cues", []):
        lines.append("Q&A cue: " + cue)
    if evidence:
        lines.append("Evidence: " + "; ".join(f"{e.get('id')}: {e.get('source_id')} p.{e.get('page', 'n/a')} {e.get('locator', '')}" for e in evidence))
    try:
        slide.notes_slide.notes_text_frame.text = "\n".join(x for x in lines if x)
    except Exception as exc:
        raise RuntimeError(f"Could not write speaker notes: {exc}") from exc
    if format_rules.get("slide_numbers", True):
        num = slide.shapes.add_textbox(int(sw * 0.92), int(sh * 0.92), int(sw * 0.05), int(sh * 0.04))
        num.name = "AP_SLIDE_NUMBER"
        num.text_frame.text = str(slide_number)
        for p in num.text_frame.paragraphs:
            p.font.size = Pt(10)
    if format_rules.get("footer"):
        footer = slide.shapes.add_textbox(int(sw * 0.055), int(sh * 0.95), int(sw * 0.75), int(sh * 0.03))
        footer.name = "AP_FOOTER"
        footer.text_frame.text = str(format_rules["footer"])
        for p in footer.text_frame.paragraphs:
            p.font.size = Pt(9)


def normalize_zip(path: Path) -> None:
    """Fix ZIP timestamps/order so repeated renders are byte-reproducible."""
    with zipfile.ZipFile(path) as zf:
        items = [(info.filename, zf.read(info.filename)) for info in zf.infolist()]
    tmp = path.with_suffix(".normalized.tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in items:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            zf.writestr(info, data)
    tmp.replace(path)


def slide_texts(path: Path) -> list[str]:
    from pptx import Presentation
    prs = Presentation(str(path))
    result = []
    for slide in prs.slides:
        result.append("\n".join(shape.text for shape in slide.shapes if hasattr(shape, "text") and shape.text))
    return result


def export_preview(pptx_path: Path, output: Path, work: Path) -> dict:
    report = {"pdf": None, "png_pages": [], "operations": [], "errors": []}
    lo = shutil.which("libreoffice") or shutil.which("soffice")
    pdftoppm = shutil.which("pdftoppm")
    if not lo or not pdftoppm:
        report["errors"].append("LibreOffice and pdftoppm are required for real PDF/PNG export")
        return report
    render_dir = output / "rendered"
    render_dir.mkdir(parents=True, exist_ok=True)
    home = work / "libreoffice-home"
    home.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["HOME"] = str(home.resolve())
    profile_uri = (work / "libreoffice-profile").resolve().as_uri()
    op = run([lo, "-env:UserInstallation=" + profile_uri, "--headless", "--convert-to", "pdf", "--outdir", str(render_dir.resolve()), str(pptx_path.resolve())], 240, env=env)
    report["operations"].append(op)
    generated = render_dir / (pptx_path.stem + ".pdf")
    if op["returncode"] != 0 or not generated.exists():
        report["errors"].append("LibreOffice did not produce the PDF; see export operation stderr")
        return report
    pdf_path = output / "presentation.pdf"
    shutil.copy2(generated, pdf_path)
    if pdf_path.read_bytes()[:4] != b"%PDF":
        report["errors"].append("Exported file lacks a PDF signature")
        return report
    report["pdf"] = str(pdf_path)
    preview_dir = output / "previews"
    preview_dir.mkdir(exist_ok=True)
    op = run([pdftoppm, "-png", "-r", "110", str(pdf_path), str(preview_dir / "slide")], 240)
    report["operations"].append(op)
    report["png_pages"] = [str(p) for p in sorted(preview_dir.glob("slide-*.png"))]
    if op["returncode"] != 0 or not report["png_pages"]:
        report["errors"].append("pdftoppm did not produce page PNGs")
    return report


def inspect_rendered_pptx(path: Path, expected_pages: int) -> dict:
    from pptx import Presentation
    prs = Presentation(str(path))
    sw, sh = prs.slide_width, prs.slide_height
    overflows, notes_missing, layout_names = [], [], []
    for i, slide in enumerate(prs.slides, 1):
        layout_names.append(slide.slide_layout.name)
        for shape in slide.shapes:
            if shape.left < 0 or shape.top < 0 or shape.left + shape.width > sw + 2 or shape.top + shape.height > sh + 2:
                overflows.append({"slide": i, "shape": shape.name})
        try:
            if not norm(slide.notes_slide.notes_text_frame.text):
                notes_missing.append(i)
        except Exception:
            notes_missing.append(i)
    return {"pptx_reopened": True, "actual_slide_count": len(prs.slides),
            "expected_slide_count": expected_pages, "slide_count_matches": len(prs.slides) == expected_pages,
            "slide_size_emu": [sw, sh], "out_of_bounds_shapes": overflows,
            "slides_without_notes": notes_missing, "slide_layout_names": layout_names,
            "theme_and_master_parts": package_signature(path)}


def render_deck(spec: dict, inventory: dict, input_dir: Path, work: Path, output: Path,
                spec_dir: Path, profile: str, no_export: bool = False) -> dict:
    try:
        import pptx
        from pptx import Presentation
    except ImportError as exc:
        raise RuntimeError("Missing dependency python-pptx. Provision it before runtime; this script never installs packages or uses network.") from exc
    output.mkdir(parents=True, exist_ok=True)
    mode = spec.get("mode", "generate")
    base = resolve_path(spec.get("base_deck"), input_dir, work, spec_dir)
    template = resolve_path(spec.get("template"), input_dir, work, spec_dir)
    origin = base if mode == "edit" else template
    prs = Presentation(str(origin)) if origin else Presentation()
    template_before = package_signature(template) if template else None
    base_text = slide_texts(base) if base and base.exists() else []
    if mode != "edit":
        remove_all_slides(prs)
    format_rules = spec.get("format_rules", {})
    actual_records = []
    for slide_spec in all_spec_slides(spec):
        target = slide_spec.get("target_slide") if mode == "edit" else None
        if target is not None:
            if not isinstance(target, int) or target < 1 or target > len(prs.slides):
                raise ValueError(f"target_slide out of range: {target}")
            slide = prs.slides[target - 1]
        else:
            slide = prs.slides.add_slide(select_layout(prs, slide_spec))
        number = list(prs.slides).index(slide) + 1
        populate_slide(slide, slide_spec, input_dir, work, spec_dir, format_rules, number)
        actual_records.append((number, slide_spec))
    if mode == "edit" and format_rules.get("apply_to_all_slides"):
        # Batch rules only add/update generated footer/page-number shapes; inherited content is not rewritten.
        for i, slide in enumerate(prs.slides, 1):
            for shape in list(slide.shapes):
                if shape.name in {"AP_SLIDE_NUMBER", "AP_FOOTER"}:
                    shape._element.getparent().remove(shape._element)
            sw, sh = prs.slide_width, prs.slide_height
            from pptx.util import Pt
            if format_rules.get("slide_numbers", True):
                num = slide.shapes.add_textbox(int(sw * .92), int(sh * .92), int(sw * .05), int(sh * .04))
                num.name = "AP_SLIDE_NUMBER"
                num.text_frame.text = str(i)
                for p in num.text_frame.paragraphs:
                    p.font.size = Pt(10)
    pptx_path = output / "presentation.pptx"
    prs.core_properties.title = spec.get("title", "Academic presentation")
    prs.core_properties.subject = "Source-linked academic presentation"
    prs.core_properties.author = "Academic PPT Skill"
    prs.core_properties.comments = f"Renderer {VERSION}; spec case {spec.get('case_id')}"
    prs.save(str(pptx_path))
    normalize_zip(pptx_path)
    inspection = inspect_rendered_pptx(pptx_path, len(prs.slides))
    template_after = package_signature(template) if template else None
    output_parts = inspection["theme_and_master_parts"]["parts"]
    template_preserved = None if not template_before else all(output_parts.get(n) == h for n, h in template_before["parts"].items())
    template_report = {"input_template": str(template) if template else None,
                       "input_signature": template_before, "output_signature": inspection["theme_and_master_parts"],
                       "theme_master_layout_xml_preserved_exactly": template_preserved,
                       "method": "Opened target PPTX as the Presentation package and inserted slides using its actual layouts; did not synthesize a replacement theme"}
    if template_preserved is False:
        inspection.setdefault("errors", []).append("Target theme/master/layout XML was not preserved exactly")
    export = {"pdf": None, "png_pages": [], "operations": [], "errors": ["Export disabled by --no-export"]} if no_export else export_preview(pptx_path, output, work)
    if export["png_pages"]:
        export["png_page_count_matches"] = len(export["png_pages"]) == len(prs.slides)
        if not export["png_page_count_matches"]:
            export["errors"].append("PNG page count differs from PPTX slide count")
    evidence_map = []
    by_number = {n: s for n, s in actual_records}
    for number in range(1, len(prs.slides) + 1):
        slide_spec = by_number.get(number)
        if slide_spec:
            evidence_map.append({"slide_number": number, "slide_id": slide_spec.get("slide_id"),
                                 "title": slide_spec.get("title"), "claim": slide_spec.get("claim"),
                                 "evidence": slide_spec.get("evidence", []), "visuals": slide_spec.get("visuals", []),
                                 "verification": "agent-authored quotes checked by validator; visual correspondence still requires human review"})
        else:
            evidence_map.append({"slide_number": number, "slide_id": None, "title": None,
                                 "evidence": [], "verification": "inherited from base deck and not re-verified"})
    write_json(output / "evidence_map.json", {"case_id": spec.get("case_id"), "slides": evidence_map})
    after_text = slide_texts(pptx_path)
    diff = "\n".join(difflib.unified_diff(base_text, after_text, fromfile="base", tofile="current", lineterm=""))
    (output / "changes.diff").write_text(diff + ("\n" if diff else ""), encoding="utf-8")
    change_log = {"renderer_version": VERSION, "case_id": spec.get("case_id"),
                  "version": spec.get("version", {"id": "v1", "parent_id": None, "changes": []}),
                  "mode": mode, "base_deck": str(base) if base else None,
                  "base_sha256": sha256(base) if base and base.exists() else None,
                  "output_sha256": sha256(pptx_path), "diff_file": "changes.diff",
                  "modified_slide_numbers": [n for n, _ in actual_records],
                  "rollback": "Use the original base_deck identified by base_sha256; no input file was modified"}
    write_json(output / "change_log.json", change_log)
    write_json(output / "template_report.json", template_report)
    report = {"renderer_version": VERSION, "python_pptx_version": pptx.__version__,
              "pptx": str(pptx_path), "pptx_sha256": sha256(pptx_path), "inspection": inspection,
              "template": template_report, "export": export}
    return report


def inspect_pptx(path: Path) -> dict:
    """Expose real layout/placeholder geometry so the agent can choose slots."""
    from pptx import Presentation
    prs = Presentation(str(path))
    layouts = []
    for i, layout in enumerate(prs.slide_layouts):
        layouts.append({"index": i, "name": layout.name, "placeholders": [
            {"idx": p.placeholder_format.idx, "name": p.name, "type": str(p.placeholder_format.type),
             "left": p.left, "top": p.top, "width": p.width, "height": p.height}
            for p in layout.placeholders]})
    return {"path": str(path), "sha256": sha256(path), "slide_width": prs.slide_width,
            "slide_height": prs.slide_height, "slide_count": len(prs.slides), "layouts": layouts,
            "package_signature": package_signature(path),
            "slides": [{"number": i, "layout": s.slide_layout.name,
                        "text": [sh.text for sh in s.shapes if hasattr(sh, "text") and sh.text]}
                       for i, s in enumerate(prs.slides, 1)]}


def pdf_pages(pdf: Path, pages: list[int], out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for page in pages:
        op = run(["pdftoppm", "-f", str(page), "-l", str(page), "-singlefile", "-png", "-r", "180",
                  str(pdf), str(out / f"page_{page:03d}")], 120)
        path = out / f"page_{page:03d}.png"
        results.append({"page": page, "path": str(path) if path.exists() else None, "operation": op})
    return {"pages": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p = sub.add_parser("validate")
    for arg in ("spec", "input", "work"):
        p.add_argument("--" + arg, type=Path, required=True)
    p.add_argument("--profile", choices=["paper", "editing", "organization", "template"], default="paper")
    p = sub.add_parser("render")
    for arg in ("spec", "input", "work", "output"):
        p.add_argument("--" + arg, type=Path, required=True)
    p.add_argument("--profile", choices=["paper", "editing", "organization", "template"], default="paper")
    p.add_argument("--no-export", action="store_true")
    p = sub.add_parser("inspect-pptx")
    p.add_argument("--pptx", type=Path, required=True)
    p = sub.add_parser("pdf-pages")
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=int, nargs="+", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        result = prepare_inputs(args.input, args.work)
        print(json.dumps({"sources": len(result["sources"]), "limitations": result["limitations"]}, ensure_ascii=False))
        return 0
    if args.command == "validate":
        inventory = read_json(args.work / "input_inventory.json")
        spec = read_json(args.spec)
        report = validate_spec(spec, inventory, args.input, args.work, args.spec.parent, args.profile)
        write_json(args.work / "spec_validation.json", report)
        print(json.dumps(report, ensure_ascii=False))
        return 0 if report["valid"] else 2
    if args.command == "render":
        inventory = read_json(args.work / "input_inventory.json")
        spec = read_json(args.spec)
        validation = validate_spec(spec, inventory, args.input, args.work, args.spec.parent, args.profile)
        write_json(args.work / "spec_validation.json", validation)
        if not validation["valid"]:
            print(json.dumps(validation, ensure_ascii=False))
            return 2
        report = render_deck(spec, inventory, args.input, args.work, args.output, args.spec.parent, args.profile, args.no_export)
        write_json(args.output / "render_report.json", report)
        print(json.dumps({"pptx": report["pptx"], "export_errors": report["export"]["errors"]}, ensure_ascii=False))
        return 0 if not report["export"]["errors"] else 3
    if args.command == "inspect-pptx":
        print(json.dumps(inspect_pptx(args.pptx), ensure_ascii=False))
        return 0
    if args.command == "pdf-pages":
        print(json.dumps(pdf_pages(args.pdf, args.pages, args.out), ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
