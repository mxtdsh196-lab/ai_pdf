# 2.9.4 相对 2.9.3 的变更
> 体积 3288517 字节，sha256 ab4531075bd5d5ef2eef57271eba22ca6ea0c18d79fdda73ae9faa3df427fd9e

## 一、修 Typst 中西文间距缺口
- 行内公式与行内代码两侧原本无中西文间距（typst#2703 / typst#2702，上游仍 open）。
- `theme2.typ` 给 `math.equation.where(block: false)` 与 inline `raw` 两侧补 `h(0.25em, weak: true)`；weak 在行首行尾自动丢弃，不影响首行缩进与行尾对齐。
- 实测修后 CJK→Math / Math→CJK 均 2.75pt（= 0.25em，11pt 正文）。

## 二、新增 3 条排版判据（共 19 条：几何 7 + 文字质量 12）
- `LINE_MEASURE`（权 2）：正文行宽中位数 > 44em 报；每行取 `bbox宽/body_pt`，只算 body_pt 字号且含汉字≥3 的行，样本≥4 才判。实测默认 report 42.8em 不报、margin=12mm8mm 50.5em 报 1 条、宽边距 39.7em 不报。
- `CJK_LATIN_GAP`（权 2）：汉字与内含数学字符的 Math span 相邻且 gap < 1.5pt。必须同时看字体名与字符内容，否则会把 CambriaMath 排的带圈数字误报。
- `FULLWIDTH_ASCII`（权 1）：行内出现全角字母/数字（Ａ-Ｚ ａ-ｚ ０-９）。
- `HEADING_RHYTHM`（权 2）：两个相邻标题之间的正文不足 2 行。
- `PUNCT_FORM`（权 2）：孤立的单个省略号「…」、半角三个点「...」、半角连字符当破折号。

## 三、误报处理
- `PUNCT_FORM` 不把正确的「……」（两个连续 U+2026）算错。
- `HEADING_RHYTHM` 排除 KPI 数字排（下一行小字号且≤14字）。
- `CJK_LATIN_GAP` 只认含数学 Unicode 或运算符的 Math span。

## 四、没采的（记录在案）
- 重复标点：真实语料 8 条全是作者有意的情绪用法，强报会误伤。
- 标点前空格：源文习惯。
- 孤字不成行 / 孤行不成页（CLREQ 7.1.2）：widow 误报太高（40 页 37 条）。

## 五、验收
- `cjk_fix.pdf` 两侧间距 2.75pt，`pdf_lint` 100 A 零告警。
- 旧包示例命中 1 条 `CJK_LATIN_GAP`；用新包重建同一份示例后缺失已消失。
- 真实讲义 100 A，质量体系演示 100 A，11 主题 / 6 style / 6 模板回归无新误报。
