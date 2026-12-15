#!/usr/bin/env python3
"""CLI for the source-bound figure skill; see SKILL.md for the agent workflow."""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from copy import deepcopy
from pathlib import Path

from figure_core import (
    SCHEMA_VERSION, SKILL_KIND, SpecError, build_scene, inspect_exports, inventory_inputs,
    load_case, load_json, normalize_spec, render_matplotlib, render_svg, result_base,
    scaffold_spec, sha256_file, source_mapping, validate_spec, validation_report, write_json,
)


def paths(args):
    return Path(args.input_dir).resolve(), Path(args.work_dir).resolve(), Path(args.output_dir).resolve()


def save_early(case, output_dir, spec_path=None):
    result = result_base(case, spec_path)
    write_json(output_dir / "result.json", result)
    return result


def bootstrap(args) -> int:
    input_dir, work_dir, output_dir = paths(args)
    work_dir.mkdir(parents=True, exist_ok=True); output_dir.mkdir(parents=True, exist_ok=True)
    case = load_case(input_dir)
    result = save_early(case, output_dir)
    inventory = inventory_inputs(input_dir, work_dir)
    write_json(output_dir / "input_inventory.json", {"files": inventory})
    spec_path = work_dir / "figure_spec.json"
    if not spec_path.exists():
        write_json(spec_path, scaffold_spec())
    result.update({
        "status": "partial", "primary_output": None,
        "artifacts": {"input_inventory": "input_inventory.json"},
        "sources": inventory,
        "uncertainties": ["No agent-authored figure_spec.json with actual scientific content has been rendered.",
                          "The generated work/figure_spec.json is only an invalid TODO scaffold, not an answer."],
        "validation": {"errors": [{"code": "spec_required", "path": str(spec_path),
                                   "message": "Read case.json, task.md and actual materials; replace the scaffold, then run render."}], "warnings": []},
        "changes": [{"action": "bootstrap", "reason": "Saved inventory and honest partial result before scientific authoring."}],
    })
    write_json(output_dir / "result.json", result)
    return 2


def validate_only(args) -> int:
    input_dir, work_dir, _ = paths(args)
    work_dir.mkdir(parents=True, exist_ok=True)
    spec = load_json(Path(args.spec).resolve() if args.spec else work_dir / "figure_spec.json")
    normalized, errors, warnings = validate_spec(spec, input_dir)
    report = {"status": "fail" if errors else ("partial" if warnings else "pass"), "errors": errors, "warnings": warnings,
              "counts": {"sources": len(normalized["sources"]), "nodes": len(normalized["nodes"]), "edges": len(normalized["edges"])}}
    write_json(work_dir / "spec_validation.json", report)
    print(json.dumps(report, ensure_ascii=False))
    return 2 if errors else 0


def render(args) -> int:
    input_dir, work_dir, output_dir = paths(args)
    work_dir.mkdir(parents=True, exist_ok=True); output_dir.mkdir(parents=True, exist_ok=True)
    case = load_case(input_dir)
    spec_path = Path(args.spec).resolve() if args.spec else work_dir / "figure_spec.json"
    result = save_early(case, output_dir, spec_path)
    if not spec_path.is_file():
        result.update({"status": "partial", "uncertainties": [f"Missing agent-authored spec: {spec_path}"],
                       "validation": {"errors": [{"code": "spec_required", "path": str(spec_path), "message": "Create figure_spec.json from actual evidence."}], "warnings": []}})
        write_json(output_dir / "result.json", result)
        return 2
    inventory = inventory_inputs(input_dir, work_dir)
    try:
        raw_spec = load_json(spec_path)
        spec, errors, warnings = validate_spec(raw_spec, input_dir)
        if errors:
            report = {"status": "fail", "errors": errors, "warnings": warnings, "checks": {"rendered": False}}
            write_json(output_dir / "validation_report.json", report)
            result.update({"status": "failed", "sources": spec.get("sources", []), "uncertainties": spec.get("metadata", {}).get("uncertainties", []) + ["Validation failed; no figure was rendered."],
                           "changes": spec.get("changes", []), "validation": report,
                           "artifacts": {"validation_report": "validation_report.json", "input_inventory": "input_inventory.json"}})
            write_json(output_dir / "result.json", result)
            write_json(output_dir / "input_inventory.json", {"files": inventory})
            return 2
        scene = build_scene(spec)
        svg_path, png_path, pdf_path = (output_dir / n for n in ("figure.svg", "figure.png", "figure.pdf"))
        render_svg(scene, spec, svg_path)
        export_errors = []
        render_matplotlib(scene, spec, png_path, pdf_path, export_errors)
        if not svg_path.is_file():
            raise SpecError("Unrecoverable: editable SVG was not created")
        artifacts = {"editable_svg": "figure.svg", "figure_spec": "figure_spec.json",
                     "source_map": "source_map.json", "change_log": "change_log.json",
                     "validation_report": "validation_report.json", "input_inventory": "input_inventory.json"}
        if png_path.is_file(): artifacts["png_preview"] = "figure.png"
        if pdf_path.is_file(): artifacts["pdf_preview"] = "figure.pdf"
        checks = inspect_exports(svg_path, png_path, pdf_path)
        smap = source_mapping(spec, scene, inventory)
        changes = deepcopy(spec.get("changes", []))
        changes.append({"action": "deterministic_render", "target": "figure.svg/figure.png/figure.pdf",
                        "reason": "Rendered the same validated scene; no scientific values changed.", "spec_sha256": sha256_file(spec_path)})
        write_json(output_dir / "figure_spec.json", spec)
        write_json(output_dir / "source_map.json", smap)
        write_json(output_dir / "change_log.json", {"case_id": result["case_id"], "changes": changes})
        write_json(output_dir / "input_inventory.json", {"files": inventory})
        report = validation_report(spec, errors, warnings, scene, artifacts, export_errors, checks)
        write_json(output_dir / "validation_report.json", report)
        status = "partial" if warnings or export_errors or not checks.get("pdf_valid") or "png_dimensions" not in checks else "completed"
        uncertainties = list(spec.get("metadata", {}).get("uncertainties", []))
        uncertainties += [f"Export warning: {e['error']}" for e in export_errors]
        if warnings: uncertainties.append("Automated validation emitted warnings; inspect validation_report.json and the preview.")
        if status == "partial" and not uncertainties: uncertainties.append("One or more export/preview checks are incomplete.")
        manifest = {name: {"sha256": sha256_file(output_dir / rel), "bytes": (output_dir / rel).stat().st_size}
                    for name, rel in artifacts.items() if (output_dir / rel).is_file()}
        write_json(output_dir / "artifact_manifest.json", manifest)
        artifacts["artifact_manifest"] = "artifact_manifest.json"
        result.update({"status": status, "primary_output": "figure.svg", "artifacts": artifacts,
                       "sources": smap["sources"], "source_map": "source_map.json", "uncertainties": uncertainties,
                       "changes": changes, "validation": report, "spec_sha256": sha256_file(spec_path)})
        write_json(output_dir / "result.json", result)
        return 0
    except Exception as exc:
        result.update({"status": "failed", "primary_output": None,
                       "uncertainties": [f"Unrecoverable rendering error: {type(exc).__name__}: {exc}"],
                       "validation": {"errors": [{"code": "render_exception", "path": str(spec_path), "message": str(exc)}], "warnings": []}})
        write_json(output_dir / "result.json", result)
        print(traceback.format_exc(), file=sys.stderr)
        return 1


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", nargs="?", default="run", choices=("run", "bootstrap", "validate", "render"))
    p.add_argument("--input-dir", default="/input")
    p.add_argument("--work-dir", default="/app/work")
    p.add_argument("--output-dir", default="/app/output")
    p.add_argument("--spec", help="Agent-authored figure_spec.json; default WORK_DIR/figure_spec.json")
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    if args.command == "bootstrap": return bootstrap(args)
    if args.command == "validate": return validate_only(args)
    if args.command == "render": return render(args)
    spec = Path(args.spec).resolve() if args.spec else Path(args.work_dir).resolve() / "figure_spec.json"
    return render(args) if spec.is_file() else bootstrap(args)


if __name__ == "__main__":
    raise SystemExit(main())
