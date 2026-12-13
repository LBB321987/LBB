# Domain method — 生物机制图与通路图

## Scope

把机制材料中的生物实体、相互作用类型、通路方向与区室位置抽成语义清单，画出箭头语义正确、图例一致的可编辑通路图。

## What the deterministic pipeline does

生物实体词表归一 → 相互作用动词判定（激活/抑制/结合/修饰/转运）→ 区室分配（胞外/膜/胞质/核）→ 有向分层布局与语义箭头末端 → 反馈环识别 → 图例与配色一致 → 可编辑源+预览+导出+编辑重绘。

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
