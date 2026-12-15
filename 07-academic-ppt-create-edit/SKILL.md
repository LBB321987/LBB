---
name: academic-ppt-generation-editing
description: >-
  生成或局部编辑证据可追溯的学术 PPT，支持按指令压缩/扩写/换受众、原图插入、真实模板版式、演讲备注、逐页 diff、版本回退和 PPTX→PDF/PNG 校验；适用于新建学术稿、修改现有科研 deck 及多轮迭代。不用于论文精读/综述代写、无原始数据的重绘制图、纯文案润色、开发 PowerPoint 软件、商业设计或编造科学内容。
---

# 学术 PPT 生成与编辑：局部修改、版本和渲染闭环

## 必须完成的工作流

1. 完整读取 `/input/case.json`、`/input/task.md`、实际论文/材料、模板及起始 deck，保留 `case_id` 和原 `output_contract` 的所有字段。先运行 `prepare`；从实际文本与图表建立来源，不从标签补内容。
2. 判断任务是 `generate`、`edit` 还是 `adapt`。存在起始 deck 且要求修改时必须用 `edit`，设置 `base_deck` 并对每个目标页写 `target_slide`；不得为“方便”整册重建而破坏未改页面。未改页会在证据映射中明确标为“继承且未重新核验”，不能伪装成已验证。
3. 用 `inspect-pptx` 读取实际母版/版式/占位符，选择 `layout_name`。编辑时仅更新标题、正文占位符及本渲染器生成的 `AP_*` 对象，保留模板装饰和未目标页；新增图表必须引用实际文件、原图号、条件和来源，不生成占位曲线或从图片估数。
4. 按 `references/spec-schema.md` 写 `/app/work/presentation_spec.json`。每次修改都写 `version.id/parent_id/change_request/changes`，逐项记录 before、after、reason；保留原 base hash 以便回退。术语、数值、单位、引用编号在压缩、扩写、换受众/语言后仍须与证据一致。
5. 每页保留一个主张、局部 evidence IDs、speaker notes 和时间。对图片只声明“图片对象可移动/替换”，不声称像素或图表内部数据可编辑。若槽位不足、图片失效或源文本不匹配，报告具体页和原因。
6. 执行 `--profile editing`，核对 `changes.diff` 是否只体现预期修改、`change_log.json` 的 base/output hash 与版本是否合理。逐页查看 PNG，复查文字裁切、符号、图像比例、备注和模板。再修改时递增版本，不覆盖输入 deck。

```bash
S=/skills/weekly-skill
python "$S/scripts/academic_ppt.py" prepare --input /input --work /app/work
# Agent 阅读实际材料与 inspect-pptx 输出后创建 presentation_spec.json
python "$S/scripts/run_case.py" --input /input --work /app/work --output /app/output \
  --spec /app/work/presentation_spec.json --profile editing
```

先阅读 `references/editing-playbook.md`、`references/spec-schema.md`、`references/execution.md`。脚本不联网、不安装依赖；缺少 `python-pptx`、Pillow、LibreOffice 或 Poppler 时保留真实 partial/failed 结果和诊断。

## 完成与边界

`changes.diff` 是文本/形状文本层面的版本证据，不证明视觉差异为零；PNG 仍需人工/Agent 检查。任意复杂 PowerPoint 动画、SmartArt、嵌入对象和无损二进制转换不在保证范围内。完整输出、状态、失败恢复、最小合成示例与测试见 references、`examples/synthetic/` 和 `tests/`。
