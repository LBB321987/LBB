# Execution, outputs, and failure handling

## Runtime interface

The installed Skill may be located at `/skills/weekly-skill`; resolve scripts relative to that Skill directory, not an author machine. The standard Harbor invocation is:

```bash
python scripts/academic_ppt.py prepare --input /input --work /app/work
# Agent reads task/source text and writes /app/work/presentation_spec.json
python scripts/run_case.py --input /input --work /app/work --output /app/output \
  --spec /app/work/presentation_spec.json --profile PROFILE
```

`PROFILE` is `paper`, `editing`, `organization`, or `template`, as named by the Skill using this file. The renderer never installs dependencies and never uses the network. Required: Python 3, `python-pptx` (with its Pillow dependency), LibreOffice (`libreoffice` or `soffice`), Poppler `pdftotext` and `pdftoppm`. PyMuPDF is optional and not required. Missing dependencies or export programs must be reported, not hidden by fake artifacts.

Useful inspection commands:

```bash
python scripts/academic_ppt.py inspect-pptx --pptx /input/actual-template.pptx
python scripts/academic_ppt.py pdf-pages --pdf /input/actual-paper.pdf --pages 3 4 --out /app/work/pdf_pages
python scripts/academic_ppt.py validate --input /input --work /app/work \
  --spec /app/work/presentation_spec.json --profile PROFILE
```

Read `environment/resources.yaml` when available and use the provided PDF/OCR/font tools. A scanned PDF with no text layer needs OCR or a clearly reported partial result; a filename or domain label is not scientific evidence.

## Output contract

A complete run writes under `/app/output`:

- `presentation.pptx`: editable titles, body text, notes, and picture objects; actual target layouts when a template is supplied.
- `presentation.pdf`: LibreOffice export of that PPTX, with a real `%PDF` signature.
- `previews/slide-N.png`: one `pdftoppm` rendering per PDF page.
- `presentation_spec.json`: the Agent-authored plan used for this run.
- `evidence_map.json`: page-level claims, evidence records, visuals, and verification scope.
- `sources.json`: actual input paths, SHA-256 hashes, extraction status, and limitations.
- `validation_report.json`: spec checks plus PPTX reopen, slide bounds, notes, template, export commands, and preview counts.
- `change_log.json` and `changes.diff`: base/current hashes, version rationale, modified slides, textual diff, and rollback identity.
- `template_report.json`: exact input/output theme, master, and layout XML hashes and the preservation method.
- `manifest.json`: hashes and sizes of runtime artifacts.
- `result.json`: exact `case_id`, honest `status` (`complete`, `partial`, or `failed`), artifacts, sources/evidence, uncertainties, and the original `output_contract` object. Every original contract key is also retained at top level; known delivery fields receive actual paths and unknown fields retain their original values.

If the task's contract requires additional named aliases, create them as real copies in `/app/output` and update paths without removing standard artifacts. Never claim a file exists before checking it.

## Status and recovery

- `complete`: source/spec validation passed; PPTX reopens; slide count and bounds checks pass; template preservation, when applicable, passes; PDF and all per-page PNGs exist and match the slide count. Warnings and scientific uncertainties remain disclosed.
- `partial`: an editable PPTX or other useful artifacts exist, but export, template, layout, or another delivery requirement failed. Read `uncertainties` and operation stderr.
- `failed`: no valid deck could be delivered, the spec is absent/invalid, source quotations do not match, or required inputs are missing.

`run_case.py` writes `result.json` early and after each important stage. Exit codes: 0 complete, 2 invalid/failed, 3 partial. A nonzero code is diagnostic, not permission to invent a success. With `--no-export`, a PPTX may be produced but status is always `partial`; this option exists for synthetic degraded-mode tests.

Save a source-valid spec and attempt a partial deck early when time is short. After rendering, inspect every page image, paying particular attention to clipping, garbled symbols, missing figures, notes, and template fidelity. Revise the spec, increment `version`, retain the base hash, and rerun. Do not repeatedly retry a deterministic failure without changing a cause.

## Validation limits

Exact quote matching proves text provenance, not that a claim follows logically from the quote. Bounds checks do not prove aesthetic quality. Package hashes prove preservation of theme/master/layout XML, not that every placeholder is visually ideal. PNG inspection and human/domain review remain necessary. No benchmark scores or official-case performance are asserted by these scripts.
