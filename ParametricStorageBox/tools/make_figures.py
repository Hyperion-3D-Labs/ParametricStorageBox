"""Render the wiki figures at true scale from the add-in's own geometry code.

    pip install shapely
    python tools/make_figures.py            # writes wiki/figures/*.svg

ParametricStorageBox.py runs without Fusion for its layout math (compute, hardware, latch_slot_points),
so every figure here is drawn from the same numbers the add-in builds with, at the default settings.
"""
import copy, json, math, os, sys
from xml.sax.saxutils import escape

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import ParametricStorageBox as T  # noqa: E402

OUT = os.path.join(ROOT, 'wiki', 'figures')

COL = {
    'base': ('#cfd5db', '#3a434c'), 'lid': ('#b9c6d4', '#3a434c'), 'comp': ('#8fa9c9', '#2f4a6b'),
    'tray': ('#b4cbe6', '#2f4a6b'), 'tpu': ('#e8873a', '#8a4a12'), 'bolt': ('#8a8f94', '#333333'),
    'latch': ('#e9d27a', '#7a6411'), 'text': ('#e8873a', '#8a4a12'), 'ghost': ('none', '#7d8790'),
}
ACC = '#d9480f'
FONT = 'Segoe UI, Arial, sans-serif'


# ---------------------------------------------------------------------------------------------- svg

class Fig:
    """Model coords (u right, v up, mm) -> pixels at a fixed scale."""

    def __init__(self, u0, u1, v0, v1, px_per_mm, pad=(70, 30, 120, 30)):
        self.u0, self.u1, self.v0, self.v1, self.k = u0, u1, v0, v1, px_per_mm
        self.pl, self.pt, self.pr, self.pb = pad
        self.w = (u1 - u0) * px_per_mm + self.pl + self.pr
        self.h = (v1 - v0) * px_per_mm + self.pt + self.pb
        self.items = []

    def X(self, u):
        return self.pl + (u - self.u0) * self.k

    def Y(self, v):
        return self.pt + (self.v1 - v) * self.k

    def P(self, u, v):
        return '%.2f,%.2f' % (self.X(u), self.Y(v))

    def geom(self, g, kind, dash=False, opacity=1.0):
        fill, stroke = COL[kind]
        polys = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
        for p in polys:
            if p.is_empty or p.geom_type != 'Polygon':
                continue
            d = 'M' + ' L'.join(self.P(*c) for c in p.exterior.coords) + ' Z'
            for r in p.interiors:
                d += ' M' + ' L'.join(self.P(*c) for c in r.coords) + ' Z'
            self.items.append('<path d="%s" fill="%s" fill-opacity="%.2f" stroke="%s" stroke-width="1.1" '
                              'fill-rule="evenodd"%s/>' % (d, fill, opacity, stroke,
                                                            ' stroke-dasharray="4 3"' if dash else ''))

    def line(self, a, b, color='#555', w=0.9, dash=None):
        self.items.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="%s"%s/>'
                          % (self.X(a[0]), self.Y(a[1]), self.X(b[0]), self.Y(b[1]), color, w,
                             (' stroke-dasharray="%s"' % dash) if dash else ''))

    def text(self, u, v, s, anchor='start', size=12, color='#222', bold=False, dx=0, dy=0, rotate=0):
        tr = ' transform="rotate(%d %.2f %.2f)"' % (rotate, self.X(u) + dx, self.Y(v) + dy) if rotate else ''
        self.items.append('<text x="%.2f" y="%.2f" font-family="%s" font-size="%d" fill="%s" text-anchor="%s"%s%s>%s</text>'
                          % (self.X(u) + dx, self.Y(v) + dy, FONT, size, color, anchor,
                             ' font-weight="600"' if bold else '', tr, escape(s)))

    def dim(self, a, b, off, label, tside=None):
        """Aligned dimension between model points a and b, offset `off` px perpendicular (screen),
        with extension lines and the value."""
        ax, ay, bx, by = self.X(a[0]), self.Y(a[1]), self.X(b[0]), self.Y(b[1])
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        a2 = (ax + nx * off, ay + ny * off)
        b2 = (bx + nx * off, by + ny * off)
        ext = lambda p, q: '<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="0.7" stroke-dasharray="3 2"/>' % (
            p[0], p[1], q[0] + nx * 4 * (1 if off >= 0 else -1), q[1] + ny * 4 * (1 if off >= 0 else -1), ACC)
        self.items.append(ext((ax, ay), a2))
        self.items.append(ext((bx, by), b2))
        self.items.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="1.1" '
                          'marker-start="url(#ar)" marker-end="url(#ar)"/>' % (a2[0], a2[1], b2[0], b2[1], ACC))
        mx, my = (a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2
        ang = math.degrees(math.atan2(dy, dx))
        if ang > 90 or ang < -90:
            ang += 180
        sgn = 1 if off >= 0 else -1
        if tside == 'below':
            sgn = -sgn
        tx, ty = mx + nx * 9 * sgn, my + ny * 9 * sgn
        if abs(dx) < 1e-6:          # vertical dimension: text beside it, upright
            self.items.append('<text x="%.2f" y="%.2f" font-family="%s" font-size="12" font-weight="600" fill="%s" '
                              'text-anchor="%s" dominant-baseline="middle">%s</text>'
                              % (mx + 6 * (1 if (tside or ('r' if sgn > 0 else 'l')) == 'r' else -1), my, FONT, ACC,
                                 'start' if (tside or ('r' if sgn > 0 else 'l')) == 'r' else 'end', escape(label)))
        else:
            self.items.append('<text x="%.2f" y="%.2f" font-family="%s" font-size="12" font-weight="600" fill="%s" '
                              'text-anchor="middle" dominant-baseline="middle" transform="rotate(%.1f %.2f %.2f)">%s</text>'
                              % (tx, ty, FONT, ACC, ang, tx, ty, escape(label)))

    def stack(self, x, spans, gap=15):
        """Vertical chain of dimensions at model x; labels to the right, pushed apart so they never overlap."""
        X = self.X(x)
        want = []
        for a, b, lab in spans:
            ya, yb = self.Y(a), self.Y(b)
            for yy in (ya, yb):
                self.items.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="0.7"/>'
                                  % (X - 5, yy, X + 5, yy, ACC))
            self.items.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="1.1" '
                              'marker-start="url(#ar)" marker-end="url(#ar)"/>' % (X, ya, X, yb, ACC))
            want.append([(ya + yb) / 2, lab, (ya + yb) / 2])
        want.sort(key=lambda w: -w[0])           # bottom label first
        for i in range(1, len(want)):
            if want[i - 1][0] - want[i][0] < gap:
                want[i][0] = want[i - 1][0] - gap
        for ylab, lab, ymid in want:
            if abs(ylab - ymid) > 1:
                self.items.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#999" stroke-width="0.7"/>'
                                  % (X + 2, ymid, X + 14, ylab))
            self.items.append('<text x="%.2f" y="%.2f" font-family="%s" font-size="12" font-weight="600" fill="%s" '
                              'dominant-baseline="middle">%s</text>' % (X + 16, ylab, FONT, ACC, escape(lab)))

    def leader(self, p, q, label, anchor='start'):
        self.line(p, q, '#555', 0.8)
        self.text(q[0], q[1], label, anchor=anchor, dx=4 if anchor == 'start' else -4, dy=4)

    def save(self, name, title, note='default settings'):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
               '<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
               'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker></defs>'
               '<rect width="100%%" height="100%%" fill="#ffffff"/>'
               '<text x="12" y="20" font-family="%s" font-size="13" font-weight="600" fill="#222">%s</text>'
               '<text x="%d" y="%d" font-family="%s" font-size="11" fill="#7a8590" text-anchor="end">true scale · '
               '%s · grid 1 mm</text>%s%s</svg>'
               % (self.w, self.h, self.w, self.h, ACC, FONT, escape(title), self.w - 10, self.h - 8, FONT, escape(note),
                  self.grid(), ''.join(self.items)))
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as fh:
            fh.write(svg)

    def grid(self):
        if self.k < 6:
            return ''
        g = []
        for i in range(int(math.floor(self.u0)), int(math.ceil(self.u1)) + 1):
            g.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#eef1f4" stroke-width="%s"/>'
                     % (self.X(i), self.Y(self.v0), self.X(i), self.Y(self.v1), 1 if i % 5 == 0 else 0.5))
        for j in range(int(math.floor(self.v0)), int(math.ceil(self.v1)) + 1):
            g.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#eef1f4" stroke-width="%s"/>'
                     % (self.X(self.u0), self.Y(j), self.X(self.u1), self.Y(j), 1 if j % 5 == 0 else 0.5))
        return ''.join(g)


# ---------------------------------------------------------------------------------------------- geometry

def rrect(w, h, r, cx=0.0, cy=0.0):
    r = max(0.0, min(r, w / 2 - 1e-6, h / 2 - 1e-6))
    b = box(cx - w / 2 + r, cy - h / 2 + r, cx + w / 2 - r, cy + h / 2 - r)
    return b.buffer(r, resolution=32) if r > 0 else box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def circ(y, z, r):
    return Point(y, z).buffer(r, resolution=64)


def teardrop(y, z, r):
    k = r * math.sqrt(0.5)
    return unary_union([circ(y, z, r), Polygon([(y - k, z + k), (y + k, z + k), (y, z + r * math.sqrt(2))])])


def shell_yz(S, g, role, seal=True):
    """YZ section of base or lid through a side wall at a place with no knuckle, local frame
    (floor at z=0, seam at z=H). Only the +Y half is needed (mirror for -Y)."""
    H = g['Hb'] if role == 'base' else g['Hl']
    Wd, t, f, e, hr, c = S['size_y'], S['wall'], S['floor'], S['rim_ext'], S['rim_h'], S['chamfer']
    zr0 = H - hr - e
    y = Wd / 2
    outer = Polygon([(0, 0), (y - c, 0), (y, c), (y, zr0), (y + e, zr0 + e), (y + e, H), (0, H)])
    body = outer.difference(box(-1, f, y - t, H + 1))
    yc = y + (e - t) / 2
    if seal and S['seal'] == 'tongue':
        if role == 'base':
            body = body.difference(circ(yc, H, S['groove_r']))
        else:
            body = body.union(circ(yc, H, S['tongue_r']).difference(box(-1, -1, 999, H)))
    if seal and S['seal'] == 'gasket' and role == 'base':
        w = S['gasket_w']
        body = body.difference(box(yc - w / 2, H - S['gasket_d'], yc + w / 2, H + 1))
    return body


def to_assembly(geom, g):
    """Lid local (floor-down) -> assembly: z' = Hb + Hl - z."""
    return affinity.affine_transform(geom, [1, 0, 0, -1, 0, g['Hb'] + g['Hl']])


def knuckle(S, g, side, zc, flat_top):
    (yc, zc_, r), pts = T.knuckle_outline(S, g, side, zc, flat_top)
    return unary_union([circ(yc, zc_, r), Polygon(pts)])


def mirror_y(geom):
    return affinity.scale(geom, xfact=-1, yfact=1, origin=(0, 0))


def latch_geom(S, g):
    hw = g['hw']
    sp = T.latch_slot_points(S, hw)
    yp, zP = g['yp_l'], g['Hb'] - hw['dz']
    kr = hw['kr']
    u_in = -(hw['pin_off'] - 1.7 * hw['k'])
    vt = sp['ro'] + 2.0 * hw['k']
    tl = S['latch_tab']
    parts = [circ(0, 0, kr - 0.05), box(u_in, 0, kr - 0.05, vt)]
    if tl > 0:
        lean = min(2.5, tl * 0.35)
        parts.append(Polygon([(u_in, vt - 1), (kr - 0.05, vt - 1), (kr - 0.05 + lean, vt + tl), (u_in + lean + 0.8, vt + tl)]))
    body = unary_union(parts)
    ro, ri, rb, s, a = sp['ro'], sp['ri'], sp['rb'], sp['s'], sp['a_end']
    Iu, Iv = sp['I']
    arc = lambda r, a0, a1, n=40: [(-r * math.sin(a0 + (a1 - a0) * i / n), r * math.cos(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    sector = Polygon(arc(ro, 0, a) + arc(ri, a, 0))          # band the bolt travels through when opening
    slot = unary_union([sector, circ(0, s, rb)])            # + the seat; the step at ri is the snap
    body = body.difference(slot).difference(circ(0, 0, hw['hole_mid'] / 2))
    # latch frame (u outward, v up from pivot) -> section (y, z): y = -(yp + u), z = zP + v
    return affinity.affine_transform(body, [-1, 0, 0, 1, -yp, zP])


def pockets_yz(sec, S, x=0.0):
    """Section of a compartment block along Y at x: block minus the pockets crossing x."""
    Wf, top, z0 = sec['Wf'], sec['top'], sec['z0']
    yc = sec.get('yc', 0.0)
    blk = box(yc - Wf / 2, z0, yc + Wf / 2, top)
    cut = []
    for pk in sec['pockets']:
        if pk['x0'] - 1e-6 <= x <= pk['x1'] + 1e-6:
            minhalf = min(pk['x1'] - pk['x0'], pk['y1'] - pk['y0']) / 2
            rs = max(0.0, min(S['scoop_r'], pk['depth'] - 0.5, minhalf - 0.3))
            r = box(pk['y0'], top - pk['depth'], pk['y1'], top + 1)
            if rs > 0.3:
                r = unary_union([r.buffer(-rs, join_style=1).buffer(rs, join_style=1, resolution=24),
                                 box(pk['y0'], top - pk['depth'] + rs, pk['y1'], top + 1)])
            cut.append(r)
    out = blk.difference(unary_union(cut)) if cut else blk
    if sec.get('head'):                       # base head room: outer walls carry on up
        cw = S['comp_wall']
        out = unary_union([out, box(yc - Wf / 2, top, yc - Wf / 2 + cw, top + sec['head']),
                           box(yc + Wf / 2 - cw, top, yc + Wf / 2, top + sec['head'])])
    lip = sec.get('lip')
    if lip and abs(x) >= sec['Lf'] / 2 - lip['len']:
        lw = lip['W'] / 2
        out = unary_union([out, box(-lw, z0, yc - Wf / 2, z0 + lip['h'])])      # front lip only
        r = min(1.0, 0.4 * lip['inset'])                      # lip-top-to-wall fillet (closing rounds inside corners only)
        out = out.buffer(r, join_style=1, resolution=16).buffer(-r, join_style=1, resolution=16)
    return out


def offset_tab_yz(S, pk, top):
    tt, drop, td, yb = S['tab_thick'], S['tab_drop'], pk['td'], pk['y1']
    zt = top - drop
    return Polygon([(yb + 0.4, zt), (yb - td, zt), (yb - td, zt - tt), (yb, zt - tt - td), (yb + 0.4, zt - tt - td)])


# ---------------------------------------------------------------------------------------------- figures

def fig_box(S, g):
    L, W, e, R = S['size_x'], S['size_y'], S['rim_ext'], S['corner_R']
    hw = g['hw']
    span, kw, kr = hw['span'], hw['kw'], hw['kr']
    f = Fig(-L / 2 - 8, L / 2 + 8, -g['yp_l'] - kr - 4, g['yp_h'] + kr + 4, 2.6, pad=(40, 60, 150, 60))
    f.geom(rrect(L + 2 * e, W + 2 * e, R + e), 'base', opacity=0.6)
    f.geom(rrect(L, W, R), 'lid')
    for xc in g['units']:
        xl, xr = xc - span / 2, xc + span / 2
        for x0 in (xl, xr - kw):
            f.geom(box(x0, W / 2 + e - 0.5, x0 + kw, g['yp_h'] + kr), 'base')                 # base hinge knuckles
            f.geom(box(x0, -(g['yp_l'] + kr), x0 + kw, -(W / 2 + e - 0.5)), 'base')           # base latch knuckles
        f.geom(box(xl + kw + hw['gap'], W / 2 + e - 0.5, xr - kw - hw['gap'], g['yp_h'] + kr), 'lid')
        f.geom(box(xl + kw + hw['gap'], -(g['yp_l'] + kr + 1.5), xr - kw - hw['gap'], -(W / 2 + e + 0.3)), 'latch')
    f.text(0, W / 2 - 10, 'hinge side (back)', 'middle')
    f.text(0, -W / 2 + 8, 'latch side (front)', 'middle')
    f.dim((-L / 2, W / 2), (L / 2, W / 2), -(g['yp_h'] + kr - W / 2) * f.k - 18, 'Width (X) %.1f' % L)
    f.dim((L / 2, W / 2), (L / 2, -W / 2), -(e + 8) * f.k - 30, 'Depth (Y) %.1f' % W, tside='r')
    xl0 = g['units'][0] - span / 2
    f.dim((-L / 2, -W / 2), (xl0, -W / 2), (g['yp_l'] + kr - W / 2) * f.k + 22, 'Inset %g' % S['hw_inset'], tside='below')
    ox, oy, oz = g['outer']
    f.text(L / 2 + e + 14, -W / 2 - 4, 'overall incl. rim', 'start', 11, '#555', dy=8)
    f.text(L / 2 + e + 14, -W / 2 - 4, 'and hinges: %.1f × %.1f' % (ox, oy), 'start', 11, '#555', dy=22)
    f.save('box.svg', 'Box size — top view (lid in blue, base/rim in grey, latches yellow)')


def fig_height(S, g, xcut=-15.0, note=None):
    Wd, t, f_ = S['size_y'], S['wall'], S['floor']
    base = shell_yz(S, g, 'base')
    lid = to_assembly(shell_yz(S, g, 'lid'), g)
    full = lambda geom: unary_union([geom, mirror_y(geom)])
    fg = Fig(-Wd / 2 - 6, Wd / 2 + 6, -2, g['H'] + 2, 4.0, pad=(40, 40, 380, 30))
    fg.geom(full(base), 'base')
    fg.geom(full(lid), 'lid')
    sec = {s_['kind']: s_ for s_ in g['sections']}
    if 'base' in sec:
        fg.geom(pockets_yz(sec['base'], S, xcut).intersection(box(-Wd / 2 + t, -1, Wd / 2 - t, 999)), 'comp')
    if 'tray' in sec:
        tr = sec['tray']
        fg.geom(pockets_yz(tr, S, xcut), 'tray')
        if tr.get('handle') == 'center' and tr['handle_axis'] == 'x':
            th = S['handle_t']
            fg.geom(box(tr['handle_pos'] - th / 2, tr['z0'] + tr['floor'], tr['handle_pos'] + th / 2, tr['handle_top']), 'tray')
    fg.line((-Wd / 2 - 4, g['Hb']), (Wd / 2 + 4, g['Hb']), '#555', 0.8, '5 4')
    fg.text(-Wd / 2 - 4, g['Hb'], 'seam', 'end', 11, dx=-2, dy=4)
    spans = [(0, f_, 'Floor %g' % f_)]
    z = f_
    if 'base' in sec:
        b_ = sec['base']
        if b_['h'] > 0:
            spans.append((z, z + b_['h'], 'Base ribs %g' % b_['h'])); z += b_['h']
        if b_.get('head'):
            spans.append((z, z + b_['head'], 'Base head room %g' % b_['head'])); z += b_['head']
    if 'tray' in sec:
        tr = sec['tray']
        spans.append((z, z + tr['h'], 'Tray ribs %g' % tr['h'])); z += tr['h']
        spans.append((z, g['ceiling'], 'Tray head room %.1f' % (g['ceiling'] - z)))
        if 'handle_top' in tr:
            fg.leader((tr['handle_pos'], tr['handle_top'] - 1), (Wd / 2 + 4, tr['handle_top'] + 6),
                      'handle (%s)' % ('full height' if S['handle_ext'] == 'full' else 'half head room'))
    else:
        spans.append((z, g['ceiling'], 'Space %.1f' % (g['ceiling'] - z)))
    spans.append((g['ceiling'], g['H'], 'Lid top %g' % f_))
    x1 = Wd / 2 + 10
    fg.stack(x1, spans)
    x2 = x1 + 175 / fg.k
    fg.stack(x2, [(0, g['Hb'], 'Hinge %.1f' % g['Hb']), (g['Hb'], g['H'], 'Lid %.1f' % g['Hl'])])
    fg.stack(x2 + 78 / fg.k, [(0, g['H'], 'Height %.1f' % g['H'])])
    fg.save('height.svg', 'Height — section through the closed box (cut %g mm left of centre)' % -xcut,
            note if note else 'default settings')


def fig_rim(S, g, seal, name, title):
    S2 = dict(S, seal=seal)
    Wd, t, e, hr = S['size_y'], S['wall'], S['rim_ext'], S['rim_h']
    Hb = g['Hb']
    base = shell_yz(S2, g, 'base')
    lid = to_assembly(shell_yz(S2, g, 'lid'), g)
    y0, y1 = Wd / 2 - 6, Wd / 2 + e + 3
    fg = Fig(y0, y1, Hb - 9, Hb + 7, 26, pad=(30, 40, 190, 30))
    clip = box(y0, Hb - 9, y1, Hb + 7)
    fg.geom(base.intersection(clip), 'base')
    fg.geom(lid.intersection(clip), 'lid')
    yc = Wd / 2 + (e - t) / 2
    if seal == 'gasket':
        w = S['gasket_w'] - 2 * S['gasket_clear']
        fg.geom(box(yc - w / 2, Hb - S['gasket_d'], yc + w / 2, Hb + S['gasket_squish']), 'tpu')
        fg.text(y0 + 0.3, Hb - 6, 'orange: TPU gasket,', 'start', 11, '#8a4a12')
        fg.text(y0 + 0.3, Hb - 6.6, 'shown uncompressed', 'start', 11, '#8a4a12')
    fg.line((y0, Hb), (y1, Hb), '#555', 0.8, '5 4')
    fg.text(y1, Hb, 'seam', 'start', 11, dx=4, dy=4)
    zr0 = Hb - hr - e
    fg.dim((Wd / 2 - t, Hb - 8.6), (Wd / 2, Hb - 8.6), -14, 'Wall %g' % t, tside='below')
    fg.dim((Wd / 2, zr0), (Wd / 2 + e, zr0), -28, 'Rim overhang %g' % e, tside='below')
    fg.dim((Wd / 2 + e, zr0 + e), (Wd / 2 + e, Hb), (y1 - Wd / 2 - e) * fg.k - 8, 'Rim height %g' % hr, tside='r')
    notes = [((Wd / 2 + e * 0.5, zr0 + e * 0.5), '45° flare')]
    if seal == 'tongue':
        notes += [((yc + S['groove_r'] * 0.7, Hb - S['groove_r'] * 0.7), 'Groove R%g (base)' % S['groove_r']),
                  ((yc + S['tongue_r'] * 0.6, Hb + S['tongue_r'] * 0.6), 'Tongue R%g (lid)' % S['tongue_r'])]
    if seal == 'gasket':
        w = S['gasket_w']
        notes += [((yc + w / 2 - 0.2, Hb - S['gasket_d'] + 0.3), 'Channel %g wide × %g deep' % (w, S['gasket_d'])),
                  ((yc, Hb + S['gasket_squish']), 'Squish %g above the rim' % S['gasket_squish'])]
    zs = [Hb + 5, Hb + 2.5, Hb - 5.5, Hb - 7.5][:len(notes)] if len(notes) > 1 else [zr0 - 1]
    zs = sorted(zs, reverse=True)
    notes.sort(key=lambda n: -n[0][1])
    for (p, lab), zt in zip(notes, zs):
        fg.leader(p, (y1 + 0.6, zt), lab)
    fg.text(y0 + 0.3, Hb - 4, 'inside', 'start', 11, '#555')
    fg.text(y1 - 0.3, Hb - 7.6, 'outside', 'end', 11, '#555')
    fg.save(name, title)


def fig_hinge(S, g):
    hw = g['hw']
    Hb, Hl, Wd, e = g['Hb'], g['Hl'], S['size_y'], S['rim_ext']
    kr, yp = hw['kr'], g['yp_h']
    base = shell_yz(S, g, 'base')
    lid = to_assembly(shell_yz(S, g, 'lid'), g)
    y0, y1 = Wd / 2 - 4, yp + kr + 3
    fg = Fig(y0, y1, Hb - 16, Hb + 9, 14, pad=(30, 40, 30, 30))
    off = (y1 - y0) + 4        # second panel to the right
    fg.u1 += off
    fg.w = (fg.u1 - fg.u0) * fg.k + fg.pl + fg.pr
    clip = box(y0, Hb - 16, y1, Hb + 9)
    # panel 1: at an outer (base) knuckle
    b1 = unary_union([base, knuckle(S, g, +1, Hb, False)]).difference(teardrop(yp, Hb, hw['hole'] / 2))
    fg.geom(b1.intersection(clip), 'base')
    fg.geom(lid.intersection(clip), 'lid')
    fg.geom(circ(yp, Hb, hw['d'] / 2), 'bolt', opacity=0.5)
    fg.text(y0 + 0.2, Hb + 8, 'at an outer knuckle (base, bolt threads in)', 'start', 12, bold=True)
    fg.dim((yp, Hb), (yp + kr, Hb), 3.5 * fg.k, 'R%.2f' % kr, tside='below')
    fg.dim((Wd / 2 + e, Hb), (yp, Hb), -(kr + 2.5) * fg.k, 'axis %.1f out' % hw['hinge_off'])
    fg.leader((yp, Hb + hw['hole'] / 2 * 1.3), (yp + 2.2, Hb + 6.5), 'teardrop Ø%.2f' % hw['hole'])
    # panel 2: at the lid knuckle
    lid_k = to_assembly(knuckle(S, g, +1, Hl, False).difference(teardrop(yp, Hl, hw['hole_mid'] / 2)), g)
    l2 = unary_union([lid, lid_k])
    sh = lambda geom: affinity.translate(geom, off, 0)
    fg.geom(sh(base.intersection(clip)), 'base')
    fg.geom(sh(l2.intersection(clip)), 'lid')
    fg.geom(sh(circ(yp, Hb, hw['d'] / 2)), 'bolt', opacity=0.5)
    fg.text(y0 + off + 0.2, Hb + 8, 'at the middle knuckle (lid, turns on the bolt)', 'start', 12, bold=True)
    for k_ in (0, off):
        fg.line((y0 + k_, Hb), (y1 + k_, Hb), '#555', 0.8, '5 4')
    fg.save('hinge.svg', 'Hinge — sections at the two knuckle types (%s × %g)' % (T.bolt_name(hw['d']), hw['span']))


def fig_latch(S, g):
    hw = g['hw']
    Hb, Hl, Wd, e = g['Hb'], g['Hl'], S['size_y'], S['rim_ext']
    kr, yp, dz = hw['kr'], g['yp_l'], hw['dz']
    base = mirror_y(shell_yz(S, g, 'base'))
    lid = to_assembly(mirror_y(shell_yz(S, g, 'lid')), g)
    lt = latch_geom(S, g)
    minx, miny, maxx, maxy = lt.bounds
    y0, y1 = minx - 3, -Wd / 2 + 5
    z0, z1 = Hb - dz - kr - 6, maxy + 3
    fg = Fig(y0, y1, z0, z1, 14, pad=(170, 40, 30, 30))
    clip = box(y0, z0, y1, z1)
    fg.geom(base.intersection(clip), 'base')
    fg.geom(lid.intersection(clip), 'lid')
    # knuckles behind the latch (outer knuckles), drawn dashed
    k_base = knuckle(S, g, -1, Hb - dz, True)
    k_lid = to_assembly(knuckle(S, g, -1, Hl - dz, True), g)
    fg.geom(k_base.intersection(clip), 'ghost', dash=True)
    fg.geom(k_lid.intersection(clip), 'ghost', dash=True)
    fg.geom(lt, 'latch')
    fg.geom(circ(-yp, Hb - dz, hw['d'] / 2), 'bolt')
    fg.geom(circ(-yp, Hb + dz, hw['d'] / 2), 'bolt')
    fg.line((y0, Hb), (y1, Hb), '#555', 0.8, '5 4')
    fg.text(y1, Hb, 'seam', 'end', 11, dx=-2, dy=14)
    fg.leader((-yp - 1, Hb - dz - 1), (y0 - 0.5, Hb - dz - 4), 'pivot bolt (base)', 'end')
    fg.leader((-yp - 1, Hb + dz + 1), (y0 - 0.5, Hb + dz + 4), 'catch bolt (lid)', 'end')
    fg.leader((minx + 1, maxy - 2), (y0 - 0.5, maxy - 1), 'thumb tab', 'end')
    fg.dim((minx - 1.5, Hb - dz), (minx - 1.5, Hb + dz), 0.001, 'bolts %.1f apart' % (2 * dz), tside='l')
    fg.text(y0 + 0.2, z0 + 1, 'dashed: knuckles either side of the latch', 'start', 11, '#555')
    fg.save('latch.svg', 'Latch — section through the middle of a latch, closed')


def fig_hinge_top(S, g):
    hw = g['hw']
    span, kw, gap, mid = hw['span'], hw['kw'], hw['gap'], hw['mid']
    d = hw['d']
    fg = Fig(-4, span + 4, -6, 10, 16, pad=(30, 50, 30, 50))
    fg.geom(box(0, 0, kw, 8), 'base')
    fg.geom(box(span - kw, 0, span, 8), 'base')
    fg.geom(box(kw + gap, 0, span - kw - gap, 8), 'lid')
    fg.geom(box(-3, 4 - d / 2 - 0.4, 0, 4 + d / 2 + 0.4), 'bolt')
    fg.geom(box(0, 4 - d / 2, span, 4 + d / 2), 'bolt', opacity=0.55)
    fg.text(kw / 2, 8, 'base', 'middle', 11, dy=-6)
    fg.text(span / 2, 8, 'lid knuckle', 'middle', 11, dy=-6)
    fg.text(span - kw / 2, 8, 'base', 'middle', 11, dy=-6)
    fg.dim((0, 0), (span, 0), 34, 'Bolt length %g' % span)
    fg.dim((0, 0), (kw, 0), 14, '%g' % kw)
    fg.dim((kw + gap, 8), (span - kw - gap, 8), -24, '%.1f' % mid)
    fg.save('hinge_top.svg', 'One hinge from above — the bolt passes through all three knuckles')


def fig_labels(S, g):
    tr = [s for s in g['sections'] if s['kind'] == 'tray']
    sec = tr[0] if tr else g['sections'][0]
    pk = max(sec['pockets'], key=lambda p: p['y1'])
    pk = dict(pk, style='offset', td=min(S['tab_depth'], pk['depth'] - S['tab_thick'] - 2 - S['tab_drop'], pk['y1'] - pk['y0'] - 4))
    top = sec['top']
    yb = pk['y1']
    y0, y1 = yb - pk['td'] - 8, yb + S['comp_wall'] + 1
    z0, z1 = top - pk['depth'] - 2, top + 2
    fg = Fig(y0, y1, z0, z1, 16, pad=(30, 40, 200, 30))
    blk = pockets_yz(sec, S, x=(pk['x0'] + pk['x1']) / 2).intersection(box(y0, z0, y1, z1))
    fg.geom(unary_union([blk, offset_tab_yz(S, pk, top)]), 'tray')
    th = min(pk['td'] - 2.0, 7.0)
    yc = yb - pk['td'] / 2
    fg.geom(box(yc - th / 2, top - S['tab_drop'], yc + th / 2, top), 'text')
    fg.text(yc, top, 'raised text (own body)', 'middle', 11, '#8a4a12', dy=-8)
    fg.line((y0, top), (y1, top), '#555', 0.8, '5 4')
    fg.dim((yb - pk['td'] - 1.5, top - S['tab_drop']), (yb - pk['td'] - 1.5, top), 0.001, 'drop %g' % S['tab_drop'], tside='l')
    fg.dim((yb - pk['td'], top - S['tab_drop'] - S['tab_thick'] - pk['td'] - 1.5), (yb, top - S['tab_drop'] - S['tab_thick'] - pk['td'] - 1.5), 0.001, 'Tab depth %.1f' % pk['td'])
    fg.dim((y1, top - S['tab_drop']), (y1, top - S['tab_drop'] - S['tab_thick']), -14, 'thickness %g' % S['tab_thick'])
    zf = top - pk['depth']
    fg.geom(box(y0 + 2, zf - S['label_depth'], y0 + 6, zf), 'text', opacity=0.9)
    fg.leader((y0 + 4, zf - S['label_depth'] / 2), (y1 + 0.4, zf + 1.5), 'Floor label: cut %g deep' % S['label_depth'])
    fg.save('labels.svg', 'Labels — offset tab (sunk %g, letters raised %g) and floor label' % (S['tab_drop'], S['tab_drop']))


def fig_walls(S, g, xcut=-15.0):
    Wd, t = S['size_y'], S['wall']
    base = shell_yz(S, g, 'base')
    full = lambda geom: unary_union([geom, mirror_y(geom)])
    sec = {s['kind']: s for s in g['sections']}
    y0, y1 = Wd / 2 - 22, Wd / 2 + S['rim_ext'] + 2
    z_top = sec['tray']['top'] + 3 if 'tray' in sec else g['Hb'] + 2
    fg = Fig(y0, y1, -1, z_top, 11, pad=(30, 40, 230, 30))
    clip = box(y0, -1, y1, z_top)
    fg.geom(full(base).intersection(clip), 'base')
    if 'base' in sec:
        fg.geom(pockets_yz(sec['base'], S, xcut).intersection(box(-Wd / 2 + t, -1, Wd / 2 - t, 999)).intersection(clip), 'comp')
    if 'tray' in sec:
        fg.geom(pockets_yz(sec['tray'], S, xcut).intersection(clip), 'tray')
    S_ = S
    tw = Wd / 2 - t
    fg.dim((tw, 1), (Wd / 2, 1), 14, 'Wall %g' % t)
    if 'base' in sec:
        b = sec['base']
        fg.leader((tw - S_['comp_wall'] / 2, b['top'] - 3), (y1 + 0.5, b['top'] - 3), 'ledge %g (tray sits on it)' % S_['comp_wall'])
        fg.leader((tw - S_['comp_wall'] - 0.9, S['floor'] + 0.9), (y1 + 0.5, S['floor'] + 3), 'floor fillet (scoop)')
    if 'tray' in sec:
        tr = sec['tray']
        gap = tw - (tr['yc'] + tr['Wf'] / 2)
        lab = ('gap %.1f = clearance %g + lip inset %g' % (gap, S_['tray_clear'], tr['lip']['inset'])
               if gap > S_['tray_clear'] + 0.01 else 'clearance %g' % S_['tray_clear'])
        fg.leader((tr['yc'] + tr['Wf'] / 2 + gap / 2, tr['top'] - 4), (y1 + 0.5, tr['top'] - 4), lab)
        fg.leader((tr['yc'] + tr['Wf'] / 2 - S_['comp_wall'] / 2, tr['top'] - 1), (y1 + 0.5, tr['top'] - 0.5), 'tray wall %g' % S_['comp_wall'])
        fg.dim((y0 + 2, tr['z0']), (y0 + 2, tr['z0'] + tr['floor']), 14, 'tray floor %g' % tr['floor'])
    fg.save('walls.svg', 'Walls — base compartments and tray at the side wall (cut %g mm left of centre)' % -xcut)


def fig_tray_lips(S, g):
    """Side section at the latch side: closed lid, the arc its lowest inner edge sweeps when opening,
    and the tray cut through a lip (end zone)."""
    tr = [s_ for s_ in g['sections'] if s_['kind'] == 'tray'][0]
    lip = tr['lip']
    Hb, Wd, t, e = g['Hb'], S['size_y'], S['wall'], S['rim_ext']
    base = mirror_y(shell_yz(S, g, 'base'))
    lid = to_assembly(mirror_y(shell_yz(S, g, 'lid')), g)
    y0, y1 = -Wd / 2 - e - 2, -Wd / 2 + 14
    z0, z1 = tr['z0'] - 3, tr['top'] + 4
    fg = Fig(y0, y1, z0, z1, 12, pad=(30, 40, 230, 30))
    clip = box(y0, z0, y1, z1)
    fg.geom(base.intersection(clip), 'base')
    fg.geom(lid.intersection(clip), 'lid', opacity=0.55)
    xl = -(tr['Lf'] / 2 - lip['len'] / 2)                     # inside a lip zone
    fg.geom(pockets_yz(tr, S, xl).intersection(clip), 'tray')
    # the lid's lowest inner front edge swings on a circle about the hinge pin
    yp, Rl = g['yp_h'], g['yp_h'] + Wd / 2 - t
    pts = []
    for k in range(121):
        a = math.radians(k * 0.15)
        y, z = yp - Rl * math.cos(a), Hb + Rl * math.sin(a)
        if y0 <= y <= y1 and z0 <= z <= z1:
            pts.append((y, z))
    for a_, b_ in zip(pts[:-1], pts[1:]):
        fg.line(a_, b_, '#d9480f', 1.6, '6 4')
    fg.line((y0, Hb), (y1, Hb), '#555', 0.8, '5 4')
    fg.text(y1, Hb, 'seam', 'end', 11, dx=-2, dy=-5)
    wf = tr['yc'] - tr['Wf'] / 2
    fg.dim((wf - lip['inset'], tr['top'] - 2), (wf, tr['top'] - 2), -16, 'inset %g' % lip['inset'])
    if pts:
        fg.leader(pts[len(pts) // 2], (y1 + 0.5, pts[len(pts) // 2][1]), 'lid swing (lowest inner edge)')
    fg.leader((wf + 0.3, tr['top'] - 0.5), (y1 + 0.5, tr['top'] - 0.5), 'tray wall clears by %.1f' % tr['swing_clear'])
    fg.leader((wf - lip['inset'] / 2, tr['z0'] + lip['h'] / 2), (y1 + 0.5, tr['z0'] + 2), 'lip %g tall, full width: locates the tray' % lip['h'])
    fg.save('tray_lips.svg', 'Tray lips — latch side, section through a lip, lid closed')


def fig_tray_lips_top(S, g):
    """Plan of the tray footprint: set-in body and the lips at each end."""
    tr = [s_ for s_ in g['sections'] if s_['kind'] == 'tray'][0]
    lip = tr['lip']
    Lf, Wb, W, R = tr['Lf'], tr['Wf'], lip['W'], lip['R']
    fg = Fig(-Lf / 2 - 6, Lf / 2 + 6, -W / 2 - 6, W / 2 + 14, 3.2, pad=(30, 60, 30, 40))
    full = rrect(Lf, W, R)
    body = rrect(Lf, Wb, min(R, Wb / 2 - 0.5), cy=tr['yc'])
    xs = Lf / 2 - lip['len']
    r = min(1.0, 0.4 * lip['inset'])
    outline = unary_union([body, full.difference(box(-xs, -W, xs, W))])
    outline = outline.buffer(r, join_style=1, resolution=16).buffer(-r, join_style=1, resolution=16)   # inside joints
    outline = outline.buffer(-r, join_style=1, resolution=16).buffer(r, join_style=1, resolution=16)   # outer corners
    lips = outline.difference(body)
    fg.geom(body, 'tray')
    fg.geom(lips, 'comp')
    pct = round(100 * lip['len'] / Lf)
    fg.dim((-Lf / 2, -W / 2), (-xs, -W / 2), 14, 'lip %d%%' % pct)
    fg.dim((xs, -W / 2), (Lf / 2, -W / 2), 14, 'lip %d%%' % pct)
    fg.text(0, 0, 'tray body (front set in %g, back full width)' % lip['inset'], 'middle', 12)
    fg.text(0, -W / 2 - 3, 'latch side (front)', 'middle', 11, '#555')
    fg.text(0, W / 2 + 4, 'hinge side (back, full width)', 'middle', 11, '#555')
    fg.save('tray_lips_top.svg', 'Tray lips — footprint from above')


def main():
    S = copy.deepcopy(T.DEFAULTS)
    # a representative layout so dividers, tabs and the handle show up
    S['base_layout'] = json.dumps([{'r': [0, 0, .5, 1], 's': 'offset', 't': 'BITS', 'd': None},
                                   {'r': [.5, 0, 1, .5], 's': 'offset', 't': 'M3', 'd': None},
                                   {'r': [.5, .5, 1, 1], 's': 'floor', 't': 'NOZZLES', 'd': None}])
    S['tray_layout'] = json.dumps([{'r': [0, 0, 1, .5], 's': 'offset', 't': 'TOOLS', 'd': None},
                                   {'r': [0, .5, 1, 1], 's': 'offset', 't': 'SPARES', 'd': None}])
    g = T.compute(S)
    fig_box(S, g)
    Sh = dict(S, base_head=6.0, hinge_h=S['hinge_h'] + 6.0)      # show the head room feature
    fig_height(Sh, T.compute(Sh), note='defaults + 6 mm base head room')
    fig_rim(S, g, 'tongue', 'rim_tongue.svg', 'Rim — tongue & groove (default)')
    fig_rim(S, g, 'gasket', 'rim_gasket.svg', 'Rim — TPU gasket')
    fig_rim(S, g, 'none', 'rim_none.svg', 'Rim — no seal')
    fig_hinge(S, g)
    fig_hinge_top(S, g)
    fig_latch(S, g)
    fig_labels(S, g)
    fig_walls(S, g)
    fig_tray_lips(S, g)
    fig_tray_lips_top(S, g)
    print('wrote', sorted(os.listdir(OUT)))


if __name__ == '__main__':
    main()
