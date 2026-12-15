---
name: academic-talk-organization-qa
description: >-
  按汇报目标、听众先验与质疑、固定时长和页数组织科研材料，形成页级唯一主张、叙事转场、非重复讲稿、证据强度、问答预案与备用页，并交付可编辑 PPTX 和真实预览；适用于组会、答辩、评审、项目汇报的内容组织。不用于论文精读/文献综述成稿、科研绘图的素材生产、纯学术写作润色、无听众约束的一般美化或编造问答事实。
---

# 学术汇报内容组织：听众—时长—主张—问答闭环

## 必须完成的工作流

1. 完整读取 `/input/case.json`、`/input/task.md` 和实际论文/材料/模板/起始稿，保留所有 `output_contract` 字段与 `case_id`。运行 `prepare`，只从实际来源提取事实；用 `inspect-pptx` 和 `pdf-pages` 核对真实槽位与图表。
2. 在 spec 的 `audience_analysis` 明确：`goal`（汇报后要听众理解/认可/决定什么）、`prior_knowledge`、`concerns`。据此决定背景比例、术语解释、证据深度与页序，不按论文目录搬运。组会强调方法与进度风险，答辩强调创新与边界，评审强调结论及证据强度；以任务实际指定为准。
3. 将固定主页数分配到问题—方法—关键证据—边界—结论，每页一个可讲主张。为每页设置 `timing_seconds`，主页总和不得超过时长，并留出现场转场余量；backup 不占用主页时长。每页备注写 opening、非重复 explanation、transition、qa_cues，使页序构成讲述路径而非段落列表。
4. 每个主张、数字和图表都绑定 evidence ID、实际 PDF 页/章节/图表定位及连续 quote。标明 direct/derived/uncertain；证据不足时收窄结论，不用自信措辞掩盖。图表引用与页内结论必须对应。
5. `qa_plan` 至少覆盖机制、数据/对照、局限三类高压力追问；每项含一致口径的 `answer_points`、全局 `evidence_refs`，必要时指向 `backup_slide_id`。备用页也必须有来源、备注和时间。未知答案写“材料未提供/需补实验”，不能编造。
6. 执行 `--profile organization`，检查实际页数、主页计时、QA 引用和逐页 PNG。若信息密度或时长不合，优先重排与删减，不通过极小字号硬塞；每次取舍写入 version changes，并核对 evidence map、diff、验证报告和 result。

```bash
S=/skills/weekly-skill
python "$S/scripts/academic_ppt.py" prepare --input /input --work /app/work
# Agent 阅读实际材料后创建 /app/work/presentation_spec.json
python "$S/scripts/run_case.py" --input /input --work /app/work --output /app/output \
  --spec /app/work/presentation_spec.json --profile organization
```

先阅读 `references/organization-playbook.md`、`references/spec-schema.md`、`references/execution.md`。脚本不联网、不安装依赖；缺软件、材料不可读或时间约束冲突时输出诚实 failed/partial 和可操作诊断。

## 完成与边界

脚本检查结构、引用和时间，不自动证明叙事适合真实听众或回答在科学上充分；必须在不确定性中保留这类判断。主结果和备用页均须真实渲染。完整接口、状态、合成示例与测试见 references、`examples/synthetic/`、`tests/`。
