# 05-graphical-abstract — Graphical Abstract（图形摘要）

Challenge ID: `graphical-abstract-7030fff2` | Track: figure | Workorder: `graphical_abstract`

## Files

| Path | Role |
|---|---|
| `SKILL.md` | Agent instructions, domain method, runtime workflow, failure handling |
| `README.md` | This file |
| `SUBMISSION.md` | 好任务 / 好作品 / 好效果 (required for the PPT track) |
| `scripts/pipeline.py` | inspect / build / validate / finalize / selftest dispatcher |
| `scripts/harness_io.py` | Real-input discovery, evidence blocks, result.json contract |
| `scripts/dsl.py` | Shared domain helpers and the figure/deck export finishers |
| `scripts/render_svg.py` | Layered editable SVG, PNG preview, PDF export, redraw proof |
| `scripts/render_deck.py` | Real pptx (master/layout/placeholders), notes, previews, version diff |
| `scripts/domain.py` | This challenge's own extraction and composition logic |
| `scripts/specialist.py` | This challenge's own deterministic checker |
| `references/` | Runtime contract, domain method, rubric-to-evidence map |
| `examples/minimal.json` | Explicitly synthetic minimal example |

## Run locally (synthetic smoke test)

```
python scripts/pipeline.py selftest
python scripts/specialist.py --selftest
```

`selftest` uses a synthetic sample only. It proves the scripts run; it is NOT an official case result and produces no score.

## Run in the evaluation environment

```
python scripts/pipeline.py inspect  --input /input --work /app/work --output /app/output
python scripts/pipeline.py build    --work /app/work --output /app/output
python scripts/pipeline.py validate --work /app/work --output /app/output
python scripts/pipeline.py finalize --work /app/work --output /app/output
```

## Boundary

Skill resources are UTF-8 text only (<=50 files, 500 KB each, 2 MB total, no symlinks). Runtime artifacts under `/app/output` may be binary. No prepared answers, official scores, API keys, or fabricated execution traces are included. The human/agent submitting must supply its own real native JSONL session trace to the Playground CLI.
