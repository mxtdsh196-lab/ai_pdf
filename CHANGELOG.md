# 2.9.6 相对 2.9.5 的变更
> 体积 3295190 字节，sha256 f846bd3f13ef9c255d18e3c863f5aca03f59974b63e541c039ebfcfb25759af9

## 一、修 pdf_info 书签（outline）恒为空（P1）
- 根因：`cmd_info` 里 `doc.get_toc()` 写在 `doc = fitz.open(pdf)` 之前，NameError 被空 except 吞掉，outline 恒为空数组。
- 实测：5 个书签的演示 PDF 返回 outline_count:0 → 修复后 5 条完整书签（level/title/page）；25 书签文档同步恢复。

## 二、统一 PDF 读取入口的输入硬化（P1）
- 根因：`open_pdf()` 只拦「缺失 + 加密」；改名纯文本、损坏文件走 `fitz.open` 抛原始 traceback（错误信息里混 MuPDF 噪音），部分路径还会产生垃圾输出文件。
- 修复：`open_pdf()` 补文件头魔数检查与打开异常捕获；merge/split/extract/rotate/stamp/split_by_outline/optimize/pdf_lint/pdf_xray/fontcov/matchfont/render_pdf_preview 全部收口走它。encrypt/decrypt/info 本就自检，不动。
- 实测（12 条错误路径全部结构化报错，0 个垃圾文件产生）：
  - 缺失 → `PDF not found: ...`
  - 伪 PDF（改名的纯文本）→ `Not a PDF file (no PDF header): ...`（带 images_to_pdf / import_document 指路）
  - 加密输入 merge/extract/split/rotate/stamp/splitoutline/optimize/lint → `这个 PDF 有密码，xxx 读不了。先调 decrypt_pdf 解密`
  - 有 PDF 头但损坏 → `PDF 打不开（FileDataError）：...`
- 正常路径回归：merge/extract/rotate/stamp 结果与修复前一致。

## 三、过时提示修正（P2）
- `check_font_exists` / `fontcov` 的「Noto CJK SC 是系统字体，不在项目库内」提示是 v2.9.5 之前的旧口径——v2.9.5 已把系统字体并入集合（实测 fontcheck found:true、cjk 41 个）。两处提示与 METADATA 描述同步改为「系统字体已并入集合」。
- JS `wrap()` 的 catch 路径信封补 `message` 双键，与 `_envelope()` 数据失败路径一致（宿主两种渲染约定都覆盖）。

## 四、验收
- 宿主端到端：pdf_info（outline 恢复）、merge_pdfs（伪 PDF / 加密输入）、pdf_lint（损坏文件）、stamp_pdf（中文水印 rendered:true）全部按预期。
- make_pdf 冒烟 100 A，render_pdf_preview 渲染正常，行内公式/代码间距（2.9.4 修复）未回退。
- 既有样本 gap_check 100 A、r3 反向对照（行首「，」仍报 KINSOKU_HEAD）不劣化。

