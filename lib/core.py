#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ai_pdf backend (Typst engine)
import sys, os, json, subprocess, tempfile, shutil, re, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
THEME = os.path.join(HERE, 'theme2.typ')

# 每套 palette = (accent, accent2, soft, soft2, ink, line, paper)
#   accent  强调色（标题装饰/数字/表头/badge primary）
#   accent2 次强调（渐变字、compare 右栏）
#   soft    浅底（表格斑马、h1 底条）
#   soft2   更浅的底（卡片、提示框、代码块）
#   ink     正文色
#   line    分隔线
#   paper   纸底 —— 不是页面颜色，是「页面填充色」；white 时保持现状
#
# 纸底来自 Kami（暖米色 f5f4ed）与 MiniMax（内容信号 → 背景+强调色）：
#   forest 教育/讲义 → 暖白偏绿；clay 文创/食物 → 暖米；plum 艺术/设计 → 淡紫白
#   gold 证书/庆典 → 暖金白；ink 正式公文 → 纯白；blue 中性商业 → 纯白
PALETTES = {
    # 默认 palette = Kami 墨蓝（#1B365D）+ 暖米纸（#F5F4ED）
    'blue': ('#1B365D', '#2D5A8A', '#EEF2F7', '#FAF9F5', '#141413', '#DEDBCF', '#F5F4ED'),
    'ink': ('#1F2933', '#52606D', '#F0F2F5', '#F8F9FA', '#111827', '#DDE3EA', '#FFFFFF'),
    'forest': ('#1F7A5A', '#3FA983', '#EAF7F1', '#F5FBF8', '#14251E', '#D5EAE0', '#F7FBF8'),
    'clay': ('#B5552B', '#E08A5C', '#FDF0E8', '#FFF9F5', '#2A1A13', '#F2DDD0', '#FFFAF6'),
    'plum': ('#6B3FA0', '#9B6BD6', '#F3ECFB', '#FAF7FE', '#1F1729', '#E3D5F2', '#FCFAFF'),
    'gold': ('#7E5F1F', '#B08A3E', '#FAF4E4', '#FDFAF0', '#241E10', '#EDE0C0', '#FFFDF6'),
    # 上一版默认蓝（白底 + #2F5BEA），供 theme=legacy 还原旧排版
    'legacy_blue': ('#2F5BEA', '#7C6BF5', '#EEF3FF', '#F6F8FF', '#1A1A1A', '#E4EAF8', '#FFFFFF'),
}

THEMES = {
    # 默认主题：学 Kami（暖米纸 + 墨蓝 + 标题正文同套衬线 + 纯字号层级）
    'report': dict(bf='Noto Serif CJK SC', hf='Noto Serif CJK SC', margin='24mm22mm', size='11pt', leading='0.74em', h1='22pt', h2='15pt', h3='12.5pt', h4='11pt', h1fill='false', h1bar='false'),
    'handout': dict(bf='Noto Sans CJK SC', hf='Noto Sans CJK SC', margin='18mm16mm', size='10.5pt', leading='0.68em', h1='18pt', h2='13.5pt', h3='11.5pt', h4='10.5pt', h1fill='true', h1bar='true'),
    'resume': dict(bf='Noto Sans CJK SC', hf='Noto Sans CJK SC', margin='16mm18mm', size='10pt', leading='0.66em', h1='17pt', h2='13pt', h3='11pt', h4='10pt', h1fill='false', h1bar='true'),
    'editorial': dict(bf='Noto Serif CJK SC', hf='LXGW WenKai', margin='24mm22mm', size='11pt', leading='0.80em', h1='20pt', h2='15pt', h3='12.5pt', h4='11pt', h1fill='false', h1bar='true'),
    'minimal': dict(bf='Noto Sans CJK SC', hf='Noto Sans CJK SC', margin='25mm24mm', size='10.5pt', leading='0.70em', h1='18pt', h2='13.5pt', h3='11.5pt', h4='10.5pt', h1fill='false', h1bar='false'),
    'certificate': dict(bf='LXGW WenKai', hf='LXGW WenKai', margin='45mm32mm', size='13pt', leading='0.95em', h1='30pt', h2='18pt', h3='14pt', h4='12pt', h1fill='false', h1bar='false'),
    'slide': dict(bf='Noto Sans CJK SC', hf='Noto Sans CJK SC', margin='0mm15mm', size='13pt', leading='0.74em', h1='20pt', h2='14pt', h3='12pt', h4='11pt', h1fill='false', h1bar='false'),
    # 学术论文：宋体正文 + 黑体标题，大边距、小正文、大行距，标题层级落差小
    'academic': dict(bf='Noto Serif CJK SC', hf='Noto Sans CJK SC', margin='28mm26mm', size='10.5pt', leading='0.78em', h1='16pt', h2='13pt', h3='11.5pt', h4='10.5pt', h1fill='false', h1bar='false'),
    # 简报/白皮书：黑体正文，中等边距，标题大、正文紧
    'brief': dict(bf='Noto Sans CJK SC', hf='Noto Sans CJK SC', margin='20mm18mm', size='10.5pt', leading='0.70em', h1='24pt', h2='14pt', h3='12pt', h4='11pt', h1fill='true', h1bar='true'),
    # 书稿：宋体，大边距，小字号、大行距（读书感）
    'book': dict(bf='Noto Serif CJK SC', hf='Noto Serif CJK SC', margin='26mm24mm', size='10.5pt', leading='0.86em', h1='20pt', h2='14pt', h3='12pt', h4='11pt', h1fill='false', h1bar='false'),
    # 上一版默认排版（白底 + #2F5BEA 蓝头 + 宋体正文黑体标题 + H1 底条色条）
    # 切换：make_pdf(theme="legacy") 或 preset="legacy"；不传任何参数则走 Kami 排版
    'legacy': dict(bf='Noto Serif CJK SC', hf='Noto Sans CJK SC', margin='22mm20mm', size='11pt', leading='0.72em', h1='19pt', h2='14pt', h3='12pt', h4='11pt', h1fill='true', h1bar='true'),
}

PKG_DIR = os.path.join(HERE, 'typst-packages')
if not os.path.isdir(PKG_DIR):
    PKG_DIR = '/sdcard/Download/.ai_pdf_runtime/typst-packages'

FONT_DIRS = ['/sdcard/Download/Operit/projects/ai-pdf/fonts', '/sdcard/Download/ai_pdf_fonts', os.path.join(HERE, 'fonts')]

# v2.9.5: 系统字体目录。typst 渲染会兜底用这里的字体（默认中文字体
# Noto Serif/Sans CJK SC 就来自 /usr/share/fonts），但 _all_faces/字体工具
# 以前只扫项目目录：list_fonts(cjk=true) 漏默认中文字体、fontcheck 对实际
# 可用字体报 found:false（工具可见集合 ≠ 真实可用集合）。
SYSTEM_FONT_DIRS = ['/usr/share/fonts', '/usr/local/share/fonts']

# Typst 的 paper 只认带标准前缀的名字，没有裸的 "b5"（实测 Typst 0.15.1
# 报 expected "iso-b5" ... "jis-b5"）。而且 B5 本身有两套标准：
#   jis-b5 = 182x257mm —— 中国印刷常用的 B5，也是 Word 里默认的 B5
#   iso-b5 = 176x250mm —— ISO 216 国际标准
# 所以 b5 默认走 JIS（符合中文场景习惯）；要用国际标准得显式写 iso-b5。
PAPER = {'a3': 'a3', 'a4': 'a4', 'a5': 'a5',
         'letter': 'us-letter', 'us-letter': 'us-letter',
         'legal': 'us-legal', 'us-legal': 'us-legal',
         'b5': 'jis-b5', 'jis-b5': 'jis-b5', 'iso-b5': 'iso-b5',
         '16-9': 'presentation-16-9', '169': 'presentation-16-9',
         '4-3': 'presentation-4-3', '43': 'presentation-4-3'}


def out(**kw):
    kw.setdefault('success', True)
    # 2026-12-18: PAGE_WARN 以前只 append 从不输出——split/extract/rotate/edit
    # 传了越界页码（如 delete:99），工具返回 success:true 没有任何提示，
    # 用户以为删了。这里统一把 PAGE_WARN 塞进 warnings（已显式给了就不覆盖）。
    if PAGE_WARN and 'warnings' not in kw:
        kw['warnings'] = list(PAGE_WARN)
    sys.stdout.write(json.dumps(kw, ensure_ascii=False) + chr(10))
    sys.exit(0)


def classify(msg):
    m = str(msg)
    pairs = [
        ('maximum function call depth', 'internal_recursion', '主题内部函数递归（工具bug），请把原文反馈给维护者'),
        ('unknown variable', 'undefined_symbol', '组件名或 Typst函数不存在；检查 extra_typst里的函数名，或组件名拼写'),
        ('invalid number suffix', 'bad_unit', '单位写错：边距用 mm，字号用 pt，行距用 em（如22mm /11pt /0.72em）'),
        ('unexpected argument', 'bad_argument', '参数不被接受；多半是 extra_typst给了不支持的键，删掉改用组件语法'),
        ('unclosed delimiter', 'syntax', 'Typst语法错误；优先删除 extra_typst'),
        ('expected', 'syntax', 'Typst语法错误；优先删除 extra_typst'),
        ('not found', 'missing_resource', '文件或字体找不到；图片用绝对路径，字体用 Noto Serif CJK SC'),
        ('Not a PDF file', 'bad_input', '这个文件没有 PDF 文件头（只是后缀或纯文本）。先确认它真的是 PDF；需要转换用 images_to_pdf 或先用 WPS/浏览器导出'),
        # 参数错误之前全部落到 unknown，提示叫用户去查 extra_typst，完全误导。
        # 这些都是调用参数写错，与 extra_typst 无关。
        ('no valid pages', 'bad_argument', 'pages 超出页数范围：先调 pdf_info看 pages 总数，再取 1 到 总页码'),
        ('必须是 90 的倍数', 'bad_argument', 'rotate 的 degrees 只能填 0/90/180/270（PDF 格式只支持直角旋转）'),
        ('out of range', 'bad_argument', '参数超出取值范围，看 error原文里的允许区间'),
        ('must be', 'bad_argument', '参数类型或取值不合法，看 error原文里的允许值'),
        ('pandoc', 'markdown', 'Markdown解析失败；检查是否有未闭合的 :::或代码块'),
        ('typst binary', 'engine', '引擎未就绪；先跑 pdf_selfcheck'),
    ]
    for k, t, h in pairs:
        if k in m:
         return (t, h)
    # 兜底不能引导去删 extra_typst：大多数未知错误跟它无关，
    # 原提示把参数错误也往 extra_typst 上带，实测 rotate 45度 / pages 越界都被误导。
    return ('unknown', '看 error原文定位；若是“Unknown component/unknown variable”才需查组件名或 extra_typst')


def err(msg, **kw):
    t, h = classify(msg)
    kw.update({'success': False, 'error': str(msg),
        'error_type': t, 'hint': h})
    sys.stdout.write(json.dumps(kw, ensure_ascii=False) + chr(10))
    sys.exit(0)


def tq(s):
    return '"' + str(s).replace(chr(92), chr(92) *2).replace('"', chr(92) + '"') + '"'


def unit(v, du='mm'):
    v = str(v).strip()
    if not v:
        return '0mm'
    if re.match(r'^-?[0-9]+(\.[0-9]+)?$', v):
        return v + du
    return v


def margin_typst(spec):
    parts = re.findall(r'[0-9]+(?:\.[0-9]+)?(?:mm|cm|in|pt|em|%)', str(spec)) or [unit(spec)]
    if not parts:
        return '(x:20mm, y:22mm)'
    if len(parts) ==1:
        return parts[0]
    if len(parts) ==2:
        return '(top: %s, right: %s, bottom: %s, left: %s)' % (parts[0], parts[1], parts[0], parts[1])
    if len(parts) ==3:
        return '(top: %s, right: %s, bottom: %s, left: %s)' % (parts[0], parts[1], parts[2], parts[1])
    return '(top: %s, right: %s, bottom: %s, left: %s)' % (parts[0], parts[1], parts[2], parts[3])


PAPER_MM = {
    'a4': (210.0, 297.0), 'a5': (148.0, 210.0), 'a3': (297.0, 420.0),
    'us-letter': (215.9, 279.4), 'us-legal': (215.9, 355.6),
    'jis-b5': (182.0, 257.0), 'iso-b5': (176.0, 250.0),
    'presentation-16-9': (297.0, 167.06), 'presentation-4-3': (280.0, 210.0),
}


def _len_mm(v):
    """把 15mm / 1.5cm / 0.8in / 12pt 转成 mm 数。"""
    m = re.match(r'^([0-9]+(?:\.[0-9]+)?)(mm|cm|in|pt)?$', str(v).strip())
    if not m:
        return None
    n = float(m.group(1))
    u = m.group(2) or 'mm'
    if u == 'cm':
        return n * 10.0
    if u == 'in':
        return n * 25.4
    if u == 'pt':
        return n * 0.352778
    return n


def content_area(a, paper_type):
    """算出真正的版心尺寸(mm)。collage 画布不能超过它，否则溢出页边。

    slide 主题 margin=15mm，16:9 页面 297mm 宽 → 版心只有 267mm。
    之前 collage 写 w=297 就直接向右溢出 15mm，pdf_lint 报 graphic_overflow。
    """
    pw, ph = PAPER_MM.get(paper_type, (210.0, 297.0))
    # 用户没传 margin 时，要回退到主题默认值（slide=15mm / report=22mm20mm 等），
    # 否则这里会当成 0 边距，版心算成整页，collage 限幅等于没做。
    spec = str(a.get('margin') or '')
    if not spec:
        _th = str(a.get('theme') or 'report').lower()
        _t = THEMES.get(_th) or THEMES['report']
        spec = str(_t.get('margin') or '')
    parts = re.findall(r'[0-9]+(?:\.[0-9]+)?(?:mm|cm|in|pt)', spec)
    if not parts:
        return pw, ph
    v = [_len_mm(x) for x in parts]
    v = [x for x in v if x is not None]
    if not v:
        return pw, ph
    # Typst 的四边距 tuple 顺序是 top right bottom left
    if len(v) == 1:
        my = mx = v[0]
    else:
        my, mx = v[0], v[1]
    return max(1.0, pw - 2.0 * mx), max(1.0, ph - 2.0 * my)


def font_paths(a):
    dirs = []
    ex = a.get('font_dir')
    if ex:
        _miss = []
        for d in str(ex).split(os.pathsep):
            d = d.strip()
            if not d:
                continue
            if os.path.isdir(d):
                dirs.append(d)
            else:
                _miss.append(d)
        # 之前直接把不存在的目录丢掉，用户写错 font_dir 永远发现不了
        if _miss:
            PARAM_WARN.append('font_dir 里这些目录不存在，已忽略：%s'
                              % '、'.join(_miss[:4]))
    for d in FONT_DIRS:
        if os.path.isdir(d) and d not in dirs:
            dirs.append(d)
    return dirs

def find_typst():
    for c in ['/root/bin/typst', '/usr/local/bin/typst', '/usr/bin/typst', os.path.join(HERE, 'typst')]:
        if os.path.exists(c) and os.access(c, os.X_OK):
            return c
    return shutil.which('typst')


def get_typst():
    t = find_typst()
    if not t:
        err('typst binary not found; expected /root/bin/typst')
    return t


PAGE_WARN = []


def parse_pages(spec, total):
    if spec is None:
        return list(range(total))
    spec = str(spec).strip()
    if spec in ('', '-', 'all', '*'):
        return list(range(total))
    got = []
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        try:
            if '-' in part:
                a, b = part.split('-', 1)
                a = int(a) if a.strip() else 1
                b = int(b) if b.strip() else total
                got.extend(range(a, b + 1))
            else:
                got.append(int(part))
        except ValueError:
            err('页码写法看不懂：%r。要写成 1 / 1-3 / 1,4 / all' % part)
            return []
    seen = []
    bad = []
    for p in got:
        if 1 <= p <= total:
            if p not in seen:
                seen.append(p)
        else:
            bad.append(p)
    if bad:
        PAGE_WARN.append('页码 %s 超出范围（共 %d 页），已跳过'
                         % ('/'.join(str(x) for x in bad[:6]), total))
    return [p -1 for p in sorted(seen)]


def get_fitz():
    try:
        import pymupdf as f
        return f
    except Exception:
        pass
    try:
        import fitz as f
        return f
    except Exception as e:
        err('PyMuPDF unavailable: %s' % e)


def esc_typ(s):
    s = str(s)
    for ch, rep in (('#', chr(92) + '#'), ('$', chr(92) + '$'), ('*', chr(92) + '*'), ('_', chr(92) + '_'), ('`', chr(92) + '`'), ('<', chr(92) + '<'), ('>', chr(92) + '>'), ('@', chr(92) + '@')):
        s = s.replace(ch, rep)
    return s


CFG_TPL = ('#let cfg = (' + chr(10) + ' accent: rgb("%s"),' + chr(10) + ' accent2: rgb("%s"),' + chr(10) + ' soft: rgb("%s"),' + chr(10) + ' soft2: rgb("%s"),' + chr(10) + ' ink: rgb("%s"),' + chr(10) + ' line: rgb("%s"),' + chr(10) + ' body-font: %s,' + chr(10) + ' head-font: %s,' + chr(10) + ' mono-font: "Noto Sans Mono CJK SC",' + chr(10) + ' base-size: %s,' + chr(10) + ' leading: %s,' + chr(10) + ' paper: %s,' + chr(10) + ' margin: %s,' + chr(10) + ' page-numbers: %s,' + chr(10) + ' paper-bg: rgb("%s"),' + chr(10) + ' header-text: %s,' + chr(10) + ' watermark: %s,' + chr(10) + ' h1-size: %s,' + chr(10) + ' h2-size: %s,' + chr(10) + ' h3-size: %s,' + chr(10) + ' h4-size: %s,' + chr(10) + ' h1-fill: %s,' + chr(10) + ' h1-bar: %s,' + chr(10) + ' slide: %s,' + chr(10) + ' st-table: "%s",' + chr(10) + ' st-code: "%s",' + chr(10) + ' st-kpi: "%s",' + chr(10) + ' st-h2: "%s",' + chr(10) + ')' + chr(10) *2)


PARAM_WARN = []


_FONT_CACHE = None


def known_fonts(a):
    """用 typst fonts 拿真实可用字体（就是实际渲染用的那个二进制）。
    
    2026-12-18: 加磁盘缓存。实测 typst fonts --font-path 扫 388MB 字体库要 0.92s，
    且每次 build 都会跑一遍（新进程，进程内 _FONT_CACHE 每次都空）。
    按「字体目录的文件清单大小+mtime + typst 路径」做 key，命中直接读 json。
    """
    global _FONT_CACHE
    if _FONT_CACHE is not None:
        return _FONT_CACHE
    names = set()
    try:
        typst = find_typst()
        if typst:
            dirs = font_paths(a)
            key = _font_cache_key(typst, dirs)
            _cache = _font_cache_load()
            _hit = _cache.get(key) if isinstance(_cache, dict) else None
            if isinstance(_hit, list) and _hit:
                names = set(_hit)
            else:
                # typst fonts 不支持 --package-path（传了会直接报错退出、返回空集）
                cmd = [typst, "fonts"]
                for fd in dirs:
                    cmd.extend(["--font-path", fd])
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                if r.returncode == 0:
                    for ln in r.stdout.splitlines():
                        ln = ln.strip()
                        if ln:
                            names.add(ln)
                # v2.9.5: 显式补扫系统字体集（不带 --font-path 再跑一次）。
                # 实测 typst 带 --font-path 时也会隐式兜底扫系统目录，但这是
                # 实现细节，不能依赖——显式合并才是单一真源。缓存 key 含目录
                # 清单与 typst 路径；系统字体变更随 typst 路径失效可接受。
                try:
                    r2 = subprocess.run([typst, "fonts"], capture_output=True, text=True, timeout=60)
                    if r2.returncode == 0:
                        for ln in r2.stdout.splitlines():
                            ln = ln.strip()
                            if ln:
                                names.add(ln)
                except Exception:
                    pass
                if names:
                    _font_cache_save(key, sorted(names))
    except Exception:
        pass
    _FONT_CACHE = names
    return names


_FONT_CACHE_FILE = os.path.join(tempfile.gettempdir(), "ai_pdf_fonts_cache.json")


def _font_cache_key(typst, dirs):
    """字体缓存 key：typst 路径 + 每个目录里文件清单（size+mtime）。
    用文件清单而非只目录 mtime——覆盖同名文件时目录 mtime 不会变。
    """
    import hashlib
    parts = [str(typst)]
    for d in dirs:
        rows = []
        try:
            for dp, _dn, fs in os.walk(d):
                for f in fs:
                    p = os.path.join(dp, f)
                    try:
                        st = os.stat(p)
                        rows.append("%s:%d:%d" % (os.path.relpath(p, d), st.st_size, int(st.st_mtime)))
                    except Exception:
                        pass
        except Exception:
            pass
        rows.sort()
        parts.append(d + "|" + ",".join(rows))
    return hashlib.md5("||".join(parts).encode("utf-8")).hexdigest()


def _font_cache_load():
    try:
        with open(_FONT_CACHE_FILE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _font_cache_save(key, names):
    try:
        cache = _font_cache_load()
        if not isinstance(cache, dict):
            cache = {}
        cache[key] = names
        # 只留最近 8 份，防止越写越大
        while len(cache) > 8:
            cache.pop(next(iter(cache)))
        with open(_FONT_CACHE_FILE, "w", encoding="utf-8") as fh:
            json.dump(cache, fh, ensure_ascii=False)
    except Exception:
        pass


def check_font(a, key):
    val = a.get(key)
    if not val:
        return
    pool = known_fonts(a)
    if not pool:
        return
    if str(val) not in pool:
        key4 = str(val).lower()[:4]
        near = [x for x in pool if key4 in x.lower()][:4]
        tip = ("，你是不是要：%s" % " / ".join(near)) if near else ""
        PARAM_WARN.append(
            "%s 写了 %s，字体库里没有（Typst 会静默回落到默认字体，不报错）%s"
            % (key, val, tip))


# 结构样式令牌（和 palette 的「颜色」不同，管的是形状/密度/装饰）
#   h1        : plain(纯字号) | bar(色条) | fill(浅底条) | banner(整幅色带)
#   table     : grid(全框+斑马) | rule(只有横线)
#   code      : box(有框灰底) | flat(无框浅底)
#   kpi       : card(卡片有框) | bare(数字+标签，无容器)
#   divider   : rule(细线) | none(留白)
#   h2        : underline(下划线+色条) | plain(纯字号)
STYLES = {
    'kami':    dict(h1='plain',  h2='plain',     table='rule', code='flat', kpi='card', divider='rule'),
    'classic': dict(h1='fill',   h2='underline', table='grid', code='box',  kpi='card', divider='rule'),
    'magazine':dict(h1='plain',  h2='underline', table='rule', code='box',  kpi='card', divider='rule'),
    'swiss':   dict(h1='plain',  h2='plain',     table='rule', code='flat', kpi='bare', divider='rule'),
    'dense':   dict(h1='bar',    h2='plain',     table='grid', code='box',  kpi='card', divider='rule'),
    'banner':  dict(h1='banner', h2='plain',     table='grid', code='box',  kpi='card', divider='rule'),
}
# 主题 → 默认 style（不传 style 时用）
THEME_STYLE = {
    'report': 'kami', 'handout': 'classic', 'resume': 'swiss',
    'editorial': 'magazine', 'minimal': 'swiss', 'certificate': 'classic',
    'slide': 'banner',
    'academic': 'magazine', 'brief': 'dense', 'book': 'kami', 'legacy': 'classic',
}


def pick_style(a):
    raw = a.get('style')
    if raw is None or str(raw).strip() == '':
        theme = (a.get('theme') or 'report').lower()
        return THEME_STYLE.get(theme, 'kami')
    st = str(raw).strip().lower()
    if st not in STYLES:
        PARAM_WARN.append("style 写了 %s，不存在，已用主题默认。可选：%s"
                          % (st, "/".join(sorted(STYLES))))
        theme = (a.get('theme') or 'report').lower()
        return THEME_STYLE.get(theme, 'kami')
    return st


def pick_theme(a):
    theme = (a.get('theme') or 'report').lower()
    if theme and theme not in THEMES:
        PARAM_WARN.append("theme 写了 %s，不存在，已用 report。可选：%s"
                          % (theme, "/".join(sorted(THEMES))))
        return 'report'
    return theme


# 主题 → 默认 palette（不传 palette 时用；显式传 palette 仍然优先）
# 原则（Kami / MiniMax 一致）：强调色跟着内容用途走，不要一律蓝。
#   report 报告讲义     → blue   中性商业
#   handout 课堂讲义    → forest 教育
#   resume 简历         → ink    正式低调
#   editorial 杂志长文  → plum   艺术设计
#   minimal 极简技术    → ink
#   certificate 证书庆典 → gold
#   slide 幻灯片        → blue
#   kami 暖纸           → kami（暖米纸 + 墨蓝，本身就是一套 palette）
THEME_PALETTE = {
    'report': 'blue', 'handout': 'forest', 'resume': 'ink',
    'editorial': 'plum', 'minimal': 'ink', 'certificate': 'gold',
    'slide': 'blue',
    'academic': 'ink', 'brief': 'blue', 'book': 'clay', 'legacy': 'legacy_blue',
}


def pick_palette(a):
    raw = a.get('palette')
    if raw is None or str(raw).strip() == '':
        theme = (a.get('theme') or 'report').lower()
        return THEME_PALETTE.get(theme, 'blue')
    pal = str(raw).strip().lower()
    if pal not in PALETTES:
        PARAM_WARN.append("palette 写了 %s，不存在，已用主题默认。可选：%s"
                          % (pal, "/".join(sorted(PALETTES))))
        theme = (a.get('theme') or 'report').lower()
        return THEME_PALETTE.get(theme, 'blue')
    return pal


def make_cfg(a):
    theme = pick_theme(a)
    pal = pick_palette(a)
    _st = STYLES[pick_style(a)]
    t = dict(THEMES[theme])
    accent, accent2, soft, soft2, ink, line, paper_bg = PALETTES[pal]
    if a.get('font_body'):
        t['bf'] = a['font_body']
    if a.get('font_head'):
        t['hf'] = a['font_head']
    if a.get('margin'):
        t['margin'] = a['margin']
    if a.get('base_size'):
        t['size'] = unit(a['base_size'], 'pt')
    if a.get('leading'):
        t['leading'] = unit(a['leading'], 'em')
    _is_slide = (theme == 'slide')
    # 幻灯片主题默认 16:9；用户显式指定 page_size 时以用户为准
    _ps = (a.get('page_size') or ('16-9' if _is_slide else 'a4')).lower()
    paper = PAPER.get(_ps, 'presentation-16-9' if _is_slide else 'a4')
    if _ps not in PAPER:
        PARAM_WARN.append("page_size 写了 %s，不存在，已用 a4。可选：%s"
                          % (_ps, "/".join(sorted(PAPER))))
    pn = a.get('page_numbers')
    # 幻灯片默认不显示页码（页码在 16:9 页面里很碎）
    if pn is None and _is_slide:
        pn = 'false'
    pn_bool = 'false' if (pn is not None and str(pn).lower() in ('false', '0', 'no', 'off')) else 'true'
    return CFG_TPL % (accent, accent2, soft, soft2, ink, line, tq(t['bf']), tq(t['hf']), t['size'], t['leading'], tq(paper), margin_typst(t['margin']), pn_bool, paper_bg, tq(a.get('header_text') or ''), tq(a.get('watermark') or ''), t['h1'], t['h2'], t['h3'], t['h4'], t['h1fill'], t['h1bar'], ('true' if _is_slide else 'false'), _st['table'], _st['code'], _st['kpi'], _st['h2'])


def make_cover(a, p):
    title = a.get('title') or ''
    sub = a.get('subtitle') or ''
    kicker = a.get('kicker') or ''
    meta = a.get('cover_meta') or ''
    hf = tq(THEMES[pick_theme(a)]['hf'])
    cards = []
    for piece in str(a.get('cover_cards') or '').split('|'):
        piece = piece.strip()
        if not piece:
            continue
        if '::' in piece:
            ct, cd = piece.split('::',1)
        else:
            ct, cd = piece, ''
        cards.append((ct.strip(), cd.strip()))
    L = []
    L.append('#page(margin:0pt, header: none, footer: none, numbering: none)[')
    L.append(' #block(width:100%%, height:100%%, fill: gradient.linear(rgb("%s"), rgb("#FFFFFF"), angle:160deg))[' % p[2])
    L.append(' #place(top + left, block(width:10mm, height:100%%, fill: gradient.linear(rgb("%s"), rgb("%s"), angle:180deg)))' % (p[0], p[1]))
    L.append(' #place(top + left, dx:24mm, dy:74mm, block[')
    if kicker:
        L.append(' #box(radius:999pt, stroke:1pt + rgb("%s"), inset: (x:13pt, y:5pt), text(font: %s, size:9pt, fill: rgb("%s"))[%s])' % (p[0], hf, p[0], esc_typ(kicker)))
        L.append(' #v(14pt)')
    if title:
        L.append(' #text(font: %s, size:32pt, weight: "bold", fill: rgb("%s"))[%s]' % (hf, p[4], esc_typ(title)))
        L.append(' #v(10pt)')
    L.append(' #block(width:46mm, height:4pt, radius:2pt, fill: gradient.linear(rgb("%s"), rgb("%s")))' % (p[0], p[1]))
    if sub:
        L.append(' #v(12pt)')
        L.append(' #block(width:126mm, text(size:12.5pt, fill: rgb("#5B6672"))[%s])' % esc_typ(sub))
    L.append(' ])')
    if cards:
        L.append(' #place(bottom + left, dx:24mm, dy: -50mm, block(width:158mm)[')
        L.append(' #block(width:100%%, height:2.4pt, radius:1.2pt, fill: gradient.linear(rgb("%s"), rgb("%s"), rgb("#FFFFFF"), angle:0deg))' % (p[0], p[1]))
        L.append(' #v(10pt)')
        cells = []
        for ct, cd in cards[:3]:
            cells.append(' block(width:100%%, radius:3pt, inset:11pt, stroke:0.5pt + rgb("%s"), fill: rgb("#FFFFFF"))[#text(font: %s, size:9pt, weight: "bold", fill: rgb("%s"))[%s]#v(4pt)#text(size:8.4pt, fill: rgb("#636D7A"))[%s]]' % (p[2], hf, p[0], esc_typ(ct), esc_typ(cd)))
        L.append(' #grid(columns: (1fr,) * %d, gutter:8pt,' % len(cards[:3]))
        L.append((',' + chr(10)).join(cells) + ',')
        L.append(' )')
        L.append(' ])')
    if meta:
        L.append(' #place(bottom + left, dx:24mm, dy: -22mm, block(width:158mm)[')
        L.append(' #block(width:100%, height:0.4pt, fill: rgb("#E6EAF0"))')
        L.append(' #v(7pt)')
        L.append(' #text(size:9.5pt, fill: rgb("#636D7A"))[%s]' % meta)
        L.append(' ])')
    L.append(' ]')
    L.append(']')
    L.append('')
    return chr(10).join(L)


def read_md(a):
    if a.get('md_file'):
        if not os.path.exists(a['md_file']):
            err('markdown file not found: %s' % a['md_file'])
        return open(a['md_file'], encoding='utf-8').read()
    if a.get('md'):
        return a['md']
    if a.get('html_file'):
        if not os.path.exists(a['html_file']):
            err('html file not found: %s' % a['html_file'])
        return open(a['html_file'], encoding='utf-8').read()
    if a.get('html'):
        return a['html']
    err('no input: provide md / md_file / html / html_file')


def cmd_build(a):
    del PARAM_WARN[:]
    # 预设方案：a["preset"] 可以是名字或别名（如「方案一」）。
    # 合并规则：用户显式传的非空值优先；preset 只补空缺。
    _cur_preset = None
    _preset_name = a.get("preset") or a.get("preset_name") or a.get("plan")
    if _preset_name:
        _pp = find_preset(_preset_name)
        if _pp is None:
            _bt = find_template(_preset_name)
            if _bt is not None:
                # 内置模板：一套完整配方（theme/palette/style/params/prompt）
                _pp = {'name': str(_preset_name), 'aliases': [],
                       'params': dict(_bt.get('params') or {}),
                       'prompt': _bt.get('prompt') or '',
                       'note': '内置模板', 'builtin': True}
                # 模板里的 theme/palette/style 也要作为默认值补上
                if _bt.get('theme') and not a.get('theme'):
                    a['theme'] = _bt['theme']
                if _bt.get('palette') and not a.get('palette'):
                    a['palette'] = _bt['palette']
                if _bt.get('style') and not a.get('style'):
                    a['style'] = _bt['style']
        if _pp is None:
            PARAM_WARN.append(
                "preset=%s 找不到；可用内置模板：%s，或调 pdf_presets action=list 看自建方案。本次按无预设走"
                % (str(_preset_name)[:40], "/".join(sorted(BUILTIN_TEMPLATES))))
        else:
            _cur_preset = _pp
            _pv = _pp.get("params") or {}
            for _k2, _v2 in _pv.items():
                if _k2 not in ("output_path", "content", "input_path") and (a.get(_k2) is None or a.get(_k2) == ""):
                    a[_k2] = _v2
            try:
                if isinstance(a.get("extra_typst"), str) and a["extra_typst"]:
                    pass
            except Exception:
                pass
    sys.path.insert(0, HERE)
    check_font(a, 'font_body')
    check_font(a, 'font_head')
    import md2typst
    md = read_md(a)
    if not os.path.exists(THEME):
        err('theme2.typ missing at %s' % THEME)
    theme = open(THEME, encoding='utf-8').read()
    pal = pick_palette(a)
    paint = PALETTES[pal]
    warn = []
    try:
        # input_format=html 之前只改了 JS 层参数名，core 一律当 markdown 解析，
        # 等于没修。这里真正分流：HTML 先转 Markdown 再排版。
        if a.get('html') is not None or a.get('html_file') is not None:
            _h = a.get('html')
            if _h is None:
                _hf = a['html_file']
                if not os.path.exists(_hf):
                    err('html_file not found: %s' % _hf)
                _h = open(_hf, encoding='utf-8', errors='replace').read()
            _r = subprocess.run(['pandoc', '-f', 'html', '-t', 'gfm', '--wrap=none'],
                                input=str(_h), capture_output=True, text=True, timeout=180)
            if _r.returncode != 0:
                err('HTML 转换失败：%s' % (_r.stderr or '')[:300])
            md = _r.stdout
        # 先告诉 md2typst 版心尺寸，collage 才能把画布限幅。
        try:
            _th = str(a.get('theme') or 'report').lower()
            _ps2 = (a.get('page_size') or ('16-9' if _th == 'slide' else 'a4')).lower()
            _paper2 = PAPER.get(_ps2, 'presentation-16-9' if _th == 'slide' else 'a4')
            _cw_mm, _ch_mm = content_area(a, _paper2)
            md2typst.set_ctx(content_w=_cw_mm, content_h=_ch_mm)
            _iw = a.get('img_width')
            if _iw:
                md2typst.set_ctx(img_width=str(_iw).strip())
        except Exception:
            pass
        body, warn = md2typst.convert_checked(md)
    except Exception as e:
        err('markdown conversion failed: %s' % e)
    parts = [make_cfg(a), theme, chr(10)]
    # 页底齐平（procrustes）：显式要求才加，默认不动页面间距
    if str(a.get('flush_bottom') or '').strip().lower() in ('true', '1', 'yes', 'on'):
        parts.append('#show: flush-doc' + chr(10) * 2)
    if a.get('cover'):
        parts.append(make_cover(a, paint))
    title = a.get('title') or ''
    # slide 模式下页面顶部的色条已经是标题了，再加页眉会跟色条重叠并超出页边
    # （pdf_lint 实测报 text_overflow 上 2.5mm）
    if title and not a.get('header_text') and pick_theme(a) != 'slide':
        parts.append('#set page(header: align(right)[#text(font: cfg.head-font, size:8pt, fill: rgb("#B0B7C3"))[%s]])' % esc_typ(title) + chr(10) *2)
    parts.append(body)
    if a.get('extra_typst'):
        parts.append(chr(10) + str(a['extra_typst']) + chr(10))
    full = ''.join(parts)
    outpath = a['out']
    if os.path.dirname(outpath):
        os.makedirs(os.path.dirname(outpath), exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix='.typ', prefix='ai_pdf_')
    os.close(fd)
    r = None
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(full)
        typst = get_typst()
        cmd = [typst, 'compile', '--root', '/']
        for fd in font_paths(a):
            cmd.extend(['--font-path', fd])
        if os.path.isdir(PKG_DIR):
            cmd.extend(['--package-path', PKG_DIR])
        cmd.extend([tmp, outpath])
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except Exception as e:
        err('typst exec error: %s' % e)
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        # md2typst 生成的 SVG/PNG 临时文件必须活到 typst 编译结束，
        # 只能在这里统一清理，否则每次构建都往 /tmp 漏一批。
        try:
            md2typst.flush_tmp()
        except Exception:
            pass
    if r.returncode !=0:
        err('typst compile failed:' + chr(10) + (r.stderr or r.stdout or '')[:1800])
    if not os.path.exists(outpath) or os.path.getsize(outpath) ==0:
        err('output not created: %s' % outpath)
    with open(outpath, 'rb') as fh:
        if fh.read(5) != b'%PDF-':
            err('output is not a PDF')
    pages = None
    try:
        fitz = get_fitz()
        dd = fitz.open(outpath)
        pages = dd.page_count
        dd.close()
    except Exception:
        pass
    allw = []
    for w in warn + PARAM_WARN:
        if w not in allw:
            allw.append(w)

    # ---- 自动版式自检 ----
    # 工具能查出问题不等于 AI 会去查。这里生成后立即跑一遍 pdfxray.anomalies，
    # 把结果直接塞进 warnings——AI 下次读返回值就会看到，不需要“记得”调 pdf_xray。
    _anom = []
    try:
        import pdfxray
        fitz = get_fitz()
        dd = fitz.open(outpath)
        # anomalies() 接收的是「单页对象」，传 Document 会 AttributeError 被静默吞掉
        for _pno in range(dd.page_count):
            try:
                _anom.extend(pdfxray.anomalies(dd[_pno], tol=1.0) or [])
            except Exception:
                pass
        dd.close()
    except Exception:
        _anom = []
    if _anom:
        _kind_cn = {
            'cross_border': '文字压穿边框',
            'out_of_page': '内容超出页面',
            'overlap': '文字互相重叠',
            'image_over_text': '图片压住文字',
            'image_overlap': '图片互相重叠',
        }
        _by_kind = {}
        for _k, _r, _msg in _anom:
            _by_kind.setdefault(_k, []).append(_msg)
        for _k, _ms in _by_kind.items():
            _cn = _kind_cn.get(_k, _k)
            allw.append("【版式问题·%s】%d 处：%s" % (_cn, len(_ms), _ms[0][:90]))
        allw.append("排版自检共发现 %d 处问题，请调 pdf_xray(detail='brief') 看全量，"
                    "修完再交付" % len(_anom))

    # ---- 体积检查 ----
    # collage 的照片裁剪默认走 PIL 预裁（300dpi 封顶 1800px），一般不会胀。
    # 但传入 gs_compress=false 的大图、或大量 fx noise 栅格图，很容易悄悄到几 MB。
    _sz_mb = os.path.getsize(outpath) / 1048576.0
    _npng = 0
    try:
        _d2 = get_fitz().open(outpath)
        for _p in _d2:
            for _im in _p.get_images(full=True):
                _npng += 1
        _d2.close()
    except Exception:
        pass
    if _sz_mb >= 3.0:
        allw.append("【体积】%.1f MB（%d 个内嵌图），超过 3 MB。"
                    "大图先在外部压到 1600px 再放；纯色块/渐变优先用 Typst 原生，不要用栅格图"
                    % (_sz_mb, _npng))
    elif _sz_mb >= 1.5:
        allw.append("【体积】%.1f MB（%d 个内嵌图），偏大。可用 compress_pdf 或先压图片"
                    % (_sz_mb, _npng))

    # ── 排版质量评分：与 pdf_lint 同一套 pdfqa，不重复判 ──
    _qa_score = None
    try:
        import pdfqa as _pq
        _fz2 = get_fitz()
        _d3 = _fz2.open(outpath)
        _qiss, _qst = _pq.check(_d3)
        _fills = _pq.page_fill(_d3)
        _d3.close()
        _lw = []
        for _a in _anom:
            _lw.append({'kind': _a[0]})
        _lw += [{'kind': x.get('code')} for x in _qiss]
        _sc = _pq.score(_lw, fill_stats=_fills)
        _qa_score = {'score': _sc['score'], 'grade': _sc['grade'],
                     'typography': _sc['breakdown']['typography']}
        if _sc['score'] < 90:
            _top = ', '.join('%s×%d' % (d['code'], d['count']) for d in _sc['deductions'][:3])
            allw.append('【排版质量】%d 分（%s）%s；用 pdf_lint 看细节'
                        % (_sc['score'], _sc['grade'], ('：' + _top) if _top else ''))
    except Exception:
        _qa_score = None

    out(output=outpath, bytes=os.path.getsize(outpath), pages=pages,
        theme=pick_theme(a), palette=pal, engine='typst',
        warnings=allw if allw else None,
        quality=_qa_score,
        layout_check='%d 处问题' % len(_anom) if _anom else 'clean',
        preset=(_cur_preset or {}).get("name"),
        preset_prompt=(_cur_preset or {}).get("prompt") or None,
        preset_params=(_cur_preset or {}).get("params") or None,
        )


def cmd_preview(a):
    pdf, outdir = a['pdf'], a['outdir']
    dpi = int(a.get('dpi') or 110)
    fitz = get_fitz()
    os.makedirs(outdir, exist_ok=True)
    doc = open_pdf(pdf, 'render_pdf_preview')
    total = doc.page_count
    idxs = parse_pages(a.get('pages'), total)
    if not idxs:
        err('no valid pages; total=%d spec=%s' % (total, a.get('pages')))
    base = os.path.splitext(os.path.basename(pdf))[0]
    files = []
    for i in idxs:
        pix = doc[i].get_pixmap(dpi=dpi)
        path = os.path.join(outdir, '%s_p%03d.png' % (base, i +1))
        pix.save(path)
        files.append({'page': i +1, 'path': path, 'width': pix.width, 'height': pix.height})
    doc.close()
    out(total_pages=total, rendered=files)


def _looks_like_pdf(path):
    """按文件头判断是不是 PDF。
    ★ PyMuPDF 能把纯文本当 PDF 打开（metadata.format 会是 'Text'，
    1 页 400x600pt），于是「文件存在 + file_size 有值」的校验会被绕过，
    Ghostscript 随后会把它转成一个空白 PDF 还返回成功（实测 2218 字节）。
    所以必须在入口按魔数 '/'+'PDF-' 判死，不能只信 open() 成功。"""
    try:
        with open(path, 'rb') as f:
            head = f.read(1024)
    except Exception:
        return False
    return b'%PDF-' in head[:1024]


def cmd_info(a):
    pdf = a['pdf']
    fitz = get_fitz()
    if not os.path.exists(pdf):
        err('PDF not found: %s' % pdf)
    if not _looks_like_pdf(pdf):
        err('Not a PDF file (no PDF header): ' + str(pdf))
    doc = fitz.open(pdf)
    # v2.9.6: get_toc 原来写在 doc 打开之前——NameError 被 except 吞掉，
    # outline 恒为空（实测 5/25 个书签的 PDF 返回 outline_count:0）。
    try:
        _toc = doc.get_toc(simple=True) or []
    except Exception:
        _toc = []
    r = doc[0].rect
    w, h = r.width, r.height
    wm, hm = round(w /72 *25.4,1), round(h /72 *25.4,1)
    meta = {k: v for k, v in (doc.metadata or {}).items() if v}
    n = doc.page_count
    # 是否加密：gs / 部分工具无法处理加密 PDF，提前把信号给出去
    try:
        enc = bool(doc.is_encrypted)
    except Exception:
        enc = False
    doc.close()
    out(outline=[{"level": int(t[0]), "title": str(t[1]), "page": int(t[2])} for t in _toc[:200]], outline_count=len(_toc), pages=n, size_pt=[round(w,1), round(h,1)], size_mm={'width_mm': wm, 'height_mm': hm}, orientation='portrait' if wm < hm else 'landscape', file_size=os.path.getsize(pdf), encrypted=enc, metadata=meta)


def cmd_merge(a):
    dest, ins = a['out'], a['inputs']
    fitz = get_fitz()
    miss = [p for p in ins if not os.path.exists(p)]
    if miss:
        err('input not found: %s' % miss)
    res = fitz.open()
    for p in ins:
        d = open_pdf(p, 'merge_pdfs')
        res.insert_pdf(d)
        d.close()
    if os.path.dirname(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
    res.save(dest)
    n = res.page_count
    res.close()
    out(output=dest, pages=n, merged_from=len(ins))


def cmd_split(a):
    pdf, outdir = a['pdf'], a['outdir']
    fitz = get_fitz()
    os.makedirs(outdir, exist_ok=True)
    doc = open_pdf(pdf, 'split_pdf')
    total = doc.page_count
    base = os.path.splitext(os.path.basename(pdf))[0]
    raw = (a.get('ranges') or '').strip()
    if raw:
        specs = [s.strip() for s in raw.split(',') if s.strip()]
    else:
        specs = [str(i +1) for i in range(total)]
    produced = []
    for spec in specs:
        idxs = parse_pages(spec, total)
        if not idxs:
            continue
        nd = fitz.open()
        for i in idxs:
            nd.insert_pdf(doc, from_page=i, to_page=i)
        tag = re.sub(r'[^0-9a-zA-Z]+', '_', spec)
        path = os.path.join(outdir, '%s_%s.pdf' % (base, tag))
        nd.save(path)
        c = nd.page_count
        nd.close()
        produced.append({'range': spec, 'path': path, 'pages': c})
    doc.close()
    out(total_pages=total, outputs=produced)


def cmd_extract(a):
    src, dest = a['pdf'], a['out']
    fitz = get_fitz()
    doc = open_pdf(src, 'extract_pdf_pages')
    idxs = parse_pages(a.get('pages'), doc.page_count)
    if not idxs:
        err('no valid pages: %s' % a.get('pages'))
    nd = fitz.open()
    for i in idxs:
        nd.insert_pdf(doc, from_page=i, to_page=i)
    if os.path.dirname(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
    nd.save(dest)
    n = nd.page_count
    nd.close()
    doc.close()
    out(output=dest, pages=n, extracted=[i +1 for i in idxs])


def parse_pages_ordered(spec, total):
    """1-based页码序列，保序、允许重复。

    与 parse_pages的区别：后者最后是 sorted(seen) ——去重且升序（给 extract/rotate
    筛页用，那个行为是对的）。本函数给 edit_pdf_pages用：需要按给定顺序重排、
    需要能重复同一页。
    """
    if spec is None:
        return list(range(total))
    s = str(spec).strip()
    if s in ("", "-", "all", "*"):
        return list(range(total))
    got = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            if "-" in part:
                aa, bb = part.split("-",1)
                aa = int(aa) if aa.strip() else 1
                bb = int(bb) if bb.strip() else total
                if aa > bb:
                    aa, bb = bb, aa
                got.extend(range(aa, bb +1))
            else:
                got.append(int(part))
        except ValueError:
            err("页码写法看不懂：%r。要写成1 /1-3 /1,4 / all" % part)
            return []
    idxs = []
    bad = []
    for p in got:
        if 1 <= p <= total:
            idxs.append(p -1)
        else:
            bad.append(p)
    if bad:
        PAGE_WARN.append("页码 %s超出范围（共 %d页），已跳过"
            % ("/".join(str(x) for x in bad[:6]), total))
    return idxs


def cmd_edit(a):
    """页级编辑：删页 /插页 /重排 /复制单页 /插空白页。

    ops用 ;分隔，按顺序执行；页号都是「当前状态下的第几页」：
     delete:3,5删掉当前第3、5页
     keep:1-3,7只保留这些页（按给定顺序）
     order:3,1,2重排（要列全；缺的页直接丢）
     insert:2=cover.pdf在第2页后插入 cover.pdf的全部页（2=0插到最前）
     blank:4在第4页后插一张空白页（尺寸跟随第一页）
     duplicate:5把第5页复制一份插到它后面
     reverse反转全部页序
    """
    src, dest = a["pdf"], a["out"]
    ops_raw = (a.get("ops") or "").strip()
    fitz = get_fitz()
    if not ops_raw:
        err("ops不能为空。可用：delete:3,5 / keep:1-3 / order:3,1,2 / "
            "insert:2=cover.pdf / blank:4 / duplicate:5 / reverse")
    doc = open_pdf(src, "edit_pdf_pages")
    if doc is None:
        return
    pages_in = doc.page_count
    #每一页用 descriptor表示：
    # ("o", i)源文件的第 i页（0-based）
    # ("b", None)空白页
    # ("f", path, i)另一个文件的第 i页
    items = [("o", i) for i in range(pages_in)]
    applied = []

    for raw in ops_raw.split(";"):
        op = raw.strip()
        if not op:
            continue
        if op.lower() == "reverse":
            items.reverse()
            applied.append("reverse")
            continue
        if ":" not in op:
            err("看不懂的操作 %r。格式是动作:参数，例如 delete:3,5" % op[:40])
        act, body = op.split(":",1)
        act = act.strip().lower()
        body = body.strip()

        if act == "delete":
            idxs = parse_pages_ordered(body, len(items))
            drop = set(idxs)
            items = [it for k, it in enumerate(items) if k not in drop]
            applied.append("delete %s" % body)
        elif act in ("keep", "order"):
            idxs = parse_pages_ordered(body, len(items))
            if act == "order" and len(set(idxs)) != len(items):
                PAGE_WARN.append(
                    "order没列全 %d页（写了 %d项），缺的页直接丢。"
                    "只想保留一部分请用 keep:%s" % (len(items), len(idxs), body))
            items = [items[i] for i in idxs]
            applied.append("%s %s" % (act, body))
        elif act == "insert":
            if "=" not in body:
                err("insert要写成 insert:2=cover.pdf（N=在第 N页后，0=最前）")
            pos_s, path = body.split("=",1)
            pos_s, path = pos_s.strip(), path.strip()
            try:
                pos = int(pos_s)
            except ValueError:
                err("insert的位置 %r不是整数" % pos_s[:20])
            if not os.path.exists(path):
                err("insert的源文件不存在：%s" % path)
            try:
                d2 = fitz.open(path)
            except Exception as e:
                err("insert的文件打不开（不是 PDF？）：%s (%s)" % (path, str(e)[:80]))
                return
            n2 = d2.page_count
            d2.close()
            if pos <0 or pos > len(items):
                PAGE_WARN.append("insert位置 %d超出 %d页范围，已按末尾处理"
                    % (pos, len(items)))
            pos = max(0, min(pos, len(items)))
            items[pos:pos] = [("f", path, i) for i in range(n2)]
            applied.append("insert %d=%s (%d页)" % (pos, os.path.basename(path), n2))
        elif act == "blank":
            try:
                pos = int(body)
            except ValueError:
                err("blank的位置 %r不是整数。写法：blank:4" % body[:20])
            if pos <0 or pos > len(items):
                PAGE_WARN.append("blank位置 %d超出 %d页范围，已按末尾处理"
                    % (pos, len(items)))
            pos = max(0, min(pos, len(items)))
            items[pos:pos] = [("b", None)]
            applied.append("blank %d" % pos)
        elif act == "duplicate":
            idxs = parse_pages_ordered(body, len(items))
            #从后往前插，避免前面的插入把自己后面的索引顶歪
            for i in sorted(idxs, reverse=True):
                items.insert(i +1, items[i])
            applied.append("duplicate %s" % body)
        else:
            err("不认识的编辑操作 %r。可用：delete / keep / order / insert / "
                "blank / duplicate / reverse" % act[:30])

    if not items:
        err("编辑之后一页都不剩了，拒绝输出空 PDF")

    #空白页尺寸：跟随第一张真实页，找不到就用 A4
    bw, bh =595.0,842.0
    for it in items:
        if it[0] == "o":
            r = doc[it[1]].rect
            bw, bh = r.width, r.height
            break
        if it[0] == "f":
            try:
                _d = fitz.open(it[1])
                r = _d[it[2]].rect
                bw, bh = r.width, r.height
                _d.close()
                break
            except Exception:
                pass

    nd = fitz.open()
    cache = {}
    try:
        for it in items:
            if it[0] == "o":
                nd.insert_pdf(doc, from_page=it[1], to_page=it[1])
            elif it[0] == "b":
                nd.new_page(width=bw, height=bh)
            else:
                pth = it[1]
                d2 = cache.get(pth)
                if d2 is None:
                    d2 = fitz.open(pth)
                    cache[pth] = d2
                nd.insert_pdf(d2, from_page=it[2], to_page=it[2])
    finally:
        for d2 in cache.values():
            try:
                d2.close()
            except Exception:
                pass
    if os.path.dirname(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".tmp"
    nd.save(tmp)
    nd.close()
    doc.close()
    os.replace(tmp, dest)
    out(output=dest, pages_in=pages_in, pages_out=len(items), ops=applied)



def cmd_rotate(a):
    src, dest = a['pdf'], a['out']
    deg = int(a.get('degrees') or 90)
    fitz = get_fitz()
    doc = open_pdf(src, 'rotate_pdf_pages')
    idxs = parse_pages(a.get('pages'), doc.page_count)
    if deg % 90 != 0:
        err('degrees 必须是 90 的倍数（0/90/180/270）。'
            'PyMuPDF 只存 90 的倍数，传 %d 会被静默吞掉（报成功但没转），所以这里直接拒绝' % deg)
        return
    for i in idxs:
        doc[i].set_rotation((doc[i].rotation + deg) %360)
    doc.save(dest)
    n = doc.page_count
    doc.close()
    out(output=dest, pages=n, rotated=len(idxs), degrees=deg)


def cmd_text(a):
    pdf = a['pdf']
    doc = open_pdf(pdf, 'extract_pdf_text')
    idxs = parse_pages(a.get('pages'), doc.page_count)
    chunks = [{'page': i + 1, 'text': doc[i].get_text()} for i in idxs]
    imgs = sum(len(doc[i].get_images()) for i in idxs)
    doc.close()
    blank = [x['page'] for x in chunks if not (x['text'] or '').strip()]
    notes = []
    if blank and imgs:
        notes.append('第 %s 页没有文本层但含图片，多半是扫描件/截图；'
                     '提取文字需要 OCR（本机未装 tesseract）'
                     % '/'.join(str(p) for p in blank[:6]))
    elif blank:
        notes.append('第 %s 页没提取到任何文字' % '/'.join(str(p) for p in blank[:6]))
    out(pages=len(chunks), content=chunks,
        blank_pages=blank if blank else None, images=imgs,
        notes=notes if notes else None)



def cmd_img2pdf(a):
    from PIL import Image
    fitz = get_fitz()
    dest = a['out']
    size = (a.get('page_size') or 'A4').upper()
    paths = a['inputs']
    miss = [p for p in paths if not os.path.exists(p)]
    if miss:
        err('image not found: %s' % miss)
    doc = fitz.open()
    for pth in paths:
        im = Image.open(pth)
        w, h = im.size
        pw, ph = (w *72.0 /96.0, h *72.0 /96.0) if size == 'FIT' else (595.276,841.89)
        page = doc.new_page(width=pw, height=ph)
        if size == 'FIT':
            page.insert_image(fitz.Rect(0,0, pw, ph), filename=pth)
        else:
            s = min(pw / w, ph / h)
            dw, dh = w * s, h * s
            x0, y0 = (pw - dw) /2.0, (ph - dh) /2.0
            page.insert_image(fitz.Rect(x0, y0, x0 + dw, y0 + dh), filename=pth)
    if os.path.dirname(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
    doc.save(dest)
    n = doc.page_count
    doc.close()
    out(output=dest, pages=n, images=len(paths))


def cmd_selfcheck(a):
    typst = find_typst()
    info = {'typst': typst or None, 'theme': os.path.exists(THEME), 'md2typst': os.path.exists(os.path.join(HERE, 'md2typst.py'))}
    ver = None
    if typst:
        try:
            r = subprocess.run([typst, '--version'], capture_output=True, text=True, timeout=30)
            ver = (r.stdout or '').strip()
        except Exception:
            pass
    info['typst_version'] = ver
    try:
        r = subprocess.run(['pandoc', '--version'], capture_output=True, text=True, timeout=30)
        info['pandoc'] = (r.stdout or '').split(chr(10))[0]
    except Exception:
        info['pandoc'] = None
    try:
        import pymupdf
        info['pymupdf'] = True
    except Exception:
        info['pymupdf'] = False
    out(ok=bool(typst) and info['theme'], detail=info)


# ============================================================
# 扩展命令（2026-11-22）
# ============================================================

def open_pdf(path, tool):
    """统一开 PDF：缺失/伪 PDF/加密三种都拦下，给结构化错误。
    v2.9.6: 以前只拦「缺失+加密」，改名的纯文本或损坏文件会带着 MuPDF
    噪音走原始 traceback；补文件头魔数检查，全部 PDF 读取入口走这里。"""
    if not path or not os.path.exists(path):
        err('PDF not found: %s' % path)
        return None
    if not _looks_like_pdf(path):
        err('Not a PDF file (no PDF header): %s。可能是改名的纯文本或损坏文件；'
            '图片转 PDF 用 images_to_pdf，docx/html 转 Markdown 用 import_document' % path)
        return None
    fz = _fitz()
    try:
        d = fz.open(path)
    except Exception as e:
        # v2.9.6: 有 PDF 头但内容损坏的文件在这里抛原始异常走 traceback；
        # 捕获后给结构化错误，与其余输入硬化口径一致。
        err('PDF 打不开（%s）：%s。文件可能损坏或只伪装成 .pdf' % (type(e).__name__, str(e)[:80]))
        return None
    if d.needs_pass:
        d.close()
        err('这个 PDF 有密码，%s 读不了。先调 decrypt_pdf 解密' % tool)
        return None
    return d


def _fitz():
    import pymupdf
    return pymupdf


def cmd_xray(a):
    """把 PDF 解析成 AI 能直读的结构，不依赖识图。
    布局字符画 + 可疑项 + 特效清单 + 逐元素坐标。"""
    src = a.get('pdf') or a.get('pdf_path')
    if not src or not os.path.exists(src):
        err('PDF not found: %s' % src)
    try:
        import pdfxray
    except Exception as e:
        err('pdfxray 模块加载失败：%s' % e)
    pages = a.get('pages') or '1'
    cols = a.get('cols') or 72
    detail = str(a.get('detail') or 'full').lower()
    if detail not in ('full', 'art', 'brief'):
        detail = 'full'
    _d0 = open_pdf(src, 'pdf_xray')
    _d0.close()
    try:
        R = pdfxray.run(src, pages, cols, detail)
    except Exception as e:
        err('xray 解析失败：%s' % e)
    out(**R)


def cmd_lint(a):
    """程序化版式体检。不依赖视觉模型。"""
    src = a.get('pdf') or a.get('pdf_path')
    if not src or not os.path.exists(src):
        err('PDF not found: %s' % src)
    tol_mm = float(a.get('tol_mm', 2.0))
    min_dpi = float(a.get('min_dpi', 150))
    max_pages = a.get('max_pages')

    fz = _fitz()
    doc = open_pdf(src, 'pdf_lint')
    total = doc.page_count
    n = min(total, int(max_pages)) if max_pages else total
    MM = 72.0 / 25.4
    tol = tol_mm * MM
    issues = []
    sizes = []

    for i in range(n):
        pg = doc[i]
        r = pg.rect
        sizes.append((round(r.width, 1), round(r.height, 1)))
        pno = i + 1
        blocks = pg.get_text('blocks')
        text = pg.get_text().strip()
        try:
            ndraw = len(pg.get_drawings())
        except Exception:
            ndraw = 0
        nimg = len(pg.get_images())

        # ① 空白页：只判「有没有字」会漏掉「只剩页眉页脚页码」的假空白
        _lines = [ln.strip() for ln in text.split(chr(10)) if ln.strip()]
        _body = [ln for ln in _lines
                 if not (ln.replace(' ', '').replace('/', '').isdigit())
                 and len(ln) > 1]
        # 只判「有没有字」会漏掉「标题被挤到新页」的近似空白页。
        # 去掉页码后整页正文不足 4 个字符、且没有图和实质图形，也算空白。
        # len(ln)>1 而不是 >3：「正文。」这种 3 字的正常行不能被当页码剔掉。
        # 阈值从 12 降到 4：一页正常的短文档（如「单页测试 / 正文。」）实测只算出 4 字
        # 会被 12 误报成 blank_page。而真正的废页（标题被挤到新页）通常只剩 0~4 字。
        _chars = sum(len(ln) for ln in _body)
        if _chars < 4 and nimg == 0 and ndraw <= 2:
            issues.append(dict(page=pno, kind='blank_page', level='error',
                               msg='近似空白页：整页只有 %d 个字符（多半是标题被挤到新页）' % _chars,
                               fix='检查是否多写了 ::: pagebreak，或该节内容为空'))
            continue
        if not text and nimg == 0 and ndraw == 0:
            issues.append(dict(page=pno, kind='blank_page', level='error',
                               msg='空白页：没有文字、图片或图形',
                               fix='检查是否多写了 ::: pagebreak，或该节内容为空'))
            continue

        # ② 文字溢出
        for b in blocks:
            x0, y0, x1, y1 = b[0], b[1], b[2], b[3]
            snip = (b[4] or '').strip().replace(chr(10), ' ')[:24]
            over = []
            if x1 > r.width + tol:
                over.append('右 %.1fmm' % ((x1 - r.width) / MM))
            if x0 < -tol:
                over.append('左 %.1fmm' % ((-x0) / MM))
            if y1 > r.height + tol:
                over.append('下 %.1fmm' % ((y1 - r.height) / MM))
            if y0 < -tol:
                over.append('上 %.1fmm' % ((-y0) / MM))
            if over:
                issues.append(dict(page=pno, kind='text_overflow', level='error',
                                   msg='文字超出页面边界 %s：%s' % ('、'.join(over), snip or '(无文字)'),
                                   fix='多为超长英文词/URL 或表格过宽；在源码里加空格断行，或把该处字号调小'))
                break

        # ②b 图形溢出（卡片/色块/装饰常画到页外，之前完全没查）
        try:
            for dr in pg.get_drawings():
                rr = dr.get('rect')
                if not rr:
                    continue
                dx1 = rr.x1 - r.width
                dy1 = rr.y1 - r.height
                if dx1 > tol or dy1 > tol or rr.x0 < -tol or rr.y0 < -tol:
                    issues.append(dict(
                        page=pno, kind='graphic_overflow', level='error',
                        msg='图形超出页面边界（右 %.1fmm / 下 %.1fmm）'
                            % (max(0, dx1) / MM, max(0, dy1) / MM),
                        fix='多半是卡片/色块宽度算错；检查 cards 列数或 extra_typst 的宽度'))
                    break
        except Exception:
            pass

        # ③ 文字压在页面边缘（可能被裁）
        edge = 3.0 * MM
        for b in blocks:
            if b[0] < edge or b[1] < edge or b[2] > r.width - edge or b[3] > r.height - edge:
                snip = (b[4] or '').strip().replace(chr(10), ' ')[:20]
                issues.append(dict(page=pno, kind='near_edge', level='warn',
                                   msg='文字离页边不足 3mm，打印可能被裁：%s' % (snip or '(无文字)'),
                                   fix='把 margin 调大，或减少该处内容'))
                break

        # ④ 图片分辨率
        for img in pg.get_images(full=True):
            xref = img[0]
            try:
                bbox = pg.get_image_bbox(img)
                if bbox.width <= 0 or bbox.height <= 0:
                    continue
                info = doc.extract_image(xref)
                dpi_x = info['width'] / (bbox.width / 72.0)
                if dpi_x < min_dpi:
                    issues.append(dict(page=pno, kind='low_dpi', level='warn',
                                       msg='图片分辨率约 %d dpi，低于 %d dpi，印刷会发虚'
                                           % (round(dpi_x), int(min_dpi)),
                                       fix='换更高清的图，或把该图显示尺寸缩小'))
            except Exception:
                pass

    # ⑤ 页面尺寸不一致
    if len(set(sizes)) > 1:
        issues.append(dict(page=0, kind='size_mismatch', level='error',
                           msg='页面尺寸不一致：%s' % ', '.join('%sx%s' % t for t in sorted(set(sizes))[:3]),
                           fix='多为混入了不同纸张来源的页；检查 page_size 是否统一'))

    # ⑦ 页面填充度（纯信息，不进 errors/warns、不影响 clean 判定）
    # 用户要求：只提醒，不带有倾向 —— 只报数字与占比，不给 fix、不定级别。
    # 算法：页面切 12x16 格，统计有内容的格占比（文字 / 图形 / 图片 bbox）。
    import pdfqa as _pq_fill
    fill_stats = _pq_fill.page_fill(doc)

    # ⑥ 字体未嵌入
    try:
        bad_fonts = []
        for i in range(n):
            for f in doc.get_page_fonts(i):
                # (xref, ext, type, basefont, name, encoding)
                if f[1] in ('n/a', '', None):
                    bad_fonts.append(f[3])
        if bad_fonts:
            issues.append(dict(page=0, kind='font_not_embedded', level='warn',
                               msg='有 %d 个字体未嵌入：%s'
                                   % (len(set(bad_fonts)), ', '.join(sorted(set(bad_fonts))[:4])),
                               fix='换成本地字体库里有的字体，或用 optimize_pdf 做字体子集化'))
    except Exception:
        pass

    doc.close()
    # ── ⑧ 文字排版质量（pdfqa）：孤行 / 对比度 / 脚注字号 / 表跨页 / 避头尾 ──
    # 与上面 ①~⑦ 不重叠：那几项管几何与字体，这几项管文字排版。
    qa_issues = []
    qa_stats = None
    try:
        import pdfqa
        try:
            doc2 = fz.open(src)
            qa_issues, qa_stats = pdfqa.check(doc2, max_pages=max_pages)
            doc2.close()
        except Exception:
            qa_issues, qa_stats = [], None
    except Exception:
        qa_issues = []

    all_issues = list(issues) + list(qa_issues)
    try:
        import pdfqa
        sc = pdfqa.score(all_issues, fill_stats=fill_stats)
    except Exception:
        sc = None

    errs = len([x for x in issues if x.get('level') == 'error'])
    warns = len([x for x in issues if x.get('level') == 'warn'])
    _qa_n = len(qa_issues)
    out(source=src, pages=total, scanned=n, errors=errs, warns=warns,
        fill_stats=fill_stats if fill_stats else None,
        clean=(errs == 0), issues=issues,
        qa_issues=(qa_issues if qa_issues else None),
        qa_stats=qa_stats,
        quality=(sc or None))


def _all_faces(a):
    """遍历字体库，返回 [(family, cmap_keys_set)]。支持 .ttc 多子字体。"""
    from fontTools.ttLib import TTFont, TTCollection
    out_list = []
    names = set()
    # v2.9.5: 并入系统字体目录，与 known_fonts/真实渲染集合对齐。
    _dirs = list(font_paths(a))
    for d in SYSTEM_FONT_DIRS:
        if os.path.isdir(d) and d not in _dirs:
            _dirs.append(d)
    for d in _dirs:
        for dp, _dn, fs in os.walk(d):
            for f in sorted(fs):
                if not f.lower().endswith(('.ttf', '.otf', '.ttc')):
                    continue
                p = os.path.join(dp, f)
                faces = []
                try:
                    if f.lower().endswith('.ttc'):
                        # 不能写成 list(TTCollection(...).fonts)：匿名集合对象
                        # 会被 GC 立即回收，连带关闭共享文件句柄，实测 ttc 只有
                        # 第一个 face 读得出来，SC/TC/HK 全被静默 except 吞掉。
                        _coll = TTCollection(p, lazy=True)
                        faces = list(_coll.fonts)
                    else:
                        faces = [TTFont(p, lazy=True)]
                except Exception:
                    continue
                for tt in faces:
                    # 收集全部 nameID=1 记录（同一字体可能有简中/繁中/英文多个别名），
                    # 之前只取第一个就 break，导致「霞鶩文楷」进了库但「LXGW WenKai」没进，
                    # FontFamily 检查因此误报“库里没有”。
                    fams = []
                    try:
                        for rec in tt['name'].names:
                            if rec.nameID != 1:
                                continue
                            try:
                                v = rec.toUnicode()
                            except Exception:
                                continue
                            if v and v not in fams:
                                # 英文/ASCII 名字排前面，更好认
                                if all(ord(ch) < 128 for ch in v):
                                    fams.insert(0, v)
                                else:
                                    fams.append(v)
                    except Exception:
                        pass
                    if not fams:
                        continue
                    fam = fams[0]
                    for f2 in fams:
                        names.add(f2)
                    try:
                        cm = tt.getBestCmap() or {}
                    except Exception:
                        cm = {}
                    if cm:
                        out_list.append((fam, set(cm.keys())))
                    # v2.9.5: ttc 的全部 face 共享同一个文件句柄，逐 face
                    # close 会把句柄关掉，后面 face 读 name 表全部抛异常、
                    # fams 为空被 continue 静默跳过——实测只剩第一个 face。
                    # 只关单字体文件；ttc 交给 GC 回收。
                    if not f.lower().endswith('.ttc'):
                        try:
                            tt.close()
                        except Exception:
                            pass
    return out_list, names


def _resolve_family(want, faces, names):
    """把字体名解析成字体库 family。

    只做「目标名包含在某 family 里」的单向匹配，不再反向包含——
    否则 'Noto Serif CJK SC' 会匹配到西文 'Noto Serif'，给出假阳性。
    且目标名至少要 4 个字符，避免 'Serif' 这种泛词乱撞。
    """
    w = str(want).strip().lower()
    exact = [f for f in names if f.lower() == w]
    if exact:
        return exact[0], True
    if len(w) < 4:
        return None, False
    part = [f for f in names if w in f.lower()]
    if part:
        # 取最短的（最贴近）那个
        return sorted(part, key=len)[0], True
    return None, False


def cmd_fontcov(a):
    """检查每个字在指定字体里是否都有字形。"""
    text = a.get('text') or ''
    src = a.get('md') or a.get('pdf') or a.get('input')
    if not text and src:
        if not os.path.exists(src):
            err('文件不存在：%s' % src)
        if src.lower().endswith('.pdf'):
            d = open_pdf(src, 'check_font_coverage')
            text = ''.join(d[i].get_text() for i in range(d.page_count))
            d.close()
        else:
            text = open(src, encoding='utf-8').read()
    text = ''.join(ch for ch in text if ch.strip())
    if not text:
        err('no text：传 text，或传 md / pdf 路径')

    want = a.get('font')
    if not want:
        err('font is required（如 Source Han Serif SC / MiSans）')

    faces, names = _all_faces(a)
    if not faces:
        err('字体库为空或无可用字形表；先跑 pdf_selfcheck')

    fam, ok = _resolve_family(want, faces, names)
    if not ok:
        sample = sorted(names)[:8]
        err('字体库里没有「%s」。可用的前 8 个：%s。'
            '注意：系统字体（Noto CJK SC 等）已并入字体库，可直接用'
            % (want, ', '.join(sample)))
        return

    have = set()
    n_face = 0
    for f2, keys in faces:
        if f2 == fam:
            have |= keys
            n_face += 1

    used = sorted(set(ord(c) for c in text))
    missing = [c for c in used if c not in have]
    sample_miss = ''.join(chr(c) for c in missing[:40])
    out(font=fam, faces=n_face, glyphs=len(have),
        chars_used=len(used), chars_missing=len(missing),
        sample=sample_miss, ok=(len(missing) == 0),
        hint=('该字体覆盖全部用字'
              if not missing else
              '缺 %d 个字形。可用 match_font 找覆盖更好的字体' % len(missing)))


def cmd_matchfont(a):
    """给一段文本，推荐字体库里覆盖最好的几款字体。"""
    text = a.get('text') or ''
    src = a.get('md') or a.get('pdf') or a.get('input')
    if not text and src and os.path.exists(src):
        if src.lower().endswith('.pdf'):
            d = open_pdf(src, 'match_font')
            text = ''.join(d[i].get_text() for i in range(d.page_count))
            d.close()
        else:
            text = open(src, encoding='utf-8').read()
    used = sorted(set(ord(c) for c in text if c.strip()))
    if not used:
        err('text 为空或全是空白')

    faces, names = _all_faces(a)
    if not faces:
        err('字体库为空')

    agg = {}
    for fam, keys in faces:
        if fam in agg:
            agg[fam] |= keys
        else:
            agg[fam] = set(keys)

    ranked = []
    for fam, keys in agg.items():
        miss = sum(1 for c in used if c not in keys)
        ranked.append((miss, fam, len(keys)))
    ranked.sort(key=lambda t: (t[0], -t[2]))

    out(chars_used=len(used), total_fonts=len(agg),
        fonts=[dict(font=f, missing=m, glyphs=g) for m, f, g in ranked[:12]],
        hint='missing=0 表示完全覆盖；中西混排建议 Source Han Serif SC / MiSans / LXGW WenKai')


def _hex2rgb(h):
    h = str(h).lstrip('#')
    if len(h) != 6:
        return (0.5, 0.5, 0.5)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def cmd_splitoutline(a):
    """按 PDF 自带书签拆成多个 PDF。"""
    src = a.get('pdf')
    dest = a.get('output_dir') or os.path.join(os.path.dirname(src), 'split_outline')
    os.makedirs(dest, exist_ok=True)
    level = int(a.get('level', 1))

    fz = _fitz()
    doc = open_pdf(src, 'split_by_outline')
    toc = doc.get_toc(simple=True) or []
    if not toc:
        doc.close()
        err('这个 PDF 没有书签（outline），没法按标题拆。'
            '本工具生成的文档请确认源 Markdown 用了 # / ## 标题；'
            '否则改用 split_pdf 按页范围拆')
        return

    marks = [(lv, title, pg) for lv, title, pg in toc if lv <= level]
    if len(marks) < 2:
        doc.close()
        err('第 %d 层只有 %d 个书签，不够拆；试试 level=2' % (level, len(marks)))
        return

    total = doc.page_count
    same_page = [m for m in marks if m[2] == marks[0][2]]
    if len(same_page) == len(marks) and total <= 1:
        doc.close()
        err('这份 PDF 只有 %d 页，所有书签都落在同一页，没法按章拆。'
            '按标题拆需要源文档本身有分页（内容够长，或章节间用 ::: pagebreak）'
            % total)
        return

    made = []
    skipped = []
    for i, (lv, title, pg) in enumerate(marks):
        start = max(0, pg - 1)
        end = (marks[i + 1][2] - 1) if i + 1 < len(marks) else total
        # 同页多书签时第 2 个起 end == start，旧代码直接 continue，静默丢章。
        # 这里记下来随结果返回，让调用方知道少拆了哪几章。
        if end <= start:
            skipped.append({"title": str(title), "page": pg,
                            "why": "与前一个书签同页，无法单独成册"})
            continue
        safe = re.sub(r'[\\/:*?"<>|\s]+', '_', str(title))[:40] or ('part%02d' % (i + 1))
        p = os.path.join(dest, '%02d_%s.pdf' % (i + 1, safe))
        nd = fz.open()
        nd.insert_pdf(doc, from_page=start, to_page=end - 1)
        nd.save(p)
        nd.close()
        made.append(dict(title=title, pages=end - start, path=p))

    doc.close()
    notes = []
    if skipped:
        notes.append('%d 个书签与前一章同页，拆不出独立册（内容仍在原册里）：%s'
                     % (len(skipped),
                        ' / '.join(x['title'] for x in skipped[:5])))
    out(output_dir=dest, count=len(made), parts=made,
        skipped=skipped if skipped else None,
        notes=notes if notes else None,
        hint='每个书签一册；同页书签拆不开时改用 split_pdf 按页拆')


def _cjk_font(fz, a):
    """找中文 TTF。必须是 TrueType 轮廓 —— subset_fonts 对 CFF/OTF 无效，
    用 OTF 会给 PDF 塞进 17-21MB 完整字库。"""
    pool = []
    for d in font_paths(a):
        for dp, _dn, fs in os.walk(d):
            for f in fs:
                low = f.lower()
                if not low.endswith('.ttf'):
                    continue
                p = os.path.join(dp, f)
                try:
                    pool.append((os.path.getsize(p), p))
                except Exception:
                    pass
    if not pool:
        return None
    pref = ['misans', 'notosanscjk', 'notoserifcjk', 'sourcehan', 'wenkai', 'sthinkra']
    for key in pref:
        cand = [(sz, p) for sz, p in pool if key in os.path.basename(p).lower()]
        if cand:
            cand.sort()
            return cand[0][1]
    pool.sort()
    return pool[0][1]


def cmd_stamp(a):
    """给 PDF 每页叠加页眉/页脚/页码/水印。"""
    src = a.get('pdf')
    dst = a.get('out') or (os.path.splitext(src)[0] + '_stamped.pdf')

    fz = _fitz()
    doc = open_pdf(src, 'stamp_pdf')
    total = doc.page_count
    MM = 72.0 / 25.4
    size = float(a.get('size', 8))
    color = _hex2rgb(a.get('color') or '#888888')
    header = a.get('header') or ''
    footer = a.get('footer') or ''
    pageno = a.get('page_numbers', True)
    skip_dup = a.get('skip_if_has_pageno', True)
    mark = a.get('watermark') or ''
    offset = float(a.get('offset', 10)) * MM
    fs = float(a.get('watermark_size', 40))

    txt_all = header + footer + mark
    need_cjk = any(u'\u4e00' <= ch <= u'\u9fff' for ch in txt_all)
    ff = _cjk_font(fz, a) if need_cjk else None
    kw = {}
    if ff:
        kw = dict(fontfile=ff, fontname='cjk')
    notes = []
    if need_cjk and not ff:
        notes.append('页眉/水印含中文，但字体库里找不到可用 TTF，中文可能画不出来')

    _pg_spec = (a.get("pages") or "").strip()
    _sel = set(parse_pages(_pg_spec, total)) if _pg_spec else None
    for i, pg in enumerate(doc):
        if _sel is not None and i not in _sel:
            continue
        r = pg.rect
        if header:
            pg.insert_text((offset, offset * 0.55), str(header),
                           fontsize=size, color=color, **kw)
        if footer:
            pg.insert_text((offset, r.height - offset * 0.5), str(footer),
                           fontsize=size, color=color, **kw)
        if pageno:
            existing = pg.get_text() or ''
            has = ('%d / %d' % (i + 1, total)) in existing
            if not (skip_dup and has):
                t = '%d / %d' % (i + 1, total)
                w = max(1, len(t)) * size * 0.5
                pg.insert_text(((r.width - w) / 2, r.height - offset * 0.5), t,
                               fontsize=size, color=color, **kw)
        if mark:
            # 用 insert_text + rotate，不用 textbox（框太窄会返回负值、什么都不写）
            angle = float(a.get('watermark_angle', 45))
            ang = 90 if abs(angle - 90) < abs(angle - 0) else 0
            try:
                pg.insert_text((r.width * 0.12, r.height * 0.55), str(mark),
                               fontsize=fs, color=(0.85, 0.85, 0.85),
                               rotate=ang, **kw)
            except Exception:
                try:
                    pg.insert_text((r.width * 0.12, r.height * 0.55), str(mark),
                                   fontsize=fs, color=(0.85, 0.85, 0.85), **kw)
                except Exception:
                    pass

    try:
        doc.subset_fonts(verbose=False)
    except Exception:
        pass
    doc.save(dst, garbage=4, deflate=True, deflate_fonts=True, clean=True)
    doc.close()

    chk = fz.open(dst)
    t0 = chk[0].get_text() or ''
    chk.close()
    checks = []
    if header:
        checks.append(dict(item='header', text=header, rendered=(header in t0)))
    if mark:
        checks.append(dict(item='watermark', text=mark, rendered=(mark in t0)))

    for c in checks:
        if not c['rendered'] and c['text']:
            c['rendered'] = c['text'][0] in t0
    bad = [c for c in checks if not c['rendered']]
    if bad:
        notes.append('以下内容没有出现在文本层：' +
                     ', '.join(c['item'] for c in bad) +
                     '（可能只是字体问题，请用 render_pdf_preview 看图确认）')

    out(output=dst, pages=total, bytes=os.path.getsize(dst),
        cjk_font=(os.path.basename(ff) if ff else None),
        checks=checks, notes=notes if notes else None,
        hint='已叠加；一定要 render_pdf_preview 看一眼位置对不对')


def cmd_encrypt(a):
    """PDF 加密。用 PyMuPDF 原生实现（系统 cryptography 太旧，pypdf 的 AES 用不了）。"""
    src = a.get('pdf')
    if not src or not os.path.exists(src):
        err('PDF not found: %s' % src)
    pw = a.get('password')
    if not pw:
        err('password is required')
    dst = a.get('out') or (os.path.splitext(src)[0] + '_locked.pdf')

    fz = _fitz()
    ALGS = {
        'aes-256': fz.PDF_ENCRYPT_AES_256,
        'aes-128': fz.PDF_ENCRYPT_AES_128,
        'rc4-128': fz.PDF_ENCRYPT_RC4_128,
        'rc4-40': fz.PDF_ENCRYPT_RC4_40,
    }
    alg = str(a.get('algorithm') or 'aes-256').lower()
    if alg not in ALGS:
        err('algorithm 写了 %s，只支持 aes-256 / aes-128 / rc4-128 / rc4-40' % alg)
        return

    doc = fz.open(src)
    if doc.needs_pass:
        if not doc.authenticate(str(a.get('old_password') or '')):
            doc.close()
            err('源文件已加密，old_password 不对或没给')
            return

    perm = fz.PDF_PERM_ACCESSIBILITY | fz.PDF_PERM_PRINT
    if a.get('allow_copy', True):
        perm |= fz.PDF_PERM_COPY
    if a.get('allow_modify', False):
        perm |= fz.PDF_PERM_MODIFY

    try:
        doc.save(dst, encryption=ALGS[alg],
                 user_pw=str(pw),
                 owner_pw=str(a.get('owner_password') or pw),
                 permissions=perm)
    except Exception as e:
        doc.close()
        err('加密失败（%s）：%s' % (alg, str(e)[:200]))
        return
    doc.close()

    chk = fz.open(dst)
    locked = bool(chk.needs_pass)
    chk.close()
    if not locked:
        err('加密后自检失败：文件未受密码保护，请反馈')
        return

    out(output=dst, bytes=os.path.getsize(dst), algorithm=alg, encrypted=True,
        hint='已加密并自检通过；打开需要密码，忘了无法恢复')


def cmd_decrypt(a):
    """PDF 解密/去密码。"""
    src = a.get('pdf')
    if not src or not os.path.exists(src):
        err('PDF not found: %s' % src)
    pw = a.get('password') or ''
    dst = a.get('out') or (os.path.splitext(src)[0] + '_unlocked.pdf')

    fz = _fitz()
    doc = fz.open(src)
    was = bool(doc.needs_pass)
    if was and not doc.authenticate(str(pw)):
        doc.close()
        err('密码不对，解不开')
        return
    doc.save(dst, encryption=fz.PDF_ENCRYPT_NONE, garbage=4, deflate=True)
    doc.close()

    chk = fz.open(dst)
    still = bool(chk.needs_pass)
    chk.close()
    if still:
        err('解密后自检失败：文件仍受保护，请反馈')
        return
    out(output=dst, bytes=os.path.getsize(dst), was_encrypted=was,
        hint=('已去除密码' if was else '源文件本来就没有密码，已另存一份'))


def cmd_optimize(a):
    """体积优化：字体子集化 + deflate + 可选 Ghostscript 压图。"""
    src = a.get('pdf')
    dst = a.get('out') or (os.path.splitext(src)[0] + '_opt.pdf')
    before = os.path.getsize(src)

    fz = _fitz()
    doc = open_pdf(src, 'optimize_pdf')
    steps = []
    if a.get('subset_fonts', True):
        try:
            doc.subset_fonts(verbose=False)
            steps.append('字体子集化')
        except Exception as e:
            steps.append('字体子集化跳过(%s)' % str(e)[:40])
    q = str(a.get('quality') or 'ebook')
    doc.save(dst, garbage=4, deflate=True, deflate_images=True,
             deflate_fonts=True, clean=True)
    doc.close()

    if a.get('gs_compress'):
        tmp = dst + '.gs.pdf'
        preset = {'screen': '/screen', 'ebook': '/ebook', 'printer': '/printer'}.get(q, '/ebook')
        r = subprocess.run(['gs', '-sDEVICE=pdfwrite', '-dCompatibilityLevel=1.7',
                            '-dPDFSETTINGS=' + preset, '-dNOPAUSE', '-dQUIET', '-dBATCH',
                            '-sOutputFile=' + tmp, dst],
                           capture_output=True, text=True, timeout=300)
        if r.returncode == 0 and os.path.exists(tmp):
            if os.path.getsize(tmp) < os.path.getsize(dst):
                os.replace(tmp, dst)
                steps.append('Ghostscript(' + preset.strip('/') + ')')
            else:
                os.remove(tmp)

    after = os.path.getsize(dst)
    out(output=dst, before=before, after=after, saved=before - after,
        ratio=('%.1f%%' % ((before - after) * 100.0 / before)) if before else '0%',
        steps=steps,
        hint=('已压缩' if after < before else '压不动了，原文件可能已经很紧凑'))


def cmd_importdoc(a):
    """docx / odt / html / xlsx -> Markdown。"""
    src = a.get('input') or a.get('src')
    if not src or not os.path.exists(src):
        err('file not found: %s' % src)
    dst = a.get('out') or (os.path.splitext(src)[0] + '.md')
    low = src.lower()

    if low.endswith(('.xlsx', '.xlsm')):
        try:
            import openpyxl
        except Exception:
            err('需要 openpyxl')
        wb = openpyxl.load_workbook(src, data_only=True)
        chunks = []
        for ws in wb.worksheets:
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue
            chunks.append('## ' + ws.title)
            head = rows[0]
            chunks.append('| ' + ' | '.join('' if c is None else str(c) for c in head) + ' |')
            chunks.append('|' + '---|' * len(head))
            for r in rows[1:]:
                chunks.append('| ' + ' | '.join('' if c is None else str(c) for c in r) + ' |')
            chunks.append('')
        md = chr(10).join(chunks)
    else:
        if low.endswith('.docx'):
            fmt = 'docx'
        elif low.endswith('.odt'):
            fmt = 'odt'
        else:
            fmt = 'html'
        r = subprocess.run(['pandoc', '-f', fmt, '-t', 'gfm', '--wrap=none', src],
                           capture_output=True, text=True, timeout=180)
        if r.returncode != 0:
            err('pandoc 转换失败：%s' % (r.stderr or '')[:300])
        md = r.stdout

    with open(dst, 'w', encoding='utf-8') as f:
        f.write(md)
    out(output=dst, bytes=os.path.getsize(dst), chars=len(md),
        preview=md[:200],
        hint='已转成 Markdown；再用 make_pdf(input_path=...) 出 PDF')


def cmd_batch(a):
    """批量生成：CSV/JSON + {{列名}} 模板，一次出多份 PDF。"""
    data_src = a.get('data')
    if not data_src or not os.path.exists(data_src):
        err('data not found: %s（CSV 或 JSON）' % data_src)
    tpl = a.get('template') or a.get('input')
    if not tpl or not os.path.exists(tpl):
        err('template not found: %s（含 {{列名}} 占位的 .md）' % tpl)
    dest = a.get('output_dir') or os.path.join(os.path.dirname(data_src), 'batch_out')
    os.makedirs(dest, exist_ok=True)

    if data_src.lower().endswith('.json'):
        obj = json.load(open(data_src, encoding='utf-8'))
        rows = obj if isinstance(obj, list) else [obj]
    else:
        import csv
        with open(data_src, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
    if not rows:
        err('data 是空的')

    tpl_txt = open(tpl, encoding='utf-8').read()
    ph = set(re.findall(r'\{\{\s*([\w\-.]+)\s*\}\}', tpl_txt))
    if not ph:
        err('template 里没有 {{列名}} 占位符，批不出来')
    cols = set(rows[0].keys())
    lack = sorted(ph - cols)
    if lack:
        err('template 用到但数据里没有的列：%s。数据实际列：%s'
            % (', '.join(lack), ', '.join(sorted(cols)[:12])))
        return

    if a.get('limit'):
        rows = rows[:int(a['limit'])]

    if a.get('name_from'):
        name_key = a['name_from']
    else:
        # 优先挑像"名字"的列，否则用第一列（不是按字母序瞎选）
        prefer = ('姓名', 'name', '标题', 'title', '学生', '员工', '编号', 'id')
        name_key = None
        for k in rows[0].keys():
            if any(p.lower() == k.lower() or p in k for p in prefer):
                name_key = k
                break
        if not name_key:
            name_key = list(rows[0].keys())[0]
    made = []
    fails = []
    for i, row in enumerate(rows):
        txt = tpl_txt
        for k in ph:
            txt = re.sub(r'\{\{\s*' + re.escape(k) + r'\s*\}\}', str(row.get(k, '')), txt)
        nm = str(row.get(name_key, '') or ('doc%03d' % (i + 1)))
        nm = re.sub(r'[\\/:*?"<>|\s]+', '_', nm)[:40] or ('doc%03d' % (i + 1))
        outp = os.path.join(dest, nm + '.pdf')
        tmpmd = os.path.join(dest, '_tmp_%03d.md' % i)
        with open(tmpmd, 'w', encoding='utf-8') as f:
            f.write(txt)
        arg = {k: v for k, v in a.items()
               if k not in ('data', 'template', 'output_dir', 'limit', 'name_from')}
        arg['md_file'] = tmpmd
        arg['out'] = outp
        if not arg.get('title'):
            arg['title'] = nm
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__), 'build',
                                json.dumps(arg, ensure_ascii=False)],
                               capture_output=True, text=True, timeout=300)
            j = json.loads((r.stdout or '{}').strip().split(chr(10))[0] or '{}')
            if j.get('success'):
                made.append(dict(row=i + 1, name=nm, path=outp, pages=j.get('pages')))
            else:
                fails.append(dict(row=i + 1, name=nm, error=str(j.get('error'))[:120]))
        except Exception as e:
            fails.append(dict(row=i + 1, name=nm, error=str(e)[:120]))
        finally:
            try:
                os.remove(tmpmd)
            except Exception:
                pass

    out(output_dir=dest, total=len(rows), made=len(made),
        failed=len(fails), files=made[:50], errors=fails[:20],
        hint=('全部成功' if not fails else '有 %d 份失败，看 errors' % len(fails)))


def cmd_fontcheck(a):
    """检查字体名是否在字体库里（含拼写建议）。"""
    want = a.get('font')
    if not want:
        err('font is required')
    faces, names = _all_faces(a)
    w0 = str(want).strip().lower()
    exact = [n for n in names if n.lower() == w0]
    if exact:
        out(font=exact[0], found=True, exact=True)
        return
    fam, ok = _resolve_family(want, faces, names)
    if ok:
        out(font=fam, found=True, exact=False,
            hint='字体库里有相近的「%s」，请确认拼写' % fam)
        return
    w = str(want).lower()[:4]
    near = [n for n in sorted(names) if w in n.lower()][:6]
    # 三元优先级原来写错了：near 非空时会把「字体库里没有」吞掉
    msg = '字体库里没有这一款。'
    if near:
        msg += '你是不是要：' + ' / '.join(near)
    out(font=want, found=False, suggestions=near, total=len(names), hint=msg)


def cmd_listfonts(a):
    """正向列举字体库里全部可用 family。
    
    以前只有「反向查」三件套（check_font_exists / match_font / check_font_coverage），
    AI 写 font_body / font_head 时只能猜名字。这里把 known_fonts() 的实测集合
    直接列出来，还能按关键词过滤、只看中文字体。
    """
    names = sorted(known_fonts(a))
    if not names:
        # typst fonts 不可用时退回 fontTools 扫字体目录
        try:
            _faces, _names = _all_faces(a)
            names = sorted(_names)
        except Exception:
            names = []
    if not names:
        err('字体库为空：typst fonts 和 fontTools 都没扫出字体。先调 pdf_selfcheck 看 typst 在不在')
    q = str(a.get("query") or a.get("filter") or "").strip().lower()
    cjk_only = str(a.get("cjk") or "").strip().lower() in ("1", "true", "yes", "on")
    cjk = []
    if cjk_only or str(a.get("show_cjk") or "").strip().lower() in ("1", "true", "yes", "on"):
        # 用 cmap 判中文：查有没有 U+4E2D「中」字形。
        # 不能看名字猜——实测 Hanuman 名字带 han 但只含拉丁字形。
        try:
            faces, _names = _all_faces(a)
            cjk = sorted({fam for fam, keys in faces if 0x4E2D in keys})
        except Exception:
            cjk = []
    if q:
        names = [n for n in names if q in n.lower()]
        cjk = [n for n in cjk if q in n.lower()]
    if cjk_only:
        names = list(cjk)
    out(total=len(names), fonts=names, cjk=cjk if cjk else None, cjk_count=len(cjk),
        query=q or None, hint="写 font_body / font_head 时从这里面挑，不要猜名字")



# 内置模板（开箱即用；preset 名直接引用，用户自建 preset 优先级更高）
# 一套模板 = theme + palette + style + 参数覆盖 + prompt（给 AI 的排版规则）
BUILTIN_TEMPLATES = {
    'kami': {
        'theme': 'report', 'palette': 'blue', 'style': 'kami',
        'params': {'font_body': 'Noto Serif CJK SC', 'font_head': 'Noto Serif CJK SC',
                   'margin': '24mm 22mm', 'base_size': '11pt', 'leading': '0.74em'},
        'prompt': 'Kami 式：暖米纸底 + 墨蓝一个强调色；标题与正文同一套衬线；'
                  'H1/H2 不画底条不画色条（纯字号层级）；表格只有横线；代码块无边框；'
                  '关键数字用无容器 statrow（大数字+小标签），不要卡片。',
    },
    'classic': {
        'theme': 'handout', 'palette': 'forest', 'style': 'classic',
        'params': {'base_size': '10.5pt', 'leading': '0.68em'},
        'prompt': '经典讲义：标题带浅底条 + 色条；表格全框 + 斑马纹；KPI 用卡片；'
                  '正文紧排，多用 side2 / side3 并排。',
    },
    'magazine': {
        'theme': 'editorial', 'palette': 'plum', 'style': 'magazine',
        'params': {'leading': '0.80em'},
        'prompt': '杂志稿：楷体标题 + 宋体正文；H2 下划线 + 色条；表格只有横线；'
                  '大页边距，图文混排，引用用 quietquote。',
    },
    'swiss': {
        'theme': 'minimal', 'palette': 'ink', 'style': 'swiss',
        'params': {},
        'prompt': '瑞士风：墨黑单一强调色；标题纯字号；无容器 KPI（statrow）；'
                  '表格只有横线；代码块无边框；大量留白。',
    },
    'dense': {
        'theme': 'handout', 'palette': 'ink', 'style': 'dense',
        'params': {'base_size': '10pt', 'leading': '0.68em', 'margin': '14mm 13mm'},
        'prompt': '密排速查：H1 带色条；能用 side3 / tasklist 就并排；'
                  '少留白，但不堆 callout（连续不超 2 个）。',
    },    'legacy': {
        'theme': 'legacy', 'palette': 'legacy_blue', 'style': 'classic',
        'params': {'font_body': 'Noto Serif CJK SC', 'font_head': 'Noto Sans CJK SC',
                   'margin': '22mm 20mm', 'base_size': '11pt', 'leading': '0.72em'},
        'prompt': '上一版默认排版：白底 + #2F5BEA 蓝头；宋体正文黑体标题；'
                  'H1 浅底条+色条、H2 下划线+色条；表格全框斑马纹、代码块有框灰底、KPI 卡片。',
    },

}


def find_template(key):
    """按模板名（忽略大小写）找内置模板"""
    if not key:
        return None
    k = str(key).strip().lower()
    return BUILTIN_TEMPLATES.get(k)


PRESETS_FILE = "/sdcard/Download/Operit/projects/ai-pdf/presets.json"


def _load_presets():
    """读预设方案。文件不存在/损坏就返回空列表（不报错）。"""
    try:
        with open(PRESETS_FILE, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        if isinstance(d, dict):
            d = d.get("presets") or []
        return [x for x in d if isinstance(x, dict) and x.get("name")]
    except Exception:
        return []


def _save_presets(items):
    os.makedirs(os.path.dirname(PRESETS_FILE), exist_ok=True)
    with open(PRESETS_FILE, "w", encoding="utf-8") as fh:
        json.dump({"presets": items}, fh, ensure_ascii=False, indent=2)


def find_preset(key):
    """按名字/别名找方案。key 忽略大小写与空白。"""
    if not key:
        return None
    k0 = str(key).strip().lower()
    for p in _load_presets():
        names = [str(p.get("name") or "")] + [str(x) for x in (p.get("aliases") or [])]
        if any(k0 == n.strip().lower() for n in names if n):
            return p
    return None


def cmd_presets(a):
    """预设方案：列/看/存/删。方案名可自定义，aliases 可写「方案一」「导数讲义」等。"""
    act = str(a.get("action") or "list").strip().lower()
    items = _load_presets()
    if act == "list":
        out(count=len(items), presets=[dict(name=p.get("name"), aliases=p.get("aliases") or [],
            params=p.get("params") or {}, prompt=p.get("prompt") or "", note=p.get("note") or "") for p in items])
    if act == "get":
        p = find_preset(a.get("name") or a.get("key"))
        if not p:
            err("没有名为 %r 的预设方案。先调 pdf_presets action=list 看有哪些" % (a.get("name") or a.get("key")))
        out(preset=p)
    if act == "delete":
        key = str(a.get("name") or a.get("key") or "").strip()
        n0 = len(items)
        items = [p for p in items if str(p.get("name")) != key]
        if len(items) == n0:
            err("没有名为 %r 的预设方案，未删除" % key)
        _save_presets(items)
        out(deleted=key, count=len(items))
    if act in ("save", "set", "add"):
        name = str(a.get("name") or "").strip()
        if not name:
            err("保存预设必须给 name")
        aliases = a.get("aliases")
        if isinstance(aliases, str):
            aliases = [x.strip() for x in aliases.split(",") if x.strip()]
        params = a.get("params") or {}
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                err("params 不是合法 JSON 对象")
        if not isinstance(params, dict):
            err("params 必须是 JSON对象（如 {\"theme\":\"handout\",\"palette\":\"ink\"}）")
        one = dict(name=name, aliases=[str(x) for x in (aliases or [])],
            params=params, prompt=str(a.get("prompt") or ""),
            note=str(a.get("note") or ""))
        items = [p for p in items if str(p.get("name")) != name]
        items.append(one)
        _save_presets(items)
        out(saved=one, count=len(items))
    err("action 只支持 list / get / save / delete，收到 %r" % act)


TABLE = {'xray': cmd_xray, 'lint': cmd_lint, 'fontcov': cmd_fontcov, 'matchfont': cmd_matchfont,
        'fontcheck': cmd_fontcheck, 'listfonts': cmd_listfonts, 'splitoutline': cmd_splitoutline,
        'stamp': cmd_stamp, 'encrypt': cmd_encrypt, 'decrypt': cmd_decrypt,
        'optimize': cmd_optimize, 'importdoc': cmd_importdoc, 'batch': cmd_batch,
        'build': cmd_build, 'preview': cmd_preview, 'info': cmd_info, 'merge': cmd_merge, 'split': cmd_split, 'extract': cmd_extract, 'edit': cmd_edit, 'rotate': cmd_rotate, 'text': cmd_text, 'img2pdf': cmd_img2pdf, 'selfcheck': cmd_selfcheck, 'presets': cmd_presets}


def main():
    if len(sys.argv) <2:
        err('usage: core.py <subcommand> [json args]')
    cmd = sys.argv[1]
    fn = TABLE.get(cmd)
    if not fn:
        err('unknown subcommand: %s' % cmd)
    a = {}
    if len(sys.argv) >2:
        try:
            a = json.loads(sys.argv[2])
        except Exception as e:
            err('bad json args: %s' % e)
    try:
        fn(a)
    except SystemExit:
        raise
    except Exception:
        err(traceback.format_exc())


if __name__ == '__main__':
    main()
