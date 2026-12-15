#!/usr/bin/env python3
"""Harbor entry point: prepare, validate an agent-written spec, render, and finalize.

The program intentionally does not invent scientific slide content. The agent must
read /input/case.json, task.md and actual sources, then supply presentation_spec.json.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import traceback

from academic_ppt import VERSION, prepare_inputs, read_json, render_deck, sha256, validate_spec, write_json


def artifact(output: Path, name: str) -> dict | None:
    path = output / name
    if not path.exists() or not path.is_file():
        return None
    return {"path": str(path), "relative_path": name, "sha256": sha256(path), "bytes": path.stat().st_size}


def build_result(case: dict, output: Path, status: str, uncertainties: list[str],
                 validation: dict | None = None, render: dict | None = None) -> dict:
    names = ["presentation.pptx", "presentation.pdf", "presentation_spec.json", "evidence_map.json",
             "validation_report.json", "render_report.json", "change_log.json", "changes.diff", "template_report.json", "sources.json"]
    artifacts = [a for name in names if (a := artifact(output, name))]
    preview_dir = output / "previews"
    previews = sorted(preview_dir.glob("slide-*.png")) if preview_dir.exists() else []
    sources_path = output / "sources.json"
    sources = read_json(sources_path).get("sources", []) if sources_path.exists() else []
    result = {
        "case_id": case.get("case_id"),
        "status": status,
        "main_result": {"pptx": str(output / "presentation.pptx") if (output / "presentation.pptx").exists() else None,
                        "pdf": str(output / "presentation.pdf") if (output / "presentation.pdf").exists() else None,
                        "spec": str(output / "presentation_spec.json") if (output / "presentation_spec.json").exists() else None},
        "artifacts": artifacts,
        "sources": sources,
        "preview_pngs": [str(p) for p in previews],
        "evidence_map": str(output / "evidence_map.json") if (output / "evidence_map.json").exists() else None,
        "change_records": str(output / "change_log.json") if (output / "change_log.json").exists() else None,
        "validation_report": validation or {},
        "uncertainties": list(dict.fromkeys(uncertainties)),
        "renderer_version": VERSION,
        "output_contract": copy_contract(case.get("output_contract", {})),
    }
    # Preserve every organizer-declared field. Known delivery fields receive actual
    # values; unknown fields remain verbatim rather than being silently discarded.
    contract = case.get("output_contract", {})
    if isinstance(contract, dict):
        for key, original in contract.items():
            if key in result:
                continue
            low = key.lower()
            if "pdf" in low:
                result[key] = result["main_result"]["pdf"]
            elif low in {"deliverable", "deck", "file", "artifact"}:
                result[key] = result["main_result"]["pptx"]
            elif "ppt" in low or "presentation" in low or "slide" in low and "count" not in low:
                result[key] = result["main_result"]["pptx"]
            elif "evidence" in low or "source" in low:
                result[key] = result["evidence_map"]
            elif "preview" in low or "png" in low:
                result[key] = result["preview_pngs"]
            elif "version" in low or "change" in low:
                result[key] = result["change_records"]
            elif "uncertain" in low or "limitation" in low:
                result[key] = result["uncertainties"]
            else:
                result[key] = copy_contract(original)
    return result


def copy_contract(value):
    # JSON round trip is sufficient for the JSON-only contract and avoids aliases.
    return json.loads(json.dumps(value, ensure_ascii=False))


def save_result(output: Path, result: dict) -> None:
    output.mkdir(parents=True, exist_ok=True)
    tmp = output / "result.json.tmp"
    write_json(tmp, result)
    tmp.replace(output / "result.json")


def write_manifest(output: Path) -> None:
    files = []
    for path in sorted(output.rglob("*")):
        if path.is_file() and path.name not in {"result.json", "manifest.json"} and not path.is_symlink():
            files.append({"relative_path": str(path.relative_to(output)), "sha256": sha256(path), "bytes": path.stat().st_size})
    write_json(output / "manifest.json", {"renderer_version": VERSION, "files": files})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("/input"))
    parser.add_argument("--work", type=Path, default=Path("/app/work"))
    parser.add_argument("--output", type=Path, default=Path("/app/output"))
    parser.add_argument("--spec", type=Path, help="Agent-authored presentation_spec.json; default: WORK/presentation_spec.json")
    parser.add_argument("--profile", choices=["paper", "editing", "organization", "template"], required=True)
    parser.add_argument("--no-export", action="store_true", help="Test/degraded mode; always produces a partial status")
    args = parser.parse_args()
    args.input = args.input.resolve()
    args.work = args.work.resolve()
    args.output = args.output.resolve()
    if args.spec:
        args.spec = args.spec.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    case_path, task_path = args.input / "case.json", args.input / "task.md"
    if not case_path.exists():
        case = {"case_id": None, "output_contract": {}}
        save_result(args.output, build_result(case, args.output, "failed", ["Missing /input/case.json"]))
        return 2
    try:
        case = read_json(case_path)
        if not isinstance(case, dict):
            raise ValueError("case.json must contain an object")
    except Exception as exc:
        case = {"case_id": None, "output_contract": {}}
        save_result(args.output, build_result(case, args.output, "failed", [f"Invalid case.json: {exc}"]))
        return 2
    uncertainties = []
    save_result(args.output, build_result(case, args.output, "partial", ["Run initialized; deliverables are not complete yet"]))
    try:
        inventory = prepare_inputs(args.input, args.work)
        write_json(args.output / "sources.json", inventory)
        uncertainties.extend(inventory.get("limitations", []))
        if not task_path.exists():
            uncertainties.append("task.md is missing; audience, template, and delivery constraints may be incomplete")
        spec_path = args.spec or args.work / "presentation_spec.json"
        if not spec_path.exists():
            uncertainties.append("No agent-authored presentation_spec.json was supplied; no scientific content or deck was fabricated")
            save_result(args.output, build_result(case, args.output, "failed", uncertainties))
            return 2
        spec = read_json(spec_path)
        uncertainties.extend(str(x) for x in spec.get("uncertainties", []))
        validation = validate_spec(spec, inventory, args.input, args.work, spec_path.parent, args.profile)
        write_json(args.work / "spec_validation.json", validation)
        combined = {"spec_validation": validation, "render_validation": None}
        write_json(args.output / "validation_report.json", combined)
        shutil.copy2(spec_path, args.output / "presentation_spec.json")
        save_result(args.output, build_result(case, args.output, "partial" if validation["valid"] else "failed",
                                              uncertainties + validation["errors"] + validation["warnings"], combined))
        if not validation["valid"]:
            return 2
        render = render_deck(spec, inventory, args.input, args.work, args.output, spec_path.parent, args.profile, args.no_export)
        write_json(args.output / "render_report.json", render)
        render_errors = list(render["export"].get("errors", [])) + list(render["inspection"].get("errors", []))
        if not render["inspection"].get("slide_count_matches"):
            render_errors.append("Rendered slide count mismatch")
        if render["inspection"].get("out_of_bounds_shapes"):
            render_errors.append("One or more shapes exceed slide bounds")
        if render["template"].get("theme_master_layout_xml_preserved_exactly") is False:
            render_errors.append("Template theme/master/layout preservation check failed")
        combined = {"spec_validation": validation, "render_validation": render}
        write_json(args.output / "validation_report.json", combined)
        status = "complete" if not render_errors else "partial"
        save_result(args.output, build_result(case, args.output, status,
                                              uncertainties + validation["warnings"] + render_errors, combined, render))
        write_manifest(args.output)
        return 0 if status == "complete" else 3
    except Exception as exc:
        uncertainties.append(f"Run failed: {type(exc).__name__}: {exc}")
        (args.work / "exception.log").write_text(traceback.format_exc(), encoding="utf-8")
        combined = {"exception": str(exc), "exception_log": str(args.work / "exception.log")}
        write_json(args.output / "validation_report.json", combined)
        status = "partial" if (args.output / "presentation.pptx").exists() else "failed"
        save_result(args.output, build_result(case, args.output, status, uncertainties, combined))
        write_manifest(args.output)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
