---
name: 03-bio-mechanism
description: 把机制材料中的生物实体、相互作用类型、通路方向与区室位置抽成语义清单，画出箭头语义正确、图例一致的可编辑通路图。 当用户要求依据真实科研材料生成可编辑、可追溯、可复核的交付物时使用。
agent_created: true
---

# 生物机制图与通路图

Official challenge ID: `challenge-83d4f050`. Organizer workorder: `biological_mechanism_pathway`. Station: https://play.bohrium.com/station/zzu/p2

## Purpose

把机制材料中的生物实体、相互作用类型、通路方向与区室位置抽成语义清单，画出箭头语义正确、图例一致的可编辑通路图。

## When to use

用户要求把基因/蛋白/复合物/细胞区室之间的激活、抑制、结合、修饰、转运关系画成通路或机制图时使用。

## Domain method

生物实体词表归一 → 相互作用动词判定（激活/抑制/结合/修饰/转运）→ 区室分配（胞外/膜/胞质/核）→ 有向分层布局与语义箭头末端 → 反馈环识别 → 图例与配色一致 → 可编辑源+预览+导出+编辑重绘。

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
