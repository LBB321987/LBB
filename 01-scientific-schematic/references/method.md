# Domain method — 科研示意图生成与编辑

## Scope

把真实材料中的实体、关系、方向与层级抽成可核对清单，再生成分层可编辑 SVG、真实预览与合规导出件。

## What the deterministic pipeline does

关系动词驱动抽取（激活/抑制/包含/导致/regulates/inhibits/binds...）→ 实体去重与边清单 → 按层级分列布局 → 语义化箭头末端 → 图例与配色对齐 → 分层 SVG + PNG 预览 + PDF 导出 → 标签编辑后整图重绘并做单图元 diff。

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
