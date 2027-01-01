# 2.9.5 相对 2.9.4 的变更
> 体积 3294382 字节，sha256 94c6c72fba1d8e91ac00dcca978c05672831dab765924581ab51501851addadf

## 一、修 pdf_lint 页面填充度恒 100（P1）
- 根因：`pdfqa.page_fill()` 对 `get_drawings()` 无过滤，默认 Kami 主题的整页纸张底色 rect（595×842，#F5F4ED）把 12×16=192 格全部占满；任何带 paper-bg 的主题 fill_pct 恒 100、flag 恒 high。
- 修复：面积 ≥90% 页面的 fill 型 drawing 视为纸底/底纹排除。阈值 0.9 下 h1 色带（约 6% 页面积）等真实内容色块不受影响。
- 实测：3 行短文档 fill 100→2；`default_verify.pdf` 21（low）；密集页 `gap_full_new` 57–74 正常分层。

## 二、修 KINSOKU_HEAD 误报段首「……」（P1）
- 根因：`KINSOKU` 串含单个 `…`，「省略号开头……」段落的行首字符就是 U+2026，被当避头尾违规。
- 修复：行首为 `…` 且紧跟第二个 `…`（合法六点省略号）时跳过；孤立单个 `…` 行首仍报，与 `PUNCT_FORM` 口径一致。
- 实测：段首「……」样本 98→100 A；真违规行首「，」对照样本仍命中（反向对照通过）。

## 三、修字体工具漏默认系统字体（P1）
- 根因（两层）：
  1. `_all_faces()` 只扫项目字体目录；系统目录（/usr/share/fonts，Noto CJK SC 所在）不在列，工具可见集合 ≠ 真实渲染可用集合。
  2. ttc 逐 face `tt.close()`：ttc 全部 face 共享同一文件句柄，关掉第一个后面 face 读 name 表全抛异常、被空 except 静默吞掉——实测只剩第一个 face（JP），SC/TC/HK 全丢。
- 修复：`_all_faces()` 并入 `SYSTEM_FONT_DIRS`；ttc 只关单字体文件，ttc 交给 GC；`known_fonts()` 显式补跑一次不带 `--font-path` 的 `typst fonts` 合并系统集。
- 实测：`fontcheck("Noto Sans CJK SC")` found:false→true；`list_fonts(cjk=true)` 22→41（新增全部 Noto CJK 变体、文泉驿等）；total 85 不变（系统集本就是子集）。

## 四、修缺失文件时空错误（P2）
- 根因：python 后端对缺失文件本来就返回完整 JSON（success:false + error + error_type + hint，实测 209 字节 rc 0）；但 JS `wrap()` 只把它放进信封 `data` 里，信封顶层没有 error——宿主失败分支无内容可渲染，用户看到空白。
- 修复：新增 `_envelope()`，失败时把 `error/error_type/hint` 提升到信封顶层，并同时带 `error` + `message` 两个键（已上线包实测两种渲染约定并存：ola-bridge 用 error、terminal-enhancer 用 message）；`wrap` 与 `wrapStatic` 统一走它。
- 实测：`pdf_info`/`compress_pdf` 对缺失文件回显「PDF not found: …」/「PDF not found or not a valid PDF: …」，不再空白；正常文件返回不受影响。

## 五、验收
- 本地：r1（fill 2/low）、r2（100 A）、r3 行首「，」（KINSOKU_HEAD 命中，反向对照）、gap_check 100 A、hr_verify 96 A 与修复前一致。
- 宿主端到端：`pdf_info` 正常/缺失两路、`compress_pdf` 缺失、`pdf_lint` 全部按预期返回。
- `gap_full_new` 扣分（LOW_CONTRAST×2、KINSOKU_HEAD「，」×2、graphic_overflow）全为旧有真违规，无新增误报。
- build 冒烟通过，行内公式/代码间距修复（2.9.4）未回退。

