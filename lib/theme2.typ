// ============================================================
// ai_pdf 主题引擎 v2 (Typst)
// cfg 由 core_typst.py 注入
// ============================================================

// 第三方库：包已内嵌，通过 --package-path 找到 @local
// 只导入命名空间，不要 * —— meander 的 elems.typ:111 定义了 pagebreak()，
// 星号导入会覆盖 Typst 内置 pagebreak，导致 ::: pagebreak 和 sectiontoc 全废。
// wrap 内部用到 placed/container/content，那里已有 import meander: *。
#import "@local/meander:0.4.6" as meander
#import "@preview/mitex:0.2.7": mi, mimath
#import "@local/basho:0.1.0": tate
#import "@preview/taskize:0.2.13": tasks as tz-tasks
#import "@preview/functable:0.2.1": sign-table as ft-sign-table
#import "@preview/quadrille:0.1.0" as qd
#import "@preview/cartouche:0.1.0": epigraph as car-epigraph
#import "@preview/procrustes:0.1.0": flush-bottom as pr-flush, glue as pr-glue

#let accent = cfg.accent
#let accent2 = cfg.accent2
#let soft = cfg.soft
#let soft2 = cfg.soft2
#let ink = cfg.ink
#let lc = cfg.line
#let bf = cfg.body-font
#let hf = cfg.head-font
#let mf = cfg.mono-font
#let bs = cfg.base-size

// ---------- 大统一样式系统（style / radius / tone） ----------
// 设计目标：AI 只需记住 3 个词，不碰具体像素。
//   style: flat | shadow | glass | gradient | outline
//   radius: 0 | 4 | 8 | pill
//   tone: primary | success | warn | danger | neutral | soft

#let tone-color(t) = {
  if t == "success" { rgb("#1F7A5C") }
  else if t == "warn" { rgb("#B45309") }
  else if t == "danger" { rgb("#BE123C") }
  else if t == "neutral" { luma(110) }
  else if t == "soft" { soft }
  else { accent }
}

#let radius-of(r) = {
  if r == "pill" { 999pt }
  else if type(r) == str {
    if r == "0" { 0pt } else if r == "4" { 4pt } else if r == "8" { 8pt } else { 6pt }
  }
  else if type(r) == int { r * 1pt }
  else { 6pt }
}

#let card-style(style: "flat", tone: "primary", rad: 8, base-fill: none) = {
  let tc = tone-color(tone)
  let rf = if base-fill == none { soft2 } else { base-fill }
  let r = radius-of(rad)
  if style == "shadow" { (rf, 0.5pt + lc, r) }
  else if style == "glass" { (rf.transparentize(35%), 0.8pt + rgb("#FFFFFF").transparentize(40%), r) }
  else if style == "gradient" { (gradient.linear(rf, tc.transparentize(88%), angle: 135deg), none, r) }
  else if style == "outline" { (none, 1pt + tc, r) }
  else { (rf, 0.6pt + lc, r) }
}

// 纯 Typst 仿阴影：下方垫一层偏移浅色块，文字层不丢
// depth=偏移量 rad=圆角 tint=阴影色 spread=右下额外外扩
#let shadowed(body, rad: 8pt, depth: 2.5pt, tint: luma(214), spread: 1.5pt) = {
  // 做法：用一个 block 自身画「外扩一圈的浅色底」，再用负 inset 把内容压回内部。
  // 全程不依赖 height: 100%（那在流式布局里会撑满可用高度，灰块会盖住整页）。
  block(
    width: 100%,
    radius: rad,
    fill: tint,
    inset: (x: 0pt, y: 0pt),
    outset: (bottom: depth, right: spread, top: 0pt, left: 0pt),
  )[#body]
}

// 胶囊标题
#let capsule(body, tone: "primary", solid: true, size: 12pt) = {
  let tc = tone-color(tone)
  box(radius: 999pt,
    fill: if solid { tc } else { none },
    stroke: if solid { none } else { 1pt + tc },
    inset: (x: 5mm, y: 2.4mm),
    text(font: hf, size: size, weight: "bold",
      fill: if solid { rgb("#FFFFFF") } else { tc })[#body])
}

// 行内颜色 / 渐变
#let clr(body, color: "primary") = text(fill: tone-color(color))[#body]
#let grad-text(body) = text(fill: gradient.linear(accent, accent2, angle: 15deg))[#body]

// 二维码
#let qrcode(src, size: 30mm, caption: none) = block(width: 100%, above: 8pt, below: 8pt)[
  #align(center)[
    #image(src, width: size)
    #if caption != none [#v(2pt) #text(size: 8.5pt, fill: luma(120))[#caption]]
  ]
]

// 价格表
#let price-plans(items, cols: 3) = {
  grid(columns: (1fr,) * cols, gutter: 5mm,
    ..items.map(((nm, pr, feats, hot)) => block(
      width: 100%, radius: 6pt, inset: 6mm,
      stroke: if hot != "" { 1.6pt + accent } else { 0.6pt + lc },
      fill: if hot != "" { soft2 } else { rgb("#FFFFFF") },
    )[
      #if hot != "" [
        #box(radius: 999pt, fill: accent, inset: (x: 3mm, y: 1.2mm),
          text(size: 8pt, fill: rgb("#FFFFFF"), weight: "bold")[#hot])
        #v(2mm)
      ]
      #block(width: 100%, text(font: hf, size: 11pt, weight: "bold", fill: ink)[#nm])
      #v(2mm)
      #block(width: 100%, text(font: hf, size: 22pt, weight: "bold", fill: accent)[#pr])
      #v(3mm)
      #block(width: 100%, height: 0.5pt, fill: lc)
      #v(3mm)
      #for f in feats [
        #block(width: 100%, text(size: 9.5pt, fill: luma(80))[· #f])
        #v(1.2mm)
      ]
    ]))
}

// FAQ
#let faq(items) = block(width: 100%, above: 8pt, below: 10pt)[
  #for (i, (q, a)) in items.enumerate() [
    #block(width: 100%, inset: (left: 4mm), stroke: (left: 2.5pt + accent))[
      #block(width: 100%, text(font: hf, size: 10.5pt, weight: "bold", fill: ink)[#q])
      #v(1.6mm)
      #block(width: 100%, text(size: 9.5pt, fill: luma(85))[#a])
    ]
    #v(3.5mm)
  ]
]

// 团队介绍
#let team(items, cols: 3) = {
  grid(columns: (1fr,) * cols, gutter: 5mm,
    ..items.map(((nm, role, bio)) => block(
      width: 100%, inset: 4mm, radius: 5pt, stroke: 0.5pt + lc, fill: soft2,
    )[
      #block(width: 12mm, height: 12mm, radius: 999pt, fill: accent.transparentize(80%))
      #v(2mm)
      #block(width: 100%, text(font: hf, size: 10.5pt, weight: "bold", fill: ink)[#nm])
      #v(1mm)
      #block(width: 100%, text(size: 8.5pt, fill: accent)[#role])
      #v(1.6mm)
      #block(width: 100%, text(size: 8.5pt, fill: luma(100))[#bio])
    ]))
}


// ---------- 页面 ----------
#set page(
  paper: cfg.paper,
  margin: cfg.margin,
  numbering: none,
  header: if cfg.header-text == "" { none } else {
    align(right)[#text(font: hf, size: 8pt, fill: rgb("#B0B7C3"))[#cfg.header-text]]
  },
  footer: if cfg.page-numbers {
    context align(center)[
      #text(font: hf, size: 8.5pt, fill: rgb("#9AA3AF"))[
        #counter(page).display("1 / 1", both: true)
      ]
    ]
  } else { none },
  background: {
    // 纸底（palette 第 7 项）：Kami 的暖米色 / MiniMax 的深底都走这里。
    // 纯白时仍画一层白块：有些阅读器会按阅读器主题给白页着色，显式铺一层最稳。
    place(top + left)[
      #rect(width: 100%, height: 100%, fill: if cfg.paper-bg == rgb("#FFFFFF") { white } else { cfg.paper-bg })
    ]
    if cfg.watermark != "" {
      place(center + horizon)[
        #rotate(-30deg)[
          #text(font: hf, size: 64pt, fill: rgb("#000000").transparentize(94%))[#cfg.watermark]
        ]
      ]
    }
  },
)

#set text(font: bf, size: bs, fill: ink, lang: "zh", region: "cn")
#set par(leading: cfg.leading, justify: true, spacing: 1.05em)
#set block(spacing:0pt)
#show math.equation.where(block: true): it => block(above: 0.85em, below: 0.85em)[#it]
// Typst 不会在行内公式与汉字之间加中西文间距（typst#2703）——
// 两侧补 weak 间距；weak 在行首行尾会被丢弃，不会撑坏首行缩进/居中。
#show math.equation.where(block: false): it => h(0.25em, weak: true) + it + h(0.25em, weak: true)

// page.margin 可能是单个 length，也可能是四边 tuple；取左边距统一走这个
#let _pg-ml(m) = if type(m) == dictionary { m.left } else { m }

// ---------- 标题 ----------
#show heading.where(level: 1): it => {
  if cfg.slide {
    // 幻灯片模式：每个 H1 = 新一页，页眉色条横贯整页
    pagebreak(weak: true)
    // margin 现在跟随 cfg.margin（用户可覆盖），负偏移量用实际左边距算
    context place(top + left, dx: -_pg-ml(page.margin), dy: 0pt,
      block(width: page.width, height: 20mm, fill: accent)[
        #place(left + bottom, dx: _pg-ml(page.margin), dy: -6.5mm)[
          #text(font: hf, size: 20pt, weight: "bold", fill: white)[#it.body]
        ]
      ])
    v(26mm)
  } else if not cfg.h1-fill and not cfg.h1-bar {
    // Kami 式「纯字号层级」：不画底条、不画色条，只靠字号 + 上下留白。
    // 原来是 block 里始终挂一个空 cell（inset 13pt）→ 没装饰时白留 13pt 缩进。
    block(width: 100%, above: 18pt, below: 8pt, breakable: false)[
      #text(font: hf, size: cfg.h1-size, weight: "bold", fill: ink)[#it.body]
    ]
  } else {
    block(width: 100%, above: 16pt, below: 10pt, breakable: false)[
      #block(
        width: 100%, radius: 3pt,
        fill: if cfg.h1-fill { soft } else { none },
        inset: (left: 13pt, y: 8pt),
      )[
        #text(font: hf, size: cfg.h1-size, weight: "bold", fill: ink)[#it.body]
      ]
      #if cfg.h1-bar [
        #v(1pt)
        #block(width: 26mm, height: 2.2pt, fill: accent, radius: 1.1pt)
      ]
    ]
  }
}

#show heading.where(level:2): it => block(
  width:100%, above:14pt, below:7pt, breakable: false,
)[
  #if cfg.st-h2 == "plain" {
    // Kami 式：H2 纯字号（无下划线、无色条）
    text(font: hf, size: cfg.h2-size, weight: "bold", fill: ink)[#it.body]
  } else {
    block(
      width:100%, stroke: (bottom:0.6pt + lc), inset: (bottom:4pt),
    )[
      #text(font: hf, size: cfg.h2-size, weight: "bold", fill: ink)[#it.body]
    ]
    v(0.5pt)
    block(width:20mm, height:1.6pt, fill: accent, radius:0.8pt)
  }
]

#show heading.where(level: 3): it => block(
  width: 100%, above: 11pt, below: 5pt, breakable: false,
)[
  #text(font: hf, size: cfg.h3-size, weight: "bold", fill: accent)[#it.body]
]

#show heading.where(level: 4): it => block(
  width: 100%, above: 9pt, below: 4pt, breakable: false,
)[
  #text(font: hf, size: cfg.h4-size, weight: "semibold", fill: ink)[#it.body]
]

// ---------- 列表 ----------
#set list(
  marker: ([#circle(fill: accent, radius: 2pt)], [--]),
  indent: 1.1em, body-indent: 0.55em, spacing: 0.85em,
)
#set enum(indent: 1.25em, body-indent: 0.55em, spacing: 0.85em, numbering: "1.")

// ---------- 引用 ----------
#show quote.where(block: true): it => block(
  width: 100%, radius: 3pt, fill: soft2,
  stroke: (left: 3pt + accent), inset: (x: 13pt, y: 9pt),
  above: 9pt, below: 9pt,
)[
  #set text(size: bs * 0.95, fill: rgb("#3A4553"))
  #it.body
]

// ---------- 代码 ----------
// raw 也不享中西文间距（typst#2702）：box 本身不带间距，两侧补 weak 间距。
#show raw.where(block: false): it => {
  h(0.25em, weak: true) + box(
    radius: 2pt, fill: soft, inset: (x: 3pt, y: 0.8pt),
  )[
    #text(font: mf, size: bs * 0.88, fill: accent, hyphenate: false)[#it.text]
  ] + h(0.25em, weak: true)
}

#show raw.where(block: true): it => block(
  width: 100%, radius: if cfg.st-code == "flat" { 4pt } else { 3pt },
  // st-code=flat：无边框 + ivory 底（Kami「4pt 圆角、mono 字体，无边框」）
  fill: if cfg.st-code == "flat" { soft2 } else { rgb("#F7F8FA") },
  stroke: if cfg.st-code == "flat" { none } else { 0.5pt + rgb("#E7EBF2") },
  inset: 10pt,
  above: 8pt, below: 10pt,
)[
  #set text(size: bs * 0.85)
  #set par(leading: 0.62em, justify: false)
  // Typst 默认语法高亮（#D73948/#198810）在浅灰底上仅 4.3:1，
  // 改为纯文本渲染，颜色统一压到 #2F3742（对比度 > 10:1）。
  #text(font: mf, size: bs * 0.85, fill: rgb("#2F3742"))[#it.text]
]

// ---------- 表格 ----------
#let _kami-table = cfg.st-table == "rule"

#set table(
  // Kami 式表格：只有横线（表头上下、行间），无竖线、无斑马纹。
  // 其余主题保持原样（全框 + 斑马纹）。
  stroke: if _kami-table { (x, y) => (bottom: 0.4pt + lc) } else { 0.5pt + lc },
  inset: (x: 7pt, y: 5.5pt),
  fill: if _kami-table { (c, r) => if r == 0 { none } else { none } }
        else { (c, r) => if r == 0 { accent } else if calc.odd(r) { soft2 } else { white } },
)

// 注意：绝不能写 breakable: false。那会让超过一页的表格直接被裁，
// 多出的行静默消失（实测 60 行只渲染 39 行）。内容完整性优先于圆角。
#show table: it => block(
  width: 100%,
  above: 8pt, below: 11pt,
)[#it]

#show table.cell.where(y: 0): it => {
  // set 在 if 块内只作用于该块；it 必须在同一分支内返回，否则 set 不生效。
  if _kami-table {
    set text(font: hf, fill: ink, weight: "bold", size: bs * 0.88)
    it
  } else {
    set text(font: hf, fill: white, weight: "bold", size: bs * 0.88)
    it
  }
}

#show table.cell: it => {
  set text(size: bs * 0.9)
  it
}

// ---------- 图片 ----------
#show figure: it => block(
  width: 100%, above: 8pt, below: 10pt, breakable: false,
)[
  #align(center)[#it.body]
  #if it.caption.body != none [
    #v(3pt)
    #text(size: bs * 0.82, fill: rgb("#8A94A3"))[#it.caption]
  ]
]

// ---------- 分割线 ----------
#let hr() = block(width: 100%, above: 11pt, below: 11pt)[
  #block(width: 100%, height: 0.8pt, fill: lc)
]

// ============================================================
// 组件
// ============================================================

// ---------- KPI 卡 ----------
#let kpi(value, label) = block(
  width: 100%, radius: 4pt,
  fill: if cfg.st-kpi == "bare" { none } else { soft2 },
  // st-kpi=bare：完全无容器（只有数字+标签）；st-kpi=card：卡片（边框情况由 h1 开关决定）
  stroke: if cfg.st-kpi == "bare" { none } else if not cfg.h1-fill and not cfg.h1-bar { none } else { 0.5pt + lc },
  inset: if cfg.st-kpi == "bare" { (x: 0pt, y: 6pt) } else { (x: 11pt, y: 10pt) },
)[
  #if cfg.st-kpi == "bare" {
    text(font: hf, size: bs * 1.7, weight: "bold", fill: accent, hyphenate: false, value)
    h(4pt)
    text(size: bs * 0.76, fill: rgb("#5C6673"), label)
  } else {
    text(font: hf, size: bs * 1.7, weight: "bold", fill: accent, hyphenate: false, value)
    v(2pt)
    text(size: bs * 0.76, fill: rgb("#5C6673"), label)
  }
]

#let kpirow(items) = {
  if items.len() == 0 { return }
  grid(
    columns: (1fr,) * items.len(), gutter: 7pt,
    ..items.map(it => kpi(it.at(0), it.at(1))),
  )
}

// ---------- 无容器组件（学 Kami 的原子组件） ----------
// Kami 的「指标」：没有卡片、没有边框、没有底色，只靠字号 + 留白分组。
//   .metric-value  serif 24px weight 500 brand，tabular-nums，line-height 1
//   .metric-label  12px olive
//   .metric         display:flex; gap 28px
// 这里对应 statrow：每个 item = (大数字, 小标签)，横向排开、无任何容器。

#let metric(value, label) = {
  block(above: 2pt, below: 2pt)[
    #text(font: hf, size: bs * 2.1, weight: "medium", fill: accent, hyphenate: false, value)
    #h(4pt)
    #text(size: bs * 0.78, fill: rgb("#6b6a64"), label)
  ]
}

#let statrow(items) = {
  if items.len() == 0 { return }
  block(above: 12pt, below: 14pt)[
    #grid(
      columns: (1fr,) * items.len(), gutter: 16pt,
      ..items.map(it => metric(it.at(0), it.at(1))),
    )
    // Kami 的 metrics 下面压一条 0.5pt 中性细线（边界明确时才加线）
    #v(8pt)
    #line(length: 100%, stroke: 0.5pt + lc)
  ]
}

// Kami「纯文本列表」：用间距形成节奏、不加符号（list-style: none）
#let plainlist(items) = block(width: 100%, above: 8pt, below: 10pt)[
  #for it in items [
    #block(width: 100%, above: 5pt, below: 5pt)[
      #text(size: bs * 0.95, fill: ink)[#it]
    ]
  ]
]

// Kami「引用」：olive 色、无侧边线、不加引号装饰
#let quietquote(body, by: none) = block(width: 100%, above: 10pt, below: 12pt)[
  #text(size: bs * 1.05, fill: rgb("#504e49"), body)
  #if by != none [
    #v(3pt)
    #text(size: bs * 0.85, fill: rgb("#6b6a64"), by)
  ]
]

// Kami「安静卡片」：ivory 浅色底 + 小圆角，无边框、无阴影
#let quietcard(body) = block(
  width: 100%, radius: 4pt, fill: soft2, inset: 8pt,
  above: 8pt, below: 10pt,
)[#body]

// Kami「章节标题」：serif 500 + 纯字号层级（不画底条、不画色条）——已在 H1 实现，此处备用


// ---------- 徽章 ----------
#let badge-kinds = (
  primary: (fill: accent, text: white),
  info: (fill: accent.darken(22%), text: white),   // 跟主题，不写死蓝
  soft: (fill: soft, text: accent),
  success: (fill: rgb("#166E49"), text: white),
  warn: (fill: rgb("#9E5B08"), text: white),
  danger: (fill: rgb("#B22C2C"), text: white),
  neutral: (fill: rgb("#EDEFF3"), text: rgb("#4B5563")),
)

#let badge(label, kind: "soft") = box(
  radius: 999pt,
  fill: badge-kinds.at(kind).fill,
  inset: (x: 8pt, y: 3pt),
)[
  #text(font: hf, size: bs * 0.78, weight: "semibold",
        fill: badge-kinds.at(kind).text)[#label]
]

#let badgerow(items) = block(above: 6pt, below: 8pt)[
  #for it in items {
    badge(it.at(0), kind: it.at(1))
    h(4pt)
  }
]

// ---------- 提示框 ----------
// note/info 原来写死蓝色（#2F5BEA / #1468B8），换 palette 后它们还是蓝的，
// 与 forest/plum/clay 主题打架。改为跟随当前主题的 accent / accent2，
// 用 soft2 当底色；success/warn/danger/quote 是语义色，保持不变。
#let callout-kinds = (
  note: (c: accent, bg: soft2),
  // info 用 accent 压深 22%：accent2 在 forest/clay/gold 下太浅（2.8:1 不过 AA）。
  info: (c: accent.darken(22%), bg: soft2),
  success: (c: rgb("#166E49"), bg: rgb("#EAF7F1")),
  warn: (c: rgb("#9E5B08"), bg: rgb("#FDF4E6")),
  danger: (c: rgb("#B22C2C"), bg: rgb("#FDEDED")),
  quote: (c: rgb("#855F2E"), bg: rgb("#FAF4E4")),
)

#let callout(body, kind: "note", title: none) = block(
  width: 100%, radius: 3.5pt,
  fill: callout-kinds.at(kind).bg,
  stroke: (left: 3.2pt + callout-kinds.at(kind).c),
  inset: (x: 13pt, y: 10pt),
  above: 9pt, below: 10pt,
)[
  #if title != none [
    #text(font: hf, size: bs * 0.94, weight: "bold",
          fill: callout-kinds.at(kind).c)[#title]
    #v(3pt)
  ]
  #set text(size: bs * 0.95, fill: rgb("#3A4553"))
  #body
]

// ---------- 卡片 ----------

// ---------- 特效层（SVG 装饰 + Typst 文字） ----------
// 关键设计：SVG 只做背景/装饰，正文永远由 Typst 排。
// 这样磨砂/泛光卡片的**文字仍然可选中、可搜索、可复制**。

#let fx-layer(src, w, h) = place(top + left, image(src, width: w, height: h))

// 背景图高度不能写死，也不能用 100%（place 的百分比相对页面，实测会撑到 472pt）。
// 正确做法：用 block 包住内容让它自然撑开，再用 measure 取内容高度画背景。
#let fx-card(body, src, inset-v:5mm, fit: "cover") = layout(size => block(width:100%)[
  #let inner = pad(x: inset-v, y: inset-v, body)
  #let h = measure(inner).height
  #place(top + left, image(src, width: 100%, height: h, fit: fit))
  #inner
])

// 泛光：outside 形状在内容外围画一圈半透明同色描边
// strength=描边透明度(0~100，越大越淡) width=描边粗细
#let fx-glow(body, color: "primary", inset-v: 5mm, rad: 6, tint: none,
             strength: 82, width: 2pt) = {
  // transparentize 要 ratio 不能给整数：传 strength: 95 会报 expected ratio
  let s = if type(strength) == int or type(strength) == float { strength * 1% } else { strength }
  let w = if type(width) == int or type(width) == float { width * 1pt } else { width }
  let tc = tone-color(color)
  let base = rgb("#FFFFFF")
  let rr = radius-of(rad)
  block(
    width: 100%, radius: rr, inset: inset-v,
    fill: if tint == none { soft2 } else { tint },
    stroke: w + tc.transparentize(s),
  )[#body]
}

// 磨砂玻璃：浅灰蓝半透明底（在白纸上才看得见）+ 亮边 + 左侧高光竖条
// opacity=底色的不透明度(0~100，越大越实) light=高光竖条透明度(0~100)
// bar=高光竖条宽度 border=边框粗细
// 磨砂玻璃。
// 演进过程（都是实测过、被否掉的）：
//   ① 单层半透明纯色 —— 白纸上就是一块浅蓝矩形，毫无磨砂感
//   ② 斜向高光渐变 —— 有反光但缺颗粒，像亮面塑料
//   ③ SVG feGaussianBlur —— 效果最像真毛玻璃，但文字被栅格化，不可选不可搜（否决）
//   ④ PNG 噪点叠加 —— 有效但体积大、放大糊
//   ⑤ 当前：Typst 原生 tiling 颗粒 + 高光 + 亮边
//      tiling 是真矢量 pattern（PDF 里 images=0，走 /Pattern），几 KB、任意缩放不糊，
//      文字仍由 Typst 排 —— 可选、可搜、可复制。
// 颗粒高度必须用 measure 量内容：place 里的 100% 相对页面（实测只铺满左半边），
// layout 的 sz.height 是可用高度（也错），只有 measure(inner, width:) 是对的。
#let fx-frost(body, rat: 6, inset-v: 5mm, tint: none,
              opacity: 55, light: 30, bar: 2.5pt, border: 0.9pt,
              grain: 0, grain-a: 0, bg: none) = {
  let o = if type(opacity) == int or type(opacity) == float { opacity * 1% } else { opacity }
  let l = if type(light) == int or type(light) == float { light * 1% } else { light }
  let bw = if type(bar) == int or type(bar) == float { bar * 1pt } else { bar }
  let bd = if type(border) == int or type(border) == float { border * 1pt } else { border }
  let gs = if type(grain) == int or type(grain) == float { grain * 1pt } else { grain }
  let ga = if type(grain-a) == int or type(grain-a) == float { grain-a * 1% } else { grain-a }
  // 底色不能是纯白：白底 + 白颗粒 + 白描边 = 白纸上什么也看不见（实测踩过）。
  // 用带一点冷调的浅蓝灰，磨砂质感才立得住；可用 tint= 自定。
  let base = if tint == none { rgb("#DCE7F5") } else { tint }
  let rad = radius-of(rat)
  let inner = pad(x: inset-v, y: inset-v, body)

  // ★ 颗粒必须是双层。原因（实测）：
  //   单层白颗粒叠在白底上，对比度只有 3.1 灰阶 = 1.2%，肉眼完全看不出来，
  //   而且 grain-a 越大越白越看不见 —— 参数方向是反的。
  //   改成「深颗粒 + 白颗粒错位半格」后，深粒子把底色压暗、白粒子提亮，
  //   才有砂面的明暗交错感。深颗粒色由背景色推出来，不影响 tint 自定义。
  //   深颗粒透明度固定 30%（实测甜点）：transparentize(100%) 是「完全不透明」的对立面
  //   —— Typst 里 transparentize(100%) = 全透明 = 看不见，之前卡到 100% 直接导致深颗粒消失。
  //   白颗粒错位半格叠加，形成「暗-亮」交错的砂面。
  //   darken(58%) 让深颗粒有足够对比，不依赖 grain-a 的放大。
  let dk = base.darken(58%)
  let dot(dc, a, off: 0pt) = place(center + horizon,
    move(dx: off, box(width: gs * 0.42, height: gs * 0.42, radius: 50%,
      fill: dc.transparentize(a))))

  // 有 bg 时底色必须极淡：底色是「雾」，压在背景上面。
  // 实测 opacity=22 的 #DCE7F5 仍会把背景冲成灰紫（用户指出“颜色不对”）。
  // 所以 bg 分支下用白色雾（不带蓝调）且不透明度减半，让背景色彩透出来。
  // 标准玻璃拟态底色：rgba(255,255,255,0.2)，即 80% 透明。
  // opacity 参数控制玻璃层的不透明度：opacity=20 → 白色 20% 实、80% 透。
  let fog = if bg == none { base.transparentize(o) } else { rgb("#FFFFFF").transparentize(100% - o) }
  let card = block(
    width: 100%, radius: rad, inset: 0pt,
    fill: fog,
    stroke: bd + rgb("#FFFFFF"),
    clip: true,
  )[
    // 颗粒层：place 的 height: 100% 在 block[...] 内是相对这个 block（不是页面），
    // 所以能正好铺满。前提是 block 的 inset 必须为 0，否则内部尺寸算不对。
    // 颗粒默认不画（grain: 0）。真实磨砂玻璃在宏观上是均匀的乳白层，
    // 像素点的噪点是「纱窗/网点纸」观感 —— 用户明确指出那不是磨砂。
    // PS 那种磨砂 = 白色半透明 + 背景模糊，没有颗粒。要纹理再显式传 grain=。
    #if gs > 0pt [
      #place(top + left, box(width: 100%, height: 100%,
        fill: tiling(size: (gs, gs), dot(dk, 30%))))
      #place(top + left, box(width: 100%, height: 100%,
        fill: tiling(size: (gs, gs), dot(rgb("#FFFFFF"), ga, off: gs * 0.5))))
    ]
    // 顶部镜面高光
    #place(top + left, block(width: 100%, height: bw,
      fill: rgb("#FFFFFF").transparentize(l)))
    // 底部反光细线
    #place(bottom + left, block(width: 100%, height: 0.5pt,
      fill: rgb("#FFFFFF").transparentize(70%)))
    #inner
  ]
  if bg == none {
    card
  } else {
    // 有背景时不能把 card 当 place 的内容（place 拿不到 block 的尺寸会塌掉）。
    // 改法：把背景图塞进 card 内部当底层，card 自己撑高。
    block(width: 100%, radius: rad, clip: true)[
      #layout(sz => [
        #place(top + left, image(bg, width: 100%, height: 100%, fit: "cover"))
        #card
      ])
    ]
  }
}

#let fx-curve(src, w: 100%) = block(width: 100%, above: 6pt, below: 6pt)[
  #align(center)[#image(src, width: w)]
]


// ---------- 商业组件（发票 / 证书 / 简历 / 菜单） ----------

// 发票明细表：自动算合计
#let invoice-table(items, cols: (3fr, 1fr, 1.2fr, 1.2fr), currency: "¥") = {
  let total = 0.0
  for it in items {
    total += it.at(1) * it.at(2)
  }
  block(width: 100%)[
    #grid(columns: cols, gutter: 0pt,
      ..(("品名", "数量", "单价", "小计").map(h =>
        block(width: 100%, inset: (x: 4pt, y: 5pt), fill: accent,
          text(size: 9pt, fill: rgb("#FFFFFF"), weight: "bold")[#h]))),
      ..items.map(it => {
        let sub = it.at(1) * it.at(2)
        (
          block(width: 100%, inset: (x: 4pt, y: 5pt), stroke: (bottom: 0.4pt + lc))[#text(size: 9pt)[#it.at(0)]],
          block(width: 100%, inset: (x: 4pt, y: 5pt), stroke: (bottom: 0.4pt + lc))[#align(right)[#text(size: 9pt)[#it.at(1)]]],
          block(width: 100%, inset: (x: 4pt, y: 5pt), stroke: (bottom: 0.4pt + lc))[#align(right)[#text(size: 9pt)[#currency#it.at(2)]]],
          block(width: 100%, inset: (x: 4pt, y: 5pt), stroke: (bottom: 0.4pt + lc))[#align(right)[#text(size: 9pt, weight: "bold")[#currency#sub]]],
        )
      }).flatten(),
    )
    #v(3mm)
    #align(right)[
      #block(inset: (x: 5mm, y: 3mm), radius: 3pt, fill: soft2)[
        #text(font: hf, size: 11pt, weight: "bold", fill: accent)[合计：#currency#total]
      ]
    ]
  ]
}

// 证书
#let cert-sheet(name: "", title: "荣誉证书", body: "", org: "", date: "", serial: "") = {
  block(width: 100%, radius: 3pt, inset: (x: 14mm, y: 12mm),
    above: 10pt, below: 12pt,
    stroke: 2.2pt + accent, fill: rgb("#FFFDF8"))[
    #block(width: 100%, radius: 2pt, inset: (x: 10mm, y: 9mm), stroke: 0.6pt + accent.transparentize(60%))[
      #align(center)[
        #text(font: hf, size: 24pt, weight: "bold", fill: accent)[#title]
        #v(3mm)
        #block(width: 28mm, height: 2pt, fill: accent)
      ]
      #v(8mm)
      #if name != "" [
        #align(center)[#text(font: hf, size: 15pt, weight: "bold")[#name]]
        #v(5mm)
      ]
      #block(width: 100%, inset: (x: 6mm), text(size: 10.5pt, fill: luma(70))[#body])
      #v(10mm)
      #grid(columns: (1fr, 1fr),
        align(right)[#text(size: 10pt, fill: luma(90))[#org] #v(2mm) #block(width: 34mm, height: 0.6pt, fill: luma(150))],
        align(right)[#text(size: 10pt, fill: luma(90))[#date] #v(2mm) #block(width: 34mm, height: 0.6pt, fill: luma(150))],
      )
      #if serial != "" [
        #v(4mm)
        #align(center)[#text(size: 8pt, fill: luma(160))[证书编号：#serial]]
      ]
    ]
  ]
}

// 简历时间线（左时间右内容）
#let resume-timeline(items) = block(width: 100%, above: 8pt, below: 12pt)[
  #for (i, (when, what, desc)) in items.enumerate() [
    #grid(columns: (32mm, 1fr), gutter: 4mm,
      block(width: 100%, inset: (top: 1.2mm), align(right)[
        #text(size: 9pt, fill: luma(110))[#when]
      ]),
      block(width: 100%, inset: (left: 4mm), stroke: (left: 1.6pt + accent))[
        #block(width: 100%, text(font: hf, size: 10.5pt, weight: "bold")[#what])
        #if desc != "" [
          #v(1.4mm)
          #block(width: 100%, text(size: 9pt, fill: luma(90))[#desc])
        ]
      ],
    )
    #v(4mm)
  ]
]

// 技能标签组
#let skill-tags(items) = block(width: 100%, above: 8pt, below: 10pt)[
  #for (i, s) in items.enumerate() [
    #box(radius: 999pt, fill: soft, inset: (x: 3.2mm, y: 1.4mm),
      text(size: 9pt, fill: accent, weight: "bold")[#s])
    #h(1.5mm)
  ]
]

// 菜单菜品行（名称 …… 价格）
#let menu-list(items) = block(width: 100%, above: 8pt, below: 10pt)[
  #for (i, (nm, pr, note)) in items.enumerate() [
    #grid(columns: (1fr, auto), gutter: 2mm,
      block(width: 100%)[
        #text(font: hf, size: 10.5pt, weight: "bold")[#nm]
        #if note != "" [#h(2mm) #text(size: 8.5pt, fill: luma(105))[#note]]
      ],
      block(inset: (top: 1.4mm), text(font: hf, size: 10.5pt, weight: "bold", fill: accent)[#pr]),
    )
    #v(0.8mm)
    #block(width: 100%, height: 0.4pt, fill: lc)
    #v(2.2mm)
  ]
]

// 海报主视觉块
#let poster(hero: "", sub: "", when: "", where: "", note: "") = {
  block(width: 100%, radius: 4pt, inset: (x: 12mm, y: 10mm), above: 10pt, below: 12pt,
    fill: gradient.linear(accent, accent2, angle: 135deg))[
    #align(center)[
      #block(width: 100%, text(font: hf, size: 26pt, weight: "bold", fill: rgb("#FFFFFF"))[#hero])
      #if sub != "" [#v(3mm) #block(width: 100%, text(size: 12pt, fill: rgb("#FFFFFF").transparentize(15%))[#sub])]
      #v(7mm)
      #block(width: 22mm, height: 2pt, fill: rgb("#FFFFFF").transparentize(40%))
      #v(6mm)
      #if when != "" [#block(width: 100%, text(size: 10.5pt, fill: rgb("#FFFFFF"))[#when])]
      #if where != "" [#v(2mm) #block(width: 100%, text(size: 10.5pt, fill: rgb("#FFFFFF"))[#where])]
      #if note != "" [#v(5mm) #block(width: 100%, text(size: 9pt, fill: rgb("#FFFFFF").transparentize(25%))[#note])]
    ]
  ]
}

#let card(title, body, style: "flat", rad: 4, tone: "primary",
         sh-depth: 2.5pt, sh-spread: 1.5pt, sh-tint: luma(214)) = {
  let cs = card-style(style: style, tone: tone, rad: rad, base-fill: rgb("#FFFFFF"))
  let inner = block(
    width: 100%, radius: cs.at(2), fill: cs.at(0), stroke: cs.at(1),
    inset: (x: 12pt, y: 10pt),
  )[
    #if title != "" [
      #text(font: hf, size: bs * 0.95, weight: "bold", fill: tone-color(tone))[#title]
      #v(4pt)
    ]
    #set text(size: bs * 0.9)
    #body
  ]
  if style == "shadow" {
    shadowed(rad: cs.at(2), depth: sh-depth, spread: sh-spread, tint: sh-tint)[#inner]
  } else { inner }
}
#let cardgrid(items, cols: 2, style: "flat", rad: 4, tone: "primary",
              sh-depth: 2.5pt, sh-spread: 1.5pt, sh-tint: luma(214)) = {
  if items.len() == 0 { return }
  grid(
    columns: (1fr,) * cols, gutter: 8pt,
    ..items.map(it => card(it.at(0), it.at(1),
      style: style, rad: rad, tone: tone,
      sh-depth: sh-depth, sh-spread: sh-spread, sh-tint: sh-tint)),
  )
}

// ---------- 进度条 ----------
#let progress(label, pct) = block(
  width: 100%, above: 6pt, below: 8pt,
)[
  #grid(
    columns: (1fr, auto),
    align: (left, right),
    [#text(size: bs * 0.9)[#label]],
    [#text(size: bs * 0.85, fill: accent, weight: "bold")[#pct%]],
  )
  #v(3pt)
  #block(
    width: 100%, height: 5pt, radius: 2.5pt, fill: soft,
    place(
      top + left,
      block(
        width: calc.min(calc.max(pct / 100.0, 0.0), 1.0) * 100%,
        height: 5pt,
        radius: 2.5pt,
        fill: accent,
      ),
    ),
  )
]

// ---------- 环形进度 ----------
// 用法： ring(72)  或  ring(72, d: 56pt)
// Typst 无 curve.arc()，用 72 段折线逼近；起点必须 curve.move，否则从 (0,0) 拉歪
#let ring(pct, d: 64pt, label: none) = {
  let r = d / 2 - 2.5pt
  let steps = 72
  let v = calc.min(calc.max(pct / 100.0, 0.0), 1.0)
  let seg = int(calc.round(v * float(steps)))
  let pt(i) = {
    let a = (float(i) / steps) * 2 * calc.pi - calc.pi / 2
    let x = d / 2 + r * calc.cos(a)
    let y = d / 2 + r * calc.sin(a)
    (x, y)
  }
  box(width: d, height: d, {
    place(top + left, curve(
      stroke: 5pt + soft2,
      curve.move(pt(0)),
      ..range(1, steps + 1).map(i => curve.line(pt(i))),
    ))
    if seg > 0 {
      place(top + left, curve(
        stroke: 5pt + accent,
        curve.move(pt(0)),
        ..range(1, seg + 1).map(i => curve.line(pt(i))),
      ))
    }
    place(center + horizon, block(align(center)[
      #text(weight: "bold", size: d * 0.22, fill: ink)[#pct%]
      #if label != none {
        linebreak()
        text(size: d * 0.12, fill: ink)[#label]
      }
    ]))
  })
}

// ---------- 时间线 ----------
#let timeline(items) = {
  // 2026-12-18: 原来只有孤立的蓝点，没有连接线，看不出是「一条时间线」。
  // 现在用 grid.cell(stroke: (left: 1pt + soft2)) 给除最后一项外每一项
  // 左侧画一条贯穿该行高度的细线（height: 100% 在 place 里取的是整页高度，
  // 不能用；grid.cell 的 stroke 才会按真实行高走）。
  block(width: 100%, above: 6pt, below: 8pt)[
    #grid(
      columns: (10pt, 1fr),
      column-gutter: 8pt,
      ..items.enumerate().map(((i, it)) => (
        grid.cell(
          stroke: if i < items.len() - 1 { (left: 1pt + soft2) } else { none },
          align: center + top,
        )[
          #v(4pt)
          #circle(fill: accent, radius: 3pt)
        ],
        [
          #text(font: hf, size: bs * 0.95, weight: "bold")[#it.at(0)]
          #if it.len() > 1 and it.at(1) != "" [
            #v(2pt)
            #text(size: bs * 0.86, fill: rgb("#5B6672"))[#it.at(1)]
          ]
          #v(9pt)
        ],
      )).flatten()
    )
  ]
}

// ---------- 横条图 ----------
#let barchart(items) = {
  if items.len() == 0 { return }
  let maxv = items.map(it => it.at(1)).fold(0.0, (a, b) => if b > a { b } else { a })
  if maxv <= 0 { maxv = 1 }
  block(width: 100%, above: 8pt, below: 10pt)[
    #for it in items [
      #grid(
        columns: (62pt, 1fr, 44pt),
        column-gutter: 6pt,
        align: (left + horizon, left + horizon, right + horizon),
        [#text(size: bs * 0.85)[#it.at(0)]],
        [
          // 不能用 place() 里的百分比：它相对页面而非这个格子，
          // 实测四条 32/45/28/61 画出来一样长。改用按比例分配的 layout + 固定轨道。
          #layout(size => {
            let track = size.width
            let ratio = it.at(1) / maxv
            box(
              width: track, height: 11pt, radius: 2pt, fill: soft,
            )[
              #box(
                width: ratio * track,
                height: 11pt,
                radius: 2pt,
                fill: accent,
              )
            ]
          })
        ],
        [#text(size: bs * 0.82, weight: "bold", fill: accent)[#it.at(1)]],
      )
      #v(5pt)
    ]
  ]
}

// ---------- 评分 ----------
#let rating(label, score, max: 5) = block(
  width: 100%, above: 5pt, below: 5pt,
  // 原写死 62mm：评分方块只占版心左边 30%，右边大片空。
  // 实测 100% 宽下 5 个方块右对齐贴到版心边（538pt），看着才不亏。
)[
  #grid(
    columns: (1fr, auto),
    align: (left, right),
    [#text(size: bs * 0.9)[#label]],
    [
      #for i in range(max) {
        box(
          width: 8pt, height: 8pt, radius: 1.8pt,
          fill: if i < score { accent } else { rgb("#DDE2EA") },
        )
        h(2.5pt)
      }
    ],
  )
]

// ---------- 对比双栏 ----------
#let compare(lt, lb, rt, rb, tone: "primary") = {
  // 2026-12-18: 原来写死左绿右红。实测「改造前 / 改造后」这种对比里，
  // 改造前（旧）是绿、改造后（新）是红——语义完全反了（旧的好新的坏？）。
  // 对比左右不一定是「好 vs 坏」，改成中性双色：左走 primary 系、右走 accent2 系。
  // 想表达好/坏仍可传 tone="success" 或 tone="danger"（此时左 green 右 red）。
  let good = if tone == "success" { (rgb("#EAF7F1"), rgb("#BFE5D4"), rgb("#166E49")) } else {
    (soft2, lc, accent)
  }
  let bad = if tone == "danger" { (rgb("#FDEDED"), rgb("#F3C9C9"), rgb("#B22C2C")) } else {
    (rgb("#F4F3F0"), rgb("#DDDAD3"), rgb("#6B6255"))
  }
  grid(
    columns: (1fr, 1fr), gutter: 9pt,
    block(
      width: 100%, radius: 4pt, fill: good.at(0),
      stroke: 0.6pt + good.at(1), inset: 11pt,
    )[
      #text(font: hf, size: bs * 0.92, weight: "bold", fill: good.at(2))[#lt]
      #v(4pt)
      #set text(size: bs * 0.88)
      #lb
    ],
    block(
      width: 100%, radius: 4pt, fill: bad.at(0),
      stroke: 0.6pt + bad.at(1), inset: 11pt,
    )[
      #text(font: hf, size: bs * 0.92, weight: "bold", fill: bad.at(2))[#rt]
      #v(4pt)
      #set text(size: bs * 0.88)
      #rb
    ],
  )
}

// ---------- 步骤 ----------
#let steps(items) = {
  block(width: 100%, above: 6pt, below: 8pt)[
    #for (i, it) in items.enumerate() [
      #grid(
        columns: (18pt, 1fr),
        column-gutter: 6pt,
        align: (center + top, left + top),
        [
          #v(1pt)
          #block(
            width: 15pt, height: 15pt, radius: 999pt, fill: accent,
            place(
              center + horizon,
              text(font: hf, size: bs * 0.72, weight: "bold", fill: white)[#(i + 1)],
            ),
          )
        ],
        [
          #text(size: bs * 0.92)[#it]
          #v(9pt)
        ],
      )
    ]
  ]
}

// ---------- 定义表 ----------
#let deflist(items) = block(width: 100%, above: 6pt, below: 8pt)[
  #for it in items [
    #block(
      width: 100%, inset: (x: 10pt, y: 7pt), radius: 3pt,
      fill: soft2, stroke: (left: 2.5pt + accent),
      above: 3pt, below: 3pt,
    )[
      #text(font: hf, size: bs * 0.9, weight: "bold", fill: accent)[#it.at(0)]
      #h(6pt)
      #text(size: bs * 0.9)[#it.at(1)]
    ]
  ]
]

// ---------- 目录 / 分页 ----------
// pagebreak用 Typst内置，不重定义（重定义会自递归）

#let sectiontoc() = {
  block(width: 100%, above: 10pt, below: 12pt)[
    #text(font: hf, size: bs * 1.4, weight: "bold")[目录]
    #v(8pt)
    #outline(title: none, indent: 1.2em, depth: 3)
  ]
  pagebreak()
}

// ---------- 行内 ----------
#let mark(body) = box(
  fill: rgb("#FFF3C4"), inset: (x: 2pt, y: 0.5pt), radius: 1.5pt,
)[#body]

#let tag(body, kind: "soft") = badge(body, kind: kind)

// blockquote别名（转换器会输出 #blockquote[...]）
#let blockquote(body) = quote(block: true)[#body]

// ---------- 文字环绕（meander） ----------
// 用法：wrap(body, obstacles: (位置: 宽x高, ...), gap)
// 位置可取：left-top / right-top / left-bottom / right-bottom
#let _wrap-pos(name) = {
  if name == "right-top" { top + right }
  else if name == "left-bottom" { bottom + left }
  else if name == "right-bottom" { bottom + right }
  else { top + left }
}

#let wrap(body, obstacles: ()) = {
  if obstacles.len() == 0 {
    body
  } else {
    meander.reflow({
      import meander: *
      for (pos, w, h) in obstacles {
        placed(_wrap-pos(pos), box(width: w, height: h, fill: luma(235), radius: 3pt))
      }
      container()
      content(body)
    })
  }
}
#let wrap-image(body, pos: "left-top", w: 42mm, h: 34mm) = {
  wrap(body, obstacles: ((pos, w, h),))
}

// ---------- 文字环绕图片（wrapimg） ----------
// 首行写 位置|宽|高|图片路径，其余行为正文。图片不存在时退化无色占位块。
#let wrapimg(body, pos: "left-top", w: 42mm, h: 34mm, src: none, radius: 4pt, gap: 4mm) = {
  // gap 不能省：中文行尾标点会往右伸，实测正文右边界 403.2pt 而图左缘 387.8pt，
  // 正好压上 15pt。container 的 margin 才是给环绕留白的地方。
  meander.reflow({
    import meander: *
    // 环绕算法会把文字顶到障碍物 bbox 边界上（实测余量恒为 0.1pt）。
    // 所以留白只能靠把障碍物 bbox 本身向外扩：contour.margin 只扩水平，
    // 纵向不扩（纵向会改变折行行数，把正文顶进下一段）。
    if src != none {
      placed(_wrap-pos(pos), box(
        width: w, height: h, radius: radius, clip: true,
        image(src, width: w, height: h, fit: "cover"),
      ))
    } else {
      placed(_wrap-pos(pos), box(width: w, height: h, fill: luma(235), radius: radius))
    }
    container(margin: gap)
    content(body)
  })
}

// ---------- 竖排（basho） ----------
// 用法：vertical(body, cols: 3, size: 10pt, gap: 3pt)
#let vertical(body, cols: 1, size: 10pt, gap: 3pt) = {
  align(center)[
    #block(width: auto)[
      #set text(size: size)
      #tate(config: (layout: (columns: cols, gap: gap, column-gap: 2em)))[#body]
    ]
  ]
}

// ---------- 幻灯片版式（16:9） ----------
// 设计：H1 = 一页幻灯片，pagebreak(weak:true) 让标题自动开新页。
// 所有版式函数只接受「已渲染的 content」，不碰 Markdown 解析。

#let _sl-w = 297mm
#let _sl-h = 167.06mm
#let _sl-pad = 15mm
#let _sl-bar = 20mm

// 页眉色条 + 标题（返回 (bar_content, spacer)）
#let slide-head(title, color: accent, tone: "fill") = block(
  width: 100%, above: 0pt, below: 0pt, breakable: false,
)[
  #place(top + left, dx: 0pt, dy: 0pt,
    block(width: _sl-w, height: _sl-bar,
      fill: if tone == "fill" { color } else { none },
      stroke: if tone == "fill" { none } else { (bottom: 2.5pt + color) },
    )[
      #place(left + bottom, dx: _sl-pad, dy: -6.5mm)[
        #text(font: hf, size: 20pt, weight: "bold",
          fill: if tone == "fill" { white } else { color })[#title]
      ]
    ])
  #v(_sl-bar + 6mm)
]

// 内容区：定宽 + 左右留边，之后 grid 的 1fr 才能撑满
#let slide-body(body) = block(width: 100%)[#body]

// ---- 1. 封面 ----
#let slide-cover(title, subtitle: none, kicker: none, meta: none) = {
  pagebreak(weak: true)
  place(top + left, dx: -15mm, dy: 0pt,
    block(width: _sl-w, height: _sl-h,
      fill: gradient.linear(soft2, rgb("#FFFFFF"), angle: 150deg))[
    ])
  place(top + left, dx: -15mm, dy: 0pt,
    block(width: 9mm, height: _sl-h,
      fill: gradient.linear(accent, accent2, angle: 180deg)))
  place(top + left, dx: 6mm, dy: 52mm, block[
    #if kicker != none [
      #box(radius: 999pt, stroke: 1pt + accent, inset: (x: 13pt, y: 5.5pt),
        text(font: hf, size: 10pt, fill: accent)[#kicker])
      #v(14pt)
    ]
    #block(width: 190mm,
      text(font: hf, size: 40pt, weight: "bold", fill: ink)[#title])
    #v(11pt)
    #block(width: 52mm, height: 4.5pt, radius: 2.2pt,
      fill: gradient.linear(accent, accent2))
    #if subtitle != none [
      #v(13pt)
      #block(width: 200mm, text(font: bf, size: 14pt, fill: luma(90))[#subtitle])
    ]
  ])
  if meta != none [
    #place(bottom + left, dx: 24mm, dy: -18mm, block(width: 200mm)[
      #block(width: 100%, height: 0.5pt, fill: lc)
      #v(7pt)
      #text(font: bf, size: 10pt, fill: luma(120))[#meta]
    ])
  ]
}
// ---- 2. 章节分隔页 ----
#let slide-section(num, title, note: none) = {
  // 这里不能写 pagebreak：slide 主题下每个 # 一级标题已经强制分页了，
  // 再加一次会把标题留在上面一页、渐变页另起一页（pdf_lint 实测报空白页）。
  place(top + left, dx: -15mm, dy: 0pt,
    block(width: _sl-w, height: _sl-h, fill: gradient.linear(accent, accent2, angle: 135deg)))
  place(center + horizon, dx: 0pt, dy: -8mm, block[
    #text(font: hf, size: 96pt, weight: "bold", fill: white.transparentize(70%))[#num]
  ])
  place(center + horizon, dx: 0pt, dy: 16mm, block[
    #text(font: hf, size: 34pt, weight: "bold", fill: white)[#title]
  ])
  if note != none [
    #place(center + horizon, dx: 0pt, dy: 34mm, block(width: 160mm,
      align(center, text(font: bf, size: 13pt, fill: white.transparentize(25%))[#note])))
  ]
}

// ---- 3. 三栏（或 N 栏）卡片 ----
#let slide-cols(items, cols: 3, gap: 6mm) = {
  block(width: 100%, grid(columns: (1fr,) * cols, gutter: gap,
    ..items.map(((t, b)) => block(
      width: 100%, radius: 4pt, inset: 6mm,
      stroke: 0.6pt + lc, fill: soft2,
    )[
      #block(width: 100%, text(font: hf, size: 14pt, weight: "bold", fill: accent)[#t])
      #v(2.6mm)
      #block(width: 100%, text(font: bf, size: 12.5pt, fill: luma(70))[#b])
    ])))
}

// ---- 4. 大数字 ----
#let slide-stats(items, cols: 2, gap: 8mm) = {
  grid(columns: (1fr,) * cols, gutter: gap,
    ..items.map(((val, lab, col)) => block(
      width: 100%, radius: 4pt, inset: (x: 6mm, y: 5mm),
      stroke: 0.6pt + lc, fill: soft2,
    )[
      #block(width: 100%, text(font: hf, size: 54pt, weight: "bold", fill: col)[#val])
      #v(2mm)
      #block(width: 14mm, height: 2.6pt, radius: 1.3pt, fill: col)
      #v(3mm)
      #block(width: 100%, text(font: bf, size: 12.5pt, fill: luma(105))[#lab])
    ]))
}

// ---- 5. 对比栏 ----
#let slide-compare(lh, lb, rh, rb, accent_l: none, accent_r: none) = {
  let cl = if accent_l == none { accent } else { accent_l }
  let cr = if accent_r == none { accent2 } else { accent_r }
  grid(columns: (1fr, 1fr), gutter: 7mm,
    block(width: 100%, radius: 4pt, inset: 6mm, stroke: 0.7pt + cl, fill: soft2)[
      #block(width: 100%, text(font: hf, size: 14.5pt, weight: "bold", fill: cl)[#lh])
      #v(3mm)
      #block(width: 100%, text(font: bf, size: 12.5pt, fill: luma(70))[#lb])
    ],
    block(width: 100%, radius: 4pt, inset: 6mm, stroke: 0.7pt + cr, fill: soft2)[
      #block(width: 100%, text(font: hf, size: 14.5pt, weight: "bold", fill: cr)[#rh])
      #v(3mm)
      #block(width: 100%, text(font: bf, size: 12.5pt, fill: luma(70))[#rb])
    ])
}

// ---- 6. 竖排要点（时间线 / 流程） ----
#let slide-flow(items, numbered: true) = {
  let n = items.len()
  block(width: 100%)[
    #for (i, (t, b)) in items.enumerate() {
      grid(columns: (11mm, 1fr), gutter: 4mm,
        align(center + top, stack(
          dir: ttb,
          spacing: 0pt,
          block(width: 8.4mm, height: 8.4mm, radius: 999pt, fill: accent,
            align(center + horizon,
              text(font: hf, size: 11pt, weight: "bold", fill: white,
                if numbered { str(i + 1) } else { "•" }))),
          if i < n - 1 {
            block(width: 1.4pt, height: 13mm, fill: lc)
          },
        )),
        block(width: 100%, inset: (top: 0.4mm))[
          #block(width: 100%, text(font: hf, size: 14pt, weight: "bold", fill: ink)[#t])
          #v(1.8mm)
          #block(width: 100%, text(font: bf, size: 12.5pt, fill: luma(75))[#b])
          #v(4mm)
        ])
    }
  ]
}

// ---- 7. 引言页 ----
#let slide-quote(text-body, who: none) = {
  place(center + horizon, dx: 0pt, dy: -6mm, block(width: 225mm)[
    #text(font: hf, size: 66pt, fill: accent.transparentize(72%))[“]
    #block(width: 100%, inset: (left: 4mm, right: 4mm),
      text(font: hf, size: 23pt, fill: ink)[#text-body])
    #v(16pt)
    #block(width: 30mm, height: 3pt, radius: 1.5pt, fill: accent)
    #if who != none [
      #v(12pt)
      #block(width: 100%, text(font: bf, size: 12pt, fill: luma(110))[—— #who])
    ]
  ])
}

// ---- 8. 挂图页（左图右文 / 右图左文） ----
#let slide-split(body, side: "right", ratio: 0.46, gap: 9mm) = {
  // 页面已有 15mm 左右 margin，这里用内容可用宽度
  let w = _sl-w - 30mm
  let lw = w * ratio - gap / 2
  let rw = w * (1 - ratio) - gap / 2
  let first = body.at(0)
  let second = body.at(1)
  grid(
    columns: if side == "right" { (rw, lw) } else { (lw, rw) },
    gutter: gap,
    block(width: 100%)[#first],
    block(width: 100%)[#second],
  )
}

// ----------分子模型（球棍 /空间填充 / VSEPR） ----------
//纯矢量：径向渐变球 +粗键。无 WASM、无外部数据，体积为0。
//用法：::: draw里写 #molecule("CH4")或 #molecule("H2O", style: "space")
#import "@preview/cetz:0.5.2" as cetz
#import "@preview/maquette:0.2.0": render-obj

//元素：颜色、半径、字色
#let _ecol2 = (
 "H": rgb("#B8B8B8"), "C": rgb("#3F3F46"), "N": rgb("#3050F8"),
 "O": rgb("#E8413A"), "F": rgb("#7CD44A"), "Cl": rgb("#2FA84F"),
 "Br": rgb("#A62929"), "S": rgb("#E8C547"), "P": rgb("#F08C2E"),
 "B": rgb("#F2B5B5"),
)
#let _erad2 = (
 "H":0.26, "C":0.36, "N":0.35, "O":0.34, "F":0.30,
 "Cl":0.34, "Br":0.36, "S":0.38, "P":0.38, "B":0.34,
)
#let _etxt2 = (
 "H": rgb("#1A1A1A"), "C": rgb("#FFFFFF"), "N": rgb("#FFFFFF"),
 "O": rgb("#FFFFFF"), "F": rgb("#1A1A1A"), "Cl": rgb("#FFFFFF"),
 "Br": rgb("#FFFFFF"), "S": rgb("#1A1A1A"), "P": rgb("#1A1A1A"),
 "B": rgb("#1A1A1A"),
)
#let _ecol(e) = _ecol2.at(e, default: rgb("#888888"))
#let _erad(e) = _erad2.at(e, default:0.34)

//空间填充：范德华半径（Å/1.4，与球心距同量纲）
#let _vrad2 = (
 "H":0.857, "C":1.214, "N":1.107, "O":1.086, "F":1.05,
 "Cl":1.25, "Br":1.28, "S":1.286, "P":1.286, "B":1.371,
)
#let _etxt(e) = _etxt2.at(e, default: rgb("#FFFFFF"))
//球体光照：按光照函数生成17个色标，比手写几个色标平滑得多
// lit = 1 - t^1.7：t是高光中心距离，lit从1降到0
//矢量球体：偏心同心圆纯色叠加。不用 gradient.radial——typst会把它栅格化成72dpi位图
//矢量球体：偏心同心圆纯色叠加（不用 gradient.radial，typst会把它栅格化成位图）
//光照按球面法线：nz=sqrt(1-q^2) 做漫反射，sp 做高光；q是归一化半径（1=球缘，0=球心）
#let _vsphere(dc, cx, cy, rc, col, n:44, kx: -0.30, ky:0.30, dif:0.62, spc:1.0, sharp:5.0, lmax:82%, dim:1.0) = {
 for i in range(0, n) {
 let u = (i *1.0) / (n -1)
 let q = 1.0 - u *0.97
 let nz = calc.sqrt(calc.max(1.0 - q * q, 0.0))
 let sp = calc.pow(calc.max(1.0 - q *1.55, 0.0), sharp)
 let lit = calc.min(nz * dif + sp * spc, 1.0)
 //空气透视：越远对比度越低、越向背景色雾化（分前后最有效的手段）
 let fm = calc.max(1.0 - dim,0.0 )
 let sat =1.0 - fm *1.5
 let lit2 =0.5 + (lit -0.5) * sat
 let c0 = if lit2 >=0.5 { col.lighten((lit2 -0.5) *2.0 * lmax) } else { col.darken((0.5 - lit2) *2.0 *70%) }
 let c = if fm >0.01 { c0.lighten(calc.min(fm *100%,45%)) } else if dim >1.001 { c0.lighten(calc.min((dim -1.0) *100%,30%)) } else { c0 }
 dc((cx + kx * u * rc, cy + ky * u * rc), radius: rc * q, fill: c, stroke: none)
 }
}
#let _sphere(col, cx: -33%, cy: -33%) = {
  let n =16
  let stops = ()
  for i in range(0, n +1) {
    let t = i / n
    let lit = 1.0 - calc.pow(t, 1.45)
 let c = if lit >=0.5 { col.lighten((lit -0.5) *2.0 *95%) } else { col.darken((0.5 - lit) *2.0 *34%) }
    stops.push((c, t * 100%))
  }
  gradient.radial(..stops, center: (cx, cy), radius:138%)
}


//构型的二维投影（已算好坐标，Typst侧不做算术，避开空格坑）
//数值是配体方向与相对键长，长度不等即有透视感
#let _proj(p, ax:20deg, ay:25deg, cam:6.0) = {
 let x = p.at(0)
 let y = p.at(1)
 let z = if p.len() >2 { p.at(2) } else {0.0 }
 let x1 = x * calc.cos(ay) + z * calc.sin(ay)
 let z1 = -x * calc.sin(ay) + z * calc.cos(ay)
 let y2 = y * calc.cos(ax) - z1 * calc.sin(ax)
 let z2 = y * calc.sin(ax) + z1 * calc.cos(ax)
 //透视：z2正 =远离观察者，除以相机距离 →近大远小
 let dd = calc.max(cam + z2,0.05 )
 (x1 * cam / dd, y2 * cam / dd, z2)
}
#let _shape = (
 "linear": ((1.0,0.0,0.0), (-1.0,0.0,0.0)),
 "bent": ((0.79, -0.61, -0.34), (-0.79, -0.61, -0.34)),
 "trigonal": ((0.0,1.0,0.55), (-0.87, -0.50, -0.275), (0.87, -0.50, -0.275)),
 "tetra": ((0.0,1.0,0.0), (0.943, -0.333,0.0), (-0.471, -0.333,0.816), (-0.471, -0.333, -0.816)),
 "pyramid": ((0.0, -0.50,0.86), (0.76, -0.50, -0.43), (-0.76, -0.50, -0.43)),
 "bipyramid": ((0.0,1.0,0.0), (0.0, -1.0,0.0), (0.95,0.0,0.30), (-0.50,0.0,0.866), (-0.50,0.0, -0.866)),
 "octa": ((0.0,1.0,0.0), (0.0, -1.0,0.0), (-1.0,0.0,0.0), (1.0,0.0,0.0), (0.0,0.0,1.0), (0.0,0.0, -1.0)),
)


//各构型的推荐视角：平面构型正对（左右对称），四面体/八面体斜视（张角均匀）
#let _view = (
 "linear": (15deg,0deg,6.0),
 "bent": (15deg,0deg,6.0),
 "trigonal": (15deg,0deg,6.0),
 "tetra": (18deg,20deg,5.0),
 "pyramid": (15deg,0deg,6.0),
 "bipyramid": (28deg,0deg,6.0),
 "octa": (26deg, -32deg,6.0),
)
//分子：中心、配体、构型、键角说明
#let _mol = (
 "H2O": (c: "O", l: ("H", "H"), s: "bent", note: "104.5° V形"),
 "CO2": (c: "C", l: ("O", "O"), s: "linear", note: "180°直线"),
 "CH4": (c: "C", l: ("H", "H", "H", "H"), s: "tetra", note: "109.5°正四面体"),
 "NH3": (c: "N", l: ("H", "H", "H"), s: "pyramid", note: "107°三角锥"),
 "BF3": (c: "B", l: ("F", "F", "F"), s: "trigonal", note: "120°平面三角"),
 "SO2": (c: "S", l: ("O", "O"), s: "bent", note: "119° V形"),
 "H2S": (c: "S", l: ("H", "H"), s: "bent", note: "92° V形"),
 "HCl": (c: "H", l: ("Cl",), s: "linear", note: "直线"),
 "H2": (c: "H", l: ("H",), s: "linear", note: "直线"),
 "Cl2": (c: "Cl", l: ("Cl",), s: "linear", note: "直线"),
 "N2": (c: "N", l: ("N",), s: "linear", note: "叁键直线"),
 "PCl5": (c: "P", l: ("Cl", "Cl", "Cl", "Cl", "Cl"), s: "bipyramid", note: "90°/120°三角双锥"),
 "SF6": (c: "S", l: ("F", "F", "F", "F", "F", "F"), s: "octa", note: "90°正八面体"),
 "CCl4": (c: "C", l: ("Cl", "Cl", "Cl", "Cl"), s: "tetra", note: "109.5°正四面体"),
)

#let mol-names() = _mol.keys().join(", ")

#let molecule(name, style: "ball", width:42mm, labels: true, sc:1.0, ax:auto, ay:auto, cam:auto) = {
 let key = name.trim()
 let m = _mol.at(key, default: none)
 if m == none {
 [分子 #(key)不在预置表，可用：] + mol-names()
 } else {
 let c = m.c
 let lig = m.l
 let dirs = _shape.at(m.s)
 let sp = style == "space"
 let vw = _view.at(m.s, default: (18deg, -15deg,5.0))
 let axx = if ax == auto { vw.at(0) } else { ax }
 let ayy = if ay == auto { vw.at(1) } else { ay }
 let camx = if cam == auto { vw.at(2) } else { cam }
 let showlab = if sp {false } else {labels }
 let d = if sp {0.99 } else {0.98 }
 //基础半径（未投影）：球棍按共价半径，空间填充按范德华半径
 let rad(e) = if sp { _vrad2.at(e, default:1.1) *0.58 } else { _erad(e) *1.0 }
 //球体在透视下的屏幕半径：R = r*cam / sqrt(D*D - r*r)，D = cam + z
 let srad(z, r0) = {
 let dd = camx + z
 r0 * camx / calc.sqrt(calc.max(dd * dd - r0 * r0,0.0004 ))
 }
 //深度缩放比，给线宽和描边用（近粗远细）
 let dscale(z) = camx / calc.max(camx + z,0.05 )
 //三维方向 →透视投影（先立体、再投影）
 let items = lig.enumerate().map(((idx, e)) => {
 let dv = dirs.at(idx)
 let dvz = if dv.len() >2 { dv.at(2) } else {0.0 }
 let pr = _proj((dv.at(0) * d, dv.at(1) * d, dvz * d), ax: axx, ay: ayy, cam: camx)
 (z: pr.at(2), e: e, x: pr.at(0), y: pr.at(1), isC: false)
 })
 items = items + ((z:0.0, e: c, x:0.0, y:0.0, isC: true),)
 //画家算法：远的先画，近的后画
 let ord = items.sorted(key: it => -it.z)
 //单位长度按最外缘（投影后半径）自适应，width参数才是真宽度
 let hw = ord.map(it => calc.abs(it.x) + srad(it.z, rad(it.e) * sc)).fold(0.0, (a, b) => calc.max(a, b))
 let unit = width *0.5 / calc.max(hw,0.001 )
 cetz.canvas(length: unit, {
 import cetz.draw: *
 //键先整体画一轮，全部在球之下；近粗远细
 if not sp {
 for it in ord {
 if not it.isC {
 //棒：梯形（近端粗、远端细），比等宽直线更像圆柱
 let bx = it.x
 let by = it.y
 let bl = calc.max(calc.sqrt(bx * bx + by * by),0.001 )
 let nx = -by / bl
 let ny = bx / bl
 let w0 =0.072
 let w1 = w0 *0.70
 line((nx * w0, ny * w0), (bx + nx * w1, by + ny * w1), (bx - nx * w1, by - ny * w1), (-nx * w0, -ny * w0), close: true, fill: rgb("#5A6472"), stroke: none)
 }
 }
 }
 for it in ord {
 let rc = srad(it.z, rad(it.e) * sc)
 let col = _ecol(it.e)
 let dimz =1.0 - it.z *0.30
 _vsphere(circle, it.x, it.y, rc, col, dim: dimz)
 //景深轮廓：近处球边缘清晰、远处球几乎无轮廓
 if not sp {
 let ew = calc.max(calc.min(1.0 - it.z *0.75,1.0 ),0.0 )
 if ew >0.08 {
 circle((it.x, it.y), radius: rc, fill: none, stroke: (0.95pt * ew) + col.darken(48%))
 }
 }
 }
 //标签单独一轮，画在所有球之上；字号随深度
 if showlab {
 for it in ord {
 let rc2 = srad(it.z, rad(it.e) * sc)
 //白字元素（C/N/O/Cl/Br）加细黑描边；深色字（H/F/B/S/P）不加，否则笔画会被描边吃掉
 let labstroke = if it.e in ("C", "N", "O", "Cl", "Br") {0.014 * rc2 * unit + rgb("#1A1A1A") } else { none }
 content((it.x, it.y), text(size: rc2 * unit *0.95, weight: "bold", fill: _etxt(it.e), stroke: labstroke, it.e))
 }
 }
 })
 }
}

//方便调用的两个包装：不需要写字符串引号
// #mol[H2O]球棍； #molspace[H2O]空间填充
#let mol(body, width:42mm, labels: true, cam:auto, ax:auto, ay:auto) = molecule(body.text, style: "ball", width: width, labels: labels, cam: cam, ax: ax, ay: ay)
#let molspace(body, width:42mm, cam:auto, ax:auto, ay:auto) = molecule(body.text, style: "space", width: width, cam: cam, ax: ax, ay: ay)

// === 3D 分子模型：Typst 现算 OBJ，交 maquette 渲染 ===
#let fnum(x) = str(calc.round(x, digits: 4)).replace("−", "-")
#let _kdstr(c) = {
  let h = color.to-hex(c)
  let n = s => int(s, base: 16) / 255.0
  fnum(n(h.slice(1, 3))) + " " + fnum(n(h.slice(3, 5))) + " " + fnum(n(h.slice(5, 7)))
}

#let ball-geo(cx, cy, cz, r, mat, nu: 18, nv: 12) = {
  let vs = ((cx, cy, cz + r),)
  for j in range(1, nv) {
    let th = calc.pi * j / nv
    for i in range(0, nu) {
      let ph = 2 * calc.pi * i / nu
      vs.push((cx + r * calc.sin(th) * calc.cos(ph), cy + r * calc.sin(th) * calc.sin(ph), cz + r * calc.cos(th)))
    }
  }
  vs.push((cx, cy, cz - r))
  let fs = ()
  let ring0 = 1
  for i in range(0, nu) {
    fs.push((0, ring0 + i, ring0 + calc.rem(i + 1, nu)))
  }
  for j in range(0, nv - 2) {
    let a = ring0 + j * nu
    let b = a + nu
    for i in range(0, nu) {
      let i2 = calc.rem(i + 1, nu)
      fs.push((a + i, b + i, b + i2))
      fs.push((a + i, b + i2, a + i2))
    }
  }
  let last = ring0 + (nv - 2) * nu
  let bot = ring0 + (nv - 1) * nu
  for i in range(0, nu) {
    fs.push((bot, last + calc.rem(i + 1, nu), last + i))
  }
  (vs: vs, fs: fs, mat: mat)
}

#let rod-geo(p0, p1, r, mat, n: 12) = {
  let ax = (p1.at(0) - p0.at(0), p1.at(1) - p0.at(1), p1.at(2) - p0.at(2))
  let L = calc.max(calc.sqrt(ax.at(0) * ax.at(0) + ax.at(1) * ax.at(1) + ax.at(2) * ax.at(2)), 0.0001)
  let ux = (ax.at(0) / L, ax.at(1) / L, ax.at(2) / L)
  let ref = if calc.abs(ux.at(2)) < 0.9 { (0.0, 0.0, 1.0) } else { (1.0, 0.0, 0.0) }
  let t1 = (ux.at(1) * ref.at(2) - ux.at(2) * ref.at(1), ux.at(2) * ref.at(0) - ux.at(0) * ref.at(2), ux.at(0) * ref.at(1) - ux.at(1) * ref.at(0))
  let l1 = calc.max(calc.sqrt(t1.at(0) * t1.at(0) + t1.at(1) * t1.at(1) + t1.at(2) * t1.at(2)), 0.0001)
  let u = (t1.at(0) / l1, t1.at(1) / l1, t1.at(2) / l1)
  let w = (ux.at(1) * u.at(2) - ux.at(2) * u.at(1), ux.at(2) * u.at(0) - ux.at(0) * u.at(2), ux.at(0) * u.at(1) - ux.at(1) * u.at(0))
  let vs = ()
  for i in range(0, n) {
    let a = 2 * calc.pi * i / n
    let dy = r * calc.cos(a)
    let dz = r * calc.sin(a)
    let d = (u.at(0) * dy + w.at(0) * dz, u.at(1) * dy + w.at(1) * dz, u.at(2) * dy + w.at(2) * dz)
    vs.push((p0.at(0) + d.at(0), p0.at(1) + d.at(1), p0.at(2) + d.at(2)))
    vs.push((p1.at(0) + d.at(0), p1.at(1) + d.at(1), p1.at(2) + d.at(2)))
  }
  let fs = ()
  for i in range(0, n) {
    let i2 = calc.rem(i + 1, n)
    fs.push((2 * i, 2 * i + 1, 2 * i2 + 1))
    fs.push((2 * i, 2 * i2 + 1, 2 * i2))
  }
  (vs: vs, fs: fs, mat: mat)
}

// 顶点索引用 0-based 本地索引，拼装时统一加偏移（否则后画的物体全指到第一个物体的顶点）
#let _assemble(geos) = {
  let acc = geos.fold((lines: (), off: 0), (a, g) => {
    let vl = g.vs.map(v => "v " + fnum(v.at(0)) + " " + fnum(v.at(1)) + " " + fnum(v.at(2)))
    let fl = ("usemtl " + g.mat,) + g.fs.map(f => "f " + str(f.at(0) + a.off + 1) + " " + str(f.at(1) + a.off + 1) + " " + str(f.at(2) + a.off + 1))
    (lines: a.lines + vl + fl, off: a.off + g.vs.len())
  })
  acc.lines.join("\n")
}

// 3D 视角：按构型选水平角（八面体要斜看、双锥要正对）
#let _az3d = ("linear": 10, "bent": 22, "trigonal": 18, "tetra": 25, "pyramid": 20, "bipyramid": 15, "octa": 22.5)
#let molecule3d(name, style: "ball", width: 24mm, cam: 3.4, azim: auto, aa: 2, upv: (0, 1, 0)) = {
  let key = name.trim()
  let m = _mol.at(key, default: none)
  if m == none {
    [分子 #(key)不在预置表，可用：] + mol-names()
  } else {
    let c = m.c
    let lig = m.l
    let dirs = _shape.at(m.s)
    let sp = style == "space"
    let az = if azim == auto { _az3d.at(m.s, default: 25) } else { azim }
    let br = if sp { 0.92 } else { 1.0 }
    let rad(e) = if sp { _vrad2.at(e, default: 1.1) * 0.58 } else { _erad(e) * 0.62 }
    let parts = lig.enumerate().map(((i, e)) => {
      let d = dirs.at(i)
      let dvz = if d.len() > 2 { d.at(2) } else { 0.0 }
      let p = (d.at(0) * br, d.at(1) * br, dvz * br)
      let rod = if sp { () } else { (rod-geo((0.0, 0.0, 0.0), p, 0.085, "rod"),) }
      rod + (ball-geo(p.at(0), p.at(1), p.at(2), rad(e), e),)
    })
    let geos = (ball-geo(0.0, 0.0, 0.0, rad(c), c),) + parts.flatten()
    let mats = geos.map(g => g.mat).fold((), (a, x) => if x in a { a } else { a + (x,) })
    let mtl = mats.map(mm => "newmtl " + mm + "\nKd " + (if mm == "rod" { "0.46 0.50 0.57" } else { _kdstr(_ecol2.at(mm, default: rgb("#888888"))) }) + "\n").join("")
    render-obj(_assemble(geos), mtl: mtl, azimuth: az, distance: cam, antialias: aa, width: width, height: width, background: none, up: upv)
  }
}

#let mol3d(body, width: 24mm, cam: 3.4, azim: auto, upv: (0, 1, 0)) = molecule3d(body.text, style: "ball", width: width, cam: cam, azim: azim, upv: upv)
#let molspace3d(body, width: 24mm, cam: 3.4, azim: auto) = molecule3d(body.text, style: "space", width: width, cam: cam, azim: azim)

// === 物理受力分析（斜面）：fbd-slope(theta: 30deg, show-decomp: false) ===
#let fbd-slope(theta: 30deg, show-decomp: false, alen: 1.2) = {
  let th = theta
  cetz.canvas(length: 1cm, {
    import cetz.draw: *
    let arr(from, dir, label, col, ln) = {
      let l = calc.sqrt(dir.at(0) * dir.at(0) + dir.at(1) * dir.at(1))
      let u = (dir.at(0) / l, dir.at(1) / l)
      let to = (from.at(0) + u.at(0) * ln, from.at(1) + u.at(1) * ln)
      line(from, to, stroke: 1.1pt + col, mark: (end: ">", fill: col, scale: 0.55))
      content((from.at(0) + u.at(0) * (ln + 0.3), from.at(1) + u.at(1) * (ln + 0.3)), text(size: 9pt, fill: col, label))
    }
    let L = 3.2
    let H = L * calc.tan(th)
    line((0, 0), (L, 0), (L, H), close: true, stroke: 0.9pt, fill: luma(246))
    let t = 0.42
    let px = L * t
    let py = H * t
    let bw = 0.62
    let bh = 0.40
    let ux = calc.cos(th)
    let uy = calc.sin(th)
    let nx = -calc.sin(th)
    let ny = calc.cos(th)
    let c1 = (px + ux * bw, py + uy * bw)
    let c2 = (c1.at(0) + nx * bh, c1.at(1) + ny * bh)
    let c3 = (px + nx * bh, py + ny * bh)
    line((px, py), c1, c2, c3, close: true, stroke: 0.9pt, fill: white)
    let gx = (px + c2.at(0)) / 2
    let gy = (py + c2.at(1)) / 2
    // 重力：长度不超过地面
    arr((gx, gy), (0, -1), $G$, rgb("#C0392B"), calc.min(alen, gy - 0.12))
    arr((gx, gy), (nx, ny), $N$, rgb("#2471A3"), alen * 0.85)
    arr((gx, gy), (ux, uy), $f$, rgb("#1E8449"), alen * 0.70)
    // 倾角标在左下角（地面与斜面的夹角）
    let ra = 0.85
    let a1 = (ra, 0)
    let a2 = (ra * calc.cos(th / 2) * 1.06, ra * calc.sin(th / 2) * 1.06)
    let a3 = (ra * calc.cos(th), ra * calc.sin(th))
    line(a1, a2, a3, stroke: 0.7pt)
    content((1.25,0.28), text(size: 9pt, [θ]))
    if show-decomp {
      arr((gx, gy), (-nx, -ny), $G_(\u{22A5})$, rgb("#C0392B"), alen * 0.55)
      arr((gx, gy), (-ux, -uy), $G_(\u{2225})$, rgb("#C0392B"), alen * 0.55)
    }
  })
}

// === 物理光路：凸透镜成像 ray-lens(f: 1.3, u: 3.2, h: 0.85) ===
#let ray-lens(f: 1.3, u: 3.2, h: 0.85, show-third: true) = {
  cetz.canvas(length: 1cm, {
    import cetz.draw: *
    let v = u * f / (u - f)
    let hi = -h * v / u
    let xr = calc.max(v, f * 1.6) * 1.18 + 0.6
    let xl = -u - 0.9
    // 主光轴
    line((xl, 0), (xr, 0), stroke: 0.6pt + luma(130))
    // 透镜
    circle((0, 0), radius: (0.10, 1.45), fill: luma(230), stroke: 0.8pt)
    // 焦点与 2F
    let pts = ((-2 * f, $2F$), (-f, $F$), (f, $F'$), (2 * f, $2F'$))
    for (x, lab) in pts {
      line((x, -0.07), (x, 0.07), stroke: 0.6pt)
      content((x, -0.3), text(size: 7pt, lab))
    }
    // 物（红箭头）
    let red = rgb("#C0392B")
    line((-u, 0), (-u, h), stroke: 1.3pt + red, mark: (end: ">", fill: red, scale: 0.6))
    content((-u, h + 0.28), text(size: 8pt, fill: red, $A$))
    // 光线1：平行主轴 → 过 F'
    let c1 = rgb("#2471A3")
    line((-u, h), (0, h), stroke: 0.8pt + c1)
    line((0, h), (xr, h - h / f * xr), stroke: 0.8pt + c1)
    // 光线2：过光心，不偏折
    let c2 = rgb("#1E8449")
    line((-u, h), (xr, -h * xr / u), stroke: 0.8pt + c2)
    // 光线3：过 F → 出射平行主轴
    if show-third {
      let c3 = rgb("#8E44AD")
      let y0 = -h * f / (u - f)
      line((-u, h), (0, y0), stroke: 0.8pt + c3)
      line((0, y0), (xr, y0), stroke: 0.8pt + c3)
    }
    // 像（橙箭头）
    let org = rgb("#E67E22")
    line((v, 0), (v, hi), stroke: 1.3pt + org, mark: (end: ">", fill: org, scale: 0.6))
    content((v, hi - 0.32), text(size: 8pt, fill: org, $A'$))
  })
}

// === 技术三视图 three-view(a: 2.0, b: 1.2, c: 1.4) ===
// === 技术三视图 three-view(a, b, c, hole: 0) — 长方体 ===
// a=长(主视图宽) b=高 c=深。按第一角投影：主视图左上、俯视图正下方、左视图正右方。
// 纯长方体的三视图就是三个矩形，不会有虚线；要看虚线/虚实判定，
// 抳 hole>0（直径，单位 cm）开一个上下贯通的圆柱孔：
//   主/左视图里孔壁是不可见轮廓 → 虚线；俯视图里圆孔可见 → 实线。
#let three-view(a: 2.0, b: 1.2, c: 1.4, gap: 0.55, lab: true, dim: true, hole: 0) = {
  let r = hole / 2
  let hx = a / 2
  // 标签/尺寸画在 y<0 方向，cetz 默认只把 content 算进 bbox，
  // 必须用 padding 把下边界扩出去，否则下一段正文会压上来。
  let pad-b = if lab { 1.05 } else if dim { 0.85 } else { 0.06 }
  let th = 0.9pt
  let hid = (dash: "dashed", thickness: 0.5pt)
  let cen = (dash: "densely-dash-dotted", thickness: 0.35pt)
  let dimc = rgb("#636D7A")
  block(above: 10pt, below: 8pt)[
  #cetz.canvas(length: 1cm, padding: (bottom: pad-b), {
    import cetz.draw: *

    // 尺寸线必须定义在 import 之后，否则里面的 line/content 取不到。
    let hdim(x0, x1, y, val) = {
      line((x0, y), (x1, y), stroke: (thickness: 0.45pt, paint: dimc),
        mark: (end: ">", fill: dimc, scale: 0.3))
      line((x0, y - 0.07), (x0, y + 0.07), stroke: (thickness: 0.45pt, paint: dimc))
      line((x1, y - 0.07), (x1, y + 0.07), stroke: (thickness: 0.45pt, paint: dimc))
      content(((x0 + x1) / 2, y + 0.04), anchor: "south", text(size: 6.5pt, fill: dimc, val))
    }
    let vdim(y0, y1, x, val) = {
      line((x, y0), (x, y1), stroke: (thickness: 0.45pt, paint: dimc),
        mark: (end: ">", fill: dimc, scale: 0.3))
      line((x - 0.07, y0), (x + 0.07, y0), stroke: (thickness: 0.45pt, paint: dimc))
      line((x - 0.07, y1), (x + 0.07, y1), stroke: (thickness: 0.45pt, paint: dimc))
      content((x + 0.05, (y0 + y1) / 2), anchor: "west", text(size: 6.5pt, fill: dimc, val))
    }

    let yt = -c - gap                  // 俯视图上沿 y
    let xl = a + gap                   // 左视图左沿 x

    // ── 主视图：矩形 a×b ──
    line((0, 0), (a, 0), (a, b), (0, b), close: true, stroke: th)

    // ── 俯视图：矩形 a×c ──
    line((0, yt), (a, yt), (a, -gap), (0, -gap), close: true, stroke: th)

    // ── 左视图：矩形 c×b ──
    line((xl, 0), (xl + c, 0), (xl + c, b), (xl, b), close: true, stroke: th)

    if hole > 0 {
      // 主视图：孔的两条母线看不见 → 虚线
      line((hx - r, 0), (hx - r, b), stroke: hid)
      line((hx + r, 0), (hx + r, b), stroke: hid)
      // 中心线（点画线）
      line((hx, -0.16), (hx, b + 0.16), stroke: cen)
      // 左视图：同样两条虚线（孔沿深度方向贯通）
      line((xl + c / 2 - r, 0), (xl + c / 2 - r, b), stroke: hid)
      line((xl + c / 2 + r, 0), (xl + c / 2 + r, b), stroke: hid)
      line((xl + c / 2, -0.16), (xl + c / 2, b + 0.16), stroke: cen)
      // 俯视图：圆孔可见 → 实线；加中心十字
      circle((hx, yt + c / 2), radius: r, stroke: th)
      line((hx - r - 0.12, yt + c / 2), (hx + r + 0.12, yt + c / 2), stroke: cen)
      line((hx, yt + c / 2 - r - 0.12), (hx, yt + c / 2 + r + 0.12), stroke: cen)
    }

    if dim {
      hdim(0, a, b + 0.44, str(a) + "cm")
      vdim(0, b, -0.46, str(b) + "cm")
      vdim(yt, -gap, a + 0.46, str(c) + "cm")
    }
    if lab {
      content((a / 2, -0.30), text(size: 7.5pt, [主视图]))
      content((a / 2, yt - 0.76), text(size: 7.5pt, [俯视图]))
      content((xl + c / 2, -0.30), text(size: 7.5pt, [左视图]))
      if hole > 0 {
        // 孔径标注必须排在宽度尺寸数字上方，否则两串文字会在 b+0.5 附近重叠
        // （pdf_lint 实测报 overlap 19.2x3.8pt）。
        content((hx, b + 0.98), text(size: 6.5pt, fill: dimc, [Ø] + str(hole) + "cm"))
      }
    }
  })
]
}

// ============================================================
// 扩展组件：外部 Typst 包包装（v2.9.0）
// taskize / functable / quadrille / cartouche / procrustes
// ============================================================
// 多栏题目、选项列表（taskize）
#let tasklist(items, columns: 2, label: "a)", flow: "horizontal", start: 1) = block(width: 100%, above: 6pt, below: 8pt)[
  #tz-tasks(columns: columns, label: label, flow: flow, start: start)[
    #for it in items { enum.item(it) }
  ]
]
// 变号表 / 单调性表（functable）
#let vartable(..args) = block(width: 100%, above: 6pt, below: 8pt)[
  #ft-sign-table(..args)
]
// 方格坐标纸函数图（quadrille）
#let graphbox(els, x: auto, y: auto, scale: auto, width: 100%, step: auto, minor: none, axes: "origin", grid: true, x-label: none, y-label: none) = block(width: 100%, above: 6pt, below: 8pt)[
  #qd.graph(x: x, y: y, scale: scale, width: width, step: step, minor: minor, axes: axes, grid: grid, x-label: x-label, y-label: y-label, ..els)
]
// 题记 / 边缘引言（cartouche）
#let epibox(body, by: none, from: none, style: "classic", position: auto, anchor: "area", float: false) = car-epigraph(body, by: by, from: from, style: style, position: position, anchor: anchor, float: float)
// 页底齐平（procrustes）：由 core 按 flush_bottom 参数决定是否 #show
// 用 .with 绑定参数：pr-flush 的 body 是第一个位置参，只能这样喂给 #show
#let flush-doc = pr-flush.with(
  paragraphs: pr-glue(0pt, plus: 1pt),
  headings: level => (above: pr-glue(0pt, plus: 2pt), below: pr-glue(0pt, plus: 1pt)),
)
