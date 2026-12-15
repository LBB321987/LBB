#!/usr/bin/env python3
"""Hermetic synthetic tests. No official case data and no network access."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "render_figure.py"
EXAMPLE = ROOT / "examples" / "synthetic"


class SkillTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="figure-skill-test-")
        base = Path(self.tmp.name)
        self.input, self.work, self.output = base / "input", base / "work", base / "output"
        self.input.mkdir(); self.work.mkdir()
        for name in ("case.json", "task.md", "material.md", "data.csv"):
            if (EXAMPLE / name).exists(): shutil.copyfile(EXAMPLE / name, self.input / name)
        self.spec = self.work / "figure_spec.json"
        shutil.copyfile(EXAMPLE / "figure_spec.json", self.spec)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, command="render", spec=None, output=None):
        cmd = [sys.executable, str(SCRIPT), command, "--input-dir", str(self.input), "--work-dir", str(self.work),
               "--output-dir", str(output or self.output), "--spec", str(spec or self.spec)]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=120)

    def test_synthetic_render_is_layered_editable_and_reproducible(self):
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        result = json.loads((self.output / "result.json").read_text())
        self.assertIn(result["status"], {"completed", "partial"})
        self.assertEqual(result["case_id"], json.loads((self.input / "case.json").read_text())["case_id"])
        self.assertEqual(result["output_contract"], json.loads((self.input / "case.json").read_text())["output_contract"])
        for name in ("figure.svg", "figure.png", "figure.pdf", "figure_spec.json", "source_map.json", "change_log.json", "validation_report.json"):
            self.assertGreater((self.output / name).stat().st_size, 20, name)
        root = ET.parse(self.output / "figure.svg").getroot()
        ns = {"s": "http://www.w3.org/2000/svg"}
        self.assertGreater(len(root.findall(".//s:text", ns)), 0)
        self.assertGreater(len(root.findall(".//s:g", ns)), 3)
        self.assertEqual(len(root.findall(".//s:image", ns)), 0)
        first = (self.output / "figure.svg").read_bytes()
        second_output = Path(self.tmp.name) / "second-output"
        proc2 = self.run_cli(output=second_output)
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertEqual(first, (second_output / "figure.svg").read_bytes(), "SVG must be deterministic")

    def test_style_edit_preserves_sources_and_scientific_payload(self):
        spec = json.loads(self.spec.read_text())
        original_sources = json.dumps(spec["sources"], sort_keys=True)
        original_story = json.dumps(spec.get("story"), sort_keys=True)
        if spec.get("nodes"):
            spec["nodes"][0]["fill"] = "#fef3c7"
            target, before, after = spec["nodes"][0]["id"], "#eff6ff", "#fef3c7"
        elif spec.get("charts"):
            spec["charts"][0]["series"][0]["color"] = "#7c3aed"
            target, before, after = "series0.color", "#2563eb", "#7c3aed"
        else:
            spec["canvas"]["background"] = "#fafafa"
            target, before, after = "canvas.background", "#ffffff", "#fafafa"
        spec["changes"].append({"action": "style_edit", "target": target, "before": before, "after": after,
                                "reason": "SYNTHETIC source-preserving style edit test", "source_ids": [spec["sources"][0]["id"]]})
        self.spec.write_text(json.dumps(spec))
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rendered = json.loads((self.output / "figure_spec.json").read_text())
        self.assertEqual(json.dumps(rendered["sources"], sort_keys=True), original_sources)
        self.assertEqual(json.dumps(rendered.get("story"), sort_keys=True), original_story)
        if spec.get("charts"):
            # Style is allowed to change, while every point and its source coordinates must not.
            for old, new in zip(spec["charts"], rendered["charts"]):
                self.assertEqual(old["series"][0]["data"], new["series"][0]["data"])
        self.assertEqual(rendered["changes"][-1]["action"], "style_edit")

    def test_missing_spec_is_honest_partial_and_nonzero(self):
        self.spec.unlink()
        proc = self.run_cli(command="run")
        self.assertNotEqual(proc.returncode, 0)
        result = json.loads((self.output / "result.json").read_text())
        self.assertEqual(result["status"], "partial")
        self.assertIsNone(result["primary_output"])
        self.assertIn("output_contract", result)

    def test_unrecoverable_validation_failure_is_nonzero(self):
        spec = json.loads(self.spec.read_text())
        if spec.get("nodes"):
            spec["nodes"][0]["source_ids"] = []
        elif spec.get("charts"):
            spec["charts"][0]["series"][0]["data"][0]["y"] = 999999
        else:
            spec["story"]["result"]["source_ids"] = []
        self.spec.write_text(json.dumps(spec))
        proc = self.run_cli()
        self.assertNotEqual(proc.returncode, 0)
        result = json.loads((self.output / "result.json").read_text())
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["validation"]["errors"])

    def test_declared_uncertainty_can_still_export_partial(self):
        spec = json.loads(self.spec.read_text())
        spec.setdefault("metadata", {})["uncertainties"] = ["SYNTHETIC unresolved annotation for partial-path testing"]
        self.spec.write_text(json.dumps(spec))
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads((self.output / "result.json").read_text())
        self.assertEqual(result["status"], "partial")
        self.assertTrue((self.output / "figure.svg").is_file())
        self.assertTrue(result["uncertainties"])

    def test_legend_series_mismatch_is_rejected(self):
        spec = json.loads(self.spec.read_text())
        spec["charts"][0]["legend_labels"] = ["wrong"]
        self.spec.write_text(json.dumps(spec))
        proc = self.run_cli()
        self.assertNotEqual(proc.returncode, 0)
        report = json.loads((self.output / "validation_report.json").read_text())
        self.assertIn("legend_mismatch", {e["code"] for e in report["errors"]})

    def test_line_scatter_box_and_heatmap_paths(self):
        for chart_type in ("line", "scatter", "box", "heatmap"):
            with self.subTest(chart_type=chart_type):
                spec = json.loads((EXAMPLE / "figure_spec.json").read_text())
                chart = spec["charts"][0]
                chart["type"] = chart_type
                if chart_type == "heatmap":
                    chart.pop("series")
                    chart.pop("legend_labels")
                    chart["matrix"] = {"rows": ["r1", "r2"], "cols": ["c1", "c2"],
                                       "values": [[1.2, 2.0], [1.5, 2.7]], "source_id": "S2"}
                    chart["color_scale"] = {"label": "Response (a.u.)"}
                self.spec.write_text(json.dumps(spec))
                out = Path(self.tmp.name) / ("output-" + chart_type)
                proc = self.run_cli(output=out)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertTrue((out / "figure.svg").is_file())
                self.assertTrue((out / "figure.png").is_file())
                marks = [e for e in json.loads((out / "source_map.json").read_text())["elements"] if e["layer"] == "chart_marks"]
                self.assertTrue(marks)

    def test_all_negative_bar_values_keep_zero_baseline_and_ticks(self):
        spec = json.loads(self.spec.read_text())
        negatives = [-1.2, -2.0, -1.5, -2.7]
        for ser in spec["charts"][0]["series"]:
            for point in ser["data"]:
                point["y"] = negatives[point["row"]-1]
        (self.input / "data.csv").write_text("condition,response,series\ncontrol,-1.2,A\ntreated,-2.0,A\ncontrol,-1.5,B\ntreated,-2.7,B\n")
        self.spec.write_text(json.dumps(spec))
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        root = ET.parse(self.output / "figure.svg").getroot()
        ns = {"s": "http://www.w3.org/2000/svg"}
        ticks = [e for e in root.findall(".//s:text", ns) if e.get("id", "").startswith("chart0.ytick")]
        self.assertGreaterEqual(len(ticks), 2)
        self.assertTrue(any("0" in "".join(e.itertext()) for e in ticks))


if __name__ == "__main__":
    unittest.main()
