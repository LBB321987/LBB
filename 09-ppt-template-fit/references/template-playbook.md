# 模板、版式与批量一致性操作法

## 1. 真实模板继承

目标模板必须是实际 PPTX。先 `inspect-pptx`，保存其 slide size、layout 名称、占位符 idx/类型/位置和包 hash。渲染器以目标 PPTX 为 `Presentation` 原点，删除的是模板示例页，不删除 theme/master/layout 部件；新页通过目标 `slide_layouts` 创建。`template_report.json` 对输入/输出 `ppt/theme/*`、`ppt/slideMasters/*`、`ppt/slideLayouts/*` 的 XML 逐个做 SHA-256 比较。

因此“保留=true”不是换色的同义词。若报告为 false，状态必须 partial。若需修改母版本身，当前渲染器不提供该能力，应报告限制而不是声称保留与修改同时完美成立。

## 2. 占位符与版心

优先写标题 placeholder 和非标题 placeholder。无正文槽位时才创建可编辑文本框，坐标按目标 slide width/height 比例计算。标题、正文、视觉区、来源脚注和页码使用一致边距。`layout_name` 必须来自真实模板；缺少槽位时记录替代策略。

默认宽屏坐标并不适用于所有模板，所以脚本从实际 slide size 计算。固定版心要求若比这更严格，应在 spec/validation 中补充具体任务约束并逐页人工检查；当前通用检查只保证 shape 不越过幻灯片外边界，不证明符合每个机构的内部网格。

## 3. 字号、字体和颜色

`title_font_size`、`body_font_size`、`min_body_font_size` 是批量阶梯，正文最低默认 14pt。主题字体家族和颜色保持继承；不要用个人机器上的字体名覆盖。字体缺失需通过环境 font discovery 和 LibreOffice 日志/PNG 检查记录，脚本不把“未显式设置字体”宣称为所有字体均存在。

内容溢出优先改标题、压缩文字、拆页或移 backup；固定页数下应删减次要细节并保留主线。不得以低于最小字号的方式隐藏冲突。公式和符号在导出后逐页检查。

## 4. 图表与整册一致性

图片按原像素宽高比缩放到容器中央，不拉伸。低分辨率、坐标轴不可读或裁切风险需记录；当前通用渲染器不做任意 PDF 矢量裁剪，先用 `pdf-pages` 渲染实际页并谨慎裁出原图/caption。图号、caption、来源 evidence 同步更新。

批量规则应用到 spec 中的每页，页脚和页码不能只处理前三页。`edit + apply_to_all_slides` 对未目标页仅批量更新本渲染器的页码/页脚对象，不改写继承正文；不要把它解释为所有科学内容已重新验证。

## 5. 导出验收

核对 PPTX 重开、实际 slide/layout 名称、shape 出界、备注、PDF 签名、PNG 页数和模板 hash。逐页 PNG 检查文本裁切、图片比例、字体回退、母版装饰、页脚和页码。复杂动画、SmartArt、OLE、宏、音视频和任意嵌入对象不保证通过重建迁移；任务要求保留时应交付 partial 并明确页/对象。
