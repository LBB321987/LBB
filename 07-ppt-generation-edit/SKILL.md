---
name: 07-ppt-generation-edit
description: 把材料组织成可打开、可继续编辑的学术演示稿，并支持一次真实的局部编辑：只改指定页，其余页逐页 diff 证明未被动过。 当用户要求依据真实科研材料生成可编辑、可追溯、可复核的交付物时使用。
agent_created: true
---

# 学术 PPT 生成与编辑

Official challenge ID: `ppt-6ad93034`. Organizer workorder: `ppt_generation_and_editing`. Station: https://play.bohrium.com/station/zzu/p2

## Purpose

把材料组织成可打开、可继续编辑的学术演示稿，并支持一次真实的局部编辑：只改指定页，其余页逐页 diff 证明未被动过。

## When to use

用户要求生成学术 PPT 后修改其中一页、或要求保留版本记录与逐页差异、避免改一页崩掉母版时使用。

## Domain method

页序规划 → 模板槽位约束填充 → 图表引用绑定 → v1 可编辑 pptx → 对指定页做一次局部修订生成 v2 → 逐页 SHA-256 签名 diff → 母版继承与预览检查。

## Runtime workflow

1. Run `python scripts/pipeline.py inspect --input /input --work /app/work --output /app/output` immediately. It indexes every real input file and writes an honest partial `result.json`. If `task.md` requires `/app/submission/SKILL.md`, the pipeline copies this installed Skill there unchanged.
2. Read `/app/work/manifest.json`, `/app/work/source_blocks.json` and `/app/work/task.md`. Only facts present in those real files may enter a deliverable. Never use a filename, label or topic name as a substitute for reading content.
3. Run `python scripts/pipeline.py build --work /app/work --output /app/output`. This deterministic pipeline applies the domain method above and writes every artifact listed under Outputs.
4. Run `python scripts/pipeline.py validate --work /app/work --output /app/output`. Read `/app/output/validation_report.json` and fix any real failure by re-running build; if a failure cannot be resolved, keep `partial`/`blocked` and describe it in `uncertainty`.
5. Run `python scripts/pipeline.py finalize --work /app/work --output /app/output`. The resulting `result.json` keeps every original `output_contract` field plus `case_id`, `status`, `sources`, `uncertainty`, `change_records`, `artifacts` and `validation`.
6. Re-read `result.json` and verify every artifact path really exists. Never claim success when validation failed, a required renderer was unavailable, or a source file could not be parsed.

## Inputs

`/input/case.json` (may contain `output_contract`), `/input/task.md`, and the real material files supplied by the organizer (PDF, text, CSV/TSV, JSON, images, starting deck or template). PDF text uses PyMuPDF then `pdftotext`; scanned PDFs require an available OCR tool and are otherwise marked `blocked`/`unverified`.

## Outputs

deck/presentation.pptx, deck/slide_model.json, deck/master_layout_map.json, deck/evidence_map.json, deck/speaker_notes.md, deck/export_check.json, previews/slide_*.png

Plus `result.json` and `validation_report.json` under `/app/output`. All editable figure/slide sources keep selectable Unicode text; PNG files are real rasterizations of the same primitive/slide model (layout previews), and a PDF is produced by an available renderer or by the bundled stdlib exporter with its limitation recorded.

## Failure handling

- Missing `case.json`, empty `task.md`, unreadable PDF, missing numeric table, absent organizer template, or missing Office renderer are recorded as uncertainty; status is downgraded rather than overstated.
- No scientific entity, value, unit, figure number, benchmark score or software state is invented. A partial result must identify its limits.
- All bundled validators use Python 3.9+ standard library only. Optional `python-pptx`, `cairosvg`, `rsvg-convert`, `inkscape`, `soffice` and PyMuPDF are used when present and their absence is disclosed.

## Minimal example

`examples/minimal.json` is synthetic and explicitly not an official case result. Verify with `python scripts/pipeline.py selftest` and `python scripts/specialist.py --selftest`.

## Submission boundary

Submit only this Skill and its UTF-8 text resources. The organizer supplies the three fixed cases, the baseline comparison and the evaluation results. Do not bundle prepared formal answers, hidden-case outputs, invented scores, credentials or fabricated traces. `SUBMISSION.md` explains the work; put a real public `GITHUB_URL.txt` in the submission root only after the linked directory is publicly readable.
