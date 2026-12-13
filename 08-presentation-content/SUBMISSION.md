# SUBMISSION.md — 学术汇报内容组织

Challenge ID: `challenge-20870c35` | Station: https://play.bohrium.com/station/zzu/p2

## 好任务

按报告目标、听众、时长与页数重排材料：每页一个唯一主张并标注证据强度，附问答准备，取舍过程可复核。 现有基础 Agent 的典型失败是：把材料里的实体、数值、图表编号或页级结论按印象改写；只留下一张无法继续编辑的位图/截图；图例、模板、母版与导出参数说不清来源；改一处就要整份重做。本 Skill 把这条链路做成可复跑、可逐项复核的确定性流程，因此值得做。

## 好作品

- **怎么用**：按 `SKILL.md` 的 Runtime workflow 依次执行 `inspect → build → validate → finalize`。平台把 Skill 装到 `/skills/weekly-skill` 后用三个固定案例运行。
- **关键流程**：听众/时长/页数设定读取（缺失则明确假设）→ 听众适配叙事顺序 → 页级唯一主张与证据强度判定 → 时长分配 → 问答与备用页绑定 → 可编辑 pptx + 讲稿备注 + 逐页证据映射 + 预览。
- **输入**：`/input/case.json`、`task.md` 与组织方提供的真实材料（不按标签臆造内容）。
- **输出**：deck/presentation.pptx, deck/slide_model.json, deck/master_layout_map.json, deck/evidence_map.json, deck/speaker_notes.md, deck/export_check.json, previews/slide_*.png；另有 `result.json`（保留全部 `output_contract` 字段、`case_id`、状态、来源、不确定性、变更记录、产物清单）与 `validation_report.json`。
- **适用条件**：材料可读、有可抽取的实体/数值/章节时给出完整结果；材料缺失时明确降级为 `partial` 并写明缺失项。不适用于生成材料之外的科学结论、统计检验或艺术化配图。

## 好效果

本包**没有**自行生成与基础 Agent 的对照分数，也不虚构任何 benchmark 结果——平台会用相同案例、相同条件运行基础 Agent 与加载本 Skill 的 Agent 并给出对照评测。可本地复核的效果证据是：

- `pipeline.py selftest` 与 `specialist.py --selftest` 通过（只证明脚本可运行）；
- 每个图元/页面都带 `source_id`、`paragraph_id`、`quote`，检查器逐项验证引文确实出现在真实材料中；
- 可编辑源文件、真实 PNG 预览、PDF 导出与导出检查清单齐备；
- 一次真实的源数据/标签编辑后整图重绘，`figure/redraw_check.json` 记录只变动一个图元；PPT 轨道另有逐页签名与版本差异记录。

最终质量与增益以平台固定案例、白板对照和可核验记录为准。
