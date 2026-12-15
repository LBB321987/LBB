# 作品说明

## 好任务

解决学术 PPT 新建/修改时整册重建破坏未改页、图表编号失真、多轮修改不可追踪、最终版本与导出件无法对应的问题。局部编辑、来源验证和版本 diff 能减少返工并支持回退。

## 好作品

Agent 按实际任务选择 generate/edit/adapt，读取真实 PPTX 槽位并编写 source-linked spec。渲染器在 edit 模式修改目标页、保留未目标页，保存 before/after 理由、base/output hash、文本 diff 和讲稿；输出可编辑 PPTX、真实 PDF/PNG、证据/模板/验证报告和保留合同字段的 result.json。

## 好效果

只报告本地合成测试：完整生成、起始 deck 局部编辑、原文件 hash 不变、diff/版本记录、禁用导出后的诚实 partial、错误 quote 失败和确定性重渲染。不包含正式案例答案，不声称平台测评分数或统计增益。复杂动画和嵌入对象不是无损保证范围。
