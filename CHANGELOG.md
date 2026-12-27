# 2.9.3 相对 2.9.2 的变更
> 体积 3244114 字节，sha256 2dddfdac6e8fda0fdddb0591ca13a1ed8b59dd902a44391df45603fdf0042ed0

## 一、成体系排版质量评分（pdfqa.py，新内嵌模块）
- `pdf_lint` 新增 `qa_issues` / `qa_stats` / `quality`：0-100 分 + A~F 等级 + 扣分明细。
- 判据分工不冲突：几何归 `pdf_lint`（空白页、溢出、贴边、DPI、字体、尺寸），文字质量归 `pdfqa`（孤行寡头、对比度、脚注字号、表跨页、标点避头尾），总分统一折算；同一 code 最多报 6 条、最多扣 3 次。
- `make_pdf` 返回 `quality`，低于 90 分时进 `warnings` 点名，不再让 AI 自己记得调 `pdf_lint`。

## 二、页面填充度收归单一真源
- `pdfqa.page_fill(doc)` 是唯一填充度算法（12x16 格），`cmd_lint` 与 `cmd_build` 都调它。
- `pdfqa.score(..., fill_stats=...)` 仅多页文档折算 `SPARSE_PAGE`（每页 -2，最多扣 3 页），与 `blank_page` 互斥，单页短文档不误扣。

## 三、主题与代码高亮低对比度修正（WCAG AA）
- 压深 muted / callout 标题色：`#7A8494→#636D7A`、`#6B7684→#5C6673`、`#1C7ED6→#1468B8`、`#1F9A66→#166E49`、`#C97A18→#9E5B08`、`#C43D3D→#B22C2C`、`#A8834A→#855F2E`、`menu` 备注 `luma(120)→luma(105)`。
- 代码块默认 Typst 语法高亮色 `#D73948` / `#198810` 在 `#F7F8FA` 上仅 4.3:1，改为纯文本 `#2F3742`（>10:1）。
- 对比度检查同步修两处误报：小色块（胶囊标签/步骤圆点）按最小包围盒优先，不被外层卡片底色盖掉；渐变海报/封面白字退回页底造成的 1.0:1 假报跳过。

## 四、生成前页纲约束
- `make_pdf` 工具描述新增「规划 → 构建 → 自审」三步，明确避免「大标题→一长串→再大标题」的流水式堆砌，把页纲约束交给 AI 而不是新增 guess 判据。

## 五、验收
- 全效果示例从 86 B（6×LOW_CONTRAST + 1×KINSOKU_HEAD）提升到 **98 A**（仅 1×KINSOKU_HEAD）。
- 学习计划表类 KPI/callout 组合 **100 A**；`qa/qt.pdf` 单页 **100 A**；稀疏页样本 `blank_page -12` 与 `SPARSE_PAGE -2` 互斥生效。

## 六、配色规则写进描述（原先只在对话里，AI 读不到）
- `make_pdf` 工具描述新增【配色选择】：不要默认蓝；按内容情绪选 palette（教育 forest / 文创 clay / 艺术 plum / 证书 gold / 公文 ink）；中性商业报告最后才 blue。
- 三条硬约束：一份文档只用一强调色、不超 3 色系；禁白底紫渐变、深蓝+金、全黑底、彩色斑马线；强调色只用于标题/数字/标签；对比度过 WCAG AA。
- `palette` 参数描述去掉「blue(默认)」。

## 七、消除与规则冲突的旧描述
- `list_pdf_themes` 里 blue 的「默认」字样改为「最后选」。
- slide 描述「蓝底白字页眉条」改为「配色强调色页眉条」。
- en 描述中的主题数/组件数更正为 7 themes + 40 类组件。

## 八、组件不再写死蓝色
- `callout note/info`、`badge info`、`compare` 中性双色改为跟随主题 accent / soft2（info 用 accent.darken(22%)，因 accent2 在 forest/clay/gold 下不够对比度）。
- `gold` 调色板 accent 压深 #9C7A2E→#7E5F1F，accent2 #C9A754→#B08A3E。
- 六配色回归（callout / badges / compare）全部 100 A。

## 九、顺手补的旧待办
- badge 的 `info` 变体补齐（theme2.typ + md2typst 枚举）。
- `vertical` 竖排居中（原 block(width:100%) 文字挤右）。
