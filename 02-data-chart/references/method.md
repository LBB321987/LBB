# Domain method — 科研数据图表生成与编辑

## Scope

把真实源数据表逐项映射成可编辑图元，保证每个数值、单位、图例项都能回到源数据的行列，并支持改数重绘。

## What the deterministic pipeline does

源表解析（CSV/TSV）→ 数值列识别 → 数值到柱高的双向绑定 → 坐标轴/单位/图例/误差线标注 → 分层 SVG + 预览 + PDF → 修改一个源数值后只重算该柱并 diff 校验 → 导出参数检查。

## Extraction rules

- Only `source_blocks.json` entries produced from real `/input` files are used.
- Every emitted item keeps `source_id`, `paragraph_id`, `quote` and `location`.
- Values, units, entity names, figure/table numbers and slide claims are copied verbatim; no rounding, translation or completion is performed.
- Missing or conflicting information becomes `not_reported` / `conflict` / `unverified` and is listed in `uncertainty`.

## Verification performed by specialist.py

See `scripts/specialist.py`: consistency between the editable source, the legend/series or page/evidence mapping, provenance of every quote, export-file existence, and an honest status. Local checks never substitute for the organizer's scientific judgement.

## Known limits

- Rule-based extraction cannot replace domain expertise on ambiguous mechanism text or complex multi-panel figures; such cases are marked partial.
- The stdlib PNG preview is a real rasterization of the same model but shows CJK glyphs as labelled boxes because no CJK font ships with Python. Editable Unicode text remains in the SVG/PPTX.
- PDF is produced by an available renderer when present; otherwise the bundled stdlib layout PDF is used and its ASCII/Helvetica limitation is recorded in `figure/export_check.json`.
- PPTX speaker notes are always delivered as an editable separate file; they are embedded as true notes slides only when `python-pptx` is available in the runtime.
