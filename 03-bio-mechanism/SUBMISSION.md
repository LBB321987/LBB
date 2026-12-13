# SUBMISSION.md — 生物机制图与通路图

Challenge ID: `challenge-83d4f050` | Station: https://play.bohrium.com/station/zzu/p2

## 好任务

把机制材料中的生物实体、相互作用类型、通路方向与区室位置抽成语义清单，画出箭头语义正确、图例一致的可编辑通路图。 现有基础 Agent 的典型失败是：把材料里的实体、数值、图表编号或页级结论按印象改写；只留下一张无法继续编辑的位图/截图；图例、模板、母版与导出参数说不清来源；改一处就要整份重做。本 Skill 把这条链路做成可复跑、可逐项复核的确定性流程，因此值得做。

## 好作品

- **怎么用**：按 `SKILL.md` 的 Runtime workflow 依次执行 `inspect → build → validate → finalize`。平台把 Skill 装到 `/skills/weekly-skill` 后用三个固定案例运行。
- **关键流程**：生物实体词表归一 → 相互作用动词判定（激活/抑制/结合/修饰/转运）→ 区室分配（胞外/膜/胞质/核）→ 有向分层布局与语义箭头末端 → 反馈环识别 → 图例与配色一致 → 可编辑源+预览+导出+编辑重绘。
- **输入**：`/input/case.json`、`task.md` 与组织方提供的真实材料（不按标签臆造内容）。
- **输出**：figure/figure.svg, figure/figure.png, figure/figure.pdf, figure/primitive_model.json, figure/data_binding.json, figure/export_check.json, figure/redraw_check.json, figure/redraw/*；另有 `result.json`（保留全部 `output_contract` 字段、`case_id`、状态、来源、不确定性、变更记录、产物清单）与 `validation_report.json`。
- **适用条件**：材料可读、有可抽取的实体/数值/章节时给出完整结果；材料缺失时明确降级为 `partial` 并写明缺失项。不适用于生成材料之外的科学结论、统计检验或艺术化配图。

## 好效果

本包**没有**自行生成与基础 Agent 的对照分数，也不虚构任何 benchmark 结果——平台会用相同案例、相同条件运行基础 Agent 与加载本 Skill 的 Agent 并给出对照评测。可本地复核的效果证据是：

- `pipeline.py selftest` 与 `specialist.py --selftest` 通过（只证明脚本可运行）；
- 每个图元/页面都带 `source_id`、`paragraph_id`、`quote`，检查器逐项验证引文确实出现在真实材料中；
- 可编辑源文件、真实 PNG 预览、PDF 导出与导出检查清单齐备；
- 一次真实的源数据/标签编辑后整图重绘，`figure/redraw_check.json` 记录只变动一个图元；PPT 轨道另有逐页签名与版本差异记录。

最终质量与增益以平台固定案例、白板对照和可核验记录为准。
