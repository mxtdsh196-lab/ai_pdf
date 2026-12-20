# -*- coding: utf-8 -*-
"""SVG 特效生成器（装饰层专用）

设计原则：**只生成背景/装饰，绝不往 SVG 里放正文**。
SVG 里的文字是矢量图形，不可选、不可搜、不可复制。
所以这里的函数只画形状，正文永远由 Typst 排。
"""
import io


def _hex(c, default='#2547A8'):
    if not c:
        return default
    c = str(c).strip().lstrip('#')
    if len(c) == 6 and all(ch in '0123456789abcdefABCDEF' for ch in c):
        return '#' + c
    return default


def glow_card(w=200, h=80, color='#2547A8', blur=7, radius=12, opacity=0.9):
    """泛光卡片：高斯模糊的色块，用作背景装饰"""
    c = _hex(color)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">'
        '<defs><filter id="g" x="-50%%" y="-50%%" width="200%%" height="200%%">'
        '<feGaussianBlur stdDeviation="%d"/></filter></defs>'
        '<rect x="%d" y="%d" width="%d" height="%d" rx="%d" fill="%s" opacity="%.2f" filter="url(#g)"/>'
        '</svg>'
    ) % (w, h, blur, blur + 4, blur + 4, w - 2 * blur - 8, h - 2 * blur - 8, radius, c, opacity)
    return svg


def frost_panel(w=300, h=160, radius=14, tint='#FFFFFF', opacity=0.55, noise=0.06):
    """磨砂玻璃面板：半透明白 + 细高光边 + 噪点"""
    t = _hex(tint, '#FFFFFF')
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">'
        '<defs>'
        '<filter id="n"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3"/>'
        '<feColorMatrix type="saturate" values="0"/>'
        '<feComponentTransfer><feFuncA type="linear" slope="%.2f"/></feComponentTransfer></filter>'
        '<linearGradient id="hl" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.9"/>'
        '<stop offset="0.06" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>'
        '</defs>'
        '<rect x="1" y="1" width="%d" height="%d" rx="%d" fill="%s" opacity="%.2f"/>'
        '<rect x="1" y="1" width="%d" height="%d" rx="%d" fill="url(#hl)" opacity="0.5"/>'
        '<rect x="1" y="1" width="%d" height="%d" rx="%d" fill="#000000" filter="url(#n)" opacity="0.5"/>'
        '<rect x="1" y="1" width="%d" height="%d" rx="%d" fill="none" stroke="#FFFFFF" stroke-opacity="0.6" stroke-width="1.2"/>'
        '</svg>'
    ) % (w, h, noise, w - 2, h - 2, radius, t, opacity,
         w - 2, h - 2, radius,
         w - 2, h - 2, radius,
         w - 2, h - 2, radius)
    return svg


def noise_png(w=600, h=220, alpha=0.12):
    """噪点纹理（栅格 PNG）。

    为什么不用 SVG feTurbulence：矢量噪点会被嵌成海量 path，
    实测一份 3 页文档从 37KB 涨到 3.4MB。栅格化后只有几十 KB。
    """
    try:
        import random
        from PIL import Image
    except Exception:
        return None
    img = Image.new('L', (w, h), 255)
    px = img.load()
    a = int(alpha * 255)
    rnd = random.Random(20261122)  # 固定种子，保证可复现
    for y in range(h):
        for x in range(w):
            if rnd.random() < 0.35:
                px[x, y] = 255 - rnd.randint(0, a)
    buf = io.BytesIO()
    img.save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def noise_texture(w=240, h=140, alpha=0.35, freq=0.85):
    """兼容旧调用：返回 SVG（已不推荐，体积大）"""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">'
        '<defs><filter id="nz"><feTurbulence type="fractalNoise" baseFrequency="%.2f" numOctaves="2"/>'
        '<feColorMatrix type="saturate" values="0"/>'
        '<feComponentTransfer><feFuncA type="linear" slope="%.2f"/></feComponentTransfer></filter></defs>'
        '<rect width="%d" height="%d" fill="#000000" filter="url(#nz)"/>'
        '</svg>'
    ) % (w, h, freq, alpha, w, h)
    return svg


def gradient_blob(w=300, h=200, c1='#2547A8', c2='#7C3AED', angle=135, strength=0.85, blur=0):
    """流体渐变底（极光感）。

    angle 真正生效：两个径向光斑的位置按角度绕中心对向分布。
    之前 angle 写在签名里但函数体完全没用，6 个角度输出 md5 全同（实测）。
    strength 控制光斑起始不透明度（0~1）。

    blur > 0 时整体套 feGaussianBlur（用户单位 = pt）。这是「真磨砂玻璃」的关键：
    磨砂模糊的是它下面的背景，只叠颗粒和半透明白层是假的（用户拿了真玻璃照片对比指出）。
    背景是纯图形，模糊它不损失任何文字可搜索性。
    """
    import math
    a = _hex(c1)
    b = _hex(c2)
    ang = float(angle) % 360.0
    rad = math.radians(ang)
    # 光斑 1 沿 angle 方向，光斑 2 在对向；半径取 0.28 保证不出画布
    r1 = 0.28
    x1 = 0.5 + r1 * math.cos(rad)
    y1 = 0.5 + r1 * math.sin(rad)
    x2 = 0.5 - r1 * math.cos(rad)
    y2 = 0.5 - r1 * math.sin(rad)
    s1 = max(0.0, min(1.0, float(strength)))
    s2 = max(0.0, min(1.0, s1 * 0.88))
    bv = float(blur or 0)
    # blur > 0 时【不用】feGaussianBlur：实测会让 Typst 把整张 SVG 栅格化，
    # 7 张背景变 5000x2167 PNG，PDF 从 54KB 涨到 6.2MB，bbox 还溢出页面。
    # 改用「饱和线性渐变底 + 一圈彩色光斑 + 白色高光」纯矢量叠出柔和色晕，
    # 视觉上等同被揉化的背景，images=0，体积几十 KB。
    blobs = []
    defs_extra = []
    hi = ''
    if bv > 0:
        n = max(3, min(12, int(bv / 5) + 3))
        for i in range(n):
            th = i * 2.4
            bx = 0.5 + 0.40 * math.cos(th)
            by = 0.5 + 0.40 * math.sin(th)
            br = 0.34 + 0.20 * ((i * 3 % 5) / 5.0)
            bc = a if i % 2 == 0 else b
            defs_extra.append(
                '<radialGradient id="s%d" cx="%.3f" cy="%.3f" r="%.3f">'
                '<stop offset="0" stop-color="%s" stop-opacity="0.42"/>'
                '<stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>'
                % (i, bx, by, br, bc, bc))
            blobs.append('<rect width="%d" height="%d" fill="url(#s%d)"/>' % (w, h, i))
        hi = '<rect width="%d" height="%d" fill="url(#hi)"/>' % (w, h)
        defs_extra.append(
            '<radialGradient id="hi" cx="%.3f" cy="%.3f" r="0.55">'
            '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.55"/>'
            '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></radialGradient>'
            % (x1, y1))
        base_fill = ('<linearGradient id="bg0" x1="0" y1="0" x2="1" y2="1">'
                     '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>'
                     '</linearGradient><rect width="%d" height="%d" fill="url(#bg0)"/>'
                     % (a, b, w, h))
    else:
        base_fill = '<rect width="%d" height="%d" fill="#FFFFFF"/>' % (w, h)
    svg = (
        ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><defs>'
         '<radialGradient id="b1" cx="%.4f" cy="%.4f" r="0.72">'
         '<stop offset="0" stop-color="%s" stop-opacity="%.2f"/>'
         '<stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>'
         '<radialGradient id="b2" cx="%.4f" cy="%.4f" r="0.66">'
         '<stop offset="0" stop-color="%s" stop-opacity="%.2f"/>'
         '<stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>'
         '%s</defs>%s'
         '<rect width="%d" height="%d" fill="url(#b1)"/>'
         '<rect width="%d" height="%d" fill="url(#b2)"/>%s%s</svg>')
        % (w, h, x1, y1, a, s1, a, x2, y2, b, s2, b, ''.join(defs_extra),
           base_fill, w, h, w, h, ''.join(blobs), hi)
    )
    return svg


def curve_ornament(w=280, h=90, path='M10,70 C60,20 140,95 270,30',
                   color='#1F7A5C', width=2.5, dot=False):
    """自定义曲线装饰。path 用 SVG path 语法。

    dot 默认关闭：原来把点画在画布正中央 (w/2, h/2)，那个位置不在曲线上，
    实测出来就是个悬空的实心圆（样张第 6 页可见）。真要在曲线上放点，
    得对 path 做贝塞尔采样，成本不值得。
    """
    c = _hex(color, '#1F7A5C')
    dot_svg = ''
    if dot:
        dot_svg = '<circle cx="%d" cy="%d" r="4" fill="%s"/>' % (w // 2, h // 2, c)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">'
        '<path d="%s" fill="none" stroke="%s" stroke-width="%.1f" stroke-linecap="round"/>'
        '%s'
        '</svg>'
    ) % (w, h, path, c, width, dot_svg)
    return svg


def wave_divider(w=400, h=24, color='#EEF2F9', amp=8):
    """波浪分割线"""
    c = _hex(color, '#EEF2F9')
    mid = h / 2
    # 闭合到画布底部才能形成「波浪线 + 下方填充」的分割线效果，
    # 之前 h 传了 220（应从 24），结果整块被填成实心色块（实测）。
    d = 'M0,%.1f Q%.1f,%.1f %.1f,%.1f T%.1f,%.1f T%d,%.1f L%d,%d L0,%d Z' % (
        mid, w * 0.125, mid - amp, w * 0.25, mid, w * 0.5, mid, w, mid, w, h, h)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">'
        '<path d="%s" fill="%s"/></svg>'
    ) % (w, h, d, c)
    return svg


KINDS = {
    'glow': glow_card,
    'frost': frost_panel,
    'noise': noise_texture,
    'gradient': gradient_blob,
    'wave': wave_divider,
}

CURVE = curve_ornament

def tex_pattern(w=300, h=200, color='111827', style='dot', gap=3.0, r=1.0, angle=45.0):
    """网点 / 斜线条纹底纹（SVG pattern）。只画装饰，不放文字。
    style: dot（圆点网点，漫画式） | stripe（斜线条纹） | cross（十字格） | vstripe（竖条）
    gap/r 单位为「图元单位」，实际渲染按 w/h 缩放，所以给大图不会糊。
    """
    c = _hex('#' + str(color).lstrip('#'), '#111827')
    st = str(style or 'dot').strip().lower()
    g = max(1.0, float(gap))
    rad = max(0.2, float(r))
    cell = g * 2.0
    if st in ('stripe', 'slash', 'line'):
        # 斜线：pattern 瓦片自带一条对角线，平铺后自然连成平行斜线。
        # ★ 不能写 rotate() 包一条超长线 —— SVG pattern 瓦片会裁掉出界的部分，
        #   结果只剩点状（实测就是一圈点）。必须是「瓦片内首尾对角」写法。
        import math
        a = float(angle)
        if a < 0:
            a = a + 180.0
        if a > 180:
            a = a % 180
        if a > 90:
            # 用镜像角度（斜率取反，瓦片高度取正值）
            a = 180.0 - a
        t = math.tan(math.radians(a))
        if abs(t) < 0.05 or a < 2.0:
            # 水平线
            pat = ('<line x1="0" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="%.2f"/>'
                   % (cell / 2, cell, cell / 2, c, rad))
            pw, ph = cell, max(1.0, cell / 4.0)
        else:
            ph = max(1.0, min(cell * 4.0, t * cell))
            pat = ('<line x1="0" y1="0" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="%.2f"/>'
                   % (cell, ph, c, rad))
            pw, ph = cell, ph
    elif st in ('vstripe', 'vbar'):
        pat = '<rect x="0" y="0" width="%.2f" height="%.2f" fill="%s"/>' % (rad, cell, c)
        pw, ph = cell, cell
    elif st in ('cross', 'grid'):
        pat = ('<line x1="0" y1="0" x2="%.2f" y2="0" stroke="%s" stroke-width="%.2f"/>' % (cell, c, rad)
               + '<line x1="0" y1="0" x2="0" y2="%.2f" stroke="%s" stroke-width="%.2f"/>' % (cell, c, rad))
        pw, ph = cell, cell
    else:
        # 圆点网点：两行错开，更像漫画
        pat = ('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s"/>' % (cell / 2, cell / 2, rad, c)
               + '<circle cx="0" cy="0" r="%.2f" fill="%s"/>' % (rad, c)
               + '<circle cx="%.2f" cy="0" r="%.2f" fill="%s"/>' % (cell, rad, c)
               + '<circle cx="0" cy="%.2f" r="%.2f" fill="%s"/>' % (cell, rad, c)
               + '<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s"/>' % (cell, cell, rad, c))
        pw, ph = cell, cell
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
            '<defs><pattern id="p" patternUnits="userSpaceOnUse" width="%.2f" height="%.2f">%s</pattern></defs>'
            '<rect width="%d" height="%d" fill="url(#p)"/></svg>'
            % (int(w), int(h), int(w), int(h), pw, ph, pat, int(w), int(h)))
