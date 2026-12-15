---
name: paper-to-academic-ppt-evidence
description: >-
  将真实论文或科研材料转换为有主线、页级来源、讲稿备注、可编辑 PPTX 和真实 PDF/PNG 预览的学术演示；适用于论文转学术 PPT、按页数与时长重组问题—方法—结果—限制—结论、绑定论文图表和复核导出。不用于文献综述或论文精读代写、科研绘图/数据编造、纯语言润色、商业路演或没有科研来源的一般幻灯片。
---

# 论文转学术 PPT：主线与证据映射

## 必须完成的工作流

1. 完整读取 `/input/case.json`、`/input/task.md` 和实际输入文件；保留 `case_id`、`output_contract`、页数、时长、听众、模板、语言和交付字段。不要根据文件名或领域标签猜科学内容。
2. 运行 `prepare`，阅读 `/app/work/input_inventory.json` 和逐源抽取文本。PDF 的 `\f` 分界对应实际页码；扫描件使用环境提供的 OCR/渲染工具，仍不可读则明确不确定性。使用 `inspect-pptx` 检查真实模板/起始稿，使用 `pdf-pages` 提取需要核对的原始页图。
3. 先提炼一句论文主线：**未解决问题 → 核心方法及其关键条件 → 最强直接证据 → 有边界的结论**。主结论与支撑细节分开，禁止按摘要/章节顺序切块。确定哪些图/表是本文证据、哪些只是背景或示意图。
4. 按 `references/spec-schema.md` 写 `/app/work/presentation_spec.json`。每个实质页只承担一个主张，含精确来源页码、章节/图表定位和连续原文 quote；数字、单位、符号、图号和必要条件保持原文。派生算术标为 `derived`，无法核实标为 `uncertain`，不得补造显著性、误差或实验条件。
5. 讲稿备注必须补充解释、条件、强调与转场，而非复制 bullets。结果页说明证据能支持什么、不能支持什么；限制不得藏在附录。视觉对象优先使用原图并保留图号、图注与条件，不把位图内部宣称为可编辑数据。
6. 执行下方 `--profile paper`，再逐页检查 PNG 与 PDF/PPTX 页数。修订科学内容、引用或版式时更新 `version.changes` 并重跑；检查 `evidence_map.json`、`validation_report.json`、`changes.diff`、`result.json`，不能把 quote 匹配当作科学含义已经自动验证。

```bash
S=/skills/weekly-skill
python "$S/scripts/academic_ppt.py" prepare --input /input --work /app/work
# Agent 阅读实际材料后创建 /app/work/presentation_spec.json
python "$S/scripts/run_case.py" --input /input --work /app/work --output /app/output \
  --spec /app/work/presentation_spec.json --profile paper
```

先阅读 `references/paper-playbook.md`、`references/spec-schema.md` 和 `references/execution.md`。脚本不联网、不安装包；缺少 `python-pptx`、Pillow、LibreOffice 或 Poppler 时诚实交付 failed/partial，不能伪造 PPTX、PDF、PNG 或验证状态。

## 完成与边界

`complete` 仍需保留科学和视觉复核的不确定性；材料缺失、无法判断、运行失败分别记录。若无法建立论文主线或无可用来源文本，不生成貌似科学的页面。详细输出、退出码、回退和合成测试见 references 与 `examples/synthetic/`。
