# ai_pdf

给 AI 用的中文 PDF 排版包：Markdown 进，Typst 级排版出。27 个工具、11 版式、6 结构样式、6 内置模板、7 配色、19 条排版判据、学科图形、拼贴版面

排版正确性由转换器保证，不指望模型写对 Typst。括号、模式、转义对 LLM 太脆弱，所以输入锁死在 Markdown，转换层承担全部语法责任。3 页文档 0.6–1 秒。

```
Markdown ──► pandoc AST ──► Typst ──► PDF
             （结构）      （排版）    （自检）
```

## 功能

- 11 版式 × 7 配色（含 16:9 幻灯片 8 种预设版式）；6 套结构样式（kami / classic / magazine / swiss / dense / banner）；6 套内置模板
- 50+ 内容组件；7 种版面骨架
- v2.9 加 5 个外部包组件：多栏题目 tasklist、变号表 vartable、坐标纸 graphpaper、题记 epigraph、电路图 circuit（ohmage，200+ 元件）；flush_bottom=true 让页底齐平（等宽双栏/三栏、2:1 与 1:2 主次栏、3:1、双栏流），按 `###` 标题切列
- 12 类学科图形：函数图、平面几何、立体几何、化学结构式、分子模型、原子结构、电场线、韦恩图、三视图、光路图、受力分析、流程图；其中 11 个可在正文直接写
- Mermaid 四类图自研：flowchart / sequence / gantt / classDiagram，零外部依赖
- 拼贴版面：整页自由叠放、异形裁剪、自动对比色、从网络取图
- 真实可扫二维码，自研编码器
- 自检三件套：`pdf_lint` 查几何、`pdf_xray` 反解结构、`render_pdf_preview` 看效果
- 预选方案：`pdf_presets` 存「排版提示词 + 参数」，`make_pdf(preset="方案一")` 时把提示词原样回给 AI；主题可不选（走默认）
- 配套工具箱面板（`ai_pdf_panel.toolpkg`）：按钮选主题/配色、写提示词、一键设为当前方案

## 使用

````markdown
# 实验报告：单摆周期

::: callout note 实验目的
验证 $T = 2\pi\sqrt{l/g}$ 在小角度下成立。
:::

::: draw

```typ
#fbd-slope(theta: 30deg, show-decomp: true)
```

:::

::: cards2
### 数据
振幅 5°，30 次全振动计时。
### 结论
$g = 9.79 \pm 0.03\ \mathrm{m/s^2}$
:::
````

出图含斜面受力图、公式、双列卡片、提示框，全部矢量，文字可选中可搜索。

11 个预置图形直接写在正文里，不用包 `::: draw`，块级/行内/表格/列表都行：

- `#fbd-slope(theta: 30deg)` — 斜面 + 物块 + G/N/f 三力箭头，可加重力分解
- `#ray-lens(f: 1.3, u: 3.2)` — 凸透镜三条特殊光线，自动算像距像高
- `#three-view(a: 2, b: 1.2, c: 1.4)` — 主/左/俯三视图；加 `hole: 0.8` 出通孔与虚实线
- `#mol[H2O]` / `#mol3d[H2O]` — 球棍模型 / 真 3D 渲染，行内自动缩到 16mm

白名单之外的 `#xxx` 一律当字面文本并写进 warnings，防止粘来的 `#热搜#` 被当代码执行。其余图形走 `::: draw`：
- `#atom(11, 23, "Na", (2,8,1))` — 原子结构示意图
- `#ve-do-thi(x => x*x-2x-3)` — 函数图像
- 另有电场线、韦恩图、平面几何、流程图等

## 安装

Typst 包：

```typ
#import "@preview/ai-pdf:2.5.0": make-pdf
```

独立运行：

```bash
export AI_PDF_FONT_DIRS=/path/to/fonts         # 可选
export AI_PDF_PKG_DIR=/path/to/typst-packages  # 可选
cd lib && python3 core.py build '{"md_file":"a.md","out":"a.pdf","theme":"report"}'
```

依赖 `typst` 0.15+、`pandoc`、`PyMuPDF`；`ghostscript` 仅压缩时需要。

## 目录结构

```
lib/
├── core.py         2353 行  Typst 后端：cfg / 封面 / 编译 / 27 个 PDF 命令
├── md2typst.py     4043 行  Markdown → Typst（pandoc JSON AST）
├── theme2.typ      1792 行  主题引擎：页面 / 标题 / 组件 / 幻灯片 / 学科图形
├── gen_package.py  1100 行  打包器（base64 内嵌 → 单文件 js）
├── pdfxray.py       864 行  PDF 反向解析：字符画（含位图明暗）/ 可疑项 / 特效清单
├── pdfqa.py         661 行  文字排版质量判据（12 条）+ 填充度 + 0-100 评分
├── mermaid.py       631 行  flowchart
├── mermaid2.py      590 行  sequence / gantt / classDiagram
├── qrgen.py         412 行  QR 编码器（零依赖）
├── texmath.py       340 行  LaTeX → Typst 数学
├── imgsrc.py        296 行  取图：下载 + 缓存
├── fxgen.py         268 行  SVG 特效生成
├── oklch.py         161 行  OKLab/OKLCH + 明度阶梯
├── colorkit.py       93 行  WCAG 2.1 对比度
└── typst-libs/      60 文件  meander（环绕）+ basho（竖排）
```

开发者文档：[踩坑记录](docs/踩坑记录.md) 全部 bug 的根因与修法、[代码结构](docs/代码结构.md)、【字体清单】[docs/字体清单.md]，可跑示例在 [examples](examples/)。

构建可复现：两次构建逐字节相同，靠 gzip `mtime=0` + `sorted(os.walk)`。这两处都漏过，同内容构建差 1520 字节。

## 注意事项

- `pdf_xray` 读的是几何与绘制指令，看不出「好不好看」——审美仍需人判断
- 它也查不出对比度：白字压浅色云海只有 1.9:1 时仍报 0 errors
- 行内嵌套分式分母只剩正文 70%，会渲染得偏小，改用 `$$...$$` 行间公式
- 字体不随仓库分发，需自备

## License

代码 MIT。内置 Typst 库（meander / basho / cetz 等）遵循各自原仓库许可。
