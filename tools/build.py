"""Builds every animated SVG in assets/.

GitHub shows README images without scripts or web fonts, so all motion here is
CSS inside the SVG and all lettering is converted to outlines.

    pip install fonttools brotli pillow
    python tools/build.py [path to the portfolio repo]

The fonts and artwork come from the portfolio repo (run `npm install` there first).
"""
import base64, io, math, random, sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / 'portfolio'
MODS = SITE / 'node_modules'
OUT = ROOT / 'assets'
VOID, DEEP, RED, BLOOD = '#080204', '#1a060b', '#ff4444', '#8f1620'
AMBER, GREEN, BONE, ASH, DIM = '#ffa52e', '#5dffa0', '#f4ece6', '#b3a5a9', '#4a1a20'
CALM = '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'


class Face:
    def __init__(self, path, **axes):
        self.font = TTFont(path)
        if axes:
            self.font = instantiateVariableFont(self.font, axes)
        self.glyphs, self.cmap = self.font.getGlyphSet(), self.font.getBestCmap()
        self.upm = self.font['head'].unitsPerEm

    def width(self, text, size):
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in text) * size / self.upm

    def path(self, text, x, y, size, anchor='start', sy=1.0):
        s = size / self.upm
        x -= {'start': 0, 'middle': 0.5, 'end': 1}[anchor] * self.width(text, size)
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
        for c in text:
            g = self.glyphs[self.cmap[ord(c)]]
            g.draw(TransformPen(pen, (s, 0, 0, -s * sy, x, y)))
            x += g.width * s
        return pen.getCommands()


SERIF = Face(MODS / '@fontsource-variable/noto-serif-display/files/noto-serif-display-latin-wdth-normal.woff2', wght=900, wdth=62.5)
SANS = Face(MODS / '@fontsource/barlow-semi-condensed/files/barlow-semi-condensed-latin-500-normal.woff2')
MONO = Face(MODS / '@fontsource/jetbrains-mono/files/jetbrains-mono-latin-400-normal.woff2')


def text(face, s, x, y, size, fill, anchor='start', sy=1.0, extra=''):
    return f'<path fill="{fill}" {extra} d="{face.path(s, x, y, size, anchor, sy)}"/>'


def save(name, w, h, css, body, title):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
           f'<title>{title}</title><style>{css}{CALM}</style>{body}</svg>')
    (OUT / name).write_text(svg, encoding='utf8')
    print(f'{name:20} {len(svg) / 1024:7.1f} KB')


def data_uri(im, quality=78):
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=quality, optimize=True, progressive=True)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def clip(poly, a, b):
    """The part of poly closer to a than to b."""
    nx, ny = b[0] - a[0], b[1] - a[1]
    c = ((a[0] + b[0]) * nx + (a[1] + b[1]) * ny) / 2
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        dp, dq = p[0] * nx + p[1] * ny - c, q[0] * nx + q[1] * ny - c
        if dp <= 0:
            out.append(p)
        if (dp < 0) != (dq < 0):
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


# ---------------------------------------------------------------- header
def header():
    """The pane breaks, shows what is behind it, and puts itself back together."""
    rnd = random.Random(28)
    W, H = 1200, 600
    art = Image.open(SITE / 'public/unit.webp').convert('RGB')
    art = art.crop((0, 298, 1706, 298 + round(1706 * H / W))).resize((W, H))
    art = art.point(lambda v: min(255, int(v * 1.5)))

    # both words fill the width with a clear gap between them
    size = (W - 68) / (SERIF.width('GLASS', 1) + SERIF.width('HANDLE', 1) + .3)
    base = H - 38
    lettering = text(SERIF, 'GLASS', 34, base, size, BONE, sy=1.2) + text(SERIF, 'HANDLE', W - 34, base, size, BONE, 'end', 1.2)
    # thin slits traced over the artwork's own eyes, with a soft bloom behind them
    eyes = ''.join(
        f'<g class="eye"><ellipse cx="{(x1 + x2) / 2}" cy="{(y1 + y2) / 2}" rx="22" ry="15" fill="url(#g)" opacity=".45"/>'
        f'<path d="M{x1} {y1}L{x2} {y2}" stroke="#b6ffd9" stroke-width="3.5" stroke-linecap="round"/></g>'
        for x1, y1, x2, y2 in ((561, 282, 577, 298), (643, 283, 627, 298)))

    hit = (700, 230)
    seeds = []
    for i in range(46):
        r = 26 + ((i + .5) / 46) ** 1.5 * 760
        a = i * 2.39996 + rnd.uniform(-.35, .35)
        p = (hit[0] + math.cos(a) * r, hit[1] + math.sin(a) * r * .8)
        if -20 < p[0] < W + 20 and -20 < p[1] < H + 20:
            seeds.append(p)
    clips, shards, cracks = [], [], []
    for i, s in enumerate(seeds):
        poly = [(0, 0), (W, 0), (W, H), (0, H)]
        for o in seeds:
            if o is not s:
                poly = clip(poly, s, o)
        if len(poly) < 3:
            continue
        cx, cy = (sum(p[k] for p in poly) / len(poly) for k in (0, 1))
        pts = ' '.join(f'{x:.0f},{y:.0f}' for x, y in poly)
        dx, dy = cx - hit[0], cy - hit[1]
        d = math.hypot(dx, dy) + 1
        push = 260 + rnd.random() * 420
        x, y = dx / d * push + dx * .5, dy / d * push * .7 + dy * .5 + 80
        lag = d / 900 * .35
        clips.append(f'<clipPath id="c{i}"><polygon points="{pts}"/></clipPath>')
        shards.append(
            f'<g class="s" style="transform-origin:{cx:.0f}px {cy:.0f}px;--x:{x:.0f}px;--y:{y:.0f}px;'
            f'--r:{rnd.uniform(-150, 150):.0f}deg;--k:{rnd.uniform(.5, 1.7):.2f};animation-delay:{lag:.2f}s">'
            f'<use href="#p" clip-path="url(#c{i})"/><polygon class="e" points="{pts}" style="animation-delay:{lag:.2f}s"/></g>')
    css = f'''
.s{{animation:s 12s infinite both}}
@keyframes s{{0%,40%{{transform:none;opacity:1}}41%{{transform:translate(calc(var(--x)*.02),calc(var(--y)*.02)) rotate(calc(var(--r)*.015))}}
46%{{transform:translate(calc(var(--x)*.035),calc(var(--y)*.035)) rotate(calc(var(--r)*.03));opacity:1;animation-timing-function:cubic-bezier(.5,0,.9,.6)}}
56%,74%{{transform:translate(var(--x),var(--y)) rotate(var(--r)) scale(var(--k));opacity:0;animation-timing-function:cubic-bezier(.1,.7,.1,1)}}
86%,100%{{transform:none;opacity:1}}}}
.e{{fill:none;stroke:#ffc4bd;stroke-width:1.6;stroke-linejoin:round;animation:e 12s infinite both}}
@keyframes e{{0%,39.9%{{opacity:0}}40.2%,82%{{opacity:1}}90%,100%{{opacity:0}}}}
.w{{animation:w 12s infinite both}}
@keyframes w{{0%,40%{{opacity:1}}40.1%,90%{{opacity:0}}91%,100%{{opacity:1}}}}
.eye{{animation:y 12s infinite}}
@keyframes y{{0%,6%{{opacity:0}}7%{{opacity:1}}8%{{opacity:.2}}10%,100%{{opacity:1}}}}
.b{{animation:b 12s infinite both}}
@keyframes b{{0%,45%{{opacity:0;transform:scale(.94)}}56%,76%{{opacity:1;transform:none}}84%,100%{{opacity:0}}}}
.b{{transform-origin:600px 280px}}
@media (prefers-reduced-motion:reduce){{.e,.b{{opacity:0}}}}'''
    behind = (f'<g class="b">{text(SERIF, "I take systems apart", 600, 190, 132, BONE, "middle", 1.12)}'
              f'{text(SERIF, "until I can build", 600, 336, 132, BONE, "middle", 1.12)}'
              f'{text(SERIF, "them myself.", 600, 482, 132, BONE, "middle", 1.12)}</g>')
    body = (f'<defs><radialGradient id="g"><stop offset="0" stop-color="#d8ffe8"/><stop offset=".22" stop-color="{GREEN}"/>'
            f'<stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="v" cy=".45" r=".7"><stop offset=".5" stop-color="{VOID}" stop-opacity="0"/><stop offset="1" stop-color="{VOID}" stop-opacity=".85"/></radialGradient>'
            f'<radialGradient id="h"><stop offset="0" stop-color="#4a0d15"/><stop offset="1" stop-color="{VOID}"/></radialGradient>'
            f'<g id="p"><image href="{data_uri(art)}" width="{W}" height="{H}"/>{eyes}<rect width="{W}" height="{H}" fill="url(#v)"/>{lettering}</g>'
            f'{"".join(clips)}</defs><rect width="{W}" height="{H}" fill="url(#h)"/>{behind}{"".join(shards)}<use class="w" href="#p"/>')
    save('header.svg', W, H, css, body, 'GLASS HANDLE. I take systems apart until I can build them myself.')


# ---------------------------------------------------------------- cards
CW, CH = 600, 380


def card(name, title, css, body, desc):
    frame = (f'<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#24080e"/><stop offset="1" stop-color="#0c0306"/></linearGradient>'
             f'<clipPath id="fr"><path d="M0 0H{CW}V{CH - 34}L{CW - 34} {CH}H0Z"/></clipPath></defs>'
             f'<g clip-path="url(#fr)"><rect width="{CW}" height="{CH}" fill="url(#bg)"/>{body}'
             f'<rect y="{CH - 84}" width="{CW}" height="84" fill="{RED}"/>'
             f'{text(SERIF, title, 24, CH - 25, 62, "#160406")}</g>')
    save(name, CW, CH, css, frame, desc)


def speech():
    rnd = random.Random(5)
    step, period, lag = 9, 540, 151  # 50 px per second, so 151 px is 3.02 s
    bars = []
    for i in range(period // step):
        env = max(0, math.sin(i / 60 * math.tau * 2) + .55 * math.sin(i / 60 * math.tau * 3 + 1))
        bars.append(max(3, env * (.45 + .55 * rnd.random()) * 62))

    def track(y, fill, shift):
        r = ''.join(f'<rect x="{i * step - period + shift + rep * period:.0f}" y="{y - b / 2:.0f}" width="4" height="{b:.0f}"/>'
                    for rep in range(3) for i, b in enumerate(bars))
        return f'<g fill="{fill}"><g class="t">{r}</g></g>'
    # newest sound is at the head on the right and drifts left
    css = f'.t{{animation:t {period / 50:.1f}s linear infinite}}@keyframes t{{to{{transform:translateX(-{period}px)}}}}'
    head = 520
    body = (f'<defs><clipPath id="k"><rect width="{head}" height="300"/></clipPath></defs><g clip-path="url(#k)">'
            f'{track(92, AMBER, period)}{track(216, BONE, period + lag)}</g>'
            f'<rect x="{head}" y="24" width="3" height="246" fill="{RED}"/>{text(SANS, "now", head + 12, 38, 17, RED)}'
            f'{text(SANS, "Hindi, still being spoken", 24, 38, 18, AMBER)}{text(SANS, "English, spoken by the model", 24, 276, 18, BONE)}'
            f'<path d="M{head - lag} 148v14M{head - lag} 155H{head}" stroke="{RED}" stroke-width="2" fill="none"/>'
            f'<rect x="{head - lag / 2 - 42}" y="143" width="84" height="24" fill="#150509"/>{text(SANS, "3.02 s lag", head - lag / 2, 161, 18, RED, "middle")}')
    card('speech.svg', 'Live translation', css, body, 'Hindi speech in, English speech out 3.02 seconds later')


def cells():
    hues = [RED, AMBER, GREEN, '#6fb7ff', '#d98bff', BONE]
    clump = [(-62, -28), (18, -46), (72, -2), (-18, 22), (36, 48), (-78, 42)]
    out, css = [], ''
    for i, (hue, (kx, ky)) in enumerate(zip(hues, clump)):
        pts = []
        for k in range(28):
            a = k / 28 * math.tau
            r = 72 * (1 + .13 * math.sin(a * 2 + i * 1.7) + .08 * math.sin(a * 3 + i * 2.9))
            pts.append(f'{math.cos(a) * r:.1f},{math.sin(a) * r:.1f}')
        gx, gy = 100 + (i % 3) * 200, 78 + (i // 3) * 142
        css += (f'@keyframes c{i}{{0%,18%,92%,100%{{transform:translate({300 + kx}px,{146 + ky}px) scale(1.08)}}'
                f'{44 + i * 2}%,{74 + i * 2}%{{transform:translate({gx}px,{gy}px) rotate({40 - i * 14}deg) scale(.86)}}}}')
        out.append(f'<g style="animation:c{i} 9s cubic-bezier(.6,0,.2,1) infinite;transform:translate({gx}px,{gy}px) scale(.86)">'
                   f'<polygon points="{" ".join(pts)}" fill="{hue}" fill-opacity=".24" stroke="{hue}" stroke-width="2.5" stroke-linejoin="round"/>'
                   f'<ellipse cx="9" cy="-4" rx="16" ry="12" fill="{VOID}" fill-opacity=".8" stroke="#ffe45c" stroke-width="2.5"/></g>')
    card('cytopeel.svg', 'cytopeel', css, ''.join(out), 'An overlapping clump of cells separates into six complete outlines')


def explorer():
    body, n = '', 3
    for i, f in enumerate(('featured', 'tokyo', 'light')):
        im = Image.open(SITE / f'public/glass-{f}.webp').convert('RGB')
        im = im.resize((900, round(900 * im.height / im.width))).crop((0, 0, 900, 444))
        body += f'<g class="w w{i}"><image href="{data_uri(im, 74)}" width="{CW}" height="{CH - 84}"/></g>'
    full, none = f'polygon(0 0,140% 0,100% 100%,0 100%)', 'polygon(0 0,0 0,-40% 100%,-40% 100%)'
    # each theme wipes over the last; the first one closes the loop
    css = (f'.w1{{animation:a 10s infinite}}.w2{{animation:b 10s infinite}}.w3{{animation:c 10s infinite}}'
           f'@keyframes a{{0%,26%{{clip-path:{none}}}34%,100%{{clip-path:{full}}}}}'
           f'@keyframes b{{0%,59%{{clip-path:{none}}}67%,100%{{clip-path:{full}}}}}'
           f'@keyframes c{{0%,91%{{clip-path:{none}}}99%,100%{{clip-path:{full}}}}}'
           f'.w1,.w2,.w3{{clip-path:{none}}}')
    first = body[body.index('<image'):body.index('</g>')].replace('<image', '<image id="i0"', 1)
    body = body.replace(first.replace(' id="i0"', ''), first, 1) + '<g class="w w3"><use href="#i0"/></g>'
    card('glass-explorer.svg', 'Glass Explorer', css, body, 'Glass Explorer switching between three of its themes')


def ports():
    cols, rows, s = 64, 16, 8.7
    ox, oy, row = (CW - cols * s) / 2, 88, .32
    T = rows * row + 3
    css = (f'.r{{transform:scaleX(0);transform-origin:{ox}px 0;animation:r {T}s linear infinite}}'
           f'@keyframes r{{0%{{transform:scaleX(0);opacity:1}}{row / T * 100:.2f}%{{transform:none;opacity:1}}{(row + .9) / T * 100:.2f}%,100%{{transform:none;opacity:0}}}}'
           f'.g{{animation:g {T}s infinite both;transform-box:fill-box;transform-origin:center}}'
           f'@keyframes g{{0%{{transform:scale(.2);opacity:1}}16%,100%{{transform:scale(5);opacity:0}}}}')
    grid = (f'<defs><pattern id="d" x="{ox}" y="{oy}" width="{s}" height="{s}" patternUnits="userSpaceOnUse">'
            f'<rect x="1" y="1" width="{s - 2}" height="{s - 2}" fill="{DIM}"/></pattern>'
            f'<pattern id="l" x="{ox}" y="{oy}" width="{s}" height="{s}" patternUnits="userSpaceOnUse">'
            f'<rect x="1" y="1" width="{s - 2}" height="{s - 2}" fill="{RED}"/></pattern></defs>'
            f'<rect x="{ox}" y="{oy}" width="{cols * s}" height="{rows * s}" fill="url(#d)"/>')
    lit = ''.join(f'<rect class="r" x="{ox}" y="{oy + i * s:.1f}" width="{cols * s:.1f}" height="{s}" fill="url(#l)" style="animation-delay:{i * row:.2f}s"/>' for i in range(rows))
    found = ''
    for port, name in ((22, 'ssh'), (53, 'dns'), (443, 'https'), (853, 'dns over tls')):
        i = port - 1
        x, y, at = ox + i % cols * s, oy + i // cols * s, i / cols * row
        lab = f'{port} {name}'
        lw = SANS.width(lab, 17) + 14
        # keep the two labels on row one apart, and inside the frame
        lx = x + s + 4 if x + lw + s < CW - 20 else x - lw - 4
        on = at / T * 100
        css += f'@keyframes o{port}{{{{0%,{on:.1f}%{{{{opacity:0}}}}{on + .1:.1f}%,94%{{{{opacity:1}}}}98%,100%{{{{opacity:0}}}}}}}}'.replace('{{', '{').replace('}}', '}')
        found += (f'<g style="animation:o{port} {T}s infinite"><circle class="g" cx="{x + s / 2:.1f}" cy="{y + s / 2:.1f}" r="9" fill="none" stroke="{GREEN}" stroke-width=".8" style="animation-delay:{at:.2f}s"/>'
                  f'<rect x="{x:.1f}" y="{y:.1f}" width="{s}" height="{s}" fill="{GREEN}"/>'
                  f'<rect x="{lx:.1f}" y="{y - 7:.1f}" width="{lw:.1f}" height="23" fill="{VOID}"/>{text(SANS, lab, lx + 7, y + 10.5, 17, GREEN)}</g>')
    body = grid + lit + found + text(SANS, 'Scanning 127.0.0.1, ports 1 to 1024', ox, 64, 20, ASH)
    card('mitnik.svg', 'MITNIK', css, body, 'A port scan sweeps 1024 ports and lights up the open ones')


def spread():
    rnd = random.Random(11)
    n = 330
    pts = [(300 + math.cos(i * 2.39996) * math.sqrt((i + .5) / n) * 268, 148 + math.sin(i * 2.39996) * math.sqrt((i + .5) / n) * 128) for i in range(n)]
    near = [sorted(range(n), key=lambda j: math.dist(pts[i], pts[j]))[1:8] + [rnd.randrange(n)] for i in range(n)]
    at, edge, step = {120: 0}, [120], 0
    while edge:
        step += 1
        nxt = []
        for i in edge:
            for j in near[i]:
                if j not in at and rnd.random() < (.6 if step < 3 else .27):
                    at[j] = step + rnd.random()
                    nxt.append(j)
        edge = nxt
    css = (f'.q{{animation:q 8s infinite both}}@keyframes q{{0%{{fill:{DIM};transform:scale(.8)}}1%{{fill:{BONE};transform:scale(2.6)}}'
           f'7%{{fill:{AMBER};transform:scale(1.7)}}20%,68%{{fill:{RED};transform:scale(1.25)}}76%,100%{{fill:{DIM};transform:scale(.8)}}}}'
           '.q{transform-box:fill-box;transform-origin:center}')
    body = ''.join(
        f'<rect x="{x - 2.5:.1f}" y="{y - 2.5:.1f}" width="5" height="5" fill="{RED if i in at else DIM}"'
        + (f' class="q" style="animation-delay:{at[i] * .16:.2f}s"' if i in at else '') + '/>'
        for i, (x, y) in enumerate(pts))
    print('   reached', len(at), 'of', n)
    card('content-diffusion.svg', 'Content Diffusion', css, body, 'A post spreads through an audience from a single viewer')


def shell():
    lines = [('$ ', 'ls | grep glass | wc -l', 0.4), ('', '2', 2.4), ('$ ', 'make && ./shell &', 3.2), ('', '[1] 4127', 5.0),
             ('$ ', 'jobs', 5.9), ('', '[1]  Running   make && ./shell', 6.8), ('$ ', 'fg 1', 7.7)]
    T, size, cw = 11, 22, MONO.width('m', 22)
    body, css = f'<rect width="{CW}" height="{CH}" fill="#000"/>', ''
    for i, (prompt, cmd, at) in enumerate(lines):
        y = 46 + i * 35
        n = len(cmd)
        x = 26 + len(prompt) * cw
        a, dur = at / T * 100, (n * .06 if prompt else .01) / T * 100
        if prompt:
            css += f'@keyframes p{i}{{0%,{max(0, a - 3):.1f}%{{opacity:0}}{max(0, a - 2.9):.1f}%,97%{{opacity:1}}98%,100%{{opacity:0}}}}'
            body += text(MONO, '$', 26, y, size, RED, extra=f'style="animation:p{i} {T}s infinite"')
        # a black cover slides off one character at a time, with the block cursor on its edge
        css += (f'@keyframes l{i}{{0%,{a:.1f}%{{transform:none;animation-timing-function:steps({n if prompt else 1})}}'
                f'{a + dur:.1f}%,97.9%{{transform:translateX({n * cw:.1f}px)}}98%,100%{{transform:none}}}}')
        body += (f'<clipPath id="k{i}"><rect x="{x:.1f}" y="{y - 24}" width="{n * cw:.1f}" height="33"/></clipPath>'
                 f'{text(MONO, cmd, x, y, size, BONE if prompt else ASH)}'
                 f'<g clip-path="url(#k{i})"><rect x="{x:.1f}" y="{y - 24}" width="{n * cw:.1f}" height="33" fill="#000" style="transform:translateX({n * cw:.1f}px);animation:l{i} {T}s infinite"/></g>')
    css += ('.u{animation:u 1s steps(1) infinite}@keyframes u{50%{opacity:0}}'
            f'.v{{animation:v {T}s steps(1) infinite}}@keyframes v{{0%{{opacity:0}}{(7.7 + .3) / T * 100:.1f}%{{opacity:1}}98%{{opacity:0}}}}')
    last = lines[-1]
    body += f'<g class="v"><rect class="u" x="{26 + (2 + len(last[1])) * cw + 4:.1f}" y="{46 + 6 * 35 - 19}" width="{cw:.1f}" height="25" fill="{RED}"/></g>'
    card('glas-sh.svg', 'glas.sh', css, body, 'glas.sh running a pipeline and a background job')


def rects():
    """Twelve frames of a turning star, each merged into rectangles like vid2desmos does."""
    GW, GH, F, s = 60, 28, 16, 9.4
    ox, oy = (CW - GW * s) / 2, 17
    out = ''
    for f in range(F):
        t = f / F * math.tau / 5
        grid = [[0] * GW for _ in range(GH)]
        for y in range(GH):
            for x in range(GW):
                dx, dy = x + .5 - GW / 2, y + .5 - GH / 2
                r, a = math.hypot(dx, dy), math.atan2(dy, dx) + t
                ring = abs(math.hypot(dx * .5, dy) - 12.8) < .7
                wave = 15 < abs(dx) < 21 and abs(dy - math.sin(dx * .5 + f / F * math.tau) * 3) < 1.5
                grid[y][x] = int((3 < r < 7.6 + 4 * math.cos(a * 5)) or ring or wave)
        shapes = {RED: '', AMBER: '', BONE: ''}
        for y in range(GH):
            for x in range(GW):
                if not grid[y][x]:
                    continue
                w = h = 1
                while x + w < GW and grid[y][x + w]:
                    w += 1
                while y + h < GH and all(grid[y + h][x:x + w]):
                    h += 1
                for b in range(h):
                    grid[y + b][x:x + w] = [0] * w
                hue = BONE if w * h > 18 else AMBER if w * h > 7 else RED
                shapes[hue] += f'M{ox + x * s + .7:.1f} {oy + y * s + .7:.1f}h{w * s - 1.4:.1f}v{h * s - 1.4:.1f}h-{w * s - 1.4:.1f}z'
        out += f'<g class="f" style="animation-delay:{f * .11:.2f}s">' + ''.join(f'<path fill="{c}" d="{d}"/>' for c, d in shapes.items() if d) + '</g>'
    css = (f'.f{{opacity:0;animation:f {F * .11:.2f}s steps(1) infinite}}.f:first-of-type{{opacity:1}}'
           f'@keyframes f{{0%{{opacity:1}}{100 / F:.2f}%,100%{{opacity:0}}}}')
    card('vid2desmos.svg', 'vid2desmos', css, f'<g>{out}</g>', 'A turning star redrawn every frame from merged rectangles')


def keys():
    rnd = random.Random(3)
    css, body = '', ''
    letters = 'QWERTYUIOPASDFGHJKLZXCVBNM'
    word = 'KEYBAVA'
    T = 6
    bw = (CW - 40) / 26
    for i, c in enumerate(letters):
        hits = [(k * .32 + .3) for k, ch in enumerate(word) if ch == c] + [2.9 + rnd.random() * 2.2]
        hits.sort()
        fr = '0%{transform:scaleY(.02)}'
        last = 0
        for h in hits:
            p, q = h / T * 100, min(99, (h + .75) / T * 100)
            if p <= last:
                continue
            top = 1 if c in word and h < 2.7 else .3 + rnd.random() * .4
            fr += f'{p:.1f}%{{transform:scaleY(.02)}}{p + .8:.1f}%{{transform:scaleY({top:.2f});animation-timing-function:cubic-bezier(.5,0,1,.6)}}{q:.1f}%{{transform:scaleY(.02)}}'
            last = q
        css += f'@keyframes k{i}{{{fr}100%{{transform:scaleY(.02)}}}}'
        x = 20 + i * bw
        body += (f'<rect x="{x + 2:.1f}" y="30" width="{bw - 4:.1f}" height="222" fill="url(#m)" style="transform-origin:0 252px;transform:scaleY({.15 + rnd.random() * .6:.2f});animation:k{i} {T}s infinite"/>'
                 f'{text(SANS, c, x + bw / 2, 279, 18, ASH, "middle")}')
    body = f'<defs><linearGradient id="m" gradientUnits="userSpaceOnUse" x1="0" y1="30" x2="0" y2="252"><stop stop-color="{AMBER}"/><stop offset=".5" stop-color="{RED}"/><stop offset="1" stop-color="{BLOOD}"/></linearGradient></defs>{body}'
    card('keybava.svg', 'keybava', css, body, 'Keyboard bars jump as keys are pressed')


# ---------------------------------------------------------------- strips
def solved():
    rnd = random.Random(9)
    kind = [0] * 490 + [1] * 410 + [2] * 100
    rnd.shuffle(kind)
    W, s = 1200, 23.2
    ox, oy = (W - 50 * s) / 2, 120
    H = round(oy + 20 * s + 24)
    css = ('.d{transform-box:fill-box;transform-origin:center;animation:d 5s ease-in-out infinite}'
           '@keyframes d{0%,100%{transform:scale(.62)}50%{transform:scale(1)}}'
           + ''.join(f'.n{k}{{animation-delay:{-5 + k * .125:.2f}s}}' for k in range(40)))
    # squares on the same diagonal share a wave phase, so group them
    groups = {}
    for i, k in enumerate(kind):
        cx, cy = i % 50, i // 50
        groups.setdefault(((cx + cy * 2) % 40, k), []).append((ox + cx * s, oy + cy * s))
    body = f'<rect width="{W}" height="{H}" fill="{VOID}"/>'
    for (phase, k), cells_ in sorted(groups.items()):
        sq = 15 if k < 2 else 19
        o = (s - sq) / 2
        body += f'<g fill="{("#7d3a40", AMBER, RED)[k]}">' + ''.join(
            f'<rect class="d n{phase}" x="{x + o:.1f}" y="{y + o:.1f}" width="{sq}" height="{sq}"/>' for x, y in cells_) + '</g>'
    body += text(SERIF, '1,000 problems solved', ox + 2, 82, 70, BONE)
    x = W - ox
    for n, label, c in ((100, 'hard', RED), (410, 'medium', AMBER), (490, 'easy', '#7d3a40')):
        lab = f'{n} {label}'
        x -= SANS.width(lab, 26)
        body += text(SANS, lab, x, 82, 26, BONE) + f'<rect x="{x - 26:.1f}" y="64" width="18" height="18" fill="{c}"/>'
        x -= 52
    save('solved.svg', W, H, css, body, '1,000 LeetCode problems solved: 490 easy, 410 medium, 100 hard')


def marquee():
    rows = [(['C', 'C++', 'Rust', 'Go', 'Python', 'SQL', 'Linux', 'POSIX', 'Docker', 'Git'], BONE, 34, 1),
            (['PyTorch', 'TensorFlow', 'OpenCV', 'scikit-learn', 'NumPy', 'Pandas', 'Flask', 'FastAPI'], RED, 40, -1),
            (['Burp Suite', 'Wireshark', 'TCP/IP', 'DNS', 'TLS', 'PostgreSQL', 'MongoDB', 'Redis'], AMBER, 37, 1)]
    W, H, size, gap = 1200, 330, 104, 56
    body, css = f'<rect width="{W}" height="{H}" fill="{VOID}"/>', ''
    for r, (words, fill, dur, way) in enumerate(rows):
        x, y, g = 0, 96 + r * 104, ''
        for w in words:
            g += text(SERIF, w, x, y, size, fill)
            x += SERIF.width(w, size) + gap / 2
            g += f'<path fill="{BLOOD}" d="M{x - 9:.0f} {y - 48}l24 9-15 21z"/>'
            x += gap / 2 + 12
        a, b = (0, -x) if way > 0 else (-x, 0)
        css += f'.m{r}{{animation:m{r} {dur}s linear infinite}}@keyframes m{r}{{from{{transform:translateX({a:.0f}px)}}to{{transform:translateX({b:.0f}px)}}}}'
        body += f'<g class="m{r}"><g id="w{r}">{g}</g><use href="#w{r}" x="{x:.1f}"/></g>'
    save('arsenal.svg', W, H, css, body, 'Tools: ' + ', '.join(w for row in rows for w in row[0]))


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for build in (header, speech, cells, explorer, ports, spread, shell, rects, keys, solved, marquee):
        build()
