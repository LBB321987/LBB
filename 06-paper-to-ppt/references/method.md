# Domain method — 论文转学术 PPT

## Scope

把连续叙述的论文重写成页级离散表达：一页一个主张，主张背后挂着论文里的图、表或段落，并在给定模板里排得下、讲得通。

## What the deterministic pipeline does

论文章节定位 → 图表编号索引 → 页级主张与证据回链 → 讲稿备注与页面文字分离生成 → 母版/版式/占位符真实继承的 pptx → 逐页 PNG 预览与导出检查。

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
