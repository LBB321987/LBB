---
name: evidence-bound-biological-pathways
description: >-
  从真实论文或机制材料绘制、修改生物机制图和信号/代谢通路图，尤其需要区分基因/蛋白/复合物、激活/抑制/结合/修饰/转运、上下游与反馈、多区室定位以及可编辑分层 SVG/PDF/PNG 和逐边证据时使用。不要用于一般统计图、无生物机制的普通流程图、实验装置装配、Graphical Abstract、实验设计或统计推断。
---

# 证据约束的生物机制与通路图

## 科学抽取优先于美化

1. 读取 `/input/case.json`、`/input/task.md`（及可能的 `/task.md`）和全部实际论文/补充材料/草图。使用实际 PDF 解析、渲染/OCR 工具；不得按领域标签补基因、物种、方向或表达量。
2. 先 `run` 保存清单和 partial result；再读 references 和 synthetic 接口示例。示例不是正式答案。
3. 在 `/app/work/figure_spec.json` 为每个实体声明 `entity_type`（gene/protein/complex/cell/small_molecule/receptor 等）、原文 `name_verbatim`、source_ids；同名基因与蛋白必须消歧，不能合并成含糊节点。别名、物种、复合物成员只有材料支持才写。
4. 相互作用使用明确类型：activation 箭头、inhibition T 端、binding 无箭头、modification/transport 虚线箭头等。原文方向缺失时用 unknown 加 uncertainty，不猜激活或抑制。每个边都有原文定位；修饰位点、证据强度、表达数值无来源不写。
5. 多区室用 `groups` 的 `kind=compartment`，节点 `compartment` 必须引用组。显式设置受体/膜/胞质/核等坐标和边的路由；检查跨膜、上下游、分支与反馈。自动布局不证明膜拓扑正确。
6. 颜色/大小编码表达量、显著性或置信度时，必须在节点/图例和来源中明确字段、数值、单位与映射；无数据仅使用区分类型的固定样式，不能暗示定量。自动边图例必须与激活/抑制等实际图形一致。
7. `render` 后实际查看 PNG，对照 source_map 逐实体逐边复核；将每次标签、语义、布局修改记录到 changes。保留真实不确定性并标 partial，不能为了 completed 删除警告。

```bash
python /skills/weekly-skill/scripts/render_figure.py run --input-dir /input --work-dir /app/work --output-dir /app/output
# Agent 完成 /app/work/figure_spec.json 后
python /skills/weekly-skill/scripts/render_figure.py render --input-dir /input --work-dir /app/work --output-dir /app/output --spec /app/work/figure_spec.json
```

输出为分层可编辑 SVG、文本未转曲的 figure_spec、真实 PDF/PNG 预览、来源映射、修改记录、验证报告和 result.json。result 保留输入 case_id/output_contract。脚本无网络、无跨 Skill 依赖；Matplotlib 用于预览，openpyxl/pdftotext 仅作可选材料清单工具。

专用校验拒绝未声明实体类型、同名 gene/protein 混用、未知区室、非生物关系语义、无 source 的实体/边，并提示孤立实体和非原文命名。它不做本体数据库验证、不判断论文机制真伪、不自动补全通路。

退出码：0 为可用（可 partial）；2 为缺 spec/不可恢复校验失败；1 为渲染异常。个别预览失败保留 SVG 并标 partial。

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

`synthetic` 测试覆盖正常、确定性、缺 spec、校验失败和不确定性部分成功。PDF 字体嵌入未独立预检，PNG/PDF 是同 scene 的平行预览。
