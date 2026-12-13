#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic runtime pipeline for 08-presentation-content.

Commands:
  inspect   index real /input files and write an honest partial result.json
  build     derive every domain artifact from those real files
  validate  run the domain-specific deterministic checker
  finalize  write result.json preserving all output_contract fields
  selftest  synthetic end-to-end smoke test (never an official case result)
"""
from __future__ import annotations
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness_io as io
import specialist
import domain

DOMAIN = "08-presentation-content"


def copy_submission_if_required(task: str, work: Path) -> None:
    if "/app/submission/SKILL.md" in task or "app/submission" in task:
        root = Path(__file__).resolve().parent.parent
        n = io.copy_skill_to_submission(root, Path("/app/submission"))
        io.jdump(work / "submission_copy.json",
                 {"required": True, "files_copied": n, "source": str(root)})


def cmd_inspect(args) -> dict:
    info = io.discover(Path(args.input), Path(args.work), Path(args.output), DOMAIN)
    task = (Path(args.work) / "task.md").read_text(encoding="utf-8", errors="replace")
    copy_submission_if_required(task, Path(args.work))
    return info


def cmd_build(args) -> dict:
    work, out = Path(args.work), Path(args.output)
    case, task, blocks, files, block_count = io.load_work(work)
    copy_submission_if_required(task, work)
    payload = domain.build(case=case, task=task, blocks=blocks, files=files,
                           work=work, out=out, io=io)
    written = []
    for rel, content in (payload.get("artifacts") or {}).items():
        safe = io.write_text(out, rel, content)
        if safe:
            written.append(safe)
    payload["_written_text_artifacts"] = written
    io.jdump(work / "payload.json", payload)
    return {"domain": DOMAIN, "status": payload.get("status"),
            "items": len(payload.get("items") or []), "text_artifacts": len(written),
            "binary_artifacts": len(payload.get("binary_artifacts") or [])}


def cmd_validate(args) -> dict:
    work, out = Path(args.work), Path(args.output)
    payload = io.jload(work / "payload.json")
    report = specialist.check(work, out, payload)
    io.jdump(out / "validation_report.json", report)
    io.jdump(work / "validation_report.json", report)
    return {"passed": report.get("passed"), "checks": len(report.get("checks") or [])}


def cmd_finalize(args) -> dict:
    work, out = Path(args.work), Path(args.output)
    payload = io.jload(work / "payload.json")
    case = io.jload(work / "case.json")
    report_path = out / "validation_report.json"
    report = io.jload(report_path) if report_path.is_file() else specialist.check(work, out, payload)
    return io.write_result(payload, case, work, out, DOMAIN, report)


def cmd_selftest(args) -> dict:
    with tempfile.TemporaryDirectory(prefix="p2-selftest-") as tmp:
        root = Path(tmp)
        inp, work, out = root / "input", root / "work", root / "output"
        inp.mkdir()
        io.jdump(inp / "case.json", {
            "case_id": "SYNTHETIC-EXAMPLE",
            "output_contract": {"main_result": "", "editable_source": "", "preview": ""},
        })
        (inp / "task.md").write_text(
            "Synthetic self-test only. Audience: committee. Duration: 15 minutes. "
            "Slides: 8. Use the supplied template and keep every claim traceable.\n",
            encoding="utf-8")
        (inp / "sample.md").write_text(
            "# Abstract\nProtein A activates Protein B in the cytoplasm. "
            "The inhibitor suppresses the pathway under condition A.\n\n"
            "# Methods\nWe measured 3 groups with a flow rate of 2.5 mL/min. "
            "Step 1 connects the pump to the reactor; Step 2 feeds into the column.\n\n"
            "# Results\nGroup,Value,Unit\nControl,1.2,mg\nTreated,3.4,mg\n"
            "Figure 1 shows a 3 percent improvement. Table 1 lists the values.\n\n"
            "# Discussion\nThe conclusion is limited by the small sample size.\n",
            encoding="utf-8")
        io.discover(inp, work, out, DOMAIN)
        case, task, blocks, files, _ = io.load_work(work)
        payload = domain.build(case=case, task=task, blocks=blocks, files=files,
                               work=work, out=out, io=io)
        for rel, content in (payload.get("artifacts") or {}).items():
            io.write_text(out, rel, content)
        report = specialist.check(work, out, payload)
        io.jdump(out / "validation_report.json", report)
        io.write_result(payload, case, work, out, DOMAIN, report)
        result = io.jload(out / "result.json")
        assert result.get("case_id") == "SYNTHETIC-EXAMPLE", "case_id lost"
        assert result.get("output_contract"), "output_contract lost"
        assert result.get("artifacts"), "no artifacts recorded"
        assert isinstance(result.get("validation"), dict), "validation missing"
        assert report.get("checks"), "checker produced no checks"
        return {"selftest": "passed", "synthetic_only": True, "domain": DOMAIN,
                "status": result.get("status"), "checks": len(report.get("checks") or [])}


def main() -> int:
    ap = argparse.ArgumentParser(description=DOMAIN + " source-bound pipeline")
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("inspect", "build", "validate", "finalize"):
        p = sub.add_parser(name)
        if name == "inspect":
            p.add_argument("--input", default="/input")
        p.add_argument("--work", default="/app/work")
        p.add_argument("--output", default="/app/output")
    sub.add_parser("selftest")
    args = ap.parse_args()
    fn = {"inspect": cmd_inspect, "build": cmd_build, "validate": cmd_validate,
          "finalize": cmd_finalize, "selftest": cmd_selftest}[args.command]
    print(json.dumps(fn(args), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
