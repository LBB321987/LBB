# 作品说明

## 好任务

解决论文转学术 PPT 时主线被章节顺序取代、图表/数字与结论错配、讲稿重复、模板与导出不可复核的问题。价值在于把每一页主张绑定到真实论文位置，同时交付可继续编辑和放映的文件。

## 好作品

Agent 读取实际 case/task/论文/模板，先写带来源 quote 的 `presentation_spec.json`，再由确定性 `python-pptx` 渲染器生成 PPTX，经 LibreOffice 和 pdftoppm 产生真实 PDF/逐页 PNG。输入 inventory、证据映射、模板 hash、版本 diff、验证报告和 result.json 形成闭环；缺源、错引和导出失败分别报告。

## 好效果

仅完成本地合成最小接口测试，不宣称正式案例或基础 Agent 对比增益。测试覆盖完整导出、错误 quote 失败、无导出 partial、重复渲染一致性和合同字段保留。正式科学质量仍须逐页及领域复核。
