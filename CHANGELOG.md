#2.9.2 相对 2.9.1 的变更
> 体积 3215225 字节，sha256 b300d61e719508130722e155b42a8ef40eb8d67f630c24b693af8496320976d4

## 一、海报风示例（examples/poster.md）

2 页 16:9 海报，可直接 copy 改坐标：

- 第1页：斜切三色带 + 绿网点 + 蓝斜纹 + 白描边斜体大标题 + 旋转小字 + 右侧 #01
- 第2页：深色顶条 + 橙十字格 + 橙斜带 + 竖条纹 + SUMMER 描边大字
- 用法：make_pdf(input_path=examples/poster.md, theme="slide", margin="0mm", page_numbers="false")

## 二、修 2 个 bug（写示例时踩出来的）

- **poly 没包 place：会被挤到流式位置**。第2页橙色带写 y=90~144mm，实测渲染在 y=152mm。
  原因：裸 `#polygon(...)` 是流式元素，会排在前面元素之后。改成 `#place(top+left, dx:0, dy:0)[#polygon(...)]`。
- **text 图层不认 bg=**。对比度检查按画布底色（#F5F2EC 米色）算对比度，
  把压在深色带上的白字判成「几乎看不清，已改成 #141414」，实际它底下是 #1E293B。
  修：text 也读 bg= 指实际底色，写了 bg 就不再跑对比度检查。

## 三、文档

- collage_doc: poly 说明补「绝对坐标，自动 place」；text 新增 bg= 说明
- examples/poster.md 入仓

## 四、联网与权限

**无变化**。

---
#2.9.1 相对 2.9.0 的变更
> 体积 3213970 字节，sha256 e6661cfe85511b6b939808e04737c4fd66f9df3b01d2881adf10f7f7ff8acf22

## 一、海报风拼贴能力（4 个新原语 + 2 个新图层）

用户拿 4 张游戏立绘海报问「这种风格能不能实现」。结论：差 4 个原语。这一版补齐。

- **text 图层 stroke=**（描边字/空心字）：`stroke=1.2pt` 或 `stroke=1.2pt:FFFFFF` 指定描边色。
  海报大标题「BURN COMPLETELY」刚需。
- **text 图层 rot=**（旋转字）：`rot=-6` 正值逆时针，用 Typst `#rotate(origin: center)`。
- **新图层 `poly`**（实心多边形/色带）：`poly|0E7A5F|0,0 297,0 297,56 0,72`，第2段颜色、第3段顶点列。
  可加 alpha= / w= / wc=。斜切色带、楔形、多边形遮罩都靠它。
- **新图层 `tex`**（网点/条纹底纹）：`style=dot` 漫画网点 | `stripe` 斜线 | `cross` 十字格 | `vstripe` 竖条。
  `gap=` 间距、`r=` 粗细、`angle=` 角度（仅 stripe）、`color=` 颜色。SVG pattern 实现，只画底纹不放文字。
- **weight 可写 black**（特粗字重），海报大字用。

## 二、踩到的 3 个坑（都实测复现了）

- **size 段里混进 k=v 不报错**：`tex|22C55E|0,0|148,80 style=dot` 的 size 段是 `148,80 style=dot`，
  旧代码 `_sz()` 只取 `148,80`、后面的参数当垃圾丢了，渲染出来全是默认点阵。
  现补：size 里检测到 `=` → 把 k=v 拎到 extra 并 **warn 点名**（不静默）。
- **SVG pattern 里不能写 `<g transform="rotate()">` 包一条超长线**：pattern 瓦片会裁掉出界部分，
  实测只剩一圈点（stripe 画成了 dot）。改写能无缝拼接的斜线瓦片后正常。
- **`<rect width="100%%">` 双百分号**：fxgen 的 % 格式化，写 `100%%` 才是字面 `100%`，多写一个就成了 `100%%`，
  浏览器/typst 认不得这个属性值 → 整张纹理空白（warnings 为 0，只有看图才能发现）。已改成整数宽高。

## 三、实测效果

- 斜切三色带 + 绿网点 + 蓝斜纹 + 白描边斜体大标题 + 旋转「She's so pretty」 → 与参考图同类风格
- 4 种 tex 样式（dot / stripe / cross / vstripe）分格排版，全部正常
- 渲染 110dpi PNG 逐张看过，layout_check clean

## 四、组件文档同步

- collage_doc 新增 poly / tex 两行示例 + 「【v2.9.1 新图层】」说明段
- text 图层说明加 stroke= / rot= / weight=black
- 组件数不变：40 类 / 86 个名字（poly and tex 是 collage 的图层，不是新组件）

## 五、联网与权限

**无变化**。

---
#2.9.0 相对 2.8.3 的变更
> 体积 3203096 字节，sha256 019d36701c9be9d6220d12eefec6a3223f76a0eb5b2b7d27393efec480bfafab

## 一、5 个新组件 + 1 个新参数（外部 Typst 包，已内嵌）

这一版是「去 Typst Universe 逛了一圈」的结果（1855 个包索引 + GitHub 搜 typst/mcp/pandoc）。
挑了 6 个低依赖的包嵌进来，新增：

- **`::: tasklist`**（taskize 0.2.13）多栏题目/选项：每行一项，`cols=1~6` 自动排栏，
  `label` 支持 a) / A) / 1) / (1) / i) / *，`flow=vertical` 竖排流，`start=1` 起始号。
  实测 4 个选项排成 2 列，x=20.7 / 207.5 左对齐、自动补标签宽度。
- **`::: vartable`**（functable 0.2.1）变号表/单调性表：每行 `表达式|零点|符号`，
  如 `|x-1|1|-,+|`；零点多个用逗号，`p:2` 表示极值点；`summary` 上标行、`var` 单调性行、
  `start`/`end` 端点、`vals=-1:$2$,1:$-2$` 标极值。实测出带箭头的完整变化表。
- **`::: graphpaper`**（quadrille 0.1.0）方格坐标纸：x="(-3,3)" y="(-2,5)" step=1 minor=5 scale=6mm，
  可加 axes=origin|edge|none、grid=false、x-label="$t$"、y-label="$v$"、width/height。
- **`::: epigraph`**（cartouche 0.1.0）题记/边缘引言：by=Ada、style=plain|classic|bar|ruled|marked，
  pos=top-end 等固定到页边（float=true 占位）。
- **`::: circuit`**（ohmage 26.12.6）电路图：代码块里写 #ohmage.circuit({...})，
  200+ 元件，IEC 与 IEEE/ANSI 风格（variant: "ieee"）。★ohmage 是 zap 的 fork（zap 官方已停维护）。
- **`make_pdf(flush_bottom=true)`**（procrustes 0.1.0）页底齐平（LaTeX flushbottom）：
  把每页底部剩余空隙摊进段间距/标题间距，页面更满。默认关（不动原间距）。

## 二、打包与运行时

- 内嵌 typst 库 274 → **337 文件**，包体积 3032824 → **3203096** 字节
- cetz 仍是 0.5.2（ohmage/fletcher 上游写 0.5.3，已改 deps.typ 指向 0.5.2，不引第二份 cetz）
- conic-toan 仍是 0.4.2（0.4.3 有更新但没动，免得换包引入新风险）

## 三、顺手修的 bug

- `_lines()` 原来只认 BulletList/OrderedList，LineBlock（行首 `|` 写法）会被当普通段落。
  新组件全用「| 每行一项」风格，所以给 `_lines` 补了 LineBlock 分支。
- `_kv_content()` 原来用 esc() 处理 $...$，把 LaTeX 反斜杠变双反斜杠，$-\infty$ 报未知变量。
  改成走 `_math()`（mitex），数学 kv 值也能写 LaTeX。
- graphpaper scale=6mm 被 `_len_ok(lo=0,hi=0)` 钳成 0（调用方传 0/0 误用为“不限”）。
- `::: draw` 的抽屉正则新增 circuit / ohmage 两个名字，否则代码块里的 #import 会被标题正则插空格。
- `_EMPTY_OK` 放行 circuit / ohmage / graphpaper / gridpaper，不再误报“没有任何数据行”。

## 四、联网与权限

**无变化**。新包都是内嵌的 Typst 库，不联网。

---
#2.8.3 相对 2.8.2 的变更
> 体积 3032824 字节，sha256 c58918b10557507ca12a8aa5e027f57d575296daac7bc915c73ad1034aa60453

##一、预选方案：提示词为主，主题可选

上一版 preset 只存 make_pdf 参数，主题还被写死成必选。这一版改成：

- 方案新增 `prompt` 字段：给 AI 看的排版规则（如「减少留白、能并排就并排」）
- `pdf_presets` 的 save 收 prompt，list/get 返回 prompt
- `make_pdf(preset=...)` 返回多带 `preset_prompt` / `preset_params`
- **主题不是必选项**：面板主题按钮组新增「不指定」档，不选就不写 theme，走 make_pdf 默认（report）
- 老方案（带 theme 的）不受影响，照旧按 theme 走
- 实测：params 只有 palette 的方案 -> make_pdf 返回 theme=report（默认）

##二、面板改造：主题选择 + 提示词编辑

工具箱里的 PDF 排版面板不再只让填 JSON：

- 主题 8 个按钮：不指定 / 报告 / 讲义 / 简历 / 杂志 / 极简 / 证书 / 幻灯片
- 配色 6 个按钮（蓝 / 墨黑 / 森绿 / 陶土 / 梅紫 / 金曜）
- 新增「排版提示词」多行输入框
- params 收进「高级参数 JSON」，常用参数单独给输入框
- 每个方案可「载入编辑」，改完保存覆盖同名方案

##三、告警降噪（跟随新版一起修）

- 行内嵌套分式（`$\frac{\frac{a}{b}}{c}$` 这种）以前每处一条 warning，一份讲义能出 18 条，把真错误淹掉
- 现在**汇总成 1 条**：「行内嵌套分式 N 处（如 ...）...只是可读性提示，不算版式错误」
- 实测 4 个公式（2 处嵌套）-> warnings 只有 1 条
- 顺带修：preset 找不到的警告以前被 `del PARAM_WARN[:]` 清掉了看不到，现在先清后处理，能看到了

##四、联网与权限

**无变化**。面板与包均只读写本地文件。

---

#2.8.2 相对 2.8.1 的变更
> 体积 3030956 字节，sha256 ed12516e0e62e80f2d453d3a217dbee1232a1b03dbf6ddb178c3a22f2914e160

##一、预选方案（pdf_presets + preset=）

把一组 make_pdf 参数存成命名方案，对话里说「用方案一」就能套用：

- 新工具 `pdf_presets`：action=list / get / save / delete
- 方案 = name + aliases（别名，如「方案1,导数讲义」）+ params（任意 make_pdf 参数）+ note
- `make_pdf(..., preset="方案一")`：按名字或别名取方案；**显式传的参数优先，preset 只补空缺**
- 数据存 /sdcard/Download/Operit/projects/ai-pdf/presets.json
- 找不到 preset 会给 warnings 提示，不静默失败

##二、新包：ai_pdf_panel（工具箱面板 ToolPkg）

工具箱里多一个「PDF 排版面板」：列出全部方案、点「设为当前」、新建/删除方案。
面板通过 ctx.callTool("ai_pdf:pdf_presets") 读写；「当前方案」写 current_preset.txt。
做法：独立 ToolPkg（compose_dsl），screen 必须传字符串路径（传 require(...).default
会报 registerToolPkgToolboxUiModule requires a serializable screen reference）。

##三、pdf_lint 加 fill_stats（页面填充度，纯信息）

新增 `fill_stats`：每页 `{page, fill_pct}`，把页面切 12x16 格统计有内容的格占比
（文字/图形/图片 bbox）。低于 25 或高于 88 的页会带 `flag: low|high`。

- **只是数字，不进 errors/warns、不影响 clean 判定**（用户要求：只提醒不带倾向）
- 实测半空页 fill_pct=15（flag low）能检出；正常页 63~79

##四、联网与权限

**无变化**。面板包不联网，只读写本地文件。

---

#2.8.1相对2.8.0的变更

> 体积 3017837 字节，sha256 0e9ea6dbc26a3a3d859c68c908d22b91c762f6249c7698a40c64af5409512140
##一、排版整洁四处（看着不对的修掉）

1. **评分 rating 列宽写死 62mm** → 方块只占版心左侧 30%，右边空一大片。改 100% 宽，方块右对齐到版心边。
2. **时间线 timeline 没有连接线** → 只有孤立蓝点，看不出是「一条线」。用 grid.cell(stroke: left 1pt) 加竖线连接。
3. **对比 compare 颜色语义反了** → 写死左绿右红，「改造前/改造后」成了旧的好、新的坏。改成中性双色（左蓝/右紫）；仍可用 tone=success / tone=danger 要绿红。
4. **表格列宽全 1fr** → 长方法名（registerMessageProcessingPlugin）溢出压到下一列（lint 报 22.2pt 文字重叠）。改为按内容估算列宽 + 长英文串插零宽空格允许断行。

> 第 4 条修完后实测 被 lint 判的「文字重叠」从 22.2pt 归 0；长名在列内换行不再越界。

##二、新工具 list_fonts（正向列举全部字体）

以前只有「反向查」三件套（check_font_exists / match_font / check_font_coverage），
AI 写 font_body / font_head 时只能猜名字。现在可以直接列出来：

- 全部 85 个 family，可 `query=` 关键词过滤
- `cjk=true` 只列中文字体（用 cmap 判，不看名字猜——实测 Hanuman 名字带 han 但只含拉丁字形）
- 实测：首次 5s（内含 fontTools 扫 cmap），缓存命中后 0.35s

##三、字体扫描加磁盘缓存

实测 `typst fonts --font-path <388MB 库>` 每次 build 要扫 0.92s（且每个进程都重跑，
进程内缓存跨进程无效）。现按「字体目录文件清单(size+mtime) + typst 路径」做 key
存到 /tmp/ai_pdf_fonts_cache.json，命中直接读，省约 0.9s。

##四、越界页码不再静默

`edit_pdf_pages` / `split_pdf` / `extract_pdf_pages` / `rotate_pdf_pages` 以前把越界页码
写进 PAGE_WARN 但从没输出——`delete:99` 返回 success:true 而什么都没提醒。
现在 `out()` 统一把 PAGE_WARN 放进 warnings：

```
删除 99 → warnings: ["页码 99超出范围（共 2页），已跳过"]
```

##五、待办：已发现但本版未动

- callout 六变体颜色是硬编码（不随 palette 变）
- slide 主题的封面/章节页留白偏多（用户提的「空白密度」）

---

#2.8.0相对2.7.1的变更（历史）
##一、新工具：edit_pdf_pages（页级编辑）

以前在已有 PDF上删页/插页只能靠 extract + split + merge拼。现在一个工具管完：

- `delete:3,5`删掉第3、5页
- `keep:1-3,7`只保留这些页（按给定顺序）
- `order:3,1,2`重排（要列全）
- `insert:2=cover.pdf`在第2页后插入整个文件（0 =插到最前）
- `blank:4`在第4页后插空白页（尺寸跟随第一页）
- `duplicate:5`把第5页复制一份插到它后面
- `reverse`反转全部页序

多个操作用 `;`分隔、按顺序执行，页号都是「当前状态下的第几页」。

##二、升级：stamp_pdf支持 pages

`stamp_pdf`加 `pages`参数（如 `1-3,5`），只给这几页盖页眉/页脚/页码/水印。
以前只能全篇盖。

##三、升级：pdf_info返回书签

`pdf_info`现在多返回 `outline`（每级标题 +页码）和 `outline_count`。
知道一份 PDF有哪些章节再决定怎么拆/怎么编辑。

##四、不用再人肉盯空格（核心体验改进）

写 Markdown时三类「差一个空格就静默失效」的情况，现在自动补：

1. **`:::`前后缺空行** →整块 `::: callout`会原样印成字面文本。
现在 preprocess自动给 `:::`前后补空行（围栏代码块里的不动）。
2. **`#标题`（#后没空格）** →不会变标题。这是2.5.33改白名单时误删了正则导致的回归，
已恢复。同时自动修 `###标题`。
3. **`-列表` / `1.列表`（符号后没空格）** →不会变列表。现在自动补空格；
 `1.5`这种小数不动。

##五、联网与权限

**无变化**。本版本未新增任何联网行为或权限请求。

##六、体积

3004396字节（sha2569815c60def016852f782255c2e1b5b48684ff41a87f30dfd5b4f0bc320f486f7）