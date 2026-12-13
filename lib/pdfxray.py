# -*- coding: utf-8 -*-
"""pdf_xray 原型：把 PDF 一页解析成 AI 能直读的结构（不依赖识图）。

三条数据源，缺一不可：
  1. get_bboxlog()  —— 唯一能看见 fill-shade（渐变/pattern 填充）的接口。
                       get_drawings()/get_cdrawings() 都漏掉它，
                       实测 slide 章节页的满屏渐变在 drawings 里是 0 条。
  2. get_drawings() —— 实色块的精确颜色（bboxlog 只给 bbox，不给填色）。
  3. get_text('dict') —— 文字、字号、字体、精确 bbox。

输出两段：
  [布局] 字符画：形状用边框字符，文字用真字叠上去（坐标就是真实坐标）
  [元素] 逐条列出：类型 rect=(x0,y0,x1,y1) mm 尺寸 颜色 字号 文字
"""


# ────────────────────────────────────────────────────────────────────────
# 附：collage / 排版参数的反直觉陷阱（完整版）
# 
# 这些都是在真实项目里踩过、且「看起来应该对但就是不对」的。工具描述里
# 只留了要点，完整原因与实测数据存档在这里，改代码前先读。
# 
# 【1】alpha 是「透明度百分比」不是不透明度
#     实现：transparentize(100 - alpha)
#     所以 alpha=0 完全不透明，alpha=100 完全透明。
#     坑：写 alpha=20 想要一层淡淡的底，实际得到 80% 不透明的浓色板。
#     例外：fx noise 的 alpha 是浓度 0~1，与上面语义不同。
# 
# 【2】dot / ring 的 size 是半径，不是直径
#     实现：circle(radius: size)
#     坑：想画直径 26mm 的圆写 26，实际画出 52mm，直接把旁边文字盖住。
#         这是本项目里发生过两次的错（2026-11-25）。
# 
# 【3】img 带 shape= 时，PDF 里的图像对象是「裁切前」尺寸
#     实现：SVG <image fit:cover> 放大填满 → <clipPath> 裁掉溢出
#     实测（A4，2026-11-25，模板：km vtext）：
#         声明 182x70mm  → get_image_info() 报 182x121.5mm
#         声明 86x86mm   → 报 86x86mm（这个方向没溢出，所以一致）
#         声明 84x162mm  → 报 84x162mm（同上）
#     结论：只有「需要 fit:cover 放大」的那一维会失真。
#     影响：显示正常，但拿图像 bbox 判「图压字」会满屏误报。
#     另：get_drawings() 里看不到 clip（实测 0 条带 clip 的对象），
#          get_bboxlog() 里也没有 clip 类型，所以无法从这两个接口恢复可见区域。
#         曾尝试解析内容流的 W 操作符，但正则会把前面绘制的无关坐标也扫进来，
#         算出 w=28337 这种垃圾框。此路不通，已放弃。
# 
# 【4】文字压在照片上时必须给 bg= 指定真实底色
#     根因：_auto_fg() 默认按「画布底色」算亮度选字色，不知道这一层压的是什么。
#     坑：白画布 → 选黑字 → 但字下面是雪山 → 完全看不见。
#     正确：vtext / text 写 bg=1E3A5F 这类真实平均色。
# 
# 【5】vtext 的内容不能套 #text(...)
#     实测（A/B/C/D 四组对照）：套了就退化成横排，PDF 里 x 坐标恒定、y 递增。
#     正确：样式全走参数（size= / gap= / color= / font=），内容放纯文本。
# 
# 【6】vtext 分列是按高度连续排的，不做均衡分配
#     实现：basho 的 tate 连续排，排满一列高度就换下一列。
#     坑：写 3 列但字数只够 2.5 列，第三列只有几个字，看起来像 bug。
#     正确：字数 ≈ (h / 行高) * cols，宁少勿多。
# 
# 【7】中文字体没有 italic 变体
#     实测：font="Noto Serif CJK SC" + style:"italic" → PDF 字体名仍是
#          NotoSerifCJKsc-Regular，字形一点没斜（静默失效）。
#          Source Han Serif SC 同理。
#     正确：用 #skew(ax: -12deg) 做伪斜体，对应参数 skew=12。
# 
# 【8】font= 写的是字族名，不是文件名
#     正确：Great_Vibes / Cormorant_Garamond / MiSans_Heavy / Pinyon_Script
#     错误：CormorantGaramond_400i（把字重/斜体写进名字，找不到会静默回退）
#     字重走 weight=bold，斜体走 skew=。
#     实测可用花体（按饱满度排序）：Great Vibes > Pinyon Script > Alex Brush
#                                     > Italianno > Parisienne
# 
# 【9】bg= 的角色名只认八种
#     deep / mid / veil / soft / pale / paper / ink / accent
#     前提：collage 参数里给了 palette_from=基色。
#     坑：写别的名字会被 _colx 当无效色丢掉，整页变白。
# 
# 【10】画布超过版心会整块 #scale，连字号一起缩
#      A4=210x297，A5=148x210。
#      margin=0mm 时画布写纸张尺寸；有边距时写版心尺寸。
# 
# 【11】图层顺序 = 代码顺序，后写的盖前面的。
# 
# 【12】block 高度由内容自动撑开，不是写死的
#      坑：算好 y=46 高 50 的块，下一个元素按 y=96 摆，实际中间空出一大块。
#      正确：用 pdf_xray 量 block 的真实 bbox 再定后面的坐标。
# 
# 【13】参考图里「深色字压浅色条」的效果怎么做
#      不要用「白字压图 + 硬调蒙版」，那样对比度靠手感，还容易出硬边。
#      正确：先一层 block 做浅色半透明竖条（fill=F6FAFD alpha=70~80），
#            再在上面放深墨字。对比度天然足够，也没有蒙版边缘。
# 
# 【14】关于「文字看不看得清」这件事
#      本工具的 image_over_text 判据判的是「图有没有压字」，但白字压图是
#      合法设计——实测一份正常版式被报 27 处。反过来它又漏报：宽度超页宽
#      85% 的失控图被 _is_bg 豁免，压住标题报 0 条。
#      曾尝试改成「渲染后采样像素算 WCAG 对比度」，试了 7 个版本全部失败：
#        · 取字内单点 → 落在笔画上，得到前景色自己（对比 1.0）
#        · 取 bbox 外廓环带 → 跨到块外浅底，深蓝块上的白字被算成 2.2:1
#        · 取 bbox 内众数 → 大字号笔画占 35.7%，众数被吃掉
#        · 用 RGB 距离剔过渡色 → 抗锯齿色距离 168，剔不掉
#        · 用亮度差剔 → 小字采样点太少（单字 144 个），仍不稳定
#      结论：稳定实现需要先做文字/底色分离（例如形态学腐蚀），成本远超收益。
#      现状：保持原判据，在 pdf_lint 描述里明确声明「查不出对比度」。
# ────────────────────────────────────────────────────────────────────────
# 
import pymupdf
import unicodedata


def _mm2pt(v):
    return v * 72.0 / 25.4


def _hex(rgb):
    if not rgb or len(rgb) < 3:
        return None
    return '#%02X%02X%02X' % tuple(max(0, min(255, int(round(c * 255)))) for c in rgb[:3])


def _page_size_mm(p):
    return p.rect.width * 25.4 / 72.0, p.rect.height * 25.4 / 72.0


def collect(p):
    """收集一页的全部元素，返回 (shapes, texts, page_w, page_h)。

    形状来源必须是 get_drawings() 而不是只用 get_bboxlog()：
    bboxlog 只给 bbox 不给描边颜色，导致「独立描边框」（type='s'）拿不到
    stroke 值，cross_border 判据直接失效（实测 cert 边框就因此漏掉）。
    另外 get_drawings() 看不见 pattern/shading 填充，所以 shade 仍靠 bboxlog 补。
    """
    r = p.rect
    shapes = []

    # --- 主来源：get_drawings()，它带 fill / color / type，几何也准 ---
    seen = set()
    for d in p.get_drawings():
        rr = d.get('rect')
        if rr is None or rr.is_empty:
            continue
        t = d.get('type')
        kind = 'fill' if t in ('f', 'fs') else ('stroke' if t == 's' else 'stroke')
        key = (round(rr.x0, 1), round(rr.y0, 1), round(rr.x1, 1), round(rr.y1, 1), kind)
        if key in seen:
            continue
        seen.add(key)
        shapes.append({
            'kind': kind,
            'rect': rr,
            'fill': _hex(d.get('fill')) if t in ('f', 'fs') else None,
            'stroke': _hex(d.get('color')) if t in ('s', 'fs') else None,
            'straight': (d.get('items') and len(d['items']) ==1 and d['items'][0][0] == 'l'),
        })

    # --- 补漏：get_bboxlog() 能看见 shading/pattern，drawings 看不见 ---
    for kind, bb in p.get_bboxlog():
        if kind in ('fill-shade', 'stroke-shade'):
            shapes.append({'kind': 'shade',
                           'rect': pymupdf.Rect(0, 0, r.width, r.height),
                           'fill': None, 'stroke': None,
                           'note': '渐变/图案填充（整页铺底）'})

    # --- 文字 ---
    texts = []
    for b in p.get_text('dict')['blocks']:
        if b['type'] != 0:
            continue
        for ln in b['lines']:
            for sp in ln['spans']:
                t = sp['text']
                if not t.strip():
                    continue
                texts.append({
                    'text': t,
                    'rect': pymupdf.Rect(*sp['bbox']),
                    'size': sp['size'],
                    'font': sp['font'],
                    'color': _hex(_rgb_from_int(sp.get('color', 0))),
                })
    return shapes, texts, r.width, r.height


def _rgb_from_int(v):
    if not isinstance(v, int):
        return None
    return (((v >> 16) & 255) / 255.0, ((v >> 8) & 255) / 255.0, (v & 255) / 255.0)


def _cw(ch):
    """终端列宽：全角/宽字符占 2 列，其余 1 列（emoji 也算 2）。
    不区分的话中文会挤掉后面一半，字符画整体错位。"""
    if unicodedata.east_asian_width(ch) in ('W', 'F'):
        return 2
    return 1


def _overlaps(a, b):
    """两个元素是否真的重叠（有面积交集，不是仅仅贴边）。"""
    x = min(a.x1, b.x1) - max(a.x0, b.x0)
    y = min(a.y1, b.y1) - max(a.y0, b.y0)
    return x > 0.5 and y > 0.5


# 位图在字符画里的亮度档：从暗到亮。用 block 字符比 ASCII 密度梯度更稳——
# 不同终端里 # % 的密度差异很大，块字符相对均匀。
_IMG_RAMP = "▓▒░"   # ▓ ▒ ░
# 位图边框/填充标记。不能用 #：Markdown 渲染时会被当标题。用 ! 醒目且安全。
_IMG_CH = "!"


def _img_luma(p, rect, nx, ny):
    """把 rect 这块区域渲染成 nx×ny 的灰度网格，返回 [row][col] 亮度 0~255。
    用渲染而不是读原始像素：PDF 里可能是 inline image、JPX、带 SMask、
    或经过 transform 缩放，直接读 XObject 像素经常拿不到（实测 get_images 返回 0）。
    渲染走的是最终显示结果，任何编码都能拿到。实测 2ms/张。
    """
    nx = max(1, int(nx))
    ny = max(1, int(ny))
    w = max(rect.width, 0.01)
    h = max(rect.height, 0.01)
    m = pymupdf.Matrix(nx / w, ny / h)
    try:
        pix = p.get_pixmap(matrix=m, clip=rect, colorspace=pymupdf.csGRAY)
    except Exception:
        return None
    if not pix.width or not pix.height:
        return None
    s = pix.samples
    st = pix.stride
    grid = []
    for y in range(min(ny, pix.height)):
        row = []
        base = y * st
        for x in range(min(nx, pix.width)):
            row.append(s[base + x] if base + x < len(s) else 255)
        grid.append(row)
    return grid


# 位图分档数（含最亮档）
_IMG_BANDS = 3


def _img_cell(lum, lo, hi):
    """单格亮度 → 字符。lo/hi 是这张图自身的亮度范围。

    必须用「图内相对亮度」而不是绝对阈值：实测一张平均亮度 239 的浅色照片，
    用绝对阈值（>=200 就归最亮档）会被整张归成同一个字符，看不出任何内容。
    按图内 min~max 归一化，才能保证暗部/亮部都有区分度。
    """
    span = max(1.0, float(hi - lo))
    v = (lum - lo) / span                      # 0=最暗 1=最亮
    k = int(v * _IMG_BANDS)
    if k < 0:
        k = 0
    if k >= _IMG_BANDS:
        k = _IMG_BANDS - 1
    return _IMG_RAMP[k]


def art(p, cols=72):
    """字符画：形状画框，文字叠真字。全角字符按 2 列占位。"""
    shapes, texts, pw, ph = collect(p)
    rows = max(8, int(round(cols * (ph / pw) * 0.5)))
    g = [[' '] * cols for _ in range(rows)]
    sw, sh = pw / cols, ph / rows

    def put(x, y, ch):
        if 0 <= y < rows and 0 <= x < cols:
            g[y][x] = ch

    def put_text(x, y, s, limit=None):
        for ch in s:
            w = _cw(ch)
            if x + w > (limit if limit is not None else cols):
                break
            if 0 <= y < rows and 0 <= x < cols:
                g[y][x] = ch
                if w == 2 and x + 1 < cols:
                    g[y][x + 1] = ''      # 占位，不覆盖
            x += w

    # 位图占用的格子：后面的形状不能覆盖，否则整页 shade 的填充字符会把
    # 位图梯度吃掉（实测一份整页照片被画成一片 . 和 *）。
    img_cells = set()

    def box(rr, edge, fillch=None):
        x0 = max(0, int(rr.x0 / sw)); x1 = min(cols - 1, int(rr.x1 / sw))
        y0 = max(0, int(rr.y0 / sh)); y1 = min(rows - 1, int(rr.y1 / sh))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if (y, x) in img_cells:
                    continue
                if y in (y0, y1) or x in (x0, x1):
                    if g[y][x] == ' ':
                        g[y][x] = edge
                elif fillch and g[y][x] == ' ':
                    g[y][x] = fillch

    # ── 位图：必须画在形状之前，否则会被整页渐变底色（shade 铺满全页）盖掉。
    # 原来 art() 只画 shapes + texts，位图完全不可见：实测一份带 3D 分子图的
    # PDF，字符画里那块 68x68pt 区域是空白；整页照片拼贴则被 shade 画成一整片
    # "*" 和 "."，看不出是图，也无法与渐变区分。
    try:
        _infos = p.get_image_info()
    except Exception:
        _infos = []
    _imgs = []
    for _ii in _infos:
        _r = pymupdf.Rect(_ii['bbox'])
        if _r.is_empty or _r.width < 2 or _r.height < 2:
            continue
        _imgs.append((_r, _ii))
    # 同一张图会被 PyMuPDF 重复报（实测一张报 4 次），按几何去重
    _uniq = []
    for _r, _ii in _imgs:
        if any(abs(_r.x0 - u.x0) < 0.5 and abs(_r.y0 - u.y0) < 0.5
               and abs(_r.width - u.width) < 0.5 and abs(_r.height - u.height) < 0.5
               for u, _ in _uniq):
            continue
        _uniq.append((_r, _ii))
    for _idx, (_r, _ii) in enumerate(_uniq):
        _x0 = max(0, int(_r.x0 / sw)); _x1 = min(cols - 1, int(_r.x1 / sw))
        _y0 = max(0, int(_r.y0 / sh)); _y1 = min(rows - 1, int(_r.y1 / sh))
        if _x1 < _x0 or _y1 < _y0:
            continue
        _cw_ = _x1 - _x0 + 1
        _ch_ = _y1 - _y0 + 1
        _area = _r.width * _r.height / max(1.0, pw * ph)
        # 大图内部用亮度梯度，小图（<3x3 格）直接实心
        _style = "ramp" if (_cw_ >= 3 and _ch_ >= 3 and _area >= 0.02) else "solid"
        _grid = _img_luma(p, _r, _cw_, _ch_) if _style == "ramp" else None
        _lo = _hi = None
        if _grid:
            _flat = [v for row in _grid for v in row]
            if _flat:
                _lo = min(_flat)
                _hi = max(_flat)
        for _yy in range(_y0, _y1 + 1):
            for _xx in range(_x0, _x1 + 1):
                img_cells.add((_yy, _xx))
                _edge = (_yy in (_y0, _y1)) or (_xx in (_x0, _x1))
                if _edge:
                    g[_yy][_xx] = _IMG_CH
                elif _grid is not None:
                    _gy = _yy - _y0
                    _gx = _xx - _x0
                    if _gy < len(_grid) and _gx < len(_grid[_gy]):
                        g[_yy][_xx] = _img_cell(_grid[_gy][_gx], _lo, _hi)
                    else:
                        g[_yy][_xx] = _IMG_CH
                else:
                    g[_yy][_xx] = _IMG_CH
        # 中心打序号，多图时能对上元素清单
        _mx = (_x0 + _x1) // 2
        _my = (_y0 + _y1) // 2
        _tag = "%d" % (_idx + 1)
        if _cw_ >= len(_tag) + 2 and _ch_ >= 3:
            _tx = _mx - len(_tag) // 2
            for _k, _c in enumerate(_tag):
                if 0 <= _tx + _k < cols and 0 <= _my < rows:
                    g[_my][_tx + _k] = _c

    # 大块先画，小块后画，避免小卡片被整页底色盖掉轮廓
    for s in sorted(shapes, key=lambda s: -(s['rect'].width * s['rect'].height)):
        if s['kind'] == 'shade':
            box(s['rect'], '*', '.')
        elif s['kind'] == 'fill':
            box(s['rect'], '=', '.')
        else:
            box(s['rect'], '+')

    for t in texts:
        cx = int(t['rect'].x0 / sw)
        cy = int(t['rect'].y0 / sh)
        # 不越过自己 span 的右边界，否则会盖掉右侧元素
        lim = int(t['rect'].x1 / sw) + 1
        put_text(cx, cy, t['text'], limit=min(cols, lim))

    return '\n'.join(''.join(r0) for r0 in g)


def _luma(hexcolor):
    """#RRGGBB → 0~255 亮度（BT.601 权重）。解析失败返回 None。"""
    if not hexcolor or len(hexcolor) != 7 or not hexcolor.startswith("#"):
        return None
    try:
        r = int(hexcolor[1:3], 16)
        g = int(hexcolor[3:5], 16)
        b = int(hexcolor[5:7], 16)
    except ValueError:
        return None
    return (r * 299 + g * 587 + b * 114) // 1000


def effects(p):
    """识别页面上的视觉特效，返回 [{kind, rect, detail}]。

    每种特效在 PDF 里有确定特征，全部实测确认（_fx2.pdf）：

      阴影 shadow   两个错位填充块，一块是深色偏移层（typst 的 shadowed 是
                    下方垫一层 tint 块）。实测 D5D6D5 与 FFFFFF 只差 y 2.5pt，
                    且深块右下各多 1.5pt。
      磨砂 frost    填充 opacity < 1 + 白色描边。实测 fill=EDF3F9 fo=0.878
                    stroke=FFFFFF so=1.0。
      泛光 glow     描边 opacity 很低（0.1~0.4）→ 半透明外圈。实测
                    stroke=2F5BE9 so=0.18。
      渐变 gradient fill-shade 出现（bboxlog 独有），常伴随一条高光条
                    fill_opacity≈0.55。
      噪点 noise    内嵌 raster image（PNG）。实测 1200x440 png。
      曲线/波浪     stroke-path，且 dashes 为空、无填色。
    """
    out = []
    shapes, texts, pw, ph = collect(p)

    fills = [s for s in shapes if s['kind'] == 'fill']
    strokes = [s for s in shapes if s['kind'] == 'stroke']

    # --- 噪点 / 任何栅格图 ---
    # 用 get_image_info() 而不是 get_images()：前者是「每次放置」，后者是去重后的 XObject。
    # 实测同一张图放两次，get_images 只回 1 个，用它会漏报；旧实现还固定取第一个
    # fill-image 的 bbox，所有图片都报成同一位置。
    for _ii in p.get_image_info():
        _r = pymupdf.Rect(_ii['bbox'])
        _w, _h = _ii.get('width', 0), _ii.get('height', 0)
        _ext = _ii.get('cs-name', '?')
        out.append({'kind': 'image', 'rect': _r,
                    'detail': '内嵌位图 %dx%d %s（噪点纹理/栅格化磨砂多为此类）' % (_w, _h, _ext)})

    # --- 阴影：恰好两个近似同尺寸的块，一个大一圈 ---
    # 实测 typst 的 shadowed 是「外扩一圈的底色块」+「卡片块」，两者宽高
    # 只差 spread/depth（典型 0.6~2.5pt），且左下同起点。
    #
    # ★ 不能只看几何！球体渐变着色（#mol 的球、#atom 的电子层）在 PDF 里是
    #   几十个同心圆，每层只小 0.3pt、x0/y0 同步微移，会完全命中「大一圈 +
    #   左下近似同点」。实测一个分子模型被报 255 条假 shadow。
    #   真正的判据是「数量」：投影恰好一对，渐变是 N 个嵌套层。
    #   所以先把所有「像外扩块」的候选按外接矩形聚类，簇内元素 >4 的判为
    #   渐变/分层着色，不报 shadow。
    _cand = []
    for a in fills:
        ra = a['rect']
        for b in fills:
            if a is b:
                continue
            rb = b['rect']
            dw = ra.width - rb.width
            dh = ra.height - rb.height
            if not (0.4 < dw <= 16 and 0.4 < dh <= 16):
                continue
            # 尺寸下限：投影是给「卡片/块」加的，外扩层至少要 8pt 见方。
            # 实测残留假阳性都是 1.6~2.1pt 的小球体渐变（分子里的 H 原子），
            # 那么小的东西不会带投影。
            if ra.width < 8 or ra.height < 8:
                continue
            # 外扩块应该左下同起点、右下更大
            if abs(ra.x0 - rb.x0) > 1.5 or abs(ra.y0 - rb.y0) > 1.5:
                continue
            # 同尺寸比例：真投影两块尺寸接近（面积比 >0.55）；
            # 球体渐变的同心圆从大到小差很多，外圈比内圈大好几倍
            _aa = max(1.0, ra.width * ra.height)
            _ab = max(1.0, rb.width * rb.height)
            if min(_aa, _ab) / max(_aa, _ab) < 0.55:
                continue
            # 颜色判据：真投影的「外扩层」是阴影，必须比卡片层暗。
            # 实测残留假阳性里最常见的是「两块同色」（球体边缘同色环），
            # 同色不可能是投影——投影就是靠暗色偏移层做出来的。
            _la = _luma(a['fill'])
            _lb = _luma(b['fill'])
            if _la is None or _lb is None:
                continue
            # ── 几何判据：真投影与外扩块的左上角完全重合 ──
            # 实测（2026-12-13，60mm 球体 vs shadowed 卡片）：
            #   真投影  dx0= 0.000  dy0= 0.000   ← 精确重合
            #   球体层  dx0=-0.214  dy0=-0.214
            #           dx0=-0.321  dy0=-0.321  ← 同步内缩，且是负值
            # 同心圆的 x0/y0 一起往内退（负），投影完全不动。
            # 只靠亮度挡不住：大球相邻层实测差 12~25 级，小球才 3 级。
            _dx0 = ra.x0 - rb.x0
            _dy0 = ra.y0 - rb.y0
            if abs(_dx0) > 0.12 or abs(_dy0) > 0.12:
                continue                 # 左上角没对齐 → 同心层，不是投影
            # 亮度：投影层必须比卡片层暗（只要暗就行，几何判据已经拦干净）
            if _la >= _lb:
                continue
                continue
            _cand.append((ra, rb, dw, dh, a['fill'], b['fill']))

    # 按「外扩块」的位置聚类：同一个球/同一张卡的所有候选会落在同一小区域
    _groups = []
    for _c in _cand:
        _r = _c[0]
        for _g in _groups:
            _gr = _g[0][0]
            if abs(_r.x0 - _gr.x0) < 3 and abs(_r.y0 - _gr.y0) < 3                     and abs(_r.width - _gr.width) < 3:
                _g.append(_c)
                break
        else:
            _groups.append([_c])

    for _g in _groups:
        # 一层渐变/分层着色会凑出 >4 个候选；真投影只有 1 个
        if len(_g) > 4:
            continue
        ra, rb, dw, dh, fa, fb = _g[0]
        out.append({'kind': 'shadow', 'rect': ra,
                    'detail': '投影层外扩 %.1f×%.1fpt  阴影色=%s 卡色=%s'
                              % (dw, dh, fa, fb)})

    # --- 磨砂 / 泛光：靠 opacity 判 ---
    for d in p.get_drawings():
        rr = d.get('rect')
        if rr is None or rr.is_empty:
            continue
        fo = d.get('fill_opacity')
        so = d.get('stroke_opacity')
        if fo is not None and 0.05 < fo < 0.95 and d.get('fill'):
            out.append({'kind': 'translucent_fill', 'rect': rr,
                        'detail': '半透明填充 opacity=%.2f 色=%s（磨砂/叠层）'
                                  % (fo, _hex(d.get('fill')))})
        if so is not None and 0.05 < so < 0.95 and d.get('color'):
            out.append({'kind': 'glow', 'rect': rr,
                        'detail': '低透明度描边 opacity=%.2f 色=%s（泛光外圈）'
                                  % (so, _hex(d.get('color')))})

    # --- 渐变：bboxlog 的 fill-shade ---
    n_shade = sum(1 for k, _ in p.get_bboxlog() if k == 'fill-shade')
    if n_shade:
        out.append({'kind': 'gradient', 'rect': pymupdf.Rect(0, 0, pw, ph),
                    'detail': 'shading 填充 %d 处（线性/径向渐变）' % n_shade})

    # --- 曲线/波浪：细长描边路径（不是卡片边框）---
    # 卡片边框虽然也是 stroke，但它是「填充块的描边」，宽高比正常；
    # 真正的 curve/wave 是高度很小(<=30pt)、宽度很大(>=120pt)的开放路径。
    # 实测 curve 的 svg 高度约 70 用户单位缩放到 ~30pt，波浪线更扁。
    for s in strokes:
        r = s['rect']
        if r.width >= 120 and r.height <= 30 and s.get('stroke'):
            dash = None
            for d in p.get_drawings():
                if d.get('type') in ('s', 'fs') and d.get('rect') and \
                        abs(d['rect'].x0 - r.x0) < 0.6 and abs(d['rect'].y0 - r.y0) < 0.6:
                    dash = d.get('dashes')
                    break
            out.append({'kind': 'curve', 'rect': r,
                        'detail': '细长描边路径 %s  %.0f×%.0fpt  dash=%s（曲线/波浪/装饰线）'
                                  % (s['stroke'], r.width, r.height, dash)})

    return out


def anomalies(p, tol=1.0):
    """判据式检查：不需要看图就能报出的确定性问题。

    只报「有明确判据」的问题，不猜美观：
      - cross_border  文字跨越形状边框（压穿/压线的数学定义）
      - overlap       两个文字块真正重叠（不是贴边）
      - out_of_page   元素超出页面可打印区域
      - empty_page    整页没有任何文字
      - tofu          字体缺字形

    cross_border 是本文件最有价值的一条。实测证据：
      _vis.pdf 里 `工程师` 的 bbox=(170,368,202,379)，而 cert 证书框底边 y=370，
      文字横跨 368→379 正好压在边框线上，渲染出来就是边框从字中间穿过。
      人眼看图能发现"压穿"，但说不出压在哪、压了多少；这里给的是坐标和 pt 数。
    """
    shapes, texts, pw, ph = collect(p)
    out = []

    # 收集填充区（用来判断文字是否被完整包住）
    fill_rects = [s['rect'] for s in shapes if s['kind'] == 'fill']
    #线不是框：cetz/手绘线的 stroke也有 rect，当框用会误报。
    #实测：球棍模型的键被当成边框，元素符号被判「压穿」10处噪声。
    #判据：宽高都 >=9pt且长宽比 <=6才当框（<9pt 的小圈是图形元素，比如 atomic 电子圈）。
    def _is_frame(s):
        if s.get('straight'):
            return False
        r = s['rect']
        if r.width <9 or r.height <9:
            return False
        return max(r.width, r.height) / max(1e-6, min(r.width, r.height)) <=6
    border_rects = [(s['rect'], s.get('stroke')) for s in shapes
        if s['kind'] in ('stroke', 'fill') and s.get('stroke')
        and _is_frame(s)]
    #容器判据：框内至少有一个文字中心，才拿它判跨框。
    #纯图形（圆/多边形/弧）框内没有文字，不当容器——否则图上的点标签（A/B/C）会被判「压穿」。
    _tc = [((t['rect'].x0 + t['rect'].x1) /2, (t['rect'].y0 + t['rect'].y1) /2) for t in texts]
    border_rects = [(r, sc) for r, sc in border_rects
                    if any(r.x0 <= cx <= r.x1 and r.y0 <= cy <= r.y1 for cx, cy in _tc)]

    def contained_in_any(r):
        for fr in fill_rects:
            if (r.x0 >= fr.x0 - tol and r.x1 <= fr.x1 + tol
                    and r.y0 >= fr.y0 - tol and r.y1 <= fr.y1 + tol):
                return True
        return False

    # 1) 跨越边框 = 与描边框相交 + 不被任何填充区完整包住
    for t in texts:
        tr = t['rect']
        if contained_in_any(tr):
            continue
        for br, _sc in border_rects:
            ix = min(tr.x1, br.x1) - max(tr.x0, br.x0)
            iy = min(tr.y1, br.y1) - max(tr.y0, br.y0)
            if ix > tol and iy > tol:
                inside = (tr.x0 >= br.x0 - tol and tr.x1 <= br.x1 + tol
                          and tr.y0 >= br.y0 - tol and tr.y1 <= br.y1 + tol)
                if not inside:
                    out.append(('cross_border', tr,
                                '文字跨越边框 %.1fpt：%r  bbox=(%.1f,%.1f,%.1f,%.1f) 框=(%.1f,%.1f,%.1f,%.1f)'
                                % (iy, t['text'][:20], tr.x0, tr.y0, tr.x1, tr.y1,
                                   br.x0, br.y0, br.x1, br.y1)))
                break

    # 2) 豆腐块
    for t in texts:
        if '\ufffd' in t['text']:
            out.append(('tofu', t['rect'], '文字含替换符，字体缺字形：%r' % t['text'][:30]))

    # 2.5) 图像压字：fx gradient / noise / 二维码等会以 image 形式插入，
    #      它们不在 get_drawings() 里（在 get_image_info()），原来完全没查，
    #      导致「渐变图高 177pt 压住下一个标题」这种严重重叠报 0 条。
    try:
        _raw_imgs = [pymupdf.Rect(i['bbox']) for i in p.get_image_info()]
    except Exception:
        _raw_imgs = []
    # PyMuPDF 对同一张图会重复返回多条（实测一张图报 4 次），先按几何去重，
    # 否则图像两两比对会变成 N×N 的重复噪音，把真正的 image_over_text 淹掉。
    imgs = []
    _bgs = []   # 背景级大图单独放，不参与重叠判定
    for _r in _raw_imgs:
        if not any(abs(_r.x0 - x.x0) < 0.5 and abs(_r.y0 - x.y0) < 0.5
                   and abs(_r.width - x.width) < 0.5 and abs(_r.height - x.height) < 0.5
                   for x in imgs + _bgs):
            if _r.width >= pw * 0.85 or _r.height >= ph * 0.85:
                _bgs.append(_r)
            else:
                imgs.append(_r)
    for ir in imgs:
        for t in texts:
            tr = t['rect']
            ox = min(tr.x1, ir.x1) - max(tr.x0, ir.x0)
            oy = min(tr.y1, ir.y1) - max(tr.y0, ir.y0)
            if not (ox > 2.0 and oy > 2.0):
                continue
            inside = (tr.x0 >= ir.x0 - 1 and tr.x1 <= ir.x1 + 1
                      and tr.y0 >= ir.y0 - 1 and tr.y1 <= ir.y1 + 1)
            if inside:
                # 完全在图内，两种可能：
                #  a) 背景图（铺满整页）上的文字 —— 设计如此，正常
                #  b) 局部小图被撑高、压住了下面别的内容 —— 真 bug
                # 区分方式：图片面积是否接近整页。
                _page_area = max(1.0, pw * ph)
                # 背景图判据：任一维度达页面 85% 以上就认为是铺底图
                # （Typst 背景图 + fit:cover 常会超出页面，不能只看面积）
                _is_bg = ((ir.width * ir.height) > _page_area * 0.5
                          or ir.width >= pw * 0.85
                          or ir.height >= ph * 0.85)
                if not _is_bg and ir.height > 230:
                    out.append(('image_over_text', tr,
                                '文字被超高图像覆盖（图高 %.0fpt，疑似溢出容器）：%r'
                                % (ir.height, t['text'][:20])))
                continue
            _is_bg2 = (ir.width >= pw * 0.85 or ir.height >= ph * 0.85)
            if _is_bg2:
                continue
            # meander-style text wrap puts the last glyph exactly on the
            # obstacle edge (measured: ink stops 0.1pt from the image).
            # That is the intended wrap behaviour, not overlap: the glyph box
            # is wider than its ink, so a sub-half-character overlap is fine.
            # Only report when the overlap exceeds half a character cell.
            _sz = float(t.get("size") or 0) or 11.0
            if ox < _sz:
                continue
            out.append(('image_over_text', tr,
                        '图像压住文字 %.1fpt 高：%r  bbox y=%.1f~%.1f 图 y=%.1f~%.1f'
                        % (oy, t['text'][:20], tr.y0, tr.y1, ir.y0, ir.y1)))

    # 2.6) 图像互相重叠
    # 不能用 get_image_info() 的 bbox 直接判重叠：Typst 的 fit:"cover" 会
    # 把图按原图比例放大再 clip，PDF 里的图像对象是放大后的尺寸
    # （实测声明 54mm、实际报 90.6mm），拿它判重叠必然满屏误报。
    # 只在「两张图几乎完全重合」时才报（真的是重复放置）。
    _pr = pymupdf.Rect(0, 0, pw, ph)
    for i in range(len(imgs)):
        for j in range(i + 1, len(imgs)):
            a, b = imgs[i], imgs[j]
            ca = a & _pr
            cb = b & _pr
            if ca.is_empty or cb.is_empty:
                continue
            if abs(ca.x0 - cb.x0) < 1.0 and abs(ca.y0 - cb.y0) < 1.0 \
                    and abs(ca.width - cb.width) < 1.0 and abs(ca.height - cb.height) < 1.0:
                continue
            ox = min(ca.x1, cb.x1) - max(ca.x0, cb.x0)
            oy = min(ca.y1, cb.y1) - max(ca.y0, cb.y0)
            if ox <= 0 or oy <= 0:
                continue
            # 只有「重叠面积占较大那张的 80% 以上」才算重复放置
            _ar = min(ca.width * ca.height, cb.width * cb.height)
            if _ar > 0 and (ox * oy) / _ar > 0.8:
                out.append(("image_overlap", ca,
                            "两张图几乎完全重叠 %.0fx%.0fpt，疑似重复放置"
                            % (ox, oy)))

    # 3) 文字两两重叠
    #    只报「明显压字」，不报排版正常的相邻/叠字：
    #    - 引号、括号这类单字符 span 与正文行框相交是中文排版常态（实测 _sl3 第3页误报）
    #    - 阈值取 3pt 以上，1~2pt 的多半是行框 padding
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i]['rect'], texts[j]['rect']
            ta, tb = texts[i]['text'].strip(), texts[j]['text'].strip()
            if len(ta) <= 2 or len(tb) <= 2:
                continue          # 引号/顿号这类标点独立 span，不算压字
            ox = min(a.x1, b.x1) - max(a.x0, b.x0)
            oy = min(a.y1, b.y1) - max(a.y0, b.y0)
            if ox > 3.0 and oy > 3.0:
                out.append(('overlap', a,
                            '两段文字重叠 %.1f×%.1fpt：%r × %r'
                            % (ox, oy, texts[i]['text'][:18], texts[j]['text'][:18])))

    # 4) 超出页面
    for t in texts:
        r = t['rect']
        if r.x1 > pw + tol or r.y1 > ph + tol or r.x0 < -tol or r.y0 < -tol:
            out.append(('out_of_page', r, '文字超出页面：%r' % t['text'][:24]))

    # 5) 空页
    if not texts:
        out.append(('empty_page', pymupdf.Rect(0, 0, pw, ph), '整页没有任何文字'))

    return out


def dump(p, idx):
    shapes, texts, pw, ph = collect(p)
    wmm, hmm = _page_size_mm(p)
    L = []
    L.append('页%d  %.1f×%.1f mm  形状%d 文字%d' % (idx, wmm, hmm, len(shapes), len(texts)))
    for s in shapes:
        rr = s['rect']
        L.append('  [%-6s] x=%.1f y=%.1f w=%.1f h=%.1f  fill=%s %s' % (
            s['kind'], rr.x0, rr.y0, rr.width, rr.height,
            s['fill'] or '-', s.get('note', '')))
    for t in texts:
        rr = t['rect']
        L.append('  [text  ] x=%.1f y=%.1f w=%.1f h=%.1f  size=%.1f  %r' % (
            rr.x0, rr.y0, rr.width, rr.height, t['size'], t['text'][:40]))
    return '\n'.join(L)


def run(path, pages='1', cols=72, detail='full'):
    """给 core.cmd_xray 调用的入口，直接返回可 JSON 化的 dict。

    detail 三档：
      full  字符画 + 可疑 + 特效 + 元素清单（最完整）
      art   只要字符画
      brief 只要可疑 + 特效（不看图也能判断有没有出问题）
    """
    D = pymupdf.open(path)
    nums = []
    for part in str(pages).replace('，', ',').split(','):
        part = part.strip()
        if not part:
            continue
        if part.lower() == 'all':
            nums = list(range(1, D.page_count + 1))
            break
        if '-' in part:
            a, b = part.split('-', 1)
            try:
                nums.extend(range(int(a), int(b) + 1))
            except Exception:
                pass
        else:
            try:
                nums.append(int(part))
            except Exception:
                pass
    if not nums:
        nums = [1]

    out_pages = []
    total_anom = 0
    for n in nums:
        if not (1 <= n <= D.page_count):
            continue
        p = D[n - 1]
        wmm, hmm = _page_size_mm(p)
        rec = {'page': n, 'size_mm': [round(wmm, 1), round(hmm, 1)]}

        an = anomalies(p)
        total_anom += len(an)
        if an:
            rec['anomalies'] = [{'kind': k, 'x': round(r.x0, 1), 'y': round(r.y0, 1),
                                 'msg': m} for k, r, m in an]

        fx = effects(p)
        if fx:
            rec['effects'] = [{'kind': e['kind'],
                               'x': round(e['rect'].x0, 1), 'y': round(e['rect'].y0, 1),
                               'w': round(e['rect'].width, 1), 'h': round(e['rect'].height, 1),
                               'detail': e['detail']} for e in fx]

        if detail in ('full', 'art'):
            rec['art'] = art(p, cols=int(cols))
        if detail == 'full':
            shapes, texts, pw, ph = collect(p)
            rec['elements'] = (
                [{'type': s['kind'], 'x': round(s['rect'].x0, 1), 'y': round(s['rect'].y0, 1),
                  'w': round(s['rect'].width, 1), 'h': round(s['rect'].height, 1),
                  'fill': s.get('fill'), 'stroke': s.get('stroke')}
                 for s in shapes]
                + [{'type': 'text', 'x': round(t['rect'].x0, 1), 'y': round(t['rect'].y0, 1),
                    'w': round(t['rect'].width, 1), 'h': round(t['rect'].height, 1),
                    'size': round(t['size'], 1), 'color': t['color'], 'text': t['text'][:60]}
                   for t in texts]
            )
        out_pages.append(rec)

    doc_pages = D.page_count
    D.close()
    return {'pages_total': doc_pages, 'pages_read': len(out_pages),
            'anomalies_total': total_anom, 'detail': detail, 'data': out_pages}


if __name__ == '__main__':
    import sys
    path = sys.argv[1]
    pages = sys.argv[2] if len(sys.argv) > 2 else '1'
    cols = sys.argv[3] if len(sys.argv) > 3 else 72
    detail = sys.argv[4] if len(sys.argv) > 4 else 'full'
    R = run(path, pages, cols, detail)
    for rec in R['data']:
        print('=' * 24, 'page', rec['page'], '=' * 24)
        if rec.get('art'):
            print(rec['art'])
            print()
        if rec.get('anomalies'):
            print('[可疑]')
            for a in rec['anomalies']:
                print('  %-12s (%.1f,%.1f) %s' % (a['kind'], a['x'], a['y'], a['msg']))
            print()
        if rec.get('effects'):
            print('[特效]')
            for e in rec['effects']:
                print('  %-16s (%6.1f,%6.1f, %6.1f×%6.1f)  %s'
                      % (e['kind'], e['x'], e['y'], e['w'], e['h'], e['detail']))
            print()
        if rec.get('elements'):
            print('[元素]')
            for el in rec['elements']:
                if el['type'] == 'text':
                    print('  [text  ] (%6.1f,%6.1f %5.1f×%5.1f) size=%-4.1f %r'
                          % (el['x'], el['y'], el['w'], el['h'], el['size'], el['text'][:36]))
                else:
                    print('  [%-6s] (%6.1f,%6.1f %5.1f×%5.1f) fill=%s stroke=%s'
                          % (el['type'], el['x'], el['y'], el['w'], el['h'],
                             el['fill'] or '-', el['stroke'] or '-'))
            print()
