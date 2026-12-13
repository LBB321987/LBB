# Domain method — Graphical Abstract（图形摘要）

## Scope

在单页内把研究问题、方法、核心结果、结论压成自洽视觉语言，每个面板、颜色与数值都能回到原始材料。

## What the deterministic pipeline does

四要素关键词分派（问题/方法/结果/结论）→ 单页四象限版面约束 → 颜色编码与图例绑定 → 数值与单位只取原文 → 可编辑源+预览+导出+编辑重绘 → 覆盖度与画布检查。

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
