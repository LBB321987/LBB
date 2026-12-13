# Domain method — 实验装置与技术路线图

## Scope

把装置清单与工艺描述解析成实体—连接—步骤—流向中间表示，再画出部件、连接、顺序、编号都可核对的技术路线图。

## What the deterministic pipeline does

步骤编号与连接动词识别 → 实体/连接/步骤/流向四表 → 按步骤分阶段布局 → 部件框与流向箭头单调编号 → 图例与颜色映射 → 可编辑源+预览+导出+编辑重绘。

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
