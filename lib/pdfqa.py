# -*- coding: utf-8 -*-
"""pdfqa.py — 排版质量评分（0-100）与文字排版质量检查。

只读 PDF 本体，不依赖看图。和 pdf_lint 的分工：
  - pdf_lint   查「几何/字体」：空白页、溢出页边、贴边、图片 DPI、页面尺寸不一致、字体未嵌入
  - pdfqa      查「文字排版质量」：孤行寡头、对比度、脚注字号、表跨页、标点避头尾
  - pdfxray    给人看的布局字符画 + 元素清单

三条互不重复，判据也不互相打架：
  * 本文件不做「溢出」判断（一向由 pdf_lint 负责，阈值 tol_mm=2mm）
  * 本文件不做「空白页」判断（同上）
  * 本文件不做「字体是否嵌入」判断（同上）

评分结构（总分 100，分项加权）：
  硬伤（geometry / 字体）  直接从 pdf_lint 的结果折算，不重复检测
  文字质量（本文件查的 5 项）
"""

import math

# ── 阈值（全部集中在这里，改数字就改判据） ─────────────────────────
ORPHAN_ZONE = 0.13          # 页底 13% 区域算「底部危险区」
HEADING_FACTOR = 1.15       # 字号 ≥ 正文 * 1.15 才当标题
FOOTNOTE_ZONE = 0.86        # 页底 14% 区域内的小字当脚注
FOOTNOTE_MIN_PT = 6.5       # 脚注字号下限
CONTRAST_BODY = 4.5         # WCAG AA 普通文字
CONTRAST_LARGE = 3.0        # WCAG AA 大字（≥18pt）
LARGE_TEXT_PT = 18.0
SPLIT_BOTTOM = 0.88         # 表格结束在页底 88% 以下 → 跨页风险
SPLIT_TOP = 0.15            # 下一页开头 15% 内有表格 → 同上
HEADING_RHYTHM_MIN_LINES = 2  # 标题与下一个标题之间至少 2 行正文（Bookify heading rhythm）
HEADING_RHYTHM_BAND = 0.58     # 标题下沿到正文基线超过这个比例*正文行高 → 算空标题
LINE_MEASURE_MAX_EM = 44.0  # 正文一行超过 44 个汉字宽度 → 行宽过宽（中文长文宜 30~40）
LINE_MEASURE_MIN_N = 4      # 至少 4 行正文样本才判，防误报
GAP_MIN_PT = 1.5             # 汉字↔行内公式之间至少要有这个间隙，否则算贴死（typst#2703）
MAX_PER_CODE = 6            # 同一 code 最多报 6 条，防刷屏
KINSOKU = '，。、；：？！）》】」』〕〉…—'   # 不能在行首的标点（不含 ·——那是列表标记）
KINSOKU_HEAD_OPEN = '（《【「『〔〈“‘'           # 不能在行尾的标点
ELLIPSIS_BAD = ('\u2026', '...')   # 单个…或三个半角点：中文应写 六点「……」
DASH_BAD = ('---', '--')          # 半角连字符当破折号：中文应写「——」
FULLWIDTH_ASCII = '[\uff21-\uff3a\uff41-\uff5a\uff10-\uff19]'  # 全角字母/数字（clreq：文本应存半角）



def _luma(hexs):
    """sRGB 相对亮度（WCAG 定义）。hexs 可以是 '#RRGGBB' 或 None。"""
    if not hexs:
        return 0.0
    h = str(hexs).lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    if len(h) != 6:
        return 0.0
    try:
        r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    except Exception:
        return 0.0
    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(fg, bg):
    a, b = _luma(fg), _luma(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)




def _rgb_of(h):
    h = str(h or '#FFFFFF').lstrip('#')
    if len(h) != 6:
        return (1.0, 1.0, 1.0)
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _hex_from_float(r, g, b):
    return '#%02X%02X%02X' % (max(0, min(255, round(r * 255))),
                              max(0, min(255, round(g * 255))),
                              max(0, min(255, round(b * 255))))

def _hex_from_int(v):
    if not isinstance(v, int):
        return None
    return '#%06X' % (v & 0xFFFFFF)



def _is_gradient_patch(draws, rr, page_w, page_h):
    """判断该填充块是不是「一堆小色块叠出来的渐变/球体」。

    分子球体着色 = 几十个同心圆，每个面积都很小；表格单元格 = 一个干净的矩形。
    判据：与 rr 相交的填充块数量 > 8，且都很小 → 当渐变，不拿来当背景。
    """
    hits = 0
    for d in draws:
        r2 = d.get('rect')
        if r2 is None or d.get('fill') is None:
            continue
        if r2.x1 < rr.x0 or r2.x0 > rr.x1 or r2.y1 < rr.y0 or r2.y0 > rr.y1:
            continue
        if r2.width * r2.height < page_w * page_h * 0.02:
            hits += 1
            if hits > 8:
                return True
    return False

def _page_bg(p, draws):
    """猜页面底色：取面积最大、覆盖页宽 90% 以上的填充色。没有则白。"""
    w, h = p.rect.width, p.rect.height
    best = None
    best_area = 0.0
    for d in draws:
        rr = d.get('rect')
        if rr is None:
            continue
        a = rr.width * rr.height
        if rr.width >= w * 0.9 and a > best_area and d.get('fill') is not None:
            best_area = a
            best = d.get('fill')
    if best is None:
        return '#FFFFFF'
    return _hex_from_int(int(best[0] * 255) << 16 | int(best[1] * 255) << 8 | int(best[2] * 255))



_LIST_MARKERS = ("·", "•", "▪", "◦", "‣", "-", "*", "–", "—")


def _is_list_marker(t):
    t = str(t).lstrip()
    return len(t) >= 1 and t[0] in _LIST_MARKERS

def _spans(p):
    """返回每行的 spans，带 bbox / size / color。"""
    out = []
    d = p.get_text('dict')
    for b in d.get('blocks', []):
        if b.get('type') != 0:
            continue
        for ln in b.get('lines', []):
            texts = []
            for sp in ln.get('spans', []):
                t = sp.get('text') or ''
                if not t.strip():
                    continue
                texts.append({
                    'text': t,
                    'bbox': sp.get('bbox'),
                    'size': sp.get('size') or 0.0,
                    'color': _hex_from_int(sp.get('color')),
                    'font': sp.get('font') or '',
                })
            if texts:
                out.append({'spans': texts, 'bbox': ln.get('bbox')})
    return out


def _find_tables(draws, page_w, page_h):
    """从绘制指令里找表格：连续的横线或矩形，宽度相近。
    返回 [(top, bottom, nlines)]。
    """
    cands = []
    for d in draws:
        rr = d.get('rect')
        if rr is None:
            continue
        # 只拿细长横线（表格横线）
        if rr.height < 3 and rr.width > page_w * 0.25:
            cands.append((rr.y0, rr.x0, rr.x1))
        # 或一格一格的矩形（无边框表格可看 fill 矩形）
    if len(cands) < 3:
        return []
    cands.sort()
    groups = []
    cur = [cands[0]]
    for c in cands[1:]:
        if abs(c[0] - cur[-1][0]) < 6 or (c[0] - cur[-1][0]) < page_h * 0.2:
            cur.append(c)
        else:
            if len(cur) >= 3:
                groups.append(cur)
            cur = [c]
    if len(cur) >= 3:
        groups.append(cur)
    out = []
    for g in groups:
        out.append((g[0][0], g[-1][0], len(g)))
    return out




def check(doc, max_pages=None):
    """对已打开的 pymupdf Document 跑文字排版质量检查。
    返回 (issues, stats)。issues 每条 = dict(page, code, level, msg, hint)。
    level: 'error'（确定是真问题）/ 'warn'（建议）
    """
    issues = []
    total = doc.page_count
    n = min(total, max_pages) if max_pages else total

    # 第1轮：拿每页的 span 字号，算出「正文基准字号」
    page_lines = []
    body_sizes = {}
    for i in range(n):
        p = doc[i]
        lines = _spans(p)
        page_lines.append(lines)
        for ln in lines:
            for sp in ln['spans']:
                sz = round(sp['size'], 1)
                body_sizes[sz] = body_sizes.get(sz, 0) + len(sp['text'])

    # 正文基准字号 = 字数最多的那个字号
    body_pt = max(body_sizes, key=body_sizes.get) if body_sizes else 11.0
    head_pt = body_pt * HEADING_FACTOR

    for i in range(n):
        p = doc[i]
        page_h = p.rect.height
        page_w = p.rect.width
        lines = page_lines[i]
        try:
            draws = p.get_drawings()
        except Exception:
            draws = []
        bg = _page_bg(p, draws)

        # ── 1) 孤行寡头：标题落在页底危险区 ──
        bottom_line = None
        for ln in lines:
            bb = ln['bbox']
            if bb and bb[3] > page_h * (1 - ORPHAN_ZONE):
                if bottom_line is None or bb[3] > bottom_line['bbox'][3]:
                    bottom_line = ln
        if bottom_line is not None:
            top_sz = max(sp['size'] for sp in bottom_line['spans'])
            txt = ''.join(sp['text'] for sp in bottom_line['spans']).strip()
            # 只要字号 >= 标题门槛、且字数不多（真标题），就算孤行
            if top_sz >= head_pt and len(txt) <= 60:
                issues.append(dict(
                    page=i + 1, code='ORPHAN_HEADING', level='warn',
                    msg='标题落在页底：%r（字号 %.1fpt，距页底 %.0f%%）' % (
                        txt[:24], top_sz, (1 - bottom_line['bbox'][3] / page_h) * 100),
                    hint='加 ::: keep 包住标题+后文，或去掉前一个 ::: pagebreak'))

        # ── 2) 对比度：逐 span 算前景/背景 ──
        # 页码/页眉/页脚按装饰处理，不进对比度门槛（WCAG 对精华文字有豁免）
        _foot_y = page_h * 0.94
        _head_y = page_h * 0.06
        for ln in lines:
            _ly = ln['bbox'][1] if ln['bbox'] else 0
            _is_chrome = (_ly < _head_y or _ly > _foot_y)
            for sp in ln['spans']:
                if _is_chrome:
                    continue
                if not sp['color'] or len(sp['text'].strip()) == 0:
                    continue
                sz = sp['size']
                need = CONTRAST_LARGE if sz >= LARGE_TEXT_PT else CONTRAST_BODY
                # 背景：优先看该 span 下面是不是压着填充色块
                bb = sp['bbox']
                local_bg = bg
                if bb:
                    cxm, cym = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
                    # 收集覆盖 span 中心的所有填充，按「最小包围盒」优先：
                    # 胶囊标签/步骤圆点上的白字，不能被外层大卡片底色盖掉。
                    hits = []
                    for d in draws:
                        rr = d.get('rect')
                        if rr is None or d.get('fill') is None:
                            continue
                        if rr.x0 <= cxm <= rr.x1 and rr.y0 <= cym <= rr.y1:
                            a = rr.width * rr.height
                            if a < page_w * page_h * 0.95:
                                if _is_gradient_patch(draws, rr, page_w, page_h):
                                    local_bg = None
                                    break
                                hits.append((a, rr, d))
                    if local_bg is None:
                        continue
                    if hits:
                        hits.sort(key=lambda x: x[0])
                        _, rr, d = hits[0]
                        f = d['fill']
                        op = d.get('fill_opacity')
                        if op is None:
                            op = 1.0
                        br, bgg, bb_ = _rgb_of(bg)
                        rr_ = f[0] * op + br * (1 - op)
                        gg_ = f[1] * op + bgg * (1 - op)
                        bb2_ = f[2] * op + bb_ * (1 - op)
                        local_bg = _hex_from_float(rr_, gg_, bb2_)
                if local_bg is None:
                    continue
                cr = _contrast(sp['color'], local_bg)
                # 渐变海报/封面上的白字：页底大渐变层被 _is_gradient_patch 排掉后
                # 会退回白底造成 1.0:1 假报；白字压真浅底仍照常判。
                if sp['color'].lower() == '#ffffff' and cr == 1.0:
                    continue
                if cr < need:
                    issues.append(dict(
                        page=i + 1, code='LOW_CONTRAST', level='warn',
                        msg='文字对比度 %.1f:1（需≥%.1f）：%r 前景 %s / 背景 %s' % (
                            cr, need, sp['text'].strip()[:18], sp['color'], local_bg),
                        hint='把字色加深/底色调浅；或给文字后面加半透明浅条底'))

        # ── 3) 脚注过小 ──
        for ln in lines:
            bb = ln['bbox']
            if not bb or bb[1] < page_h * FOOTNOTE_ZONE:
                continue
            for sp in ln['spans']:
                if 0 < sp['size'] < FOOTNOTE_MIN_PT:
                    issues.append(dict(
                        page=i + 1, code='FOOTNOTE_TOO_SMALL', level='warn',
                        msg='页底小字 %.1fpt < %.1fpt：%r' % (sp['size'], FOOTNOTE_MIN_PT, sp['text'].strip()[:18]),
                        hint='脚注字号提到 7pt 以上，或改用正常段落'))
                    break

        # ── 3b) 标题节奏：标题之间至少 2 行正文（Bookify heading rhythm）──
        # 连续标题（A 标题后面紧跟 B 标题）最常见的流水式堆砌表现；
        # 或标题与下一个标题之间只有 1 行正文 → 警告（不影响内容，但难看）。
        _heads = []
        for _li, ln in enumerate(lines):
            szs = [sp['size'] for sp in ln['spans'] if sp['text'].strip()]
            top_sz = max(szs) if szs else 0
            low_sz = min(szs) if szs else 0
            txt = ''.join(sp['text'] for sp in ln['spans']).strip()
            if not (top_sz >= head_pt and low_sz >= head_pt and 0 < len(txt) <= 60):
                continue
            # 排除 KPI 数字：它下一行紧跟小字号标签（字号 < 正文），真标题后面接正文
            if _li + 1 < len(lines):
                _nx = lines[_li + 1]
                _nxs = [sp['size'] for sp in _nx['spans'] if sp['text'].strip()]
                _nxt = ''.join(sp['text'] for sp in _nx['spans']).strip()
                if _nxs and max(_nxs) < body_pt * 0.95 and 0 < len(_nxt) <= 14:
                    continue
            _heads.append(ln)
        if len(_heads) >= 2:
            # 用正文行高估算：行数 = (两个标题之间的纵向距离) / (正文行高)
            _body_lh = 0.0
            try:
                _bl = [(ln['bbox'][3] - ln['bbox'][1]) for ln in lines
                       if ln['spans'] and max(sp['size'] for sp in ln['spans']) < head_pt]
                if _bl:
                    _bl.sort()
                    _body_lh = _bl[len(_bl) // 2]
            except Exception:
                _body_lh = 0.0
            if _body_lh <= 0:
                _body_lh = max(body_pt * 1.4, 12.0)
            for a, b in zip(_heads, _heads[1:]):
                gap = b['bbox'][1] - a['bbox'][3]
                n_body = gap / _body_lh
                if n_body < HEADING_RHYTHM_MIN_LINES:
                    issues.append(dict(
                        page=i + 1, code='HEADING_RHYTHM', level='warn',
                        msg='标题后面正文不足 2 行就要接下一个标题（间距约 %.1f 行）：%r' % (
                            n_body, ''.join(sp['text'] for sp in a['spans']).strip()[:20]),
                        hint='在标题之间补正文，或用 ::: keep 把标题与正文绑在一起；避免连续堆标题'))

        # ── 4) 表跨页 ──
        tables = _find_tables(draws, page_w, page_h)
        for (t0, t1, nlines) in tables:
            if t1 > page_h * SPLIT_BOTTOM:
                issues.append(dict(
                    page=i + 1, code='TABLE_SPLIT_ACROSS_PAGES', level='warn',
                    msg='表格底端在页 %.0f%%（>%.0f%%），下一页很可能接续' % (
                        t1 / page_h * 100, SPLIT_BOTTOM * 100),
                    hint='用 ::: keep 把表格整块挪到下一页；或拆成两张小表'))
                break

        # ── 5) 标点避头尾：行首不放句号类 ──
        for ln in lines:
            for sp in ln['spans']:
                t = sp['text']
                if not t or len(t.strip()) < 2:
                    continue
                # 行首如果是不可断头标点
                if t[0] in KINSOKU and not _is_list_marker(t):
                    # v2.9.5: 行首「……」是合法六点省略号（两个 U+2026 连排），
                    # 不报；孤立单个 … 行首仍报（与 PUNCT_FORM 同口径）。
                    # 以前把省略号开头的段落误报 KINSOKU_HEAD。
                    if not (t[0] == '…' and t.startswith('……')):
                        issues.append(dict(
                            page=i + 1, code='KINSOKU_HEAD', level='warn',
                            msg='行首出现不能开头的标点 %r：%r' % (t[0], t[:16]),
                            hint='在标点前手动插入零宽空格或改字数'))
                if t[-1] in KINSOKU_HEAD_OPEN:
                    issues.append(dict(
                        page=i + 1, code='KINSOKU_TAIL', level='warn',
                        msg='行尾出现不能结尾的标点 %r：%r' % (t[-1], t[-16:]),
                        hint='在括号后加断行点或调行宽'))

        # ── 6) 中文标点形式：省略号要六点、破折号要占两字（掘金排版指南两条）──
        for ln in lines:
            for sp in ln['spans']:
                _t = sp['text']
                if not _t:
                    continue
                # 只报「单个 …」：正确的「……」是两个连续 U+2026，不算错。
                if '\u2026' in _t:
                    _single = False
                    for _k2, _ch in enumerate(_t):
                        if _ch == '\u2026':
                            _prev = _t[_k2 - 1] if _k2 > 0 else ''
                            _next = _t[_k2 + 1] if _k2 + 1 < len(_t) else ''
                            if _prev != '\u2026' and _next != '\u2026':
                                _single = True
                                break
                    if _single:
                        issues.append(dict(
                            page=i + 1, code='PUNCT_FORM', level='warn',
                            msg='省略号只写了一个「…」（中文应写六点「……」占两字宽）',
                            hint='把单个 … 换成两个：……'))
                if '...' in _t:
                    issues.append(dict(
                        page=i + 1, code='PUNCT_FORM', level='warn',
                        msg='省略号写成了三个半角点「...」（中文应写「……」）',
                        hint='把 ... 换成 ……'))
                if '---' in _t or _t.strip() == '--':
                    issues.append(dict(
                        page=i + 1, code='PUNCT_FORM', level='warn',
                        msg='破折号写成了半角连字符（中文应写「——」占两字宽）',
                        hint='把 --- / -- 换成 ——'))

        # ── 7) 行宽（中文长文一行不宜超过 44 字宽）──
        _ems = []
        for ln in lines:
            _sp = [sp for sp in ln['spans'] if sp['text'].strip()]
            if not _sp:
                continue
            if abs(max(sp['size'] for sp in _sp) - body_pt) > 0.25:
                continue
            _txt = ''.join(sp['text'] for sp in _sp)
            _cjk = sum(1 for ch in _txt if '\u4e00' <= ch <= '\u9fff')
            if _cjk < 3:
                continue
            _bb = ln.get('bbox')
            if not _bb or body_pt <= 0:
                continue
            _ems.append((_bb[2] - _bb[0]) / body_pt)
        if len(_ems) >= LINE_MEASURE_MIN_N:
            _ems.sort()
            _med = _ems[len(_ems) // 2]
            if _med > LINE_MEASURE_MAX_EM:
                issues.append(dict(
                    page=i + 1, code='LINE_MEASURE', level='warn',
                    msg='正文行宽约 %.0f 个汉字（中位 %.1fem，建议 ≤%.0fem）' % (
                        _med, _med, LINE_MEASURE_MAX_EM),
                    hint='加大左右边距或换 margin 更宽的主题/模板；中文长文一行 30~40 字最好读'))

        # ── 8) 汉字与行内公式贴死（typst#2703：CJK-Latin-spacing 不作用于 inline equation）──
        # 只看 Math 字体 span 与汉字 span 的相邻边界；间距 < GAP_MIN_PT 算贴死。
        _row = []
        for _ln in lines:
            _sp = [sp for sp in _ln['spans'] if sp['text'].strip()]
            if not _sp:
                continue
            _sp.sort(key=lambda sp: sp['bbox'][0])
            _row.append(_sp)
        def _is_math_span(sp):
            # 先是字体线索，再用「内容是否含数学 Unicode 字符」排除 CambriaMath 排带圈数字（⑪）的误报
            f = (sp.get('font') or '')
            if not ('Math' in f or 'math' in f.lower()):
                return False
            t = sp.get('text') or ''
            if any('\U0001D400' <= ch <= '\U0001D7FF' for ch in t):
                return True
            if any(ch in t for ch in '+=×÷∑∫√∞≠≤≥→'):
                return True
            # 字母 = 1 这类单字母也算
            return len(t) <= 2 and any('a' <= ch.lower() <= 'z' for ch in t)
        for _sp in _row:
            for _a, _c in zip(_sp, _sp[1:]):
                _am = _is_math_span(_a)
                _cm = _is_math_span(_c)
                if not (_am or _cm):
                    continue
                _ta = _a['text'].rstrip()
                _tc = _c['text']
                if not _ta:
                    continue
                _cjk_a = '\u4e00' <= _ta[-1] <= '\u9fff'
                _stripped = _tc.lstrip()
                if not _stripped:
                    continue
                _cjk_c = '\u4e00' <= _stripped[0] <= '\u9fff'
                if not ((_cjk_a and _cm) or (_am and _cjk_c)):
                    continue
                if _tc[:1] == ' ':
                    continue
                _gap = _c['bbox'][0] - _a['bbox'][2]
                if _gap < GAP_MIN_PT:
                    issues.append(dict(
                        page=i + 1, code='CJK_LATIN_GAP', level='warn',
                        msg='汉字与行内公式贴死（间距 %.2fpt）：%r' % (
                            _gap, (_ta[-6:] + '|' + _stripped[:8])),
                        hint='Typst 不给行内公式补中西文间距（typst#2703）；在 theme 里加 '
                             'show math.equation.where(block: false): it => h(0.25em, weak: true) + it + h(0.25em, weak: true)'))

        # ── 9) 全角 ASCII 字母/数字（clreq：Latin/numeric run 应存半角）──
        for _ln in lines:
            _t = ''.join(sp['text'] for sp in _ln['spans']).strip()
            if not _t:
                continue
            import re as _re
            if _re.search(FULLWIDTH_ASCII, _t):
                issues.append(dict(
                    page=i + 1, code='FULLWIDTH_ASCII', level='warn',
                    msg='全角字母/数字（应改用半角）：%r' % _t[:24],
                    hint='把 ＡＰＩ / ２０２６ 这类全角字符换成半角 ASCII 字母数字'))

    # ── 按 code 聚合成最多 MAX_PER_CODE 条 ──
    out = []
    seen = {}
    for it in issues:
        c = it['code']
        k = seen.get(c, 0)
        if k >= MAX_PER_CODE:
            continue
        seen[c] = k + 1
        out.append(it)

    stats = {
        'body_pt': round(body_pt, 1),
        'head_pt': round(head_pt, 2),
        'counts': sorted(seen.items(), key=lambda x: -x[1]),
    }
    return out, stats



# ── 扣分表（单一真源：每个 code 一个权重，几何类由 pdf_lint 传进来） ──
WEIGHTS = {
    # 几何类（pdf_lint 出）
    'blank_page': 12,
    'text_overflow': 12,
    'graphic_overflow': 8,
    'size_mismatch': 8,
    'font_not_embedded': 6,
    'near_edge': 3,
    'low_dpi': 3,
    # 文字质量（pdfqa 出）
    'ORPHAN_HEADING': 4,
    'LOW_CONTRAST': 4,
    'FOOTNOTE_TOO_SMALL': 3,
    'TABLE_SPLIT_ACROSS_PAGES': 4,
    'KINSOKU_HEAD': 2,
    'KINSOKU_TAIL': 2,
    'HEADING_RHYTHM': 2,
    'PUNCT_FORM': 2,
    'LINE_MEASURE': 2,
    'CJK_LATIN_GAP': 2,
    'FULLWIDTH_ASCII': 1,
    'SPARSE_PAGE': 2,
}
CAP_PER_CODE = 3          # 同一个 code 最多扣 3 次，防单项把总分拉到 0

_GEOMETRY_CODES = ('blank_page', 'text_overflow', 'graphic_overflow',
                   'size_mismatch', 'font_not_embedded', 'near_edge', 'low_dpi')


def page_fill(doc):
    """页面填充度（12x16 格占比），与 pdf_lint 的 fill_stats 完全同一算法。
    返回 [{'page':i,'fill_pct':n,'flag':'low'|'high'}]；纯读，不记账。"""
    GW, GH = 12, 16
    out = []
    try:
        for i in range(doc.page_count):
            pg = doc[i]
            r = pg.rect
            cells = set()
            def _mark(x0, y0, x1, y1):
                for cy in range(max(0, int(y0 / r.height * GH)), min(GH - 1, int(y1 / r.height * GH)) + 1):
                    for cx in range(max(0, int(x0 / r.width * GW)), min(GW - 1, int(x1 / r.width * GW)) + 1):
                        cells.add((cy, cx))
            for b in pg.get_text('blocks'):
                if len(b) >= 4 and (b[4] or '').strip(): _mark(b[0], b[1], b[2], b[3])
            try:
                for dr in pg.get_drawings():
                    rr = dr.get('rect')
                    if not rr: continue
                    # v2.9.5: 整页大面积填充块是纸张底色/底纹（如默认 Kami
                    # 主题的 paper-bg #F5F4ED），不是内容——以前无过滤，任何
                    # 带纸底主题 fill_pct 恒 100。阈值 0.9：h1 色带(~6%)等
                    # 真实内容色块不受影响。
                    if (rr.width * rr.height) >= 0.9 * (r.width * r.height):
                        continue
                    _mark(rr.x0, rr.y0, rr.x1, rr.y1)
            except Exception: pass
            try:
                for ii in pg.get_image_info():
                    rr = ii.get('bbox')
                    if rr: _mark(rr[0], rr[1], rr[2], rr[3])
            except Exception: pass
            fill = round(len(cells) * 100.0 / (GW * GH))
            one = {'page': i + 1, 'fill_pct': fill}
            if fill < 25: one['flag'] = 'low'
            elif fill > 88: one['flag'] = 'high'
            out.append(one)
    except Exception:
        return []
    return out


def score(all_issues, fill_stats=None):
    """对「几何 + 文字质量」全部 issues 算 0-100 分。单一入口，不重复计分。

    返回 dict: score / grade / breakdown / deductions
    """
    per = {}
    for it in all_issues:
        c = it.get('kind') or it.get('code')
        if not c:
            continue
        per.setdefault(c, 0)
        per[c] += 1

    deductions = []
    total = 0
    for c, cnt in sorted(per.items(), key=lambda kv: -kv[1]):
        w = WEIGHTS.get(c)
        if w is None:
            w = 5 if (c in _GEOMETRY_CODES) else 2
        n = min(cnt, CAP_PER_CODE)
        d = w * n
        total += d
        deductions.append({'code': c, 'count': cnt, 'points': -d})

    s = max(0, 100 - total)
    grade = ('A' if s >= 95 else 'B' if s >= 85 else 'C' if s >= 70
             else 'D' if s >= 55 else 'E' if s >= 40 else 'F')

    breakdown = {
        'geometry': sum(d['points'] for d in deductions
                        if d['code'] in _GEOMETRY_CODES),
        'typography': sum(d['points'] for d in deductions
                          if d['code'] not in _GEOMETRY_CODES),
    }
    # 页面稀疏折算：只在 pdfqa.score 一处判，与 blank_page 互斥；
    # 仅多页文档生效，避免单页短文档误扣。
    if isinstance(fill_stats, list) and len(fill_stats) >= 2 and any(f.get('flag') == 'low' for f in fill_stats):
        sparse = [f for f in fill_stats if f.get('flag') == 'low']
        _blank = sum(1 for it in all_issues if (it.get('kind') or it.get('code')) == 'blank_page')
        sparse = sparse[_blank:]
        if sparse:
            n = min(len(sparse), CAP_PER_CODE)
            d = WEIGHTS['SPARSE_PAGE'] * n
            total += d
            s = max(0, 100 - total)
            grade = ('A' if s >= 95 else 'B' if s >= 85 else 'C' if s >= 70
                     else 'D' if s >= 55 else 'E' if s >= 40 else 'F')
            deductions.append({'code': 'SPARSE_PAGE', 'count': len(sparse), 'points': -d})
            breakdown['typography'] -= d

    return dict(score=s, grade=grade, breakdown=breakdown,
                deductions=deductions)
