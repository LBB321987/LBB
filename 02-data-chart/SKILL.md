---
name: 02-data-chart
description: 把真实源数据表逐项映射成可编辑图元，保证每个数值、单位、图例项都能回到源数据的行列，并支持改数重绘。 当用户要求依据真实科研材料生成可编辑、可追溯、可复核的交付物时使用。
agent_created: true
---

# 科研数据图表生成与编辑

Official challenge ID: `challenge-1bd90d8a`. Organizer workorder: `source_value_chart`. Station: https://play.bohrium.com/station/zzu/p2

## Purpose

把真实源数据表逐项映射成可编辑图元，保证每个数值、单位、图例项都能回到源数据的行列，并支持改数重绘。

## When to use

用户要求依据数据表生成或编辑科研柱状图/折线图，且要求数值不失真、图例与系列一致、源文件可继续修改时使用。

## Domain method

源表解析（CSV/TSV）→ 数值列识别 → 数值到柱高的双向绑定 → 坐标轴/单位/图例/误差线标注 → 分层 SVG + 预览 + PDF → 修改一个源数值后只重算该柱并 diff 校验 → 导出参数检查。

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

figure/figure.svg, figure/figure.png, figure/figure.pdf, figure/primitive_model.json, figure/data_binding.json, figure/export_check.json, figure/redraw_check.json, figure/redraw/*

Plus `result.json` and `validation_report.json` under `/app/output`. All editable figure/slide sources keep selectable Unicode text; PNG files are real rasterizations of the same primitive/slide model (layout previews), and a PDF is produced by an available renderer or by the bundled stdlib exporter with its limitation recorded.

## Failure handling

- Missing `case.json`, empty `task.md`, unreadable PDF, missing numeric table, absent organizer template, or missing Office renderer are recorded as uncertainty; status is downgraded rather than overstated.
- No scientific entity, value, unit, figure number, benchmark score or software state is invented. A partial result must identify its limits.
- All bundled validators use Python 3.9+ standard library only. Optional `python-pptx`, `cairosvg`, `rsvg-convert`, `inkscape`, `soffice` and PyMuPDF are used when present and their absence is disclosed.

## Minimal example

`examples/minimal.json` is synthetic and explicitly not an official case result. Verify with `python scripts/pipeline.py selftest` and `python scripts/specialist.py --selftest`.

## Submission boundary

Submit only this Skill and its UTF-8 text resources. The organizer supplies the three fixed cases, the baseline comparison and the evaluation results. Do not bundle prepared formal answers, hidden-case outputs, invented scores, credentials or fabricated traces. `SUBMISSION.md` explains the work; put a real public `GITHUB_URL.txt` in the submission root only after the linked directory is publicly readable.
