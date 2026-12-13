# Rubric-to-evidence map — Graphical Abstract（图形摘要）

The official score table is identical for all nine challenges: 实际效果 40 (任务完成度 15 / 结果正确性 15 / 结果完整性 5 / 结果可核验性 5), 使用增益 25 (质量增益 15 / 效率增益 5 / 增益可验证性 5), 创新增益 15, 可靠体验 10, 生态贡献 10, plus GitHub public link 5.

| Dimension | Where the verifiable evidence lives in this submission |
|---|---|
| 任务完成度 | `result.json` + the full artifact list (`figure/figure.svg, figure/figure.png, figure/figure.pdf, figure/primitive_model.json, figure/data_binding.json, figure/export_check.json, figure/redraw_check.json, figure/redraw/*`) |
| 结果正确性 | `items[].quote` checked against `source_blocks.json`; `deck/evidence_map.json` or `figure/primitive_model.json` |
| 结果完整性 | `figure/export_check.json` / `deck/export_check.json`, legend and preview coverage |
| 结果可核验性 | provenance attributes in SVG, `figure/data_binding.json`, `deck/slide_model.json`, `validation_report.json` |
| 质量增益 | deterministic pipeline replaces manual redraw/reformat; one-command reproducible output |
| 效率增益与可验证性 | `figure/redraw_check.json` (one-primitive edit) or `deck/version_diff.json` (one-page edit) |
| 新增能力/方法改进 | topic-specific intermediate representation described in `references/method.md` |
| 运行稳定性/异常处理 | `pipeline.py selftest`, honest `partial`/`blocked` paths, `uncertainty` list |
| 文档/资源复用 | `SKILL.md`, `README.md`, `SUBMISSION.md`, `references/`, `examples/minimal.json` |
| GitHub +5 | a real public `GITHUB_URL.txt` in the submission root (verify anonymously first) |

No local file claims an official score. The organizer's fixed cases and baseline comparison decide the score.
