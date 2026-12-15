---
name: academic-ppt-template-adaptation
description: >-
  将科研内容真实套入指定 PPTX 模板/母版/版式，按占位符和固定版心批量统一标题、正文字号、页脚页码、图表等比缩放与来源，验证主题/母版 XML 保留并输出可编辑 PPTX、真实 PDF/逐页 PNG 和偏差记录；适用于模板迁移与整册格式适配。不用于仅换肤换色、无模板的从零美化、科研绘图/论文代写、保证任意复杂动画或嵌入对象无损转换。
---

# 学术 PPT 模板与格式适配：真实继承与整册一致性

## 必须完成的工作流

1. 完整读取 `/input/case.json`、`/input/task.md`、实际论文/材料、目标模板和起始 deck，保留 `case_id` 及原 `output_contract`。运行 `prepare`，再对目标模板和 base 执行 `inspect-pptx`，记录 slide size、每个 layout 的名称/占位符 idx/几何和现有页。
2. 目标模板存在时必须写入 spec 的 `template`。渲染器直接打开该 PPTX 包、使用其实际 layout 建页；禁止新建默认 deck 后仅复制颜色。模板没有合适槽位时选择最近的真实 layout 并记录替代，不伪造母版继承。
3. 按 `references/spec-schema.md` 写 `/app/work/presentation_spec.json`。`adapt` 模式必须把需要保留的起始稿内容全部转成有来源的 slides，并用 `base_deck` 做版本对比/回退；不能只改封面和前几页。`edit` 只用于真正局部修改，未目标页标记为未重新验证。
4. 在 `format_rules` 明确标题/正文字号、最小字号、页脚页码和批量应用规则。字体家族和主题色默认继承模板，不硬编码覆盖。长标题优先改写为忠于来源的短主张；正文过多优先拆页/删减，不能低于 `min_body_font_size`。所有页面使用同一来源脚注、边距和页码规则。
5. 图表以原始宽高比放入容器，保留坐标轴、图例、编号、单位、图注与来源；不变形拉伸，不丢失证据。每页主张/数字/图表仍需实际 PDF 页或章节定位与连续 quote。缺图、低分辨率、公式为图片、字体不可用时明确记录。
6. 执行 `--profile template`，必须检查 `template_report.json` 的 `theme_master_layout_xml_preserved_exactly=true`，并逐页核对 PNG。该检查证明 theme/master/layout XML 未被替换，不代替视觉验收；检查出界 shapes、页数、备注、图表比例与 PDF/PNG 页数，失败则 partial，不能宣称完成。

```bash
S=/skills/weekly-skill
python "$S/scripts/academic_ppt.py" prepare --input /input --work /app/work
python "$S/scripts/academic_ppt.py" inspect-pptx --pptx /input/实际模板.pptx > /app/work/template_layouts.json
# Agent 阅读实际材料与版式后创建 presentation_spec.json
python "$S/scripts/run_case.py" --input /input --work /app/work --output /app/output \
  --spec /app/work/presentation_spec.json --profile template
```

先阅读 `references/template-playbook.md`、`references/spec-schema.md`、`references/execution.md`。脚本不联网、不安装依赖；缺少 `python-pptx`、Pillow、LibreOffice 或 Poppler 时清楚报告，不生成假预览。

## 完成与边界

不保证任意动画、SmartArt、OLE、宏或复杂嵌入对象的无损迁移；存在这些对象且任务要求保留时必须标不确定性/部分完成。文本和添加的图片对象可编辑，位图内部不是可编辑数据。完整接口、失败处理、合成模板测试和限制见 references、`examples/synthetic/`、`tests/`。
