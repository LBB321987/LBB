# 生成、局部编辑与版本迭代操作法

## 选择正确模式

- `generate`：没有起始 deck，或任务明确要求全新整稿；有模板时设置 `template`。
- `edit`：已有 deck 且只修改指定页。设置 `base_deck` 和每个 `target_slide`。未列出的页保留，科学证据标为未重新核验。
- `adapt`：以目标 `template` 重建由 spec 明确列出的全部内容，`base_deck` 仅用于文本 diff、hash 和回退。不能暗示未列入 spec 的复杂对象已经迁移。

不要通过修改 `/input` 原文件实现编辑。所有输出进入 `/app/output`，中间文件进入 `/app/work`。

## 内容编辑的守恒量

压缩、扩写、换受众或换语言时，先固定不可变项：术语定义、方法名称、符号、数值、单位、样本量、对照、图号、引用编号、条件与限制。只改变信息层级、句长、顺序和解释深度。扩写不得引入新实验事实；新解释也须有证据或标为讲者建议。

局部编辑一页时检查其转场和相邻页，避免前页仍预告已删除内容。替换图表时同步更新图号、caption、证据 ID、来源脚注和讲稿；保留宽高比。不能用一张“类似”图片代替指定原图。

## 版本协议

每轮修改写入：

```json
{
  "id": "v3",
  "parent_id": "v2",
  "change_request": "用户本轮原指令的准确摘要",
  "changes": [{"slide_id": "s04", "before": "旧文本或对象描述", "after": "新文本或对象描述", "reason": "可复核的修改原因"}]
}
```

渲染器将 base 与当前的文本写入 `changes.diff`，记录 base/output SHA-256 和实际修改页。回退依据是原始 `base_deck` 及其 hash；若需保留多个中间版本，在 `/app/output/versions/` 复制真实 PPTX/spec，并在 change log 补充关系。不要伪造未保存的版本或 diff。

文本 diff 不覆盖像素、动画和格式差异。逐页 PNG 用于视觉复核；必要时将不同版本的预览分目录保存并人工比较。不得声称“只改了一页”而不检查 diff 和未目标页。

## 常见失败

- 缺 base/template：停止相应模式，交付 failed，说明缺失路径。
- `target_slide` 越界：修正实际页号；不要删除其他页来规避。
- layout 名称不匹配：用 `inspect-pptx` 的真实名称，或谨慎使用 layout_index 并记录。
- 引用 quote 不匹配：回到原文修正，不关闭验证。
- PDF 导出失败：保留 PPTX、spec、evidence map 和 export stderr，状态 partial。
- 内容太多：优先删减/拆页；无法同时满足固定页数和内容时记录冲突，不以不可读小字假装成功。
