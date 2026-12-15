#!/usr/bin/env python3
"""Synthetic integration and degraded-mode tests; never uses organizer cases."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import re
import zipfile

PROFILE = "template"
SKILL_DIR = Path(__file__).resolve().parents[1]
EXAMPLE = SKILL_DIR / "examples" / "synthetic"
RUN_CASE = SKILL_DIR / "scripts" / "run_case.py"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def make_pptx(path: Path, slides: int) -> None:
    from pptx import Presentation
    prs = Presentation()
    prs.core_properties.title = "Synthetic runtime template/base"
    for i in range(slides):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = f"Original synthetic slide {i + 1}"
        slide.placeholders[1].text = "Original editable synthetic body"
    prs.save(path)
    # Give the runtime template non-default theme and master markers. The test
    # therefore fails if the renderer silently substitutes python-pptx defaults.
    with zipfile.ZipFile(path) as zf:
        parts = [(info.filename, zf.read(info.filename)) for info in zf.infolist()]
    customized = []
    for name, data in parts:
        if name == "ppt/theme/theme1.xml":
            data, count = re.subn(rb'(<a:accent1>\s*<a:srgbClr val=")[0-9A-Fa-f]{6}', rb'\g<1>123456', data, count=1)
            assert count == 1, "synthetic theme marker could not be installed"
        elif name == "ppt/slideMasters/slideMaster1.xml":
            data, count = re.subn(rb'<p:cSld(?:\s[^>]*)?>', b'<p:cSld name="Synthetic Custom Master">', data, count=1)
            assert count == 1, "synthetic master marker could not be installed"
        customized.append((name, data))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in customized:
            zf.writestr(name, data)


class SkillIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix=f"synthetic_{PROFILE}_")
        root = Path(self.temp.name)
        self.input, self.work, self.output = root / "input", root / "work", root / "output"
        self.input.mkdir()
        for name in ("case.json", "task.md", "paper.md"):
            shutil.copy2(EXAMPLE / name, self.input / name)
        self.spec = load(EXAMPLE / "presentation_spec.json")
        if PROFILE == "editing":
            make_pptx(self.input / "base.pptx", 8)
            self.spec["mode"] = "edit"
            self.spec["base_deck"] = "base.pptx"
            for i, slide in enumerate(self.spec["slides"] + self.spec["backup_slides"], 1):
                slide["target_slide"] = i
            self.spec["version"] = {"id": "v2", "parent_id": "v1", "change_request": "Synthetic local edit",
                                    "changes": [{"slide_id": "all", "before": "original synthetic text", "after": "source-linked synthetic text", "reason": "Test version diff and rollback metadata"}]}
        if PROFILE == "template":
            make_pptx(self.input / "template.pptx", 2)
            self.spec["template"] = "template.pptx"
        self.spec_path = self.work / "presentation_spec.json"
        self.work.mkdir()
        self.spec_path.write_text(json.dumps(self.spec, ensure_ascii=False, indent=2), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, output: Path, work: Path, extra=()):
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run([sys.executable, str(RUN_CASE), "--input", str(self.input), "--work", str(work),
                               "--output", str(output), "--spec", str(self.spec_path), "--profile", PROFILE, *extra],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=360)

    def test_complete_contract_and_real_previews(self):
        proc = self.invoke(self.output, self.work)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        result = load(self.output / "result.json")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["case_id"], "synthetic-minimal-001")
        self.assertEqual(result["custom_flag"], "preserve-this-value")
        self.assertEqual(result["deliverable"], result["main_result"]["pptx"])
        self.assertEqual(result["output_contract"]["custom_flag"], "preserve-this-value")
        self.assertTrue(result["sources"])
        self.assertTrue(any("fabricated" in item for item in result["uncertainties"]))
        self.assertTrue((self.output / "presentation.pptx").exists())
        self.assertTrue((self.output / "presentation.pdf").read_bytes().startswith(b"%PDF"))
        pngs = sorted((self.output / "previews").glob("slide-*.png"))
        self.assertEqual(len(pngs), 8)
        self.assertTrue(all(p.read_bytes().startswith(b"\x89PNG") for p in pngs))
        evidence = load(self.output / "evidence_map.json")
        self.assertEqual(len(evidence["slides"]), 8)
        self.assertTrue(all(check["quote_match"] for check in result["validation_report"]["spec_validation"]["evidence_checks"]))
        from pptx import Presentation
        prs = Presentation(self.output / "presentation.pptx")
        self.assertEqual(len(prs.slides), 8)
        self.assertTrue(all(slide.notes_slide.notes_text_frame.text.strip() for slide in prs.slides))
        if PROFILE == "template":
            report = load(self.output / "template_report.json")
            self.assertTrue(report["theme_master_layout_xml_preserved_exactly"])
            self.assertGreaterEqual(report["input_signature"]["master_count"], 1)
            self.assertGreaterEqual(report["input_signature"]["layout_count"], 1)
            with zipfile.ZipFile(self.output / "presentation.pptx") as zf:
                self.assertIn(b"123456", zf.read("ppt/theme/theme1.xml"))
                self.assertIn(b"Synthetic Custom Master", zf.read("ppt/slideMasters/slideMaster1.xml"))
        if PROFILE == "editing":
            original_hash = __import__("hashlib").sha256((self.input / "base.pptx").read_bytes()).hexdigest()
            log = load(self.output / "change_log.json")
            self.assertEqual(log["base_sha256"], original_hash)
            self.assertEqual(log["version"]["id"], "v2")
            self.assertIn("Original synthetic slide", (self.output / "changes.diff").read_text(encoding="utf-8"))

    def test_partial_without_export_is_honest_and_deterministic(self):
        # First obtain the reference PPTX; skip rather than disguise a renderer outage.
        reference = self.invoke(self.output, self.work)
        if reference.returncode != 0:
            self.skipTest("Complete export unavailable: " + reference.stdout + reference.stderr)
        reference_hash = load(self.output / "result.json")["artifacts"][0]["sha256"]
        partial_out = Path(self.temp.name) / "partial_output"
        partial_work = Path(self.temp.name) / "partial_work"
        proc = self.invoke(partial_out, partial_work, ("--no-export",))
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        result = load(partial_out / "result.json")
        self.assertEqual(result["status"], "partial")
        self.assertTrue((partial_out / "presentation.pptx").exists())
        self.assertFalse((partial_out / "presentation.pdf").exists())
        self.assertTrue(any("Export disabled" in x for x in result["uncertainties"]))
        pptx_artifact = next(a for a in result["artifacts"] if a["relative_path"] == "presentation.pptx")
        self.assertEqual(pptx_artifact["sha256"], reference_hash)

    def test_bad_quote_fails_without_fabricating_deck(self):
        self.spec["slides"][1]["evidence"][0]["quote"] = "This sentence is deliberately absent from the synthetic source."
        self.spec_path.write_text(json.dumps(self.spec), encoding="utf-8")
        proc = self.invoke(self.output, self.work)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        result = load(self.output / "result.json")
        self.assertEqual(result["status"], "failed")
        self.assertFalse((self.output / "presentation.pptx").exists())
        self.assertTrue(any("quote not found" in x for x in result["uncertainties"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
