#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Source-bound runtime helpers for the ZZU P2 Skill family (stdlib only).

Every fact reaching a deliverable must come from a file actually discovered
under /input. Nothing is inferred from filenames, labels, or topic names.
"""
from __future__ import annotations
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

TEXT_EXT = {".txt", ".md", ".json", ".csv", ".tsv", ".xml", ".html", ".htm",
            ".tex", ".bib", ".yaml", ".yml", ".svg"}
MAX_FILE_BYTES = 30 * 1024 * 1024
ALLOWED_STATUS = {"success", "partial", "blocked", "reported", "inferred",
                  "not_reported", "conflict", "unverified"}


def jdump(path: Any, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def jload(path: Any) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def norm(text: Any) -> str:
    return re.sub(r"\s+", "", str(text or "")).lower()


def clip(text: Any, n: int = 220) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s if len(s) <= n else s[:n] + "..."


def which(name: str) -> str:
    return shutil.which(name) or ""


def flatten_json(value: Any, out: list) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            out.append(str(key))
            flatten_json(child, out)
    elif isinstance(value, list):
        for child in value:
            flatten_json(child, out)
    elif value is not None:
        out.append(str(value))


def read_pdf(path: Path) -> tuple:
    """Return (page_texts, warnings). Never invent a text layer."""
    warnings: list = []
    try:
        import fitz  # type: ignore
        doc = fitz.open(str(path))
        pages = [page.get_text("text") for page in doc]
        doc.close()
        if any(p.strip() for p in pages):
            return pages, []
        return pages, ["PDF has no extractable text layer; an OCR tool is required: " + path.name]
    except Exception as exc:
        warnings.append("PyMuPDF unavailable or failed: " + type(exc).__name__)
    tool = which("pdftotext")
    if tool:
        try:
            proc = subprocess.run([tool, "-layout", str(path), "-"],
                                  capture_output=True, text=True, timeout=60, check=False)
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.split("\f"), []
            warnings.append("pdftotext produced no text; OCR or blocked status required: " + path.name)
        except Exception as exc:
            warnings.append("pdftotext failed: " + type(exc).__name__)
    else:
        warnings.append("No PDF text extractor available; OCR or blocked status required: " + path.name)
    return [], warnings


def read_text_file(path: Path) -> tuple:
    raw = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            parts: list = []
            flatten_json(json.loads(raw), parts)
            return ["\n".join(parts)], []
        except Exception:
            pass
    if suffix in {".xml", ".html", ".htm", ".svg"}:
        raw = re.sub(r"<[^>]+>", " ", raw)
    return [raw], []


def make_blocks(rel: str, pages: list) -> list:
    blocks: list = []
    for page_no, text in enumerate(pages, 1):
        paras = re.split(r"\n\s*\n+", str(text))
        for para_no, para in enumerate(paras, 1):
            clean = para.strip()
            if not clean:
                continue
            blocks.append({
                "source_id": rel,
                "paragraph_id": "p%04d" % para_no,
                "page": page_no,
                "section": "",
                "text": clean[:4000],
                "char_start": None,
                "char_end": None,
            })
    return blocks


def discover(input_dir: Path, work_dir: Path, output_dir: Path, domain: str) -> dict:
    """Index real inputs and immediately save an honest partial result.json."""
    input_dir = Path(input_dir)
    work_dir = Path(work_dir)
    output_dir = Path(output_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    case_path = input_dir / "case.json"
    case = jload(case_path) if case_path.is_file() else {}
    task_path = input_dir / "task.md"
    task = task_path.read_text(encoding="utf-8", errors="replace") if task_path.is_file() else ""
    uncertainties: list = []
    if not case_path.is_file():
        uncertainties.append("case.json missing; relying on task.md and discovered material files.")
    if not task.strip():
        uncertainties.append("task.md missing or empty; hidden task requirements are not inferred.")
    blocks: list = []
    files: list = []
    for path in sorted(p for p in input_dir.rglob("*") if p.is_file() and not p.is_symlink()):
        if path in (case_path, task_path):
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            uncertainties.append("File skipped for size: " + path.name)
            continue
        rel = str(path.relative_to(input_dir)).replace("\\", "/")
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            pages, warns = read_pdf(path)
        elif suffix in TEXT_EXT:
            pages, warns = read_text_file(path)
        else:
            files.append({"path": rel, "kind": "unparsed-binary", "bytes": path.stat().st_size})
            uncertainties.append("Binary file not parsed (no content is invented): " + rel)
            continue
        uncertainties.extend(warns)
        blocks.extend(make_blocks(rel, pages))
        files.append({"path": rel, "kind": "parsed", "bytes": path.stat().st_size,
                      "pages": len(pages), "text_chars": sum(len(str(p)) for p in pages)})
    if not blocks:
        uncertainties.append("No readable source blocks found; deliverables remain honest partials.")
    jdump(work_dir / "case.json", case)
    (work_dir / "task.md").write_text(task, encoding="utf-8")
    jdump(work_dir / "source_blocks.json", blocks)
    jdump(work_dir / "manifest.json", {
        "input_dir": str(input_dir), "files": files, "block_count": len(blocks),
        "case_keys": sorted(case.keys()), "domain": domain,
    })
    base = make_base(case, case.get("output_contract", {}), domain)
    base["status"] = "partial"
    base["summary"] = "Honest early partial result: real inputs indexed, domain work not yet run."
    base["sources"] = [{"source_id": b["source_id"], "paragraph_id": b["paragraph_id"],
                        "location": "page %s" % b["page"]} for b in blocks[:100]]
    base["uncertainty"] = sorted(set(uncertainties))
    base["change_records"] = [{"step": "inspect", "action": "discover and index real inputs",
                               "result": "partial"}]
    base["artifacts"] = []
    jdump(output_dir / "result.json", base)
    return {"files": len(files), "blocks": len(blocks), "result": str(output_dir / "result.json")}


def make_base(case: dict, contract: Any, domain: str) -> dict:
    base = {
        "case_id": case.get("case_id", case.get("id", "unknown")),
        "domain": domain,
        "status": "partial",
        "summary": "",
        "sources": [],
        "uncertainty": [],
        "change_records": [],
        "artifacts": [],
        "output_contract": contract,
    }
    if isinstance(contract, dict):
        for key, value in contract.items():
            base.setdefault(key, value)
    return base


def load_work(work_dir: Path) -> tuple:
    work_dir = Path(work_dir)
    case = jload(work_dir / "case.json") if (work_dir / "case.json").is_file() else {}
    task = (work_dir / "task.md").read_text(encoding="utf-8", errors="replace") if (work_dir / "task.md").is_file() else ""
    blocks = jload(work_dir / "source_blocks.json") if (work_dir / "source_blocks.json").is_file() else []
    manifest = jload(work_dir / "manifest.json") if (work_dir / "manifest.json").is_file() else {}
    return case, task, blocks, manifest.get("files", []), manifest.get("block_count", 0)


def write_text(out_dir: Path, rel: str, content: Any) -> str:
    rel = str(rel).replace("\\", "/")
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        return ""
    target = Path(out_dir) / p
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, (dict, list)):
        jdump(target, content)
    else:
        target.write_text(str(content), encoding="utf-8")
    return rel


def list_artifacts(out_dir: Path, exclude: set) -> list:
    result = []
    for p in sorted(Path(out_dir).rglob("*")):
        if p.is_file() and not p.is_symlink():
            rel = str(p.relative_to(out_dir)).replace("\\", "/")
            if rel not in exclude:
                result.append(rel)
    return result


def write_result(payload: dict, case: dict, work_dir: Path, out_dir: Path,
                 domain: str, validation: dict) -> dict:
    contract = case.get("output_contract", {})
    result = make_base(case, contract, domain)
    for key, value in payload.items():
        if key in {"artifacts", "validation", "output_contract"}:
            continue
        result[key] = value
    if isinstance(contract, dict):
        for key, value in contract.items():
            result.setdefault(key, value)
        result["output_contract"] = contract
    result["artifacts"] = list_artifacts(out_dir, {"result.json"})
    result["validation"] = validation
    status = str(payload.get("status", "partial")).lower()
    if status not in {"success", "partial", "blocked"}:
        status = "partial"
    uncertainty = list(result.get("uncertainty") or [])
    if not validation.get("passed", False):
        if status == "success":
            status = "partial"
        uncertainty.append("Local deterministic checks did not fully pass; status downgraded.")
    if not result.get("sources"):
        uncertainty.append("No source-backed items were extracted from the supplied material.")
    result["status"] = status
    result["uncertainty"] = sorted(set(str(u) for u in uncertainty))
    result["change_records"] = list(result.get("change_records") or []) + [
        {"step": "finalize", "action": "write result.json with original output_contract fields",
         "result": status}]
    jdump(Path(out_dir) / "result.json", result)
    return {"result": str(Path(out_dir) / "result.json"), "status": status,
            "artifacts": len(result["artifacts"])}


def try_external(cmd: list, timeout: int = 90) -> dict:
    if not cmd or not which(str(cmd[0])):
        return {"ok": False, "tool": str(cmd[0]) if cmd else "", "error": "tool not found"}
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return {"ok": proc.returncode == 0, "tool": str(cmd[0]),
                "returncode": proc.returncode,
                "stderr": clip(proc.stderr, 200)}
    except Exception as exc:
        return {"ok": False, "tool": str(cmd[0]), "error": type(exc).__name__}


def copy_skill_to_submission(skill_root: Path, submission_root: Path) -> int:
    """Only when task.md explicitly asks for /app/submission/SKILL.md."""
    skill_root, submission_root = Path(skill_root), Path(submission_root)
    count = 0
    for path in sorted(skill_root.rglob("*")):
        if not path.is_file() or path.suffix in {".pyc", ".png", ".pdf", ".pptx"}:
            continue
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(skill_root)
        target = submission_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        count += 1
    return count
