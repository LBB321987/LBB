---
name: traceable-scientific-data-charts
description: >-
  从真实 CSV/TSV/XLSX 或论文表格创建、修改科研柱状图、折线图、散点图、箱线图、热图和多面板数据图，并需要逐点来源映射、轴/单位/误差线/图例校验及可编辑 SVG/PDF/PNG 时使用。不要用于纯概念关系示意图、生物通路拓扑、实验装置/技术路线、Graphical Abstract、统计方法或显著性结论选择、艺术插画。
---

# 逐单元格可追溯的科研数据图表

## 执行顺序

1. 读取 `/input/case.json`、`/input/task.md`（也可查找 `/task.md`）及 `/input` 全部实际材料。表格要查看表头、工作表、单位、注释和实际值；PDF 读取实际 PDF，不凭标签或文件名补数。
2. 先运行 `run` 保存输入清单和诚实部分结果。缺少 spec 时退出 2 是预期保护；TODO 脚手架不是答案。
3. 阅读 `references/figure-spec.md` 与 `references/validation.md`，参考但绝不复制 synthetic 科学内容。
4. Agent 根据任务选择**呈现方式**而非统计方法，创建 `/app/work/figure_spec.json`：`kind=data_chart`，使用 `charts` 支持多面板。每个点填写原样 x/y、`source_id/source_path/row/column`；行号是不含表头的 1-based 数据行，`x_column` 可同时核验 x。系列名称、顺序、颜色、marker 与图例一致；单位/量级按源材料，不能随意缩放。
5. 有 `yerr` 必须填写来源明确的 `error_meaning`（SD/SEM/CI 等）；没有依据就不画。显著性、n、P 值、条件标签必须来自材料，渲染器不计算或认可统计结论。柱图保持零基线。缺失值不得变为 0；空值/非有限值会失败。
6. 运行 `render`，实际查看 PNG，核对每根柱/每个点/色阶与 source_map 和源表。检查坐标截断、长标签、面板对齐、色觉可辨性和导出尺寸。任何实质编辑均记录 before/after/reason/source_ids 后重跑。
7. 最终 result 必须保留 case_id 与完整 output_contract，诚实记录 completed/partial/failed、来源、不确定性、修改和产物。自动单元格一致不代表选列或统计解释正确。

```bash
python /skills/weekly-skill/scripts/render_figure.py run --input-dir /input --work-dir /app/work --output-dir /app/output
# 阅读材料并编写 /app/work/figure_spec.json 后
python /skills/weekly-skill/scripts/render_figure.py render --input-dir /input --work-dir /app/work --output-dir /app/output --spec /app/work/figure_spec.json
```

`validate` 仅校验；`bootstrap` 仅保存清单和部分结果。脚本不联网、不跨目录导入。Python 3.10+；SVG 标准库生成，PNG/PDF 需 Matplotlib；XLSX 清单预览可用 openpyxl。CSV/TSV 自动精确比对；XLSX 当前必须人工核对具体单元格并在记录中说明。

## 故障与状态

- 0：已写出可用产物；有不确定性或预览导出问题时仍标 partial。
- 2：spec 缺失、点值与 CSV 源单元格不符、来源/字段/图例/误差定义等校验失败。
- 1：不可恢复渲染异常。SVG 可用而 PDF/PNG 失败时保留部分结果，不伪造文件。

`examples/synthetic/` 是合成接口示例，不是正式答案。测试：

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

覆盖导出、确定性、源值错配失败、缺 spec 和不确定性部分成功。箱线图采用 spec 文档所述线性分位数和 min/max whiskers，不替代研究者的统计约定。PDF 字体仅请求 Type42，未独立预检；不承诺 CMYK。
