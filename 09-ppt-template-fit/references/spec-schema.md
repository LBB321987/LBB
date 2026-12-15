# `presentation_spec.json` contract

The calling Agent authors this file after reading the actual case, task, paper/materials, and PPTX layouts. It is a structured intermediate, not a prepared answer. Use UTF-8 JSON. Paths may be absolute runtime paths or relative to the spec directory, `/input`, or `/app/work`; do not use personal paths.

## Top level

- `spec_version`: `"1.0"`.
- `case_id`: exact value from `case.json`.
- `title`: presentation title.
- `mode`: `generate` for a new deck; `edit` for in-place edits to `base_deck`; `adapt` for rebuilding all specified content in `template` while retaining `base_deck` as the comparison/rollback source.
- `template`: target PPTX, when supplied. The renderer opens this package and uses its actual layouts; it does not create a substitute theme.
- `base_deck`: starting PPTX for editing or version comparison.
- `requirements`: `audience`, `goal`, `duration_minutes`, `slide_count`, `language`. `slide_count` counts main slides, not `backup_slides`. Use `null` only when the source task genuinely does not specify it and record the uncertainty.
- `slides`: ordered main slides. `backup_slides`: optional appendix/Q&A slides rendered after the main deck.
- `audience_analysis`: `goal`, `prior_knowledge`, `concerns`; required by the organization profile.
- `qa_plan`: question, `answer_points`, `evidence_refs`, and optional `backup_slide_id`; at least three items for the organization profile.
- `format_rules`: `title_font_size`, `body_font_size`, `min_body_font_size`, `slide_numbers`, `footer`, `apply_to_all_slides`. Explicit sizes are points. Theme font families/colors remain inherited.
- `version`: `id`, `parent_id`, `change_request`, and `changes`. Each change records `slide_id`, `before`, `after`, and `reason`.
- `uncertainties`: honest source, visual, font, scientific, and delivery limitations.

## Slide object

Required/recognized fields:

```json
{
  "slide_id": "s03",
  "slide_type": "result",
  "title": "One readable message title",
  "claim": "The single claim this page supports",
  "bullets": [{"text": "A source-faithful point", "level": 0, "sources": ["e03a"]}],
  "evidence": [{
    "id": "e03a",
    "source_id": "paper",
    "page": 4,
    "section": "Results",
    "locator": "Fig. 2 and its caption",
    "quote": "An exact contiguous source quotation including original numbers and units.",
    "strength": "direct",
    "claim": "Optional narrower mapping from this evidence to the page claim"
  }],
  "visuals": [{"path": "/app/work/figures/page_004.png", "figure": "Fig. 2", "caption": "Original Fig. 2; conditions retained", "sources": ["e03a"]}],
  "timing_seconds": 75,
  "layout_name": "Title and Content",
  "notes": {
    "opening": "A non-duplicative spoken lead-in",
    "explanation": "Conditions, interpretation, emphasis, and caveats not already printed",
    "transition": "Why the next page follows",
    "qa_cues": ["A concise evidence-linked response cue"]
  }
}
```

`slide_type` is normally `title`, `problem`, `method`, `result`, `limitation`, `conclusion`, `section`, `closing`, or `backup`. Every substantive slide needs a claim, evidence, positive timing, and non-duplicative `notes.explanation`. Evidence IDs are global unique strings. Bullet and visual `sources` refer to evidence IDs on the same slide; `qa_plan.evidence_refs` can refer to any slide evidence.

Use `page` for the actual 1-based PDF page and `locator` for a figure/table/equation/caption/section. For text materials, omit `page` and provide section plus line/paragraph locator. `quote` must be contiguous source text; whitespace is normalized for matching, but words, numbers, symbols, and punctuation are not corrected automatically. Do not assemble a quote from separated passages. Use multiple evidence records instead.

`layout_name` must exactly match an entry from `inspect-pptx`; `layout_index` is a fallback. In `edit` mode, `target_slide` is a 1-based existing slide number. Omitting it appends a slide. Existing non-target slides survive, but their evidence is marked `inherited from base deck and not re-verified`; this is not a claim of scientific validation.

## Visuals and evidence strength

Use original source figures whenever the task requires them. Render relevant PDF pages with `pdf-pages`, crop only to the actual figure/caption without distorting content, and cite the original figure. A raster picture remains an editable picture object, but its internal pixels are not claimed to be editable data. Do not redraw a chart from estimated pixels. Only redraw when underlying data and units are actually supplied and the transformation is disclosed.

`strength` should distinguish `direct` (explicit source statement/data), `derived` (transparent arithmetic from supplied values), and `uncertain` (unresolved). The validator verifies source quotes and references, not scientific entailment or visual correctness; the Agent must inspect those and disclose remaining uncertainty.
