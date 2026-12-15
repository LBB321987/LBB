#!/usr/bin/env python3
"""Deterministic, source-bound scientific figure kernel. No network access.

The agent supplies scientific judgement in figure_spec.json; this module only
validates, lays out, renders, exports and audits that explicit specification.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

SKILL_KIND = "relationship_schematic"
SCHEMA_VERSION = "1.0"
SVG_NS = "http://www.w3.org/2000/svg"
INKSCAPE_NS = "http://www.inkscape.org/namespaces/inkscape"
PALETTE = ["#2563eb", "#e11d48", "#059669", "#7c3aed", "#d97706", "#0891b2", "#4f46e5", "#be123c"]
EDGE_TYPES = {
    "activation", "inhibition", "binding", "association", "modification",
    "transport", "flow", "material", "energy", "information", "sequence",
    "dependency", "contains", "reflux", "feedback", "unknown",
}
NODE_SHAPES = {"rect", "rounded", "ellipse", "circle", "diamond", "hexagon", "cylinder"}
CHART_TYPES = {"bar", "line", "scatter", "box", "heatmap"}
LAYER_ORDER = ("background", "groups", "story_panels", "edges", "edge_markers", "nodes",
               "chart_grid", "chart_axes", "chart_marks", "chart_errorbars", "node_labels",
               "edge_labels", "group_labels", "chart_labels", "story_text", "annotations", "legend", "title")


class SpecError(ValueError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SpecError(f"Cannot read JSON {path}: {exc}") from exc


def load_case(input_dir: Path) -> dict:
    path = input_dir / "case.json"
    if not path.exists():
        return {}
    value = load_json(path)
    if not isinstance(value, dict):
        raise SpecError("/input/case.json must contain an object")
    return value


def result_base(case: dict, spec_path: Path | None = None) -> dict:
    """Preserve both the complete contract and any non-colliding contract keys."""
    contract = deepcopy(case.get("output_contract", {}))
    result = {
        "case_id": case.get("case_id", case.get("id", "unknown")),
        "output_contract": contract,
        "input_output_contract": deepcopy(contract),
        "status": "running",
        "kind": SKILL_KIND,
        "primary_output": None,
        "artifacts": {},
        "sources": [],
        "uncertainties": ["Scientific content has not yet been validated."],
        "changes": [],
        "validation": {"errors": [], "warnings": []},
        "spec": str(spec_path) if spec_path else None,
    }
    if isinstance(contract, dict):
        for key, value in contract.items():
            result.setdefault(str(key), deepcopy(value))
    return result


def inventory_inputs(input_dir: Path, work_dir: Path) -> list[dict]:
    """Inventory actual materials; text previews are aids, never extracted answers."""
    records = []
    if not input_dir.is_dir():
        raise SpecError(f"Input directory does not exist: {input_dir}")
    for path in sorted((p for p in input_dir.rglob("*") if p.is_file()), key=lambda p: p.as_posix()):
        rel = path.relative_to(input_dir).as_posix()
        rec = {"path": rel, "bytes": path.stat().st_size, "sha256": sha256_file(path), "preview_status": "not_attempted"}
        suffix = path.suffix.lower()
        try:
            if suffix in {".txt", ".md", ".json", ".csv", ".tsv", ".xml", ".svg", ".yaml", ".yml"}:
                rec["preview"] = path.read_text(encoding="utf-8", errors="replace")[:12000]
                rec["preview_status"] = "utf8_preview_truncated_at_12000_chars"
            elif suffix in {".xlsx", ".xlsm"}:
                import openpyxl
                wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
                preview = {}
                for ws in wb.worksheets:
                    preview[ws.title] = [list(row) for row in ws.iter_rows(min_row=1, max_row=30, values_only=True)]
                wb.close()
                rec["preview"] = preview
                rec["preview_status"] = "first_30_rows_per_sheet"
            elif suffix == ".pdf":
                exe = shutil.which("pdftotext")
                if exe:
                    proc = subprocess.run([exe, "-layout", str(path), "-"], capture_output=True, timeout=60)
                    rec["preview"] = proc.stdout.decode("utf-8", errors="replace")[:12000]
                    rec["preview_status"] = "pdftotext" if proc.returncode == 0 else f"pdftotext_failed_{proc.returncode}"
                    if proc.returncode:
                        rec["preview_error"] = proc.stderr.decode("utf-8", errors="replace")[:1000]
                else:
                    rec["preview_status"] = "pdf_parser_unavailable_use_agent_pdf_tool"
            else:
                rec["preview_status"] = "binary_requires_agent_material_reader"
        except Exception as exc:  # inventory must remain available for honest partial output
            rec["preview_status"] = "preview_failed"
            rec["preview_error"] = str(exc)
        records.append(rec)
    write_json(work_dir / "input_inventory.json", {"input_dir": str(input_dir), "files": records})
    return records


def scaffold_spec() -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": SKILL_KIND,
        "title": "TODO: source-bound figure title",
        "canvas": {"width": 1200, "height": 700, "dpi": 300, "background": "#ffffff"},
        "sources": [{"id": "S1", "path": "task.md", "locator": "TODO line/section", "evidence": "TODO exact supporting excerpt"}],
        "nodes": [], "edges": [], "groups": [], "texts": [],
        "metadata": {"assumptions": [], "uncertainties": ["Replace every TODO after reading actual materials."]},
        "changes": [],
    }


def _err(errors, code, path, message):
    errors.append({"code": code, "path": path, "message": message})


def _warn(warnings, code, path, message):
    warnings.append({"code": code, "path": path, "message": message})


def _unique_ids(items, label, errors):
    seen = set()
    for i, item in enumerate(items):
        ident = item.get("id") if isinstance(item, dict) else None
        if not ident or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", str(ident)):
            _err(errors, "invalid_id", f"{label}[{i}].id", "ID must match [A-Za-z][A-Za-z0-9_.-]*")
        elif ident in seen:
            _err(errors, "duplicate_id", f"{label}[{i}].id", f"Duplicate ID {ident}")
        seen.add(ident)
    return seen


def _check_sources(items, label, source_ids, errors, required=True):
    for i, item in enumerate(items):
        refs = item.get("source_ids", [])
        if required and not refs:
            _err(errors, "missing_source", f"{label}[{i}].source_ids", "At least one source ID is required")
        for ref in refs or []:
            if ref not in source_ids:
                _err(errors, "unknown_source", f"{label}[{i}].source_ids", f"Unknown source ID {ref}")


def normalize_spec(spec: dict) -> dict:
    spec = deepcopy(spec)
    if "chart" in spec:
        if spec.get("charts"):
            raise SpecError("Use either chart or charts, not both")
        spec["charts"] = [spec.pop("chart")]
    for key in ("sources", "nodes", "edges", "groups", "texts", "charts", "changes"):
        spec.setdefault(key, [])
    spec.setdefault("canvas", {})
    spec["canvas"].setdefault("width", 1200)
    spec["canvas"].setdefault("height", 700)
    spec["canvas"].setdefault("dpi", 300)
    spec["canvas"].setdefault("background", "#ffffff")
    spec.setdefault("metadata", {})
    spec["metadata"].setdefault("uncertainties", [])
    spec["metadata"].setdefault("assumptions", [])
    return spec


def _validate_chart(chart, ci, source_ids, input_dir, errors, warnings):
    base = f"charts[{ci}]"
    ctype = chart.get("type")
    if ctype not in CHART_TYPES:
        _err(errors, "chart_type", base + ".type", f"Supported types: {sorted(CHART_TYPES)}")
        return
    if ctype != "heatmap":
        for axis in ("x", "y"):
            if not chart.get(axis, {}).get("label"):
                _err(errors, "axis_label", f"{base}.{axis}.label", "Axis label is required; include unit separately when applicable")
    for axis_name in ("x", "y"):
        axis = chart.get(axis_name, {})
        limits = [axis.get(k) for k in ("min", "max") if axis.get(k) is not None]
        if any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in limits):
            _err(errors, "axis_range", f"{base}.{axis_name}", "Axis limits must be finite numbers")
        elif axis.get("min") is not None and axis.get("max") is not None and axis["min"] >= axis["max"]:
            _err(errors, "axis_range", f"{base}.{axis_name}", "Axis min must be smaller than max")
    if ctype == "bar":
        ymin = chart.get("y", {}).get("min")
        if ymin not in (None, 0):
            _err(errors, "truncated_bar_axis", base + ".y.min", "Bar charts must start at zero unless the spec explicitly uses another chart type")
    if ctype == "heatmap":
        matrix = chart.get("matrix", {})
        rows, cols, values = matrix.get("rows", []), matrix.get("cols", []), matrix.get("values", [])
        if not rows or not cols or len(values) != len(rows) or any(len(r) != len(cols) for r in values):
            _err(errors, "heatmap_shape", base + ".matrix", "rows/cols and rectangular values are required")
            return
        for ref in ([matrix.get("source_id")] if matrix.get("source_id") else matrix.get("source_ids", [])):
            if ref not in source_ids:
                _err(errors, "unknown_source", base + ".matrix", f"Unknown matrix source ID {ref}")
        if not matrix.get("source_id") and not matrix.get("source_ids"):
            _err(errors, "missing_source", base + ".matrix.source_id", "Matrix source is required")
        for ri, row in enumerate(values):
            for xi, value in enumerate(row):
                if not isinstance(value, (int, float)) or not math.isfinite(value):
                    _err(errors, "nonfinite", f"{base}.matrix.values[{ri}][{xi}]", "Heatmap values must be finite numbers")
        if not chart.get("color_scale", {}).get("label"):
            _warn(warnings, "colorbar_label", base + ".color_scale.label", "Color scale should state its meaning and unit")
        return
    series = chart.get("series", [])
    if not series:
        _err(errors, "no_series", base + ".series", "At least one source-bound series is required")
        return
    names = [s.get("name") for s in series]
    if len(set(names)) != len(names) or any(not n for n in names):
        _err(errors, "series_names", base + ".series", "Series names must be nonempty and unique")
    for si, ser in enumerate(series):
        if not ser.get("source_ids"):
            _warn(warnings, "series_source", f"{base}.series[{si}].source_ids", "Point-level sources are primary; series-level source is also recommended")
        points = ser.get("data", [])
        if not points:
            _err(errors, "empty_series", f"{base}.series[{si}].data", "Series cannot be empty")
        seen_x = set()
        for pi, point in enumerate(points):
            p = f"{base}.series[{si}].data[{pi}]"
            if not isinstance(point, dict):
                _err(errors, "point_object", p, "Each point must be an object with x/y/source_id/row/column")
                continue
            y = point.get("y")
            if not isinstance(y, (int, float)) or isinstance(y, bool) or not math.isfinite(y):
                _err(errors, "invalid_y", p + ".y", "y must be a finite source value")
            if "x" not in point:
                _err(errors, "missing_x", p + ".x", "x is required (number or verbatim category)")
            key = str(point.get("x"))
            if ctype in {"bar", "line"} and key in seen_x:
                _err(errors, "duplicate_x", p + ".x", f"Duplicate x {key} in ordered series")
            seen_x.add(key)
            if point.get("source_id") not in source_ids:
                _err(errors, "point_source", p + ".source_id", "A declared source_id is required for every point")
            if point.get("row") is None or not point.get("column"):
                _err(errors, "cell_mapping", p, "row (1-based data row) and column (y field) are required")
            if point.get("yerr") is not None:
                if not isinstance(point["yerr"], (int, float)) or point["yerr"] < 0:
                    _err(errors, "invalid_error", p + ".yerr", "Error length must be nonnegative")
                if not chart.get("error_meaning"):
                    _err(errors, "error_meaning", base + ".error_meaning", "Define SD/SEM/CI/etc.; do not guess")
            _audit_point(point, p, input_dir, errors, warnings)
    explicit = chart.get("legend_labels")
    if explicit is not None and list(explicit) != names:
        _err(errors, "legend_mismatch", base + ".legend_labels", "Legend order/labels must exactly match series order/names")
    if len(names) > len(PALETTE):
        _warn(warnings, "palette_cycle", base + ".series", "More series than the default palette; declare distinguishable colors/markers")


def _audit_point(point, path, input_dir, errors, warnings):
    # Exact CSV/TSV cell audit; unsupported tabular formats remain explicitly manual.
    source_path = point.get("source_path")
    if not source_path:
        return
    full = (input_dir / source_path).resolve()
    try:
        full.relative_to(input_dir.resolve())
    except ValueError:
        _err(errors, "source_escape", path + ".source_path", "Source path must stay under input_dir")
        return
    if not full.exists():
        _err(errors, "source_missing", path + ".source_path", f"Missing {source_path}")
        return
    if full.suffix.lower() not in {".csv", ".tsv"}:
        _warn(warnings, "manual_cell_audit", path, "Automatic exact-cell audit currently supports CSV/TSV; verify this spreadsheet cell manually")
        return
    try:
        with full.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f, delimiter="\t" if full.suffix.lower() == ".tsv" else ","))
        record = rows[int(point["row"]) - 1]
        actual = record[point["column"]]
        expected = float(point["y"])
        if not math.isclose(float(actual), expected, rel_tol=0, abs_tol=1e-12):
            _err(errors, "source_value_mismatch", path + ".y", f"Source cell is {actual!r}, spec has {point['y']!r}")
        if point.get("x_column"):
            xactual = record[point["x_column"]]
            xexpected = point.get("x")
            same = str(xactual) == str(xexpected)
            if not same:
                try:
                    same = math.isclose(float(xactual), float(xexpected), rel_tol=0, abs_tol=1e-12)
                except (TypeError, ValueError):
                    pass
            if not same:
                _err(errors, "source_x_mismatch", path + ".x", f"Source x cell is {xactual!r}, spec has {xexpected!r}")
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        _err(errors, "cell_audit", path, f"Cannot audit source cell: {exc}")


def validate_spec(raw_spec: dict, input_dir: Path) -> tuple[dict, list, list]:
    errors, warnings = [], []
    if not isinstance(raw_spec, dict):
        raise SpecError("figure_spec.json must contain a JSON object")
    spec = normalize_spec(raw_spec)
    if spec.get("schema_version") != SCHEMA_VERSION:
        _err(errors, "schema_version", "schema_version", f"Expected {SCHEMA_VERSION}")
    if spec.get("kind") != SKILL_KIND:
        _err(errors, "wrong_skill", "kind", f"This renderer requires kind={SKILL_KIND!r}")
    canvas = spec["canvas"]
    for dim in ("width", "height"):
        value = canvas.get(dim)
        if not isinstance(value, (int, float)) or not 240 <= value <= 5000:
            _err(errors, "canvas", f"canvas.{dim}", "Dimension must be 240..5000 viewBox units")
    if not 72 <= canvas.get("dpi", 0) <= 1200:
        _err(errors, "dpi", "canvas.dpi", "DPI must be 72..1200")
    source_ids = _unique_ids(spec["sources"], "sources", errors)
    if not spec["sources"]:
        _err(errors, "no_sources", "sources", "Declare actual evidence sources")
    for i, source in enumerate(spec["sources"]):
        if not source.get("locator") or not source.get("evidence") or "TODO" in str(source):
            _err(errors, "source_detail", f"sources[{i}]", "Real locator and exact/supporting evidence are required; TODO is forbidden")
        if source.get("path"):
            path = (input_dir / source["path"]).resolve()
            try:
                path.relative_to(input_dir.resolve())
            except ValueError:
                _err(errors, "source_escape", f"sources[{i}].path", "Source must be under input_dir")
                continue
            if not path.is_file():
                _err(errors, "source_missing", f"sources[{i}].path", f"No such actual material: {source['path']}")
    node_ids = _unique_ids(spec["nodes"], "nodes", errors)
    _unique_ids(spec["edges"], "edges", errors)
    group_ids = _unique_ids(spec["groups"], "groups", errors)
    _unique_ids(spec["texts"], "texts", errors)
    _check_sources(spec["nodes"], "nodes", source_ids, errors)
    _check_sources(spec["edges"], "edges", source_ids, errors)
    _check_sources(spec["groups"], "groups", source_ids, errors)
    _check_sources(spec["texts"], "texts", source_ids, errors, required=False)
    for i, node in enumerate(spec["nodes"]):
        if not node.get("label"):
            _err(errors, "node_label", f"nodes[{i}].label", "Verbatim/source-bound label required")
        if node.get("shape", "rounded") not in NODE_SHAPES:
            _err(errors, "node_shape", f"nodes[{i}].shape", f"Choose from {sorted(NODE_SHAPES)}")
        if node.get("group") and node["group"] not in group_ids:
            _err(errors, "node_group", f"nodes[{i}].group", "Unknown group")
        for dim in ("x", "y", "w", "h"):
            if dim in node and (not isinstance(node[dim], (int, float)) or not math.isfinite(node[dim])):
                _err(errors, "node_geometry", f"nodes[{i}].{dim}", "Finite number required")
        if any(isinstance(node.get(k), (int, float)) and node[k] <= 0 for k in ("w", "h")):
            _err(errors, "node_geometry", f"nodes[{i}]", "Node width and height must be positive")
    directed_pairs = {}
    for i, edge in enumerate(spec["edges"]):
        etype = edge.get("type", "association")
        if etype not in EDGE_TYPES:
            _err(errors, "edge_type", f"edges[{i}].type", f"Choose from {sorted(EDGE_TYPES)}")
        if edge.get("from") not in node_ids or edge.get("to") not in node_ids:
            _err(errors, "edge_endpoint", f"edges[{i}]", "Both endpoints must reference declared nodes")
        pair = (edge.get("from"), edge.get("to"))
        if pair in directed_pairs and {etype, directed_pairs[pair]} == {"activation", "inhibition"}:
            _err(errors, "contradictory_edges", f"edges[{i}]", "Same directed pair cannot be both activation and inhibition")
        directed_pairs[pair] = etype
        if etype == "unknown":
            if not edge.get("uncertainty"):
                _err(errors, "unknown_edge", f"edges[{i}].uncertainty", "Unknown edges must state what is unresolved")
            else:
                _warn(warnings, "declared_unknown_relation", f"edges[{i}].uncertainty", str(edge["uncertainty"]))
    for i, group in enumerate(spec["groups"]):
        if any(not isinstance(group.get(k), (int, float)) for k in ("x", "y", "w", "h")):
            _err(errors, "group_geometry", f"groups[{i}]", "Groups require finite x/y/w/h")
        elif group["w"] <= 0 or group["h"] <= 0:
            _err(errors, "group_geometry", f"groups[{i}]", "Group width and height must be positive")
        if group.get("shape", "rounded") not in NODE_SHAPES:
            _err(errors, "group_shape", f"groups[{i}].shape", f"Choose from {sorted(NODE_SHAPES)}")
    for i, text in enumerate(spec["texts"]):
        if not text.get("text") or any(not isinstance(text.get(k), (int, float)) for k in ("x", "y")):
            _err(errors, "annotation_geometry", f"texts[{i}]", "Annotations require text and finite x/y")
    for ci, chart in enumerate(spec["charts"]):
        _validate_chart(chart, ci, source_ids, input_dir, errors, warnings)
    for key, item in spec.get("story", {}).items():
        for ref in item.get("source_ids", []):
            if ref not in source_ids:
                _err(errors, "unknown_source", f"story.{key}.source_ids", f"Unknown source ID {ref}")
    _validate_layout(spec, errors, warnings)
    _validate_specialized(spec, node_ids, group_ids, errors, warnings)
    if not spec["nodes"] and not spec["charts"] and not spec.get("story"):
        _err(errors, "empty_figure", "nodes/charts/story", "No renderable scientific content")
    if not spec.get("changes"):
        _warn(warnings, "change_log", "changes", "No edits recorded; initial creation should normally have a creation record")
    for i, change in enumerate(spec.get("changes", [])):
        if not change.get("action") or not change.get("reason"):
            _err(errors, "change_record", f"changes[{i}]", "Each change needs action and reason")
    if spec["metadata"].get("uncertainties"):
        for item in spec["metadata"]["uncertainties"]:
            _warn(warnings, "declared_uncertainty", "metadata.uncertainties", str(item))
    return spec, errors, warnings


def _validate_layout(spec, errors, warnings):
    width, height = spec["canvas"]["width"], spec["canvas"]["height"]
    groups = {g["id"]: g for g in spec["groups"] if "id" in g}
    boxes = []
    for i, node in enumerate(spec["nodes"]):
        if not all(isinstance(node.get(k), (int, float)) for k in ("x", "y", "w", "h")):
            continue  # deterministic auto-layout will supply missing geometry
        x0, y0 = node["x"]-node["w"]/2, node["y"]-node["h"]/2
        x1, y1 = node["x"]+node["w"]/2, node["y"]+node["h"]/2
        if x0 < 0 or y0 < 0 or x1 > width or y1 > height:
            _warn(warnings, "canvas_overflow", f"nodes[{i}]", "Node extends beyond the canvas; adjust layout and inspect preview")
        if node.get("group") in groups:
            g = groups[node["group"]]
            if all(isinstance(g.get(k), (int, float)) for k in ("x", "y", "w", "h")):
                if x0 < g["x"] or y0 < g["y"] or x1 > g["x"]+g["w"] or y1 > g["y"]+g["h"]:
                    _err(errors, "group_containment", f"nodes[{i}].group", "Declared visual group does not contain the node bounds")
        boxes.append((i, node, x0, y0, x1, y1))
    for a in range(len(boxes)):
        for b in range(a+1, len(boxes)):
            ia, na, ax0, ay0, ax1, ay1 = boxes[a]
            ib, nb, bx0, by0, bx1, by1 = boxes[b]
            if na.get("allow_overlap") or nb.get("allow_overlap"):
                continue
            area = max(0, min(ax1, bx1)-max(ax0, bx0))*max(0, min(ay1, by1)-max(ay0, by0))
            smaller = min((ax1-ax0)*(ay1-ay0), (bx1-bx0)*(by1-by0))
            if smaller and area/smaller > .1:
                _warn(warnings, "node_overlap", f"nodes[{ia}]/nodes[{ib}]", f"Nodes {na['id']} and {nb['id']} overlap; allow_overlap must be scientifically intentional")
    for i, group in enumerate(spec["groups"]):
        if all(isinstance(group.get(k), (int, float)) for k in ("x", "y", "w", "h")):
            if group["x"] < 0 or group["y"] < 0 or group["x"]+group["w"] > width or group["y"]+group["h"] > height:
                _warn(warnings, "canvas_overflow", f"groups[{i}]", "Group extends beyond canvas")
    for i, chart in enumerate(spec["charts"]):
        region = chart.get("region")
        if region and all(isinstance(region.get(k), (int, float)) for k in ("x", "y", "w", "h")):
            if region["x"] < 0 or region["y"] < 0 or region["x"]+region["w"] > width or region["y"]+region["h"] > height:
                _warn(warnings, "canvas_overflow", f"charts[{i}].region", "Chart region extends beyond canvas")


def _validate_specialized(spec, node_ids, group_ids, errors, warnings):
    kind = spec["kind"]
    nodes, edges = spec["nodes"], spec["edges"]
    if kind == "relationship_schematic":
        if len(nodes) < 2 or not edges:
            _err(errors, "relationship_content", "nodes/edges", "Relationship schematic requires at least two sourced nodes and one typed edge")
        adjacency = defaultdict(list)
        for edge in edges:
            if edge.get("type") == "contains":
                adjacency[edge["from"]].append(edge["to"])
        if _has_cycle(adjacency, node_ids):
            _err(errors, "containment_cycle", "edges", "contains relations must form an acyclic hierarchy")
    elif kind == "data_chart":
        if not spec["charts"]:
            _err(errors, "chart_required", "charts", "Data-chart skill requires source-bound chart data")
    elif kind == "biological_pathway":
        if not nodes or not edges:
            _err(errors, "pathway_content", "nodes/edges", "Pathway requires biological entities and interactions")
        allowed = {"gene", "protein", "complex", "cell", "small_molecule", "receptor", "compartment", "phenotype", "other"}
        compartments = {g["id"] for g in spec["groups"] if g.get("kind") == "compartment"}
        labels = defaultdict(set)
        for i, node in enumerate(nodes):
            entity = node.get("entity_type")
            if entity not in allowed:
                _err(errors, "entity_type", f"nodes[{i}].entity_type", f"Declare one of {sorted(allowed)}; do not conflate gene/protein")
            labels[node.get("label")].add(entity)
            comp = node.get("compartment")
            if comp and comp not in compartments:
                _err(errors, "compartment", f"nodes[{i}].compartment", "Compartment must reference a declared compartment group")
            if entity in {"gene", "protein", "complex"} and not node.get("name_verbatim"):
                _warn(warnings, "verbatim_name", f"nodes[{i}].name_verbatim", "Record exact source spelling and species/context; aliases need explicit evidence")
        for label, types in labels.items():
            if "gene" in types and "protein" in types:
                _err(errors, "gene_protein_conflation", "nodes", f"Same label {label!r} used for gene and protein; disambiguate labels/IDs")
        for i, edge in enumerate(edges):
            if edge.get("type") not in {"activation", "inhibition", "binding", "association", "modification", "transport", "feedback", "unknown"}:
                _err(errors, "biological_semantic", f"edges[{i}].type", "Use explicit biological interaction semantics")
        connected = {e.get("from") for e in edges} | {e.get("to") for e in edges}
        for node in nodes:
            if node["id"] not in connected:
                _warn(warnings, "orphan_entity", f"nodes.{node['id']}", "Entity has no interaction; confirm it belongs in the mechanism")
    elif kind == "apparatus_workflow":
        if not nodes or not edges:
            _err(errors, "workflow_content", "nodes/edges", "Apparatus/workflow requires components/steps and connections")
        steps = {}
        for i, node in enumerate(nodes):
            if "step" in node:
                if not isinstance(node["step"], int) or node["step"] < 1:
                    _err(errors, "step_number", f"nodes[{i}].step", "Steps are positive integers")
                elif node["step"] in steps:
                    _err(errors, "duplicate_step", f"nodes[{i}].step", "Duplicate step number")
                steps[node["step"]] = node["id"]
        byid = {n["id"]: n for n in nodes}
        for i, edge in enumerate(edges):
            if edge.get("type") not in {"flow", "material", "energy", "information", "sequence", "dependency", "reflux", "feedback", "unknown"}:
                _err(errors, "workflow_semantic", f"edges[{i}].type", "Use material/energy/information/sequence/dependency/reflux semantics")
            a, b = byid.get(edge.get("from"), {}), byid.get(edge.get("to"), {})
            if edge.get("type") in {"sequence", "material", "flow", "energy", "information", "dependency"} and "step" in a and "step" in b:
                if a["step"] >= b["step"] and not edge.get("loop"):
                    _err(errors, "step_direction", f"edges[{i}]", "Directed workflow edge conflicts with ascending step numbers; true loops need loop=true")
            for side, node in (("from_port", a), ("to_port", b)):
                port = edge.get(side)
                declared = node.get("ports", [])
                if port and declared and port not in declared:
                    _err(errors, "unknown_port", f"edges[{i}].{side}", f"Port {port!r} not declared on {node.get('id')}")
                if declared and not port:
                    _warn(warnings, "unbound_port", f"edges[{i}].{side}", "Component declares ports; bind this connection explicitly")
    elif kind == "graphical_abstract":
        story = spec.get("story", {})
        for key in ("question", "method", "result", "conclusion"):
            item = story.get(key, {})
            if not item.get("text") or not item.get("source_ids"):
                _err(errors, "story_element", f"story.{key}", "Graphical abstract needs sourced question/method/result/conclusion")
        if story and not spec.get("layout", {}).get("custom") and (nodes or edges or spec["charts"]):
            _err(errors, "story_layout", "layout.custom", "Story layout is exclusive; set layout.custom=true for hand-placed panels")
        source_by_id = {s.get("id"): s for s in spec.get("sources", [])}
        for key, item in story.items():
            evidence = " ".join(str(source_by_id.get(ref, {}).get("evidence", "")) for ref in item.get("source_ids", []))
            for token in re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?", item.get("text", "")):
                if token not in evidence:
                    _warn(warnings, "numeric_provenance", f"story.{key}.text", f"Numeric token {token!r} is not verbatim in the cited evidence; verify units/scale manually")
        result_text = story.get("result", {}).get("text", "")
        if result_text and not re.search(r"\d|increase|decrease|change|提高|降低|变化|差异|无显著", result_text, re.I):
            _warn(warnings, "result_specificity", "story.result.text", "Core result should preserve a sourced qualitative or quantitative finding")


def _has_cycle(adjacency, nodes):
    visiting, done = set(), set()
    def visit(n):
        if n in visiting:
            return True
        if n in done:
            return False
        visiting.add(n)
        for m in adjacency.get(n, []):
            if visit(m):
                return True
        visiting.remove(n); done.add(n)
        return False
    return any(visit(n) for n in nodes if n not in done)


def layout_nodes(spec):
    """Fill missing node positions deterministically using directed longest ranks."""
    nodes = spec["nodes"]
    if not nodes:
        return
    byid = {n["id"]: n for n in nodes}
    ranks = {n["id"]: 0 for n in nodes}
    directed = [e for e in spec["edges"] if e.get("type") not in {"binding", "association", "contains"}]
    for _ in range(max(0, len(nodes) - 1)):
        changed = False
        for edge in directed:
            a, b = edge.get("from"), edge.get("to")
            if a in ranks and b in ranks and ranks[b] < ranks[a] + 1:
                ranks[b] = ranks[a] + 1; changed = True
        if not changed:
            break
    cap = max(ranks.values(), default=0)
    if cap >= len(nodes):
        ranks = {n["id"]: i % 4 for i, n in enumerate(nodes)}
    levels = defaultdict(list)
    for n in nodes:
        levels[ranks[n["id"]]].append(n)
    width, height = spec["canvas"]["width"], spec["canvas"]["height"]
    top = 100 if spec.get("title") else 35
    bottom = 95 if spec.get("legend", True) else 35
    cols = max(1, len(levels))
    for rank in sorted(levels):
        row = levels[rank]
        for j, n in enumerate(row):
            n.setdefault("w", 170)
            n.setdefault("h", 72)
            n.setdefault("x", (rank + 0.5) * width / cols)
            n.setdefault("y", top + (j + 0.5) * max(80, height - top - bottom) / len(row))
    for n in nodes:
        n.setdefault("w", 170); n.setdefault("h", 72)
        n.setdefault("x", width / 2); n.setdefault("y", height / 2)


def _scene_add(scene, layer, ident, ptype, **kwargs):
    scene.append({"layer": layer, "id": str(ident), "type": ptype, **kwargs})


def _text_width(text, size):
    return sum(size * (1.0 if ord(c) > 255 else 0.56) for c in str(text))


def wrap_text(text, max_width, size):
    lines = []
    for raw in str(text).splitlines() or [""]:
        if not max_width or _text_width(raw, size) <= max_width:
            lines.append(raw); continue
        current = ""
        tokens = list(raw) if any(ord(c) > 255 for c in raw) else re.findall(r"\S+\s*", raw)
        for token in tokens:
            if current and _text_width(current + token, size) > max_width:
                lines.append(current.strip()); current = token
            else:
                current += token
        if current:
            lines.append(current.strip())
    return lines or [""]


def _add_text(scene, layer, ident, x, y, text, size=20, anchor="middle", fill="#0f172a", weight="normal", max_width=None, **extra):
    _scene_add(scene, layer, ident, "text", x=x, y=y, text=str(text), size=size, anchor=anchor,
               fill=fill, weight=weight, max_width=max_width, line_height=1.25, **extra)


def _node_scene(scene, node):
    x, y, w, h = (float(node[k]) for k in ("x", "y", "w", "h"))
    fill, stroke = node.get("fill", "#eff6ff"), node.get("stroke", "#2563eb")
    shape = node.get("shape", "rounded")
    _scene_add(scene, "nodes", node["id"], "shape", shape=shape, x=x-w/2, y=y-h/2, w=w, h=h,
               fill=fill, stroke=stroke, sw=node.get("stroke_width", 2), source_ids=node.get("source_ids", []))
    label = str(node.get("label", ""))
    if node.get("step") is not None:
        label = f"{node['step']}. {label}"
    _add_text(scene, "node_labels", node["id"] + ".label", x, y, label, node.get("font_size", 19),
              max_width=w-18, weight="bold" if node.get("emphasis") else "normal", source_ids=node.get("source_ids", []))


def _boundary(node, toward):
    x, y, w, h = (float(node[k]) for k in ("x", "y", "w", "h"))
    tx, ty = toward
    dx, dy = tx-x, ty-y
    if dx == dy == 0:
        return x, y
    scale = 1 / max(abs(dx)/(w/2 or 1), abs(dy)/(h/2 or 1))
    return x + dx*scale, y + dy*scale


def _arrow(scene, edge_id, start, end, color, etype, dashed=False, sw=2.4):
    sx, sy = start; ex, ey = end
    _scene_add(scene, "edges", edge_id, "line", points=[[sx, sy], [ex, ey]], fill="none", stroke=color,
               sw=sw, dash="8,6" if dashed else None)
    angle = math.atan2(ey-sy, ex-sx)
    if etype == "inhibition":
        dx, dy = math.cos(angle), math.sin(angle)
        px, py = -dy*7, dx*7
        _scene_add(scene, "edge_markers", edge_id+".bar", "line", points=[[ex-px, ey-py], [ex+px, ey+py]],
                   fill="none", stroke=color, sw=sw+1)
    elif etype not in {"binding", "association", "contains"}:
        length, half = 13, 6
        dx, dy = math.cos(angle), math.sin(angle)
        px, py = -dy*half, dx*half
        tip = (ex, ey); base = (ex-dx*length, ey-dy*length)
        _scene_add(scene, "edge_markers", edge_id+".arrow", "polygon",
                   points=[list(tip), [base[0]+px, base[1]+py], [base[0]-px, base[1]-py]], fill=color, stroke=color, sw=1)


def _edge_scene(scene, edge, byid):
    a, b = byid[edge["from"]], byid[edge["to"]]
    color = edge.get("color", "#475569")
    etype = edge.get("type", "association")
    dashed = edge.get("dashed", etype in {"modification", "transport", "dependency", "information", "unknown", "feedback"})
    if edge.get("points"):
        pts = [[float(v) for v in p] for p in edge["points"]]
        for i in range(len(pts)-1):
            _arrow(scene, edge["id"] + f".segment{i}", pts[i], pts[i+1], color,
                   etype if i == len(pts)-2 else "association", dashed, edge.get("stroke_width", 2.4))
        mid = pts[len(pts)//2]
    elif edge["from"] == edge["to"]:
        x, y, w = a["x"], a["y"], a["w"]
        pts = [(x+w/2, y), (x+w/2+55, y-65), (x, y-65), (x, y-a["h"]/2)]
        for i in range(3):
            _arrow(scene, edge["id"]+f".segment{i}", pts[i], pts[i+1], color,
                   etype if i == 2 else "association", dashed)
        mid = (x+w/2+30, y-65)
    else:
        centers = (a["x"], a["y"]), (b["x"], b["y"])
        start, end = _boundary(a, centers[1]), _boundary(b, centers[0])
        _arrow(scene, edge["id"], start, end, color, etype, dashed, edge.get("stroke_width", 2.4))
        mid = ((start[0]+end[0])/2, (start[1]+end[1])/2)
    label = edge.get("label", "?" if etype == "unknown" else "")
    if label:
        _add_text(scene, "edge_labels", edge["id"]+".label", mid[0], mid[1]-9, label, 15,
                  fill=color, max_width=150, source_ids=edge.get("source_ids", []))


def _legend_scene(scene, spec):
    items = []
    if isinstance(spec.get("legend"), dict):
        items = spec["legend"].get("items", [])
    elif spec.get("legend") is False:
        return
    if not items:
        types = []
        for e in spec["edges"]:
            if e.get("type") not in types:
                types.append(e.get("type"))
        items = [{"label": t, "edge_type": t} for t in types]
        for ci, chart in enumerate(spec["charts"]):
            for si, ser in enumerate(chart.get("series", [])):
                items.append({"label": ser.get("name"), "color": ser.get("color", PALETTE[si % len(PALETTE)]), "marker": ser.get("marker", "square")})
    if not items:
        return
    width, height = spec["canvas"]["width"], spec["canvas"]["height"]
    x, y = 35, height-38
    for i, item in enumerate(items):
        label = str(item.get("label", ""))
        _add_text(scene, "legend", f"legend.{i}.label", x+32, y, label, 14, anchor="start", max_width=150)
        if item.get("edge_type"):
            et = item["edge_type"]
            _arrow(scene, f"legend.{i}", (x, y-5), (x+25, y-5), item.get("color", "#475569"), et,
                   et in {"modification", "transport", "dependency", "information", "unknown", "feedback"}, 2)
        else:
            _scene_add(scene, "legend", f"legend.{i}.mark", "shape", shape="rect", x=x+4, y=y-13, w=16, h=16,
                       fill=item.get("color", PALETTE[i % len(PALETTE)]), stroke="#334155", sw=1)
        x += min(230, max(105, _text_width(label, 14)+65))
        if x > width-130:
            x = 35; y -= 26


def _numeric_range(charts):
    vals = []
    for chart in charts:
        for ser in chart.get("series", []):
            for p in ser.get("data", []):
                if isinstance(p.get("y"), (int, float)):
                    err = p.get("yerr", 0) or 0
                    vals.extend([p["y"]-err, p["y"]+err])
    return vals


def _ticks(vmin, vmax, count=5):
    if vmin == vmax:
        return [vmin]
    raw = (vmax-vmin)/count
    mag = 10**math.floor(math.log10(abs(raw))) if raw else 1
    step = min((1, 2, 5, 10), key=lambda m: abs(raw/mag-m))*mag
    start = math.ceil(vmin/step)*step
    out = []
    v = start
    while v <= vmax+step*1e-8:
        out.append(0 if abs(v) < step*1e-10 else v); v += step
    return out


def _fmt(v):
    return f"{v:.4g}" if isinstance(v, (float, int)) else str(v)


def _chart_scene(scene, chart, ci, spec):
    region = chart.get("region", {})
    cw, ch = spec["canvas"]["width"], spec["canvas"]["height"]
    rx, ry = region.get("x", 90), region.get("y", 90 if spec.get("title") else 35)
    rw, rh = region.get("w", cw-160), region.get("h", ch-ry-110)
    left, top = rx+75, ry+35
    pw, ph = max(50, rw-125), max(50, rh-100)
    prefix = f"chart{ci}"
    if chart.get("title"):
        _add_text(scene, "chart_labels", prefix+".title", rx+rw/2, ry+5, chart["title"], 19, weight="bold")
    if chart.get("type") == "heatmap":
        _heatmap_scene(scene, chart, prefix, left, top, pw, ph)
        return
    series = chart.get("series", [])
    allpts = [p for s in series for p in s.get("data", [])]
    yvals = _numeric_range([chart]) or [0, 1]
    if chart.get("type") == "bar":
        ymin = chart.get("y", {}).get("min", min(0, min(yvals)))
        ymax = chart.get("y", {}).get("max", max(0, max(yvals)))
    else:
        ymin = chart.get("y", {}).get("min", min(yvals))
        ymax = chart.get("y", {}).get("max", max(yvals))
    if chart.get("type") == "bar" and ymin == ymax == 0 and chart.get("y", {}).get("max") is None:
        ymax = 1
    if ymin == ymax:
        ymin -= 0.5; ymax += 0.5
    pad = (ymax-ymin)*0.06
    if chart.get("y", {}).get("max") is None: ymax += pad
    if chart.get("y", {}).get("min") is None and chart.get("type") != "bar": ymin -= pad
    numeric_x = all(isinstance(p.get("x"), (int, float)) for p in allpts)
    categories = []
    if not numeric_x:
        for p in allpts:
            if str(p["x"]) not in categories: categories.append(str(p["x"]))
    if numeric_x:
        xvals = [float(p["x"]) for p in allpts] or [0, 1]
        xmin = chart.get("x", {}).get("min", min(xvals)); xmax = chart.get("x", {}).get("max", max(xvals))
        if xmin == xmax: xmin -= .5; xmax += .5
    else:
        xmin, xmax = 0, max(1, len(categories))
    def X(v):
        if numeric_x: return left+(float(v)-xmin)/(xmax-xmin)*pw
        return left+(categories.index(str(v))+.5)/len(categories)*pw
    def Y(v): return top+ph-(float(v)-ymin)/(ymax-ymin)*ph
    _scene_add(scene, "chart_axes", prefix+".xaxis", "line", points=[[left, top+ph], [left+pw, top+ph]], stroke="#334155", sw=1.5)
    _scene_add(scene, "chart_axes", prefix+".yaxis", "line", points=[[left, top], [left, top+ph]], stroke="#334155", sw=1.5)
    for ti, tick in enumerate(_ticks(ymin, ymax)):
        yy = Y(tick)
        _scene_add(scene, "chart_grid", f"{prefix}.ytick{ti}", "line", points=[[left-5, yy], [left+pw, yy]], stroke="#e2e8f0", sw=.8)
        _add_text(scene, "chart_labels", f"{prefix}.ytick{ti}.label", left-9, yy, _fmt(tick), 13, anchor="end")
    xticks = _ticks(xmin, xmax) if numeric_x else categories
    for ti, tick in enumerate(xticks):
        xx = X(tick)
        _scene_add(scene, "chart_axes", f"{prefix}.xtick{ti}", "line", points=[[xx, top+ph], [xx, top+ph+5]], stroke="#334155", sw=1)
        _add_text(scene, "chart_labels", f"{prefix}.xtick{ti}.label", xx, top+ph+21, _fmt(tick), 13, max_width=min(130, pw/max(1, len(xticks))))
    xlabel = chart.get("x", {}).get("label", "") + (f" ({chart['x']['unit']})" if chart.get("x", {}).get("unit") else "")
    ylabel = chart.get("y", {}).get("label", "") + (f" ({chart['y']['unit']})" if chart.get("y", {}).get("unit") else "")
    _add_text(scene, "chart_labels", prefix+".xlabel", left+pw/2, top+ph+62, xlabel, 16)
    _add_text(scene, "chart_labels", prefix+".ylabel", rx+15, top+ph/2, ylabel, 16, rotate=-90)
    if chart.get("type") == "bar":
        groups = categories if not numeric_x else [str(p["x"]) for p in allpts]
        nser = len(series)
        for si, ser in enumerate(series):
            for pi, p in enumerate(ser.get("data", [])):
                xx = X(p["x"]); yy = Y(p["y"]); zero = Y(max(0, ymin))
                slot = pw/max(1, len(groups)); bw = slot*.72/nser
                x0 = xx-slot*.36+si*bw
                ident = f"{prefix}.series{si}.point{pi}"
                _scene_add(scene, "chart_marks", ident, "shape", shape="rect", x=x0, y=min(yy, zero), w=bw*.92,
                           h=abs(zero-yy), fill=ser.get("color", PALETTE[si % len(PALETTE)]), stroke="#334155", sw=.8,
                           source_ids=[p.get("source_id")], data={"x": p.get("x"), "y": p.get("y"), "row": p.get("row"), "column": p.get("column")})
                _errorbar_scene(scene, chart, ident, xx-slot*.36+(si+.46)*bw, p, Y)
    else:
        for si, ser in enumerate(series):
            pts = ser.get("data", [])
            color = ser.get("color", PALETTE[si % len(PALETTE)])
            if chart.get("type") == "line" and len(pts) > 1:
                _scene_add(scene, "chart_marks", f"{prefix}.series{si}.line", "line", points=[[X(p["x"]), Y(p["y"])] for p in pts], stroke=color, sw=2)
            if chart.get("type") == "box":
                _box_scene(scene, chart, si, ser, prefix, left, top, pw, ph, X, Y, color)
                continue
            for pi, p in enumerate(pts):
                ident = f"{prefix}.series{si}.point{pi}"
                _scene_add(scene, "chart_marks", ident, "shape", shape=ser.get("marker", "circle"), x=X(p["x"])-5, y=Y(p["y"])-5,
                           w=10, h=10, fill=color, stroke="#ffffff", sw=.8, source_ids=[p.get("source_id")],
                           data={"x": p.get("x"), "y": p.get("y"), "row": p.get("row"), "column": p.get("column")})
                _errorbar_scene(scene, chart, ident, X(p["x"]), p, Y)


def _errorbar_scene(scene, chart, ident, xx, point, Y):
    if point.get("yerr") is None: return
    y1, y2 = Y(point["y"]-point["yerr"]), Y(point["y"]+point["yerr"])
    refs = [point.get("source_id")] if point.get("source_id") else []
    payload = {"y": point.get("y"), "yerr": point.get("yerr"), "meaning": chart.get("error_meaning"), "row": point.get("row"), "column": point.get("column")}
    _scene_add(scene, "chart_errorbars", ident+".error", "line", points=[[xx, y1], [xx, y2]], stroke="#334155", sw=1.3, source_ids=refs, data=payload)
    for suffix, yy in (("low", y1), ("high", y2)):
        _scene_add(scene, "chart_errorbars", ident+".error."+suffix, "line", points=[[xx-4, yy], [xx+4, yy]], stroke="#334155", sw=1.3, source_ids=refs, data=payload)


def _percentile(values, q):
    values = sorted(values); pos = (len(values)-1)*q; lo = int(math.floor(pos)); hi = int(math.ceil(pos))
    return values[lo]+(values[hi]-values[lo])*(pos-lo)


def _box_scene(scene, chart, si, ser, prefix, left, top, pw, ph, X, Y, color):
    points = ser.get("data", [])
    values = [p["y"] for p in points]
    if not values: return
    center = X(points[0].get("x", si))
    q1, med, q3 = (_percentile(values, q) for q in (.25, .5, .75))
    low, high = min(values), max(values)
    bw = min(45, pw/max(4, len(chart.get("series", [])))*.4)
    refs = ser.get("source_ids") or sorted({p.get("source_id") for p in points if p.get("source_id")})
    payload = {"summary": {"min": low, "q1": q1, "median": med, "q3": q3, "max": high},
               "convention": "linear percentile; min/max whiskers", "source_rows": [p.get("row") for p in points]}
    _scene_add(scene, "chart_marks", f"{prefix}.series{si}.box", "shape", shape="rect", x=center-bw/2, y=Y(q3), w=bw, h=Y(q1)-Y(q3), fill=color, stroke="#334155", sw=1.2, source_ids=refs, data=payload)
    for suffix, a, b in (("median", (center-bw/2, Y(med)), (center+bw/2, Y(med))), ("whisker", (center, Y(low)), (center, Y(high)))):
        _scene_add(scene, "chart_marks", f"{prefix}.series{si}.{suffix}", "line", points=[list(a), list(b)], stroke="#334155", sw=1.5, source_ids=refs, data=payload)


def _heatmap_scene(scene, chart, prefix, left, top, pw, ph):
    matrix = chart["matrix"]; rows, cols, vals = matrix["rows"], matrix["cols"], matrix["values"]
    flat = [v for row in vals for v in row]; vmin, vmax = min(flat), max(flat)
    cmin = chart.get("color_scale", {}).get("min_color", "#eff6ff"); cmax = chart.get("color_scale", {}).get("max_color", "#1d4ed8")
    def rgb(c): return tuple(int(c.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
    a, b = rgb(cmin), rgb(cmax)
    def color(v):
        t = .5 if vmax == vmin else (v-vmin)/(vmax-vmin)
        return "#" + "".join(f"{round(a[i]+t*(b[i]-a[i])):02x}" for i in range(3))
    cellw, cellh = pw/len(cols), ph/len(rows)
    matrix_refs = [matrix["source_id"]] if matrix.get("source_id") else matrix.get("source_ids", [])
    for ri, row in enumerate(vals):
        for xi, value in enumerate(row):
            _scene_add(scene, "chart_marks", f"{prefix}.r{ri}.c{xi}", "shape", shape="rect", x=left+xi*cellw, y=top+ri*cellh,
                       w=cellw, h=cellh, fill=color(value), stroke="#ffffff", sw=1, source_ids=matrix_refs,
                       data={"row_label": rows[ri], "column_label": cols[xi], "value": value})
            _add_text(scene, "chart_labels", f"{prefix}.r{ri}.c{xi}.value", left+(xi+.5)*cellw, top+(ri+.5)*cellh, _fmt(value), 12,
                      fill="#ffffff" if vmax != vmin and (value-vmin)/(vmax-vmin) > .55 else "#0f172a")
    for xi, label in enumerate(cols): _add_text(scene, "chart_labels", f"{prefix}.col{xi}", left+(xi+.5)*cellw, top+ph+20, label, 12)
    for ri, label in enumerate(rows): _add_text(scene, "chart_labels", f"{prefix}.row{ri}", left-8, top+(ri+.5)*cellh, label, 12, anchor="end")
    _add_text(scene, "chart_labels", prefix+".scale", left+pw/2, top-15, chart.get("color_scale", {}).get("label", ""), 14)


def _story_scene(scene, spec):
    story = spec.get("story", {})
    if not story or spec.get("layout", {}).get("custom"): return
    width, height = spec["canvas"]["width"], spec["canvas"]["height"]
    labels = [("question", "1 研究问题 / Question"), ("method", "2 方法 / Method"),
              ("result", "3 核心结果 / Result"), ("conclusion", "4 结论 / Conclusion")]
    gap, margin, top = 45, 35, 105
    pw = (width-2*margin-3*gap)/4; ph = height-top-100
    for i, (key, heading) in enumerate(labels):
        x = margin+i*(pw+gap)
        _scene_add(scene, "story_panels", "story."+key, "shape", shape="rounded", x=x, y=top, w=pw, h=ph,
                   fill=["#eff6ff", "#f0fdf4", "#fff7ed", "#f5f3ff"][i], stroke=PALETTE[i], sw=2,
                   source_ids=story.get(key, {}).get("source_ids", []))
        _add_text(scene, "story_text", "story."+key+".heading", x+pw/2, top+35, heading, 18, weight="bold", max_width=pw-20)
        _add_text(scene, "story_text", "story."+key+".text", x+pw/2, top+ph/2, story.get(key, {}).get("text", ""), 19,
                  max_width=pw-30, source_ids=story.get(key, {}).get("source_ids", []))
        if i < 3:
            _arrow(scene, "story.flow"+str(i), (x+pw+6, top+ph/2), (x+pw+gap-6, top+ph/2), "#64748b", "sequence")


def build_scene(spec):
    spec = deepcopy(spec); layout_nodes(spec)
    scene = []
    width, height = spec["canvas"]["width"], spec["canvas"]["height"]
    _scene_add(scene, "background", "canvas", "shape", shape="rect", x=0, y=0, w=width, h=height,
               fill=spec["canvas"].get("background", "#ffffff"), stroke="none", sw=0)
    if spec.get("title"):
        _add_text(scene, "title", "figure.title", width/2, 42, spec["title"], 27, weight="bold", max_width=width-80)
    _story_scene(scene, spec)
    for group in spec["groups"]:
        _scene_add(scene, "groups", group["id"], "shape", shape=group.get("shape", "rounded"),
                   x=group["x"], y=group["y"], w=group["w"], h=group["h"], fill=group.get("fill", "#f8fafc"),
                   stroke=group.get("stroke", "#94a3b8"), sw=group.get("stroke_width", 1.5), source_ids=group.get("source_ids", []))
        _add_text(scene, "group_labels", group["id"]+".label", group["x"]+12, group["y"]+23, group.get("label", ""), 16,
                  anchor="start", weight="bold", max_width=group["w"]-24)
    byid = {n["id"]: n for n in spec["nodes"]}
    for edge in spec["edges"]:
        if edge.get("from") in byid and edge.get("to") in byid: _edge_scene(scene, edge, byid)
    for node in spec["nodes"]: _node_scene(scene, node)
    for ci, chart in enumerate(spec["charts"]): _chart_scene(scene, chart, ci, spec)
    for text in spec["texts"]:
        _add_text(scene, "annotations", text["id"], text.get("x", width/2), text.get("y", height/2), text.get("text", ""),
                  text.get("font_size", 18), text.get("anchor", "middle"), text.get("fill", "#0f172a"),
                  text.get("weight", "normal"), text.get("max_width"), rotate=text.get("rotate"), source_ids=text.get("source_ids", []))
    _legend_scene(scene, spec)
    return scene


def render_svg(scene, spec, path: Path):
    ET.register_namespace("", SVG_NS); ET.register_namespace("inkscape", INKSCAPE_NS)
    width, height = spec["canvas"]["width"], spec["canvas"]["height"]
    root = ET.Element(f"{{{SVG_NS}}}svg", {"version": "1.1", "width": str(width), "height": str(height),
                                           "viewBox": f"0 0 {width} {height}", "role": "img", "aria-label": spec.get("title", "Scientific figure")})
    layers = {}
    for name in LAYER_ORDER:
        layer = ET.SubElement(root, f"{{{SVG_NS}}}g", {"id": "layer-"+name, f"{{{INKSCAPE_NS}}}groupmode": "layer", f"{{{INKSCAPE_NS}}}label": name})
        layers[name] = layer
    for item in scene:
        parent = layers.setdefault(item["layer"], root)
        common = {"id": item["id"]}
        if item.get("source_ids"):
            common["data-source-ids"] = " ".join(str(s) for s in item["source_ids"] if s)
        if item.get("data"):
            common["data-source-value"] = json.dumps(item["data"], ensure_ascii=False, sort_keys=True)
        t = item["type"]
        if t == "shape":
            shape, x, y, w, h = item["shape"], item["x"], item["y"], item["w"], item["h"]
            style = {"fill": item.get("fill", "none"), "stroke": item.get("stroke", "#334155"), "stroke-width": str(item.get("sw", 1))}
            if shape in {"rect", "rounded", "cylinder"}:
                el = ET.SubElement(parent, f"{{{SVG_NS}}}rect", {**common, "x": str(x), "y": str(y), "width": str(w), "height": str(h), "rx": str(12 if shape == "rounded" else 0), **style})
                if shape == "cylinder":
                    ET.SubElement(parent, f"{{{SVG_NS}}}ellipse", {"id": item["id"]+".top", "cx": str(x+w/2), "cy": str(y+8), "rx": str(w/2), "ry": "8", **style})
            elif shape in {"ellipse", "circle"}:
                ET.SubElement(parent, f"{{{SVG_NS}}}ellipse", {**common, "cx": str(x+w/2), "cy": str(y+h/2), "rx": str(w/2), "ry": str(h/2), **style})
            elif shape in {"diamond", "hexagon"}:
                if shape == "diamond": pts = [(x+w/2,y),(x+w,y+h/2),(x+w/2,y+h),(x,y+h/2)]
                else: pts = [(x+w*.25,y),(x+w*.75,y),(x+w,y+h/2),(x+w*.75,y+h),(x+w*.25,y+h),(x,y+h/2)]
                ET.SubElement(parent, f"{{{SVG_NS}}}polygon", {**common, "points": " ".join(f"{a},{b}" for a,b in pts), **style})
            else:
                raise SpecError(f"Unsupported SVG shape {shape}")
        elif t == "line":
            attrs = {**common, "points": " ".join(f"{a},{b}" for a,b in item["points"]), "fill": "none",
                     "stroke": item.get("stroke", "#334155"), "stroke-width": str(item.get("sw", 1)), "stroke-linecap": "round", "stroke-linejoin": "round"}
            if item.get("dash"): attrs["stroke-dasharray"] = item["dash"]
            ET.SubElement(parent, f"{{{SVG_NS}}}polyline", attrs)
        elif t == "polygon":
            ET.SubElement(parent, f"{{{SVG_NS}}}polygon", {**common, "points": " ".join(f"{a},{b}" for a,b in item["points"]),
                          "fill": item.get("fill", "#334155"), "stroke": item.get("stroke", "#334155"), "stroke-width": str(item.get("sw", 1))})
        elif t == "text":
            lines = wrap_text(item["text"], item.get("max_width"), item.get("size", 18))
            attrs = {**common, "x": str(item["x"]), "y": str(item["y"]), "font-family": item.get("font", "Noto Sans CJK JP, Noto Sans, Arial, sans-serif"),
                     "font-size": str(item.get("size", 18)), "font-weight": item.get("weight", "normal"), "fill": item.get("fill", "#0f172a"),
                     "text-anchor": {"start": "start", "end": "end"}.get(item.get("anchor"), "middle")}
            if item.get("rotate") is not None:
                attrs["transform"] = f"rotate({item['rotate']} {item['x']} {item['y']})"
            el = ET.SubElement(parent, f"{{{SVG_NS}}}text", attrs)
            total = (len(lines)-1)*item.get("size", 18)*item.get("line_height", 1.25)
            for li, line in enumerate(lines):
                dy = -total/2 if li == 0 else item.get("size", 18)*item.get("line_height", 1.25)
                span = ET.SubElement(el, f"{{{SVG_NS}}}tspan", {"x": str(item["x"]), "dy": str(dy)})
                span.text = line
        else:
            raise SpecError(f"Unsupported scene primitive {t}")
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def render_matplotlib(scene, spec, png_path: Path, pdf_path: Path, export_errors: list):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import patches
        from matplotlib.lines import Line2D
        from matplotlib import font_manager
        matplotlib.rcParams["pdf.fonttype"] = 42
        matplotlib.rcParams["ps.fonttype"] = 42
        matplotlib.rcParams["svg.fonttype"] = "none"
        names = {f.name for f in font_manager.fontManager.ttflist}
        family = next((n for n in ("Noto Sans CJK JP", "Noto Sans CJK SC", "Noto Sans", "DejaVu Sans") if n in names), "DejaVu Sans")
        width, height = spec["canvas"]["width"], spec["canvas"]["height"]
        width_mm = spec["canvas"].get("width_mm")
        if width_mm:
            win = float(width_mm)/25.4; hin = win*height/width
        else:
            win, hin = width/100, height/100
        font_scale = win*72/width
        fig = plt.figure(figsize=(win, hin), dpi=100, facecolor=spec["canvas"].get("background", "#ffffff"))
        ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, width); ax.set_ylim(height, 0); ax.set_aspect("equal"); ax.axis("off")
        for item in scene:
            t = item["type"]
            z = 2 + LAYER_ORDER.index(item["layer"]) * 10 if item["layer"] in LAYER_ORDER else 200
            if t == "shape":
                x,y,w,h = item["x"],item["y"],item["w"],item["h"]
                common = {"facecolor": item.get("fill", "none"), "edgecolor": item.get("stroke", "#334155"), "linewidth": item.get("sw", 1), "zorder": z}
                if item.get("fill") == "none": common["facecolor"] = "none"
                shape = item["shape"]
                if shape in {"rect", "cylinder"}: patch = patches.Rectangle((x,y),w,h,**common)
                elif shape == "rounded": patch = patches.FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0,rounding_size=12",**common)
                elif shape in {"ellipse", "circle"}: patch = patches.Ellipse((x+w/2,y+h/2),w,h,**common)
                elif shape in {"diamond", "hexagon"}:
                    pts = [(x+w/2,y),(x+w,y+h/2),(x+w/2,y+h),(x,y+h/2)] if shape == "diamond" else [(x+w*.25,y),(x+w*.75,y),(x+w,y+h/2),(x+w*.75,y+h),(x+w*.25,y+h),(x,y+h/2)]
                    patch = patches.Polygon(pts, closed=True, **common)
                else: raise SpecError(f"Unsupported preview shape {shape}")
                ax.add_patch(patch)
                if shape == "cylinder":
                    ax.add_patch(patches.Ellipse((x+w/2,y+8),w,16,zorder=z+1,**{k:v for k,v in common.items() if k != "zorder"}))
            elif t == "line":
                pts = item["points"]
                ax.add_line(Line2D([p[0] for p in pts],[p[1] for p in pts],color=item.get("stroke","#334155"),linewidth=item.get("sw",1),
                                   linestyle=(0,(4,3)) if item.get("dash") else "solid",solid_capstyle="round",zorder=z))
            elif t == "polygon":
                ax.add_patch(patches.Polygon(item["points"],closed=True,facecolor=item.get("fill","#334155"),edgecolor=item.get("stroke","#334155"),linewidth=item.get("sw",1),zorder=z))
            elif t == "text":
                lines = wrap_text(item["text"],item.get("max_width"),item.get("size",18))
                ax.text(item["x"],item["y"],"\n".join(lines),fontsize=item.get("size",18)*font_scale,color=item.get("fill","#0f172a"),
                        fontfamily=family,fontweight=item.get("weight","normal"),ha={"start":"left","end":"right"}.get(item.get("anchor"),"center"),
                        va="center",multialignment="center",rotation=item.get("rotate") or 0,linespacing=item.get("line_height",1.25),zorder=z)
        metadata = {"Creator": "source-bound deterministic figure kernel", "CreationDate": None}
        png_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(png_path, dpi=spec["canvas"].get("dpi",300), facecolor=fig.get_facecolor(), metadata={"Software":"deterministic figure kernel"})
        fig.savefig(pdf_path, format="pdf", facecolor=fig.get_facecolor(), metadata=metadata)
        plt.close(fig)
    except Exception as exc:
        export_errors.append({"format": "png/pdf", "error": f"{type(exc).__name__}: {exc}"})


def source_mapping(spec, scene, inventory):
    hashes = {r["path"]: r["sha256"] for r in inventory}
    sources = []
    for s in spec["sources"]:
        item = deepcopy(s)
        if s.get("path") in hashes: item["sha256"] = hashes[s["path"]]
        sources.append(item)
    elements = [{"element_id": p["id"], "layer": p["layer"], "primitive": p["type"],
                 "source_ids": p.get("source_ids", []), "data": p.get("data")} for p in scene if p.get("source_ids") or p.get("data")]
    return {"schema_version": SCHEMA_VERSION, "kind": SKILL_KIND, "sources": sources, "elements": elements,
            "note": "Evidence and locators are agent-authored from actual materials; hashes bind local files. Renderer does not certify scientific truth."}


def validation_report(spec, errors, warnings, scene, artifacts, export_errors, preview_checks):
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "fail" if errors else ("partial" if warnings or export_errors else "pass"),
        "errors": errors, "warnings": warnings, "export_errors": export_errors,
        "counts": {"sources": len(spec["sources"]), "nodes": len(spec["nodes"]), "edges": len(spec["edges"]),
                   "charts": len(spec["charts"]), "editable_scene_elements": len(scene)},
        "checks": {
            "all_node_edge_sources_declared": not any(e["code"] in {"missing_source", "unknown_source"} for e in errors),
            "svg_is_vector_with_editable_text": preview_checks.get("svg_text_count", 0) > 0,
            "svg_has_named_layers": preview_checks.get("svg_layer_count", 0) > 0,
            "png_dimensions_checked": "png_dimensions" in preview_checks,
            "pdf_structure_checked": preview_checks.get("pdf_valid", False),
            "human_scientific_review": "not_performed_by_renderer",
            "human_visual_overlap_review": "required_agent_preview_inspection",
        },
        "preview_checks": preview_checks, "artifacts": artifacts,
        "limitations": ["Automated checks cannot prove scientific completeness or replace source reading.",
                        "PDF font embedding is requested as TrueType Type42 but not independently preflighted.",
                        "PNG/PDF are parallel deterministic previews of the same scene, not SVG rasterization."],
    }


def inspect_exports(svg_path: Path, png_path: Path, pdf_path: Path):
    checks = {}
    try:
        root = ET.parse(svg_path).getroot()
        checks["svg_text_count"] = len(root.findall(f".//{{{SVG_NS}}}text"))
        checks["svg_layer_count"] = len(root.findall(f".//{{{SVG_NS}}}g"))
        checks["svg_embedded_raster_count"] = len(root.findall(f".//{{{SVG_NS}}}image"))
        checks["svg_bytes"] = svg_path.stat().st_size
    except Exception as exc: checks["svg_error"] = str(exc)
    try:
        from PIL import Image
        with Image.open(png_path) as im:
            checks["png_dimensions"] = list(im.size); checks["png_mode"] = im.mode; checks["png_dpi"] = list(im.info.get("dpi", []))
    except Exception as exc: checks["png_error"] = str(exc)
    try:
        data = pdf_path.read_bytes()
        checks["pdf_valid"] = data.startswith(b"%PDF-") and b"%%EOF" in data[-2048:]
        checks["pdf_bytes"] = len(data)
        checks["pdf_font_embedding"] = "Type42 requested; independent font preflight not available"
    except Exception as exc: checks["pdf_error"] = str(exc)
    return checks
