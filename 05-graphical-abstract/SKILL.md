---
name: auditable-graphical-abstracts
description: >-
  从真实论文、实验记录和研究结果制作或修改单页科研 Graphical Abstract，需组织研究问题→方法→核心结果→受限结论、保留条件/数值/图例来源并输出可编辑分层 SVG/PDF/PNG 和可复核记录时使用。不要用于普通数据图、详细生物通路、装置装配/技术路线、论文正文、统计推断、期刊封面或艺术海报。
---

# 可审计的单页 Graphical Abstract

## 从证据到视觉主线

1. 阅读 `/input/case.json`、`/input/task.md`（及可能的 `/task.md`）和全部实际论文/图表/补充材料；PDF 必须实际解析。不能把整个正文图简单缩小拼贴，也不能补原文没有的数字、机制、结论或条件。
2. 先 `run` 保存输入清单与 partial result；阅读 references 和 synthetic 示例。示例不是正式案例输出。
3. 在 `/app/work/figure_spec.json` 中填写 `kind=graphical_abstract` 和 story 四项：question、method、result、conclusion。每项有简洁 text 和 source_ids，结论保留研究对象、条件、限定词与不确定性。核心结果必须来自材料，不能把相关写成因果、把局部结论推广到所有人群/体系。
4. 默认 story 模式生成四段带编号和阅读方向的可编辑面板，适合简洁单页摘要。若任务需要分子/细胞/材料/器件图元、空间关系、数据编码或定制多面板，设 `layout.custom=true`，用 sourced nodes/edges/groups/charts 构建场景，同时仍保留 story 四项作为审计主线。图例、比例尺、单位和数值必须来自材料；无定量依据的面积/颜色不能暗示效应大小。
5. 显式安排视觉焦点和阅读顺序，避免密集文字；不要为简洁省略会改变结论的实验条件。自动 story 面板不自动选择科学图标，定制图形的语义由 Agent 从材料提取。
6. `render` 后实际查看 PNG，检查单页可读性、文本换行、方向、遮挡、颜色/灰度可辨性和条件保留；对照 source_map 逐项核验。所有实质修改写 before/after/reason/source_ids，再重跑。
7. result.json 保留 case_id 和完整 output_contract，诚实标明 completed/partial/failed、主 SVG、预览、来源、不确定性和修改记录。重复运行应得到逐字节一致 SVG。

```bash
python /skills/weekly-skill/scripts/render_figure.py run --input-dir /input --work-dir /app/work --output-dir /app/output
# Agent 根据实际材料完成 /app/work/figure_spec.json 后
python /skills/weekly-skill/scripts/render_figure.py render --input-dir /input --work-dir /app/work --output-dir /app/output --spec /app/work/figure_spec.json
```

校验强制四项 story 及来源，并提示结果不够具体；story 默认模式与自定义图元互斥，防止意外叠图。自动检查不证明摘要完整性、因果解释或期刊适配。SVG 为编辑主文件；PDF/PNG 是同 scene 平行预览，PDF 字体未独立预检且不承诺 CMYK。

退出码 0 为产物可用（可 partial），2 为缺 spec/校验失败，1 为不可恢复渲染异常。预览失败保留可用 SVG 和限制说明。

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
```

明确 synthetic 示例与测试覆盖正常导出、确定性、缺 spec 非零、校验失败非零和不确定性部分成功。
