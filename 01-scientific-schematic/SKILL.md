---
name: source-bound-relationship-schematics
description: >-
  从真实科研材料创建或修改可追溯、分层可编辑的科研关系示意图、结构图、包含/并列/因果/时序流程图，并导出 SVG/PDF/PNG、来源映射与校验报告时使用；也适用于已有 figure_spec.json 的源保留重绘。不要用于以数值表为主体的统计图表、专门生物通路语义、实验装置装配/技术路线、论文 Graphical Abstract、艺术插画或论文写作。
---

# 来源约束的科研关系示意图

## 必做工作流

1. **先读实际输入**：读取 `/input/case.json`、`/input/task.md`（若 Harbor 将 `task.md` 放在其他挂载位置，同时查找 `/task.md`），再逐个查看 `/input` 下论文、表格、草图和其他材料。不能只凭文件名、领域标签或本说明猜科学内容。PDF 必须读取实际 PDF；可用运行环境提供的 PDF 文本/渲染/OCR 工具。
2. **先保存诚实部分结果**：运行下方 `run`（尚无 spec 时会生成清单、TODO 脚手架和 `/app/output/result.json`，并以状态码 2 停止）。脚手架不是答案，不能跳过材料阅读。
3. **阅读规范**：查看 `references/figure-spec.md`、`references/validation.md` 和本目录的 synthetic 示例。示例只解释接口，禁止复制其科学内容到正式案例。
4. **由 Agent 创建 `/app/work/figure_spec.json`**：从材料提取实体、方向、包含/并列/时序/因果层级和图面约束。每个节点、边、分组均引用真实 `source_ids`；source 必须有实际路径、精确页/段/行/表定位和支撑摘录。原文没有的关系不得补画；确实未知时使用 `type=unknown` 并写明 `uncertainty`，不能擅自选择激活/方向。保留原文数值、单位、命名及条件。
5. **渲染**：运行 `render`。同一场景确定性地产生真正分层 SVG（`<text>` 可编辑、无内嵌位图）、PDF/PNG 预览、`source_map.json`、`change_log.json`、`validation_report.json`、清单和结果 JSON。
6. **检查并迭代**：用图像查看工具实际查看 PNG；核对每个标签、方向、分组边界、连线遮挡、图例与来源。自动通过不等于科学正确。修改 spec 后重跑；把每次实质修改写入 `changes` 的 before/after/reason/source_ids。不得为了消除警告而删除真实不确定性。
7. **最终确认**：`/app/output/result.json` 必须保留原 `case_id` 和完整 `output_contract`，并如实给出 `completed`/`partial`/`failed`、主结果、来源、不确定性和修改记录。不要将 automated checks 写成人工或科学审查已通过。

## 调用

```bash
python /skills/weekly-skill/scripts/render_figure.py run \
  --input-dir /input --work-dir /app/work --output-dir /app/output
# Agent 阅读材料并替换 /app/work/figure_spec.json 后：
python /skills/weekly-skill/scripts/render_figure.py render \
  --input-dir /input --work-dir /app/work --output-dir /app/output \
  --spec /app/work/figure_spec.json
```

也可 `validate` 仅校验 spec，或 `bootstrap` 只生成清单/部分结果。所有路径均为参数；脚本无网络访问、无跨 Skill 导入、无个人路径依赖。Python 3.10+；SVG 仅用标准库，PNG/PDF 需要 Matplotlib，输入清单的 XLSX 预览可选 openpyxl，PDF 文本预览可选系统 `pdftotext`。

## 编辑任务

先定位已有可编辑源或数据；若只有 PDF/PNG，可读取其内容但不得声称它可分层编辑。把原标签/关系逐项映射进 spec，在 changes 中记录源保留修改。若输入本身为 SVG，可检查其 `<text>` 和图层，但最终仍须由明确 spec 重绘。不得覆盖输入材料。

## 异常和退出码

- `0`：可交付结果已写入；状态仍可能因不确定性/导出不完整而为 `partial`。
- `2`：缺 spec、材料引用不存在、来源/关系/导出参数等不可恢复校验失败；先读 result 和 validation report，再修复。
- `1`：渲染器等不可恢复异常；result 记录错误，不伪造导出。
- SVG 成功但 PNG/PDF 失败时保留 SVG 和来源文件，标 `partial`，通常返回 0；所有科学内容缺失或无法验证时返回非零。

## 最小 synthetic 示例与测试

`examples/synthetic/` 是明确标注的合成接口示例，不是正式案例答案。运行：

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

测试覆盖正常导出、SVG 确定性、缺 spec 非零部分结果、校验失败非零及带不确定性部分成功。限制详见 references；尤其渲染器不判断科学真实性、不自动统计推断、不独立预检 PDF 字体嵌入，PNG/PDF 是同一 scene 的平行预览而非 SVG 栅格化。
