---
name: verifiable-apparatus-and-workflows
description: >-
  从真实方法段落、装置清单、装配说明或研究计划创建、修改实验装置图、仪器连接图、材料/能量/信息流向图、编号实验流程和技术路线图，并需要端口/步骤/回流校验、分层可编辑 SVG/PDF/PNG 和来源追踪时使用。不要用于统计数值图、生物分子通路、纯概念关系图、Graphical Abstract、实验方案合理性判断或海报美术。
---

# 可复核的实验装置与技术路线图

## 工作流

1. 阅读 `/input/case.json`、`/input/task.md`（以及可能的 `/task.md`）和 `/input` 实际材料。核对装置清单、接口、编号、物料方向、支路/回流和阶段依赖；实际 PDF 用 PDF 工具读取。不得根据“常见装置”补管路口径、温度、压力、部件或连接。
2. 先运行 `run` 保存 input_inventory 与诚实 partial；阅读 references 和 synthetic 示例。TODO 脚手架与示例科学内容都不能作为答案。
3. Agent 编写 `/app/work/figure_spec.json`，`kind=apparatus_workflow`。部件/步骤用 nodes；编号用正整数且唯一的 `step`。已声明接口写入 `ports`，边通过 `from_port/to_port` 绑定；若接口未知，保留不确定性而不是虚构端口。
4. 区分 material、energy、information、sequence、dependency、reflux；所有边均 from→to，材料流向不能画反。sequence 与步骤递增冲突会被拒绝，真实循环须 `loop:true` 和来源。技术路线可用 sourced groups 表示阶段，显式路由分支、合流与终止。
5. 保留原文参数和单位；缺条件不补。使用 cylinder/rect 等通用可编辑形状，不假装通用图形是按工程比例绘制的 CAD。需要比例/局部放大时，必须有来源并在文字中说明，渲染器不生成精确工程尺寸。
6. 运行 `render`，实际查看 PNG：逐端口、逐步骤、逐箭头核查，检查断头线、交叉、编号、组边界和文字。将 before/after/reason/source_ids 记录到 changes 并重跑。
7. 最终 result 保留 case_id 和完整 output_contract，主 SVG、预览、来源映射、修改与验证齐全，状态/不确定性诚实。

```bash
python /skills/weekly-skill/scripts/render_figure.py run --input-dir /input --work-dir /app/work --output-dir /app/output
# 材料抽取与 spec 完成后
python /skills/weekly-skill/scripts/render_figure.py render --input-dir /input --work-dir /app/work --output-dir /app/output --spec /app/work/figure_spec.json
```

专用校验检查来源、端点、唯一步骤、步骤/序列冲突、未声明端口和流程语义；声明端口却未绑定时给警告。它不能证明实际装配安全、接口物理兼容或实验设计合理。

退出码 0 表示有可用产物（可能 partial），2 表示缺 spec/不可恢复校验错误，1 表示渲染异常。单个预览失败时保留 SVG 和审计文件，不伪造完成。

无网络、无个人路径、无跨 Skill 导入；Python 标准库生成 SVG，Matplotlib 导出 PNG/PDF。PDF 字体未独立预检，不支持 CMYK/工程 CAD 语义。

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

测试使用明确 synthetic 输入，覆盖正常导出、确定性、失败、缺 spec 非零和带不确定性部分结果。
