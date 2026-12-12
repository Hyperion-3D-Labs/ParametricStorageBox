# ParametricStorageBox - parametric hinged toolbox with built-in base compartments + one removable tray
# for Fusion 360. Hinge/latch layout follows the X1/P1 Toolbox reference; hardware = bolt size + length.
# Parametric Storage Box (c) 2026 Hyperion-inc90 - CC BY-NC-SA 4.0, see LICENSE
#
# Coordinates (assembly): X = length, Y = width (front/latch = -Y, back/hinge = +Y), Z up.
# Base floor at z=0, seam at z=Hb, lid shown closed. All settings are in mm.

import json, math, os, re, time, traceback

try:
    import adsk.core, adsk.fusion
    HAVE_ADSK = True
except ImportError:  # allows offline testing of the layout math
    HAVE_ADSK = False

VERSION = '1.11.0'   # keep in step with ParametricStorageBox.manifest
ATTR = 'ParametricStorageBox'
OLD_ATTRS = ('ToolboxDesigner',)   # names used before 1.11.0; still read so older boxes can be edited
CMD_ID = 'psbDesignerCmd'
OLD_CMD_IDS = ('tbDesignerCmd', 'tbDesignerRebuildCmd')   # old/removed commands, cleaned up on start
PANEL_ID = 'SolidCreatePanel'
BED = 256.0  # P1S / X1 build plate
HERE = os.path.dirname(os.path.abspath(__file__))

HANDLE_STYLES = ['none', 'center', 'notches']
LABEL_STYLES = ['none', 'offset', 'floor']
HANDLE_NAMES = {'none': 'None', 'center': 'Center', 'notches': 'Notches'}
LID_STYLES = ['engrave', 'inlay']
TAB_ALIGNS = ['center', 'left', 'right']
TAB_ALIGN_NAMES = {'center': 'Center', 'left': 'Left', 'right': 'Right'}
HANDLE_EXT_NAMES = {'half': 'Half tray head room', 'full': 'Full height'}
SEALS = ['tongue', 'gasket', 'none']
SEAL_NAMES = {'tongue': 'Tongue & groove', 'gasket': 'Gasket (TPU)', 'none': 'None (flat)'}
BOLTS = {'M2.5': 2.5, 'M3': 3.0, 'M4': 4.0, 'M5': 5.0}
EPS = 1e-4

DEFAULTS = {
    # box
    'size_x': 163.4, 'size_y': 100.4, 'size_z': 54.8, 'fit_height': 1,
    'corner_R': 7.0, 'wall': 2.0, 'floor': 2.0, 'lid_top': 2.0,
    'rim_ext': 2.0, 'rim_h': 3.0, 'chamfer': 2.0,
    'seal': 'tongue', 'groove_r': 1.0, 'tongue_r': 0.8,
    'gasket_w': 2.0, 'gasket_d': 1.5, 'gasket_squish': 0.4, 'gasket_clear': 0.15,
    # hardware: bolt size + length, everything else derived
    'hw_count': 0, 'hw_inset': 12.0, 'bolt_d': 3.0, 'bolt_len': 30.0,
    'make_latch': 1, 'latch_snap': 0.2, 'latch_tab': 7.0,
    'hinge_h': 27.4,          # seam / hinge pin height above the bottom of the base
    # base compartment (always there, fused into the base) + an optional removable tray.
    # Heights stack: floor + base ribs + base head room + tray + tray head room + lid top
    'base_h': 22.0, 'base_head': 0.0, 'base_layout': '',
    'tray_on': 1, 'tray_h': 17.4, 'tray_head': 11.4, 'tray_layout': '',
    # tray lips (X1/P1 style): the tray's front (latch-side) wall is set in so the opening lid clears it;
    # short full-width lips at the bottom of each end of that wall locate the tray in the box
    'tray_lip': 1, 'tray_lip_inset': 2.0,
    'handle': 'center', 'handle_ext': 'full',
    # walls
    'tray_clear': 0.2, 'comp_wall': 1.6, 'comp_div': 1.2, 'tray_floor': 1.2,
    'pocket_r': 3.0, 'scoop_r': 3.0, 'handle_t': 4.0, 'handle_len': 40.0,
    # labels
    'tab_w': 0.0, 'tab_align': 'center', 'tab_depth': 10.0, 'tab_thick': 1.2,
    'tab_drop': 1.0,          # offset tab sits this far below the top; its text is raised the same, so flush
    'label_h': 0.0, 'label_depth': 0.6, 'font': 'Barlow',   # label_depth = floor label cut depth
    # lid label (on the outside of the lid top)
    'lid_label': 0, 'lid_text': 'TOOLBOX', 'lid_font': 'Barlow', 'lid_text_h': 12.0,
    'lid_x': 0.0, 'lid_y': 0.0, 'lid_rot': 0.0, 'lid_style': 'engrave', 'lid_depth': 0.6,
    'lid_bold': 0, 'lid_underline': 0,
    'lid_ratio': 0.55,   # text width / (height x characters), measured by the lid preview
}

# numeric settings mirrored to Fusion User Parameters (key -> unit)
PARAM_KEYS = {
    'size_x': 'mm', 'size_y': 'mm', 'size_z': 'mm', 'fit_height': '',
    'corner_R': 'mm', 'wall': 'mm', 'floor': 'mm', 'lid_top': 'mm',
    'rim_ext': 'mm', 'rim_h': 'mm', 'chamfer': 'mm', 'groove_r': 'mm', 'tongue_r': 'mm',
    'gasket_w': 'mm', 'gasket_d': 'mm', 'gasket_squish': 'mm', 'gasket_clear': 'mm',
    'hw_count': '', 'hw_inset': 'mm', 'bolt_d': 'mm', 'bolt_len': 'mm',
    'make_latch': '', 'latch_snap': 'mm', 'latch_tab': 'mm', 'hinge_h': 'mm',
    'base_h': 'mm', 'base_head': 'mm', 'tray_on': '', 'tray_h': 'mm', 'tray_head': 'mm',
    'tray_lip': '', 'tray_lip_inset': 'mm',
    'tray_clear': 'mm', 'comp_wall': 'mm', 'comp_div': 'mm', 'tray_floor': 'mm',
    'pocket_r': 'mm', 'scoop_r': 'mm', 'handle_t': 'mm', 'handle_len': 'mm',
    'tab_w': 'mm', 'tab_depth': 'mm', 'tab_thick': 'mm', 'tab_drop': 'mm',
    'label_h': 'mm', 'label_depth': 'mm',
    'lid_label': '', 'lid_bold': '', 'lid_underline': '', 'lid_text_h': 'mm', 'lid_x': 'mm', 'lid_y': 'mm', 'lid_rot': '', 'lid_depth': 'mm',
}
INT_KEYS = {'lid_label', 'lid_bold', 'lid_underline', 'fit_height', 'hw_count', 'make_latch', 'tray_on', 'tray_lip'}


class TBError(Exception):
    pass


# ----------------------------------------------------------------------------------------------
# Pure layout math (no Fusion API) — testable offline
# ----------------------------------------------------------------------------------------------
# Compartment layout = JSON list of rectangles in fractions of the usable area:
#   [{"r": [x0, y0, x1, y1], "s": "tab", "t": "Bits", "d": 12}, ...]
#   x: 0 = left (-X) .. 1 = right;  y: 0 = back (+Y, label side) .. 1 = front
#   s = label style (none/offset/floor), t = label text, d = pocket depth mm (null = full)
# Empty layout = one compartment covering everything.

def default_layout():
    return [{'r': [0.0, 0.0, 1.0, 1.0], 's': 'none', 't': '', 'd': None}]


def parse_layout(text):
    text = (text or '').strip()
    if not text:
        return default_layout()
    try:
        raw = json.loads(text)
    except ValueError:
        raise TBError('Layout data is corrupt (reset the compartments)')
    comps = []
    for c in raw:
        r = [min(1.0, max(0.0, float(v))) for v in c['r']]
        if r[2] - r[0] < EPS or r[3] - r[1] < EPS:
            continue
        s = c.get('s', 'none')
        s = 'offset' if s in ('tab', 'angled') else s            # older layouts
        comps.append({'r': r, 's': s if s in LABEL_STYLES else 'none',
                      't': str(c.get('t', '') or '').replace('"', ''),
                      'd': None if c.get('d') in (None, '') else float(c['d'])})
    area = sum((c['r'][2] - c['r'][0]) * (c['r'][3] - c['r'][1]) for c in comps)
    if abs(area - 1.0) > 1e-3:
        raise TBError('Compartments do not cover the tray (reset the compartments)')
    for i, a in enumerate(comps):
        for b in comps[i + 1:]:
            ox = min(a['r'][2], b['r'][2]) - max(a['r'][0], b['r'][0])
            oy = min(a['r'][3], b['r'][3]) - max(a['r'][1], b['r'][1])
            if ox > EPS and oy > EPS:
                raise TBError('Compartments overlap (reset the compartments)')
    comps.sort(key=lambda c: (round(c['r'][1], 4), round(c['r'][0], 4)))
    return comps


def encode_layout(comps):
    out = []
    for c in comps:
        out.append({'r': [round(v, 6) for v in c['r']], 's': c['s'], 't': c['t'], 'd': c['d']})
    return json.dumps(out, separators=(',', ':'))


def hardware(S):
    """Everything hinge/latch-related derives from the bolt (reference = M3x30)."""
    d = S['bolt_d']
    k = d / 3.0
    hw = {
        'd': d, 'k': k, 'span': S['bolt_len'],
        'kr': round(3.45 * k, 3),          # knuckle radius
        'hinge_off': round(4.0 * k, 3),    # hinge axis beyond rim
        'pin_off': round(3.5 * k, 3),      # latch pins beyond rim
        'dz': round(3.5 * k, 3),           # latch pins from seam
        'kw': max(3.0, round(4.0 * k, 2)), # outer knuckle width
        'gap': 0.2,
        # X1/P1 reference: the outer arms are tap-drill size so the bolt cuts its own thread (3.3 for M4),
        # and the parts that turn on the bolt are 0.3 mm bigger (X1 had +0.2; the user wanted another 0.1)
        'hole': round(3.3 / 4.0 * d, 2),          # arms: hinge arms on the base, latch arms on base and lid
        'hole_mid': round(3.3 / 4.0 * d + 0.3, 2),  # turning parts: the lid's hinge knuckle and the latch
    }
    hw['mid'] = hw['span'] - 2 * hw['kw'] - 2 * hw['gap']
    return hw


LIP_H = 3.4        # lip height (mm), as on the X1/P1 insert
LIP_LEN = 0.20     # each lip runs the outer 20% of the tray length


def tray_lip(S, Lf, Wf, h):
    """Lip geometry for the tray, or None when lips are off. Only the front (latch side) is set in: on the
    hinge side the lid's back wall moves away from the tray as it opens, so the back stays full width."""
    if not int(S['tray_lip']):
        return None
    i = S['tray_lip_inset']
    if i <= 0:
        return None
    if Wf - i - 2 * S['comp_wall'] < 10:
        raise TBError('Tray lip inset %.1f leaves the tray too narrow' % i)
    lh = min(LIP_H, h - 1.0)
    if lh < 1.0:
        return None
    return {'inset': i, 'h': lh, 'len': LIP_LEN * Lf}


def lid_swing_check(S, g, tr, W):
    """The lid swings about the hinge pin (on the seam, behind the box). Its lowest inner front edge is
    R = yp_h + Wd/2 - wall from the pin, so every part of the tray above the seam must stay inside R."""
    Rl = g['yp_h'] + S['size_y'] / 2 - S['wall']
    seam = g['Hb']
    def reach(y_front, z):            # distance from the pin to a tray point at y = -y_front, height z
        return math.hypot(g['yp_h'] + y_front, max(z - seam, 0.0))
    margin = 0.2
    body = reach(tr['Wf'] / 2 - tr['yc'], tr['top'])
    tr['swing_clear'] = round(Rl - body, 2)
    lip = tr.get('lip')
    if body > Rl - margin:
        hb = max(tr['top'] - seam, 0.0)
        need = (g['yp_h'] + S['size_y'] / 2 - S['wall'] - S['tray_clear']) - math.sqrt(max((Rl - margin) ** 2 - hb * hb, 0))
        W.append('Opening lid hits the tray front wall by %.1f mm. %s' % (
            body - (Rl - margin),
            ('Set Tray lip inset to at least %.1f mm.' if lip else 'Turn on Tray lips with an inset of at least %.1f mm.') % need))
    if lip:
        # the lips are full width, so they keep only the tray-to-box clearance; they must stay near the seam
        lr = reach(lip['W'] / 2, tr['z0'] + lip['h'])
        if lr > Rl - S['tray_clear'] / 2:
            W.append('Opening lid hits the tray lips (lip top %.1f mm above the seam). Give the base more of '
                     'the height (Lid : Base ratio) or lower the tray.' % (tr['z0'] + lip['h'] - seam))


def section_geo(S, kind, z0, h, layout, W, head=0.0):
    """Pocket rectangles (mm) for the base compartments or the tray. Base only: head = head room above the
    ribs, where the outer walls carry on up (so the tray sits on them); h = 0 means walls only, no ribs."""
    L, Wd, R, t = S['size_x'], S['size_y'], S['corner_R'], S['wall']
    if kind == 'base':
        Lf, Wf, Rf = L - 2 * t, Wd - 2 * t, R - t
        fl = 0.0
        lip = None
    else:
        ct = S['tray_clear']
        Lf, Wf, Rf = L - 2 * t - 2 * ct, Wd - 2 * t - 2 * ct, max(R - t - ct, 0.5)
        fl = S['tray_floor']
        lip = tray_lip(S, Lf, Wf, h)
        if lip:
            lip['W'], lip['R'] = Wf, Rf          # lips keep the full footprint
            Wf -= lip['inset']                   # tray body: front wall set in, back stays full width
    yc = lip['inset'] / 2 if lip else 0.0        # body centre in Y (shifted toward the hinge side)
    cw, dv = S['comp_wall'], S['comp_div']
    xin0, Ain = -Lf / 2 + cw, Lf - 2 * cw
    yin1, Bin = yc + Wf / 2 - cw, Wf - 2 * cw
    full = h - fl
    name = 'Base' if kind == 'base' else 'Tray'
    try:
        comps = parse_layout(layout) if h > 0 else []
    except TBError as ex:
        raise TBError('%s: %s' % (name, ex))
    pockets = []
    for n, c in enumerate(comps):
        fx0, fy0, fx1, fy1 = c['r']
        x0 = xin0 + fx0 * Ain + (dv / 2 if fx0 > EPS else 0)
        x1 = xin0 + fx1 * Ain - (dv / 2 if fx1 < 1 - EPS else 0)
        y1 = yin1 - fy0 * Bin - (dv / 2 if fy0 > EPS else 0)      # back edge
        y0 = yin1 - fy1 * Bin + (dv / 2 if fy1 < 1 - EPS else 0)  # front edge
        tag = '%s #%d' % (name, n + 1)
        if x1 - x0 < 4 or y1 - y0 < 4:
            raise TBError('%s is only %.1f x %.1f mm (min 4 mm); merge or split less.' % (tag, x1 - x0, y1 - y0))
        dep = full if c['d'] is None else min(c['d'], full)
        if dep < 1.0:
            raise TBError('%s depth too small' % tag)
        style, txt = c['s'], c['t']
        drop = S['tab_drop'] if style == 'offset' else 0.0
        td = min(S['tab_depth'], dep - S['tab_thick'] - 2.0 - drop, (y1 - y0) - 4.0)
        if style == 'offset' and td < 5.0:
            W.append('%s: too shallow/short for a label tab, skipped.' % tag)
            style = 'none'
        pockets.append({'x0': x0, 'x1': x1, 'y0': y0, 'y1': y1, 'depth': dep, 'style': style,
                        'td': td, 'drop': drop, 'label': txt if style != 'none' else '', 'name': tag})
        if txt and style == 'none':
            W.append('%s: label text needs a label style, skipped.' % tag)
    sec = {'kind': kind, 'name': name, 'z0': z0, 'h': h, 'top': z0 + h, 'Lf': Lf, 'Wf': Wf, 'Rf': Rf,
           'floor': fl, 'full': full, 'pockets': pockets, 'Ain': Ain, 'Bin': Bin, 'yc': yc, 'lip': lip,
           'head': head, 'wall_top': z0 + h + head}
    sec['ribs_v'], sec['ribs_h'] = divider_ribs(comps, xin0, Ain, yin1, Bin)
    return sec


def _merge(segs):
    out = []
    for key, lo, hi in sorted(segs):
        if out and abs(out[-1][0] - key) < EPS and lo <= out[-1][2] + EPS:
            out[-1][2] = max(out[-1][2], hi)
        else:
            out.append([key, lo, hi])
    return out


def divider_ribs(comps, xin0, Ain, yin1, Bin):
    """Divider walls as straight segments (mm).
    ribs_v: front-to-back walls (x, y_lo, y_hi); ribs_h: side-to-side walls (y, x_lo, x_hi)."""
    v = _merge([(c['r'][0], c['r'][1], c['r'][3]) for c in comps if c['r'][0] > EPS])
    h = _merge([(c['r'][1], c['r'][0], c['r'][2]) for c in comps if c['r'][1] > EPS])
    ribs_v = [(xin0 + fx * Ain, yin1 - f1 * Bin, yin1 - f0 * Bin) for fx, f0, f1 in v]
    ribs_h = [(yin1 - fy * Bin, xin0 + f0 * Ain, xin0 + f1 * Ain) for fy, f0, f1 in h]
    return ribs_v, ribs_h


def place_handle(sec, want_len):
    """Handle sits inside a divider wall (so it never splits a compartment), as close to the middle of the
    tray as possible; dividers in both directions compete. No dividers: through the middle, side to side.
    Returns (axis the handle runs along, wall position, centre along the wall, length)."""
    pick, yc = None, sec.get('yc', 0.0)
    for axis, ribs in (('y', sec['ribs_v']), ('x', sec['ribs_h'])):
        for pos, lo, hi in ribs:
            seg = hi - lo
            if seg < 15.0:
                continue
            ln = min(want_len, seg)
            c = min(max(0.0, lo + ln / 2), hi - ln / 2)
            dx, dy = (pos, c - yc) if axis == 'y' else (c, pos - yc)
            score = math.hypot(dx, dy) + 0.5 * (want_len - ln)     # small penalty for a shortened handle
            if pick is None or score < pick[0] - 1e-6:
                pick = (score, axis, pos, c, ln)
    if pick:
        return pick[1:]
    return 'x', yc, 0.0, min(want_len, sec['Ain'])


def compute(S):
    """Derive all dimensions, validate, and return a geometry dict + warnings."""
    g = {'warn': []}
    W = g['warn']
    L, Wd, R, t, f = S['size_x'], S['size_y'], S['corner_R'], S['wall'], S['floor']
    e = S['rim_ext']
    if R <= t + 0.5:
        raise TBError('Corner radius must exceed wall + 0.5 mm')
    hw = hardware(S)
    g['hw'] = hw
    if hw['mid'] < 8:
        raise TBError('Bolt too short: M%g x %g leaves %.1f mm for the lid knuckle (min 8)'
                      % (hw['d'], hw['span'], hw['mid']))
    tray_on = int(S['tray_on'])
    hs = max(S['base_h'], 0.0)                         # base rib height (0 = no ribs)
    hh = max(S['base_head'], 0.0)                      # base head room above the ribs
    ht = S['tray_h'] if tray_on else 0.0               # tray rib height (whole tray, floor included)
    th = max(S['tray_head'], 0.0) if tray_on else 0.0  # tray head room (tray top to lid ceiling)
    if 0 < hs < 4:
        raise TBError('Base rib height must be 0 (no ribs) or at least 4 mm')
    if tray_on and S['tray_floor'] < 0.4:
        raise TBError('Tray floor thickness must be at least 0.4 mm')
    if tray_on and ht < S['tray_floor'] + 3:
        raise TBError('Tray rib height is too small for the tray floor (min %.1f mm)' % (S['tray_floor'] + 3))
    stack = hs + hh + ht
    need = stack + th
    g['clear'] = th

    # total closed height (outer, without knuckles): typed, or fitted to the contents
    lt = S['lid_top']
    H_need = round(need + f + lt, 2)
    g['H_need'] = H_need
    parts_txt = 'base ribs %g + base head room %g' % (hs, hh)
    if tray_on:
        parts_txt += ' + tray %g + tray head room %g' % (ht, th)
    parts_txt += ' + floor %g + lid top %g' % (f, lt)
    if int(S['fit_height']):
        H = H_need
    else:
        H = S['size_z']
        if H < H_need - 0.05:
            raise TBError('The contents need %.1f mm (%s) but Height is %.1f mm. Check your measurements or tick '
                          '"Height generated automatically from contents".' % (H_need, parts_txt, H))
        if H > H_need + 0.05:
            W.append('Height %.1f mm is %.1f mm more than the contents need (%s = %.1f). Check your measurements or '
                     'tick "Height generated automatically from contents"; the extra space goes above the %s.'
                     % (H, H - H_need, parts_txt, H_need, 'tray' if tray_on else 'base'))

    # hinge height = where the base meets the lid (the seam), set on the Hinge / Latch tab
    Hb = round(S['hinge_h'], 2)
    hmin = round(max(16.0, 4.7 * hw['kr']), 1)
    if int(S['fit_height']) and H < Hb + hmin:
        W.append('Height raised to %.1f mm so the lid is tall enough for the hinges and latches; the extra %.1f mm '
                 'goes above the %s.' % (Hb + hmin, Hb + hmin - H, 'tray' if tray_on else 'base'))
        H = Hb + hmin
    Hl = round(H - Hb, 2)
    if Hb < hmin:
        raise TBError('Hinge height %.1f mm is below the %.0f mm the hinges and latches need.' % (Hb, hmin))
    if Hl < hmin:
        raise TBError('Hinge height %.1f mm leaves the lid %.1f mm tall; the hinges and latches need %.0f mm. '
                      'Lower Hinge height to %.1f mm or less, or make the box taller.' % (Hb, Hl, hmin, H - hmin))
    base_top = f + hs + (hh if tray_on else 0.0)       # base walls only rise into the head room for a tray
    if base_top > Hb + 1e-6:
        raise TBError('The base %s reach %.1f mm but Hinge height is %.1f mm. Raise Hinge height (Hinge / Latch '
                      'tab) to at least %.1f mm or lower the base.'
                      % ('ribs and head room' if tray_on and hh > 0 else 'ribs', base_top, Hb, base_top))
    g.update(Hb=Hb, Hl=Hl, H=Hb + Hl)
    g['ceiling'] = Hb + Hl - lt
    if S['seal'] == 'gasket':
        if S['gasket_w'] > t + e - 1.6:
            raise TBError('Gasket width %.1f leaves less than 0.8 mm of rim each side (max %.1f)'
                          % (S['gasket_w'], t + e - 1.6))
        if S['gasket_d'] > S['rim_h'] + e - 0.5:
            raise TBError('Gasket channel too deep for the rim (max %.1f)' % (S['rim_h'] + e - 0.5))

    g['sections'] = []
    if hs > 0 or (tray_on and hh > 0):
        g['sections'].append(section_geo(S, 'base', f, hs, S['base_layout'], W, hh if tray_on else 0.0))
    if tray_on:
        tr = section_geo(S, 'tray', f + hs + hh, ht, S['tray_layout'], W)
        tr['handle'] = S['handle']
        if S['handle'] == 'center':
            room = g['ceiling'] - tr['top']
            if room < 1.0:
                tr['handle_top'] = tr['top']
                W.append('Tray head room is %.1f mm, so the handle can\'t stick up above the tray.' % room)
            elif S['handle_ext'] == 'half':
                tr['handle_top'] = tr['top'] + room / 2
            else:
                tr['handle_top'] = g['ceiling'] - 0.5      # just under the lid: a closed lid holds the tray down
            tr['handle_axis'], tr['handle_pos'], tr['handle_c'], tr['handle_len'] = place_handle(tr, S['handle_len'])
        g['sections'].append(tr)
    g['stack'] = stack

    if int(S['lid_label']) and S['lid_text'].strip():
        if S['lid_depth'] > lt - 0.6:
            raise TBError('Lid label depth %.1f leaves less than 0.6 mm of lid top (lid top %.1f)' % (S['lid_depth'], lt))
        if S['lid_text_h'] < 3:
            raise TBError('Lid label text must be at least 3 mm tall')
        tw = S['lid_ratio'] * S['lid_text_h'] * len(S['lid_text'].strip())
        th = S['lid_text_h']
        a = math.radians(S['lid_rot'])
        hx = (abs(tw * math.cos(a)) + abs(th * math.sin(a))) / 2
        hy = (abs(tw * math.sin(a)) + abs(th * math.cos(a))) / 2
        if abs(S['lid_x']) + hx > L / 2 - S['chamfer'] - 1 or abs(S['lid_y']) + hy > Wd / 2 - S['chamfer'] - 1:
            W.append('Lid label runs off the flat part of the lid top.')

    span_ = hw['span']
    n = int(S['hw_count'])
    if n <= 0:
        n = 2 if L < 260 else 3
    xmin, xmax = -L / 2 + S['hw_inset'], L / 2 - S['hw_inset']
    if xmin < -L / 2 + R - 0.01:
        W.append('Hinge inset is inside the corner radius; knuckles will overhang the curve.')
    if n == 1:
        centres = [0.0]
    else:
        c0, c1 = xmin + span_ / 2, xmax - span_ / 2
        if c1 - c0 < (n - 1) * (span_ + 4):
            raise TBError('%d hinges/latches of %g mm do not fit along a %.1f mm box' % (n, span_, L))
        centres = [c0 + (c1 - c0) * k / (n - 1) for k in range(n)]
    g['units'] = centres
    g['yp_h'] = Wd / 2 + e + hw['hinge_off']
    g['yp_l'] = Wd / 2 + e + hw['pin_off']
    for sec in g['sections']:
        if sec['kind'] == 'tray':
            lid_swing_check(S, g, sec, W)

    ox, oy = L + 2 * e, g['yp_h'] + g['yp_l'] + 2 * hw['kr']
    g['outer'] = (ox, oy, Hb + Hl)
    if ox > BED or oy > BED:
        W.append('Base/lid footprint %.0f x %.0f mm exceeds the %.0f mm bed.' % (ox, oy, BED))
    return g


def bolt_name(d):
    for k, v in BOLTS.items():
        if abs(v - d) < 1e-6:
            return k
    return 'M%g' % d


def summary_text(S, g):
    ox, oy, oz = g['outer']
    hw = g['hw']
    n = len(g['units'])
    parts = []
    for sec in g['sections']:
        parts.append('%s %.1f mm (%d)%s' % (sec['name'].lower(), sec['h'], len(sec['pockets']),
                                            ' + head room %g' % sec['head'] if sec.get('head') else ''))
    lines = [
        'Parametric Storage Box v%s' % VERSION,
        'Outer: %.1f x %.1f x %.1f mm (with hinges)' % (ox, oy, oz),
        'Base %.1f (hinge) + Lid %.1f = %.1f | interior %.1f mm' % (g['Hb'], g['Hl'], g['H'], g['H'] - S['floor'] - S['lid_top']),
        'Stack: %s' % (' + '.join(parts) if parts else 'empty box'),
    ]
    for sec in g['sections']:
        if 'handle_top' in sec:
            lines.append('Handle: %.1f above tray, %.1f under lid' % (sec['handle_top'] - sec['top'], g['ceiling'] - sec['handle_top']))
        if 'swing_clear' in sec:
            lines.append('Lid swing clears the tray by %.1f mm' % sec['swing_clear'])
    lines.append('Bolts: %d x %sx%g | holes: arms %.2f (self-thread), turning parts %.2f mm'
                 % (3 * n, bolt_name(hw['d']), hw['span'], hw['hole'], hw['hole_mid']))
    for w in g['warn']:
        lines.append('! ' + w)
    return '\n'.join(lines)


def latch_slot_points(S, hw):
    """Latch slot geometry in latch frame (u outward, v up from pivot)."""
    s = hw['dz'] * 2 - 0.1 * hw['k']   # seat, slightly preloaded
    rb = hw['d'] / 2 + 0.1
    ro = s + rb
    ri = s - rb + S['latch_snap']
    v = (ri * ri - rb * rb + s * s) / (2 * s)
    u = -math.sqrt(max(ri * ri - v * v, 0.0))
    a_end = math.radians(40)
    a_I = math.atan2(-u, v)
    return {'s': s, 'rb': rb, 'ro': ro, 'ri': ri, 'I': (u, v), 'a_end': a_end, 'a_I': a_I}


def knuckle_outline(S, g, side, zc, flat_top):
    """Knuckle side profile in the shell's floor-down frame (y, z): boss circle + support polygon.
    The support's underside is a 45 deg line tangent to the outer-lower side of the boss, so nothing
    under the boss overhangs as printed (base and lid are both printed floor-down).
    flat_top: the top runs level from the wall to the top of the boss (latch knuckles); otherwise it
    stops at the bolt axis (hinge, which sits on the seam)."""
    kr = g['hw']['kr']
    yp = g['yp_h'] if side > 0 else g['yp_l']
    yw = S['size_y'] / 2 - min(0.6, S['wall'] / 2)      # just inside the outer wall face
    s = math.sqrt(0.5)
    yt, zt = yp + kr * s, zc - kr * s                    # 45 deg tangent point
    zfoot = zt - (yt - yw)                               # where the 45 deg line meets the wall
    ztop = zc + kr if flat_top else zc
    pts = [(yw, ztop)]
    if zfoot >= 0:
        pts.append((yw, zfoot))
    else:                                                # tiny box: the line reaches the bed first
        pts += [(yw, 0.0), (yt - zt, 0.0)]
    pts += [(yt, zt), (yp, zc)]
    if ztop > zc:
        pts.append((yp, ztop))
    return (side * yp, zc, kr), [(side * y, z) for y, z in pts]


# ----------------------------------------------------------------------------------------------
# Fusion helpers
# ----------------------------------------------------------------------------------------------

def cm(v):
    return v / 10.0


def VI(mm):
    return adsk.core.ValueInput.createByReal(cm(mm))


def coll(items):
    oc = adsk.core.ObjectCollection.create()
    for it in items:
        oc.add(it)
    return oc


def new_sketch(comp, plane, name=None):
    sk = comp.sketches.add(plane)
    sk.isComputeDeferred = True
    if name:
        sk.name = name
    return sk


def done(sk):
    sk.isComputeDeferred = False
    sk.isVisible = False
    return sk


class Pen:
    """Draws closed loops in a sketch from model-space mm coordinates via a (u,v)->(x,y,z) map.
    Arcs use 3 points so sketch-plane orientation never matters."""

    def __init__(self, sk, fmap):
        self.sk, self.f = sk, fmap
        self.first = None
        self.cur = None
        self.curuv = None
        self.curves = []

    def P(self, u, v):
        x, y, z = self.f(u, v)
        p = self.sk.modelToSketchSpace(adsk.core.Point3D.create(cm(x), cm(y), cm(z)))
        p.z = 0.0          # keep every sketch curve planar
        return p

    def move(self, u, v):
        self.first, self.cur, self.curuv = None, None, (u, v)

    def line(self, u, v, close=False):
        a = self.cur if self.cur is not None else self.P(*self.curuv)
        b = self.first if (close and self.first is not None) else self.P(u, v)
        ln = self.sk.sketchCurves.sketchLines.addByTwoPoints(a, b)
        if self.first is None:
            self.first = ln.startSketchPoint
        self.cur, self.curuv = ln.endSketchPoint, (u, v)
        self.curves.append(ln)
        return ln

    def arc(self, mu, mv, u, v, close=False):
        a, m, b = self.P(*self.curuv), self.P(mu, mv), self.P(u, v)
        arc = self.sk.sketchCurves.sketchArcs.addByThreePoints(a, m, b)
        sp, ep = arc.startSketchPoint, arc.endSketchPoint
        if sp.geometry.distanceTo(a) > ep.geometry.distanceTo(a):
            sp, ep = ep, sp
        if self.cur is not None:
            try:
                self.cur.merge(sp)
            except Exception:
                pass
        if self.first is None:
            self.first = sp
        if close and self.first is not None:
            try:
                self.first.merge(ep)
            except Exception:
                pass
        self.cur, self.curuv = ep, (u, v)
        self.curves.append(arc)
        return arc

    def poly(self, pts):
        self.move(*pts[0])
        for p in pts[1:]:
            self.line(*p)
        self.line(*pts[0], close=True)

    def rrect(self, cu, cv, w, h, r):
        """Rounded rectangle; returns the +u straight line (used as sweep path)."""
        hw, hh = w / 2.0, h / 2.0
        r = max(0.0, min(r, hw - 0.01, hh - 0.01))
        if r < 0.05:
            self.poly([(cu - hw, cv - hh), (cu + hw, cv - hh), (cu + hw, cv + hh), (cu - hw, cv + hh)])
            return self.curves[-3]
        k = r * (1 - math.sqrt(0.5))
        self.move(cu - hw + r, cv - hh)
        self.line(cu + hw - r, cv - hh)
        self.arc(cu + hw - k, cv - hh + k, cu + hw, cv - hh + r)
        right = self.line(cu + hw, cv + hh - r)
        self.arc(cu + hw - k, cv + hh - k, cu + hw - r, cv + hh)
        self.line(cu - hw + r, cv + hh)
        self.arc(cu - hw + k, cv + hh - k, cu - hw, cv + hh - r)
        self.line(cu - hw, cv - hh + r)
        self.arc(cu - hw + k, cv - hh + k, cu - hw + r, cv - hh, close=True)
        return right

    def circle(self, u, v, r):
        return self.sk.sketchCurves.sketchCircles.addByCenterRadius(self.P(u, v), cm(r))


def xy_map(z):
    return lambda u, v: (u, v, z)


def yz_map(x=0.0):
    return lambda u, v: (x, u, v)


def all_profiles(sk):
    return coll([sk.profiles.item(i) for i in range(sk.profiles.count)])


def direction(sk, want):
    n = sk.xDirection.crossProduct(sk.yDirection)
    d = n.x * want[0] + n.y * want[1] + n.z * want[2]
    E = adsk.fusion.ExtentDirections
    return E.PositiveExtentDirection if d >= 0 else E.NegativeExtentDirection


OP_NEW = OP_JOIN = OP_CUT = None


def _ops():
    global OP_NEW, OP_JOIN, OP_CUT
    F = adsk.fusion.FeatureOperations
    OP_NEW, OP_JOIN, OP_CUT = F.NewBodyFeatureOperation, F.JoinFeatureOperation, F.CutFeatureOperation


def extrude(comp, sk, profiles, dist, op, want, body=None, start=None):
    """Extrude `dist` mm in direction `want`. `start` = offset (mm, along `want`'s axis, as a model
    coordinate) where the extrusion begins, so one sketch on an origin plane serves many features."""
    ext = comp.features.extrudeFeatures
    inp = ext.createInput(profiles, op)
    if start:
        n = sk.xDirection.crossProduct(sk.yDirection)
        axis = [abs(w) for w in want]
        sgn = n.x * axis[0] + n.y * axis[1] + n.z * axis[2]
        inp.startExtent = adsk.fusion.OffsetStartDefinition.create(VI(start * (1 if sgn >= 0 else -1)))
    inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(dist)), direction(sk, want))
    if body is not None and op != OP_NEW:
        inp.participantBodies = [body]
    return ext.add(inp)


def chamfer_edges(comp, edges, d):
    ch = comp.features.chamferFeatures
    try:
        ci = ch.createInput2()
        ci.chamferEdgeSets.addEqualDistanceChamferEdgeSet(coll(edges), VI(d), True)
    except Exception:
        ci = ch.createInput(coll(edges), True)
        ci.setToEqualDistance(VI(d))
    return ch.add(ci)


def face_edges(face, outer_only=True):
    out = []
    for i in range(face.loops.count):
        lp = face.loops.item(i)
        if lp.isOuter or not outer_only:
            out += [lp.edges.item(j) for j in range(lp.edges.count)]
    return out


def fillet_edges(comp, edges, r):
    fl = comp.features.filletFeatures
    fi = fl.createInput()
    try:
        fi.edgeSetInputs.addConstantRadiusEdgeSet(coll(edges), VI(r), True)
    except Exception:
        fi.addConstantRadiusEdgeSet(coll(edges), VI(r), True)
    return fl.add(fi)




# --- edge picking for fillets ------------------------------------------------------------------

def is_axis_plane(face, axis='x'):
    """Planar face whose normal is along the given axis."""
    try:
        gm = face.geometry
        n = gm.normal
        v = {'x': n.x, 'y': n.y, 'z': n.z}[axis]
        return gm.objectType == adsk.core.Plane.classType() and abs(abs(v) - 1) < 1e-3
    except Exception:
        return False


def is_x_plane(face):
    return is_axis_plane(face, 'x')


def edge_mid(edge):
    ev = edge.evaluator
    _, a, b = ev.getParameterExtents()
    _, p = ev.getPointAtParameter((a + b) / 2)
    return p


def crease_edges(body, edges, convex_only=True, min_angle=12.0, keep=None, concave_only=False):
    """Sharp (non-tangent) edges; convex_only drops inside corners (fillets there would add material).
    Convex test: step off the edge below face 1 and past face 2; that point is outside only at a convex edge."""
    out, seen = [], set()
    cmax = math.cos(math.radians(min_angle))
    OUT = adsk.fusion.PointContainment.PointOutsidePointContainment
    for e in edges:
        try:
            if e.tempId in seen or e.faces.count != 2:
                continue
            m = edge_mid(e)
            if keep is not None and not keep(e, m):
                continue
            f1, f2 = e.faces.item(0), e.faces.item(1)
            ok1, n1 = f1.evaluator.getNormalAtPoint(m)
            ok2, n2 = f2.evaluator.getNormalAtPoint(m)
            if not (ok1 and ok2) or abs(n1.dotProduct(n2)) > cmax:
                continue
            if convex_only or concave_only:
                eps = 0.01  # cm
                p = adsk.core.Point3D.create(m.x - eps * n1.x + eps * n2.x, m.y - eps * n1.y + eps * n2.y,
                                             m.z - eps * n1.z + eps * n2.z)
                convex = body.pointContainment(p) == OUT
                if (concave_only and convex) or (not concave_only and not convex):
                    continue
            seen.add(e.tempId)
            out.append(e)
        except Exception:
            continue
    return out


_LAST_ERR = ['']


def why():
    """Fusion's message for the last failed fillet, for the build notes."""
    m = _LAST_ERR[0]
    return (' [Fusion: %s]' % m) if m else ''


def try_fillet(comp, edges, r):
    """Fillet with r, retry at r/2; True if it worked (or nothing to do)."""
    _LAST_ERR[0] = ''
    if not edges:
        return True
    for rr in (r, r / 2):
        if rr < 0.15:
            break
        try:
            fillet_edges(comp, edges, rr)
            _LAST_ERR[0] = ''
            return True
        except Exception as ex:
            txt = str(ex).strip().splitlines()
            _LAST_ERR[0] = ('%d edges, r %.2f: %s' % (len(edges), rr, txt[-1] if txt else '?'))[:160]
            continue
    return False


def merge_bodies(comp, bodies, name):
    """Text extrudes make one body per letter: join them into one body (one body = one AMS colour pick)."""
    bodies = [b for b in bodies if b is not None]
    if not bodies:
        return None
    target = bodies[0]
    if len(bodies) > 1:
        try:
            cf = comp.features.combineFeatures
            ci = cf.createInput(target, coll(bodies[1:]))
            ci.operation = OP_JOIN
            ci.isKeepToolBodies = False
            cf.add(ci)
        except Exception:
            pass
    target.name = name
    return target


def merged_survivors(bodies, name):
    """After merge_bodies: every body that still exists (letters that don't touch can stay separate).
    Leftovers are named after the label so they are easy to find; callers move/colour all of them."""
    out = []
    for b in bodies:
        try:
            if b is not None and b.isValid:
                out.append(b)
        except Exception:
            pass
    for i, b in enumerate(out[1:], 2):
        try:
            b.name = '%s %d' % (name, i)
        except Exception:
            pass
    return out


def feature_bodies(feat):
    return [feat.bodies.item(i) for i in range(feat.bodies.count)]
# Builders
# ----------------------------------------------------------------------------------------------
# Timeline style: no construction planes. Sketches go on the origin planes (YZ for anything
# extruded along X, XY for anything extruded along Z) or on faces the previous feature made;
# a shared profile is placed several times with extrude start offsets. Chamfers/fillets take their
# edges straight from the feature that made them.

def rrect_area(w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    return w * h - (4 - math.pi) * r * r


def pick_profile(sk, area_mm2, loops=None):
    best, bd = None, 1e18
    for i in range(sk.profiles.count):
        p = sk.profiles.item(i)
        if loops is not None and p.profileLoops.count != loops:
            continue
        d = abs(p.areaProperties().area * 100 - area_mm2)
        if d < bd:
            best, bd = p, d
    return best


def pick_profile_by_curve(sk, curve):
    """The single-loop profile bounded by `curve` (a sketch curve we drew)."""
    for i in range(sk.profiles.count):
        p = sk.profiles.item(i)
        if p.profileLoops.count != 1:
            continue
        lp = p.profileLoops.item(0)
        for j in range(lp.profileCurves.count):
            if lp.profileCurves.item(j).sketchEntity == curve:
                return p
    return None


def knuckle_profile(sk, g, S, side, zc, flat_top):
    """Knuckle = boss circle + support whose underside is a 45 deg tangent to the boss (no overhang)."""
    (yc, zc_, r), pts = knuckle_outline(S, g, side, zc, flat_top)
    p = Pen(sk, yz_map())
    p.circle(yc, zc_, r)
    p.poly(pts)


def teardrop(pen, y, z, r):
    """Bolt hole with a 45 deg point on top (+Z is up as printed, for both base and lid)."""
    k = r * math.sqrt(0.5)
    pen.circle(y, z, r)
    pen.poly([(y - k, z + k), (y + k, z + k), (y, z + r * math.sqrt(2))])


def build_shell(comp, S, g, role):
    """Base or lid, modelled floor-down with the seam at z=H. The lid is moved into place afterwards."""
    H = g['Hb'] if role == 'base' else g['Hl']
    L, Wd, R, t = S['size_x'], S['size_y'], S['corner_R'], S['wall']
    f = S['floor'] if role == 'base' else S['lid_top']
    e, hr, c = S['rim_ext'], S['rim_h'], S['chamfer']
    hw = g['hw']
    kw, kr, gap, span_, dz = hw['kw'], hw['kr'], hw['gap'], hw['span'], hw['dz']
    zr0 = H - hr - e
    name = 'Base' if role == 'base' else 'Lid'
    W = g['warn']

    # 1 wall: extrude the body outline, chamfer its bottom edge
    sk = new_sketch(comp, comp.xYConstructionPlane, 'wall')
    Pen(sk, xy_map(0)).rrect(0, 0, L, Wd, R)
    done(sk)
    wall = extrude(comp, sk, sk.profiles.item(0), zr0, OP_NEW, (0, 0, 1))
    body = wall.bodies.item(0)
    body.name = name
    sk_lbl = None
    if role == 'lid' and int(S['lid_label']) and S['lid_text'].strip():
        sk_lbl = comp.sketches.add(wall.startFaces.item(0))     # outside of the lid top; reads from outside
        sk_lbl.name = 'lid label'
    if c > 0:
        try:
            chamfer_edges(comp, face_edges(wall.startFaces.item(0)), c)
        except Exception:
            W.append('%s: bottom chamfer failed.' % name)

    # 2 rim: sketched on the wall's top face, extruded up, bottom edge chamfered into the 45 deg flare
    skr = new_sketch(comp, wall.endFaces.item(0), 'rim')
    Pen(skr, xy_map(zr0)).rrect(0, 0, L + 2 * e, Wd + 2 * e, R + e)
    done(skr)
    rim = extrude(comp, skr, all_profiles(skr), hr + e, OP_JOIN, (0, 0, 1), body)
    if e > 0:
        under = []
        for i in range(rim.startFaces.count):
            under += face_edges(rim.startFaces.item(i))
        done_flare = False
        for d in (e, e - 0.05):
            try:
                chamfer_edges(comp, under, d)
                done_flare = True
                break
            except Exception:
                continue
        if not done_flare:
            W.append('%s: rim flare chamfer failed (rim left square underneath).' % name)

    # sketches on the rim top face, made now while that face is whole
    top_face = rim.endFaces.item(0)
    off = (e - t) / 2.0
    skc = new_sketch(comp, top_face, 'cavity')
    Pen(skc, xy_map(H)).rrect(0, 0, L - 2 * t, Wd - 2 * t, R - t)
    done(skc)
    seal = S['seal']
    skp = skg = None
    if seal == 'tongue':
        skp = new_sketch(comp, top_face, 'seal path')
        seal_path = Pen(skp, xy_map(H)).rrect(0, 0, L + 2 * off, Wd + 2 * off, R + off)   # +X side runs along Y
        done(skp)
    elif seal == 'gasket' and role == 'base':
        gw = S['gasket_w']
        skg = new_sketch(comp, top_face, 'gasket channel')
        pg = Pen(skg, xy_map(H))
        pg.rrect(0, 0, L + 2 * off + gw, Wd + 2 * off + gw, R + off + gw / 2)
        pg.rrect(0, 0, L + 2 * off - gw, Wd + 2 * off - gw, R + off - gw / 2)
        done(skg)

    # 3 cavity
    cav = pick_profile(skc, rrect_area(L - 2 * t, Wd - 2 * t, R - t))
    extrude(comp, skc, cav, H - f, OP_CUT, (0, 0, -1), body)

    # 4 knuckles: one profile sketch per side, placed at every knuckle with an offset extrude
    if role == 'base':
        hinge_x = [(xc - span_ / 2, kw) for xc in g['units']] + [(xc + span_ / 2 - kw, kw) for xc in g['units']]
    else:
        hinge_x = [(xc - span_ / 2 + kw + gap, hw['mid']) for xc in g['units']]
    latch_x = [(xc - span_ / 2, kw) for xc in g['units']] + [(xc + span_ / 2 - kw, kw) for xc in g['units']]
    skh = new_sketch(comp, comp.yZConstructionPlane, 'hinge knuckle')
    knuckle_profile(skh, g, S, +1, H, flat_top=False)
    done(skh)
    skl = new_sketch(comp, comp.yZConstructionPlane, 'latch knuckle')
    knuckle_profile(skl, g, S, -1, H - dz, flat_top=True)
    done(skl)
    for x0, ln in sorted(hinge_x):
        extrude(comp, skh, all_profiles(skh), ln, OP_JOIN, (1, 0, 0), body, start=x0)
    for x0, ln in sorted(latch_x):
        extrude(comp, skl, all_profiles(skl), ln, OP_JOIN, (1, 0, 0), body, start=x0)

    # 5 bolt holes: the hole lines run outside the rim, so one cut along the whole box does them all
    skb = new_sketch(comp, comp.yZConstructionPlane, 'bolt holes')
    pb = Pen(skb, yz_map())
    teardrop(pb, g['yp_h'], H, (hw['hole_mid'] if role == 'lid' else hw['hole']) / 2)   # lid knuckle turns
    teardrop(pb, -g['yp_l'], H - dz, hw['hole'] / 2)                                      # latch arms
    done(skb)
    extrude(comp, skb, all_profiles(skb), L + 2 * e + 2, OP_CUT, (1, 0, 0), body, start=-(L / 2 + e + 1))

    # 6 seal, after the knuckles so their supports cannot refill the groove
    if skp is not None:
        try:
            xs = L / 2 + off
            sks = new_sketch(comp, comp.xZConstructionPlane, 'seal profile')   # perpendicular to the +X side
            Pen(sks, lambda u, v: (u, 0.0, v)).circle(xs, H, S['groove_r'] if role == 'base' else S['tongue_r'])
            done(sks)
            path = comp.features.createPath(seal_path, True)
            sw = comp.features.sweepFeatures
            si = sw.createInput(sks.profiles.item(0), path, OP_CUT if role == 'base' else OP_JOIN)
            try:
                si.participantBodies = [body]
            except Exception:
                pass
            sw.add(si)
        except Exception as ex:
            W.append('%s: %s failed (%s); rim left flat.'
                     % (name, 'groove' if role == 'base' else 'tongue', str(ex).splitlines()[0][:80]))
    if skg is not None:
        try:
            gw = S['gasket_w']
            ring = (rrect_area(L + 2 * off + gw, Wd + 2 * off + gw, R + off + gw / 2)
                    - rrect_area(L + 2 * off - gw, Wd + 2 * off - gw, R + off - gw / 2))
            extrude(comp, skg, pick_profile(skg, ring, loops=2), S['gasket_d'], OP_CUT, (0, 0, -1), body)
        except Exception as ex:
            W.append('Base: gasket channel failed (%s).' % str(ex).splitlines()[0][:80])

    # 7 round the knuckles: convex edges of their end faces (bolt holes are inner loops, excluded)
    yr = Wd / 2 + e + 0.5
    edges = []
    for i in range(body.faces.count):
        fc = body.faces.item(i)
        if not is_x_plane(fc):
            continue
        bb = fc.boundingBox
        ys = (abs(bb.maxPoint.y) * 10, abs(bb.minPoint.y) * 10)
        if bb.maxPoint.y * bb.minPoint.y > 0 and max(ys) > yr:
            edges += face_edges(fc)
    if not try_fillet(comp, crease_edges(body, edges), min(0.8, 0.2 * kr)):
        W.append('%s: knuckle fillets failed, left sharp.' % name + why())

    # 8 lid label. The lid is modelled upside down and later turned 180 deg about Y, so assembly X is
    # local -X here; Y is unchanged. Reading from the front (latch side) when the box is closed.
    if sk_lbl is not None:
        a = math.radians(S['lid_rot'])
        txt = S['lid_text'].strip()
        st = place_text(comp, sk_lbl, body, dict(S, font=S['lid_font'], label_depth=S['lid_depth']), txt,
                        S['lid_text_h'], (-S['lid_x'], S['lid_y'], 0.0),
                        (-math.cos(a), math.sin(a), 0.0), (math.sin(a), math.cos(a), 0.0), (0, 0, 1),
                        ratio=S['lid_ratio'], bold=bool(int(S['lid_bold'])), underline=bool(int(S['lid_underline'])))
        if not st:
            W.append('Lid label could not be placed (font?).')
        elif S['lid_style'] == 'inlay':
            try:
                ext = extrude(comp, sk_lbl, st, S['lid_depth'], OP_NEW, (0, 0, 1))
                letters = feature_bodies(ext)
                merge_bodies(comp, letters, 'Lid label (inlay)')
                # every letter body moves with the lid (letters that don't touch may not merge into one body)
                g.setdefault('lid_extra', []).extend(merged_survivors(letters, 'Lid label (inlay)'))
            except Exception as ex:
                W.append('Lid label inlay body failed (%s).' % str(ex).splitlines()[0][:80])
        sk_lbl.isVisible = False
    return body


def build_gasket(comp, S, g):
    """Separate TPU ring that sits in the base channel and stands gasket_squish proud of the rim."""
    L, Wd, R, t, e = S['size_x'], S['size_y'], S['corner_R'], S['wall'], S['rim_ext']
    off = (e - t) / 2.0
    w = S['gasket_w'] - 2 * S['gasket_clear']
    sk = new_sketch(comp, comp.xYConstructionPlane, 'gasket')
    pen = Pen(sk, xy_map(0))
    pen.rrect(0, 0, L + 2 * off + w, Wd + 2 * off + w, R + off + w / 2)
    pen.rrect(0, 0, L + 2 * off - w, Wd + 2 * off - w, R + off - w / 2)
    done(sk)
    ring = rrect_area(L + 2 * off + w, Wd + 2 * off + w, R + off + w / 2) - rrect_area(L + 2 * off - w, Wd + 2 * off - w, R + off - w / 2)
    body = extrude(comp, sk, pick_profile(sk, ring, loops=2), S['gasket_d'] + S['gasket_squish'], OP_NEW, (0, 0, 1),
                   start=g['Hb'] - S['gasket_d']).bodies.item(0)
    body.name = 'Gasket (TPU)'
    return body


def move_lid(comp, bodies, g):
    m = adsk.core.Matrix3D.create()
    m.setToRotation(math.pi, adsk.core.Vector3D.create(0, 1, 0), adsk.core.Point3D.create(0, 0, 0))
    m.translation = adsk.core.Vector3D.create(0, 0, cm(g['Hb'] + g['Hl']))
    mv = comp.features.moveFeatures
    try:
        mi = mv.createInput2(coll(bodies))
        mi.defineAsFreeMove(m)
    except Exception:
        mi = mv.createInput(coll(bodies), m)
    mv.add(mi)


def build_latch(comp, S, g):
    hw = g['hw']
    sp = latch_slot_points(S, hw)
    yp, zP = g['yp_l'], g['Hb'] - hw['dz']
    wl = hw['mid']
    x0 = g['units'][0] - wl / 2
    kr = hw['kr']
    u_in = -(hw['pin_off'] - 1.7 * hw['k'])
    vt = sp['ro'] + 2.0 * hw['k']
    tl = S['latch_tab']
    fmap = lambda u, v: (0.0, -(yp + u), zP + v)   # on the YZ plane; u = outward from the front wall

    sk = new_sketch(comp, comp.yZConstructionPlane, 'latch body')
    p = Pen(sk, fmap)
    p.circle(0, 0, kr - 0.05)
    p.poly([(u_in, 0), (kr - 0.05, 0), (kr - 0.05, vt), (u_in, vt)])
    if tl > 0:
        lean = min(2.5, tl * 0.35)
        p.poly([(u_in, vt - 1.0), (kr - 0.05, vt - 1.0), (kr - 0.05 + lean, vt + tl), (u_in + lean + 0.8, vt + tl)])
    done(sk)
    body = extrude(comp, sk, all_profiles(sk), wl, OP_NEW, (1, 0, 0), start=x0).bodies.item(0)
    body.name = 'Latch'

    sk2 = new_sketch(comp, comp.yZConstructionPlane, 'latch slot')
    q = Pen(sk2, fmap)
    ro, ri, rb, s, a = sp['ro'], sp['ri'], sp['rb'], sp['s'], sp['a_end']
    Iu, Iv = sp['I']
    q.move(0, ro)
    q.arc(-ro * math.sin(a / 2), ro * math.cos(a / 2), -ro * math.sin(a), ro * math.cos(a))
    q.line(-ri * math.sin(a), ri * math.cos(a))
    am = (a + sp['a_I']) / 2
    q.arc(-ri * math.sin(am), ri * math.cos(am), Iu, Iv)
    q.arc(rb, s, 0, ro, close=True)
    q.circle(0, 0, hw['hole_mid'] / 2)           # the latch turns on its bolt
    done(sk2)
    extrude(comp, sk2, all_profiles(sk2), wl + 1, OP_CUT, (1, 0, 0), body, start=x0 - 0.5)

    # fillets: long corners (not near the hook seat, which keeps its snap ledge), then the side outlines
    seat_y, seat_z = cm(-yp), cm(zP + s)
    clear = cm(rb + 1.2)

    def long_corner(e, m):
        gm = e.geometry
        if gm.objectType != adsk.core.Line3D.classType():
            return False
        d = gm.startPoint.vectorTo(gm.endPoint)
        if d.length < 1e-6 or abs(d.x) / d.length < 0.999:
            return False
        return math.hypot(m.y - seat_y, m.z - seat_z) > clear

    all_edges = [body.edges.item(i) for i in range(body.edges.count)]
    ok1 = try_fillet(comp, crease_edges(body, all_edges, keep=long_corner), min(0.8, 0.25 * kr))
    side = []
    for i in range(body.faces.count):
        fc = body.faces.item(i)
        if is_x_plane(fc):
            side += face_edges(fc)
    ok2 = try_fillet(comp, crease_edges(body, side), 0.4)
    if not (ok1 and ok2):
        g['warn'].append('Latch: some fillets failed, left sharp.' + why())
    return body


# ----------------------------------------------------------------------------------------------
def tab_range(S, pk):
    w = pk['x1'] - pk['x0']
    if S['tab_w'] <= 0:
        return pk['x0'], w
    ln = min(S['tab_w'], w)
    al = S['tab_align']
    if al == 'left':
        return pk['x0'], ln
    if al == 'right':
        return pk['x1'] - ln, ln
    return (pk['x0'] + pk['x1'] - ln) / 2, ln


def _v(a, b, k=1.0):
    return tuple(x + k * y for x, y in zip(a, b))


def place_text(comp, sk, body, S, text, h, centre, base_dir, up_dir, cut_dir, start=None, ratio=0.58, cut=True,
               bold=False, underline=False):
    """Engrave single-line text centred on `centre` (model mm), baseline along base_dir.
    `start` = height of the surface when the sketch sits on the XY origin plane."""
    est_w = ratio * h * len(text)
    p0 = _v(_v(centre, base_dir, -est_w / 2), up_dir, -h / 2)

    def toS(p):
        q = sk.modelToSketchSpace(adsk.core.Point3D.create(cm(p[0]), cm(p[1]), cm(p[2])))
        q.z = 0.0
        return q

    pa, pb = toS(centre), toS(_v(centre, base_dir, 1.0))
    ang = math.atan2(pb.y - pa.y, pb.x - pa.x)
    st = None
    for font in (S.get('font') or '', ''):
        try:
            ti = sk.sketchTexts.createInput(text, cm(h), toS(p0))
            ti.angle = ang
            if font:
                ti.fontName = font
            flags = 0
            if bold:
                flags |= adsk.fusion.TextStyles.TextStyleBold
            if underline:
                flags |= adsk.fusion.TextStyles.TextStyleUnderline
            if flags:
                try:
                    ti.textStyle = flags
                except Exception:
                    pass
            st = sk.sketchTexts.add(ti)
            break
        except Exception:
            st = None
    if st is None:
        return False
    if cut:
        extrude(comp, sk, st, S['label_depth'], OP_CUT, cut_dir, body, start=start)
    return st


def text_height(S, txt, region_w, region_h, cap):
    if S['label_h'] > 0:
        return S['label_h']
    return min(cap, region_h, (region_w - 2.0) / max(1, len(txt)) / 0.58)


def _edges(body):
    return [body.edges.item(i) for i in range(body.edges.count)]


def fillet_lips(comp, body, z0, lh, xs, yf, lip, warn):
    """Round the tray lips: the vertical outer corner at each lip end (convex), then every inside joint
    in one fillet: lip end to tray wall (vertical) and lip top to tray wall (the long horizontal joint,
    running round the corner arc). Convex top edges stay sharp (user rule: tops are not rounded)."""
    r = min(1.0, 0.4 * lip['inset'])
    zl, zm = (z0 + lh) / 10.0, (z0 + lh / 2) / 10.0
    xe, yo, yi = xs / 10.0, lip['W'] / 20.0, yf / 10.0        # lips are on the front (-y) side only
    tol = 0.02

    def vertical_at(y):
        return lambda e, m: abs(abs(m.x) - xe) < tol and abs(m.y + y) < tol and abs(m.z - zm) < tol

    convex = crease_edges(body, _edges(body), convex_only=True, keep=vertical_at(yo))
    if not try_fillet(comp, convex, r):
        warn.append('Tray: lip end corner fillets failed, left sharp.' + why())
    inner_v = crease_edges(body, _edges(body), convex_only=False, concave_only=True, keep=vertical_at(yi))
    inner_h = crease_edges(body, _edges(body), convex_only=False, concave_only=True,
                           keep=lambda e, m: abs(m.z - zl) < tol)
    if try_fillet(comp, inner_v + inner_h, r):
        return
    ok_v = try_fillet(comp, inner_v, r)
    inner_h = crease_edges(body, _edges(body), convex_only=False, concave_only=True,
                           keep=lambda e, m: abs(m.z - zl) < tol)
    ok_h = try_fillet(comp, inner_h, r)
    if not (ok_v and ok_h):
        warn.append('Tray: some lip-to-wall fillets failed, left square.' + why())


def build_section(comp, S, g, sec, base_body, warn):
    """Base compartments (fused into base_body) or the removable tray (own body)."""
    Lf, Wf, Rf = sec['Lf'], sec['Wf'], sec['Rf']
    z0, h, top = sec['z0'], sec['h'], sec['top']
    XY, YZ = comp.xYConstructionPlane, comp.yZConstructionPlane
    sk = new_sketch(comp, XY, sec['name'] + ' outline')
    if sec['kind'] == 'base':
        Pen(sk, xy_map(0)).rrect(0, 0, Lf + 0.4, Wf + 0.4, Rf + 0.2)   # overlaps the shell walls
        done(sk)
        head = sec.get('head', 0.0)
        blk = extrude(comp, sk, sk.profiles.item(0), h + head, OP_JOIN, (0, 0, 1), base_body, start=z0)
        body = base_body
        if head > 0:
            # head room: the outer walls (tray ledge) carry on up; everything inside drops back to rib height
            cw = S['comp_wall']
            # sketch on the XY plane (a face sketch also projects the face edges, giving extra profiles)
            skh = new_sketch(comp, XY, 'base head room')
            ph = Pen(skh, xy_map(0))
            # same corner radius as the pockets below, so the wall runs straight up with no step in the corners
            ph.rrect(0, 0, Lf - 2 * cw, Wf - 2 * cw, max(min(max(S['pocket_r'], S['scoop_r']), Rf - cw), 0.5))
            done(skh)
            prof = pick_profile_by_curve(skh, ph.curves[0]) or skh.profiles.item(0)
            blk = extrude(comp, skh, prof, head, OP_CUT, (0, 0, -1), body, start=z0 + h + head)
    elif sec.get('lip'):
        # X1/P1-style lips: full-footprint base for the lip height, the middle of the front cut back to the
        # body line, then the body (front set in, back full width) on top. All sketches on XY, offset starts.
        lip = sec['lip']
        lh, yc = lip['h'], sec['yc']
        yf = Wf / 2 - yc                        # distance from the centre line to the set-in front face
        Pen(sk, xy_map(0)).rrect(0, 0, Lf, lip['W'], lip['R'])
        done(sk)
        base = extrude(comp, sk, sk.profiles.item(0), lh, OP_NEW, (0, 0, 1), start=z0)
        body = base.bodies.item(0)
        body.name = 'Tray'
        xs = Lf / 2 - lip['len']
        if xs > 0.5:
            skc = new_sketch(comp, XY, 'tray lip relief')
            pc = Pen(skc, xy_map(0))
            yo = lip['W'] / 2 + 1.0
            pc.poly([(-xs, -yo), (xs, -yo), (xs, -yf), (-xs, -yf)])
            done(skc)
            extrude(comp, skc, all_profiles(skc), lh, OP_CUT, (0, 0, 1), body, start=z0)
        skb = new_sketch(comp, XY, 'Tray body')
        Pen(skb, xy_map(0)).rrect(0, yc, Lf, Wf, min(Rf, Wf / 2 - 0.5))
        done(skb)
        blk = extrude(comp, skb, skb.profiles.item(0), h - lh, OP_JOIN, (0, 0, 1), body, start=z0 + lh)
        if xs > 0.5:
            fillet_lips(comp, body, z0, lh, xs, yf, lip, warn)
    else:
        Pen(sk, xy_map(0)).rrect(0, 0, Lf, Wf, Rf)
        done(sk)
        blk = extrude(comp, sk, sk.profiles.item(0), h, OP_NEW, (0, 0, 1), start=z0)
        body = blk.bodies.item(0)
        body.name = 'Tray'
    top_face = blk.endFaces.item(0) if blk.endFaces.count else None

    # pockets: one sketch per depth on the block's top face (all made before any cut), one cut + one fillet each
    groups = {}
    for pk in sec['pockets']:
        groups.setdefault(round(pk['depth'], 2), []).append(pk)
    plan = []
    for dep, pks in sorted(groups.items(), reverse=True):
        minhalf = min(min(p['x1'] - p['x0'], p['y1'] - p['y0']) for p in pks) / 2
        rs = max(0.0, min(S['scoop_r'], dep - 0.5, minhalf - 0.3))
        rp = min(max(S['pocket_r'], rs), minhalf - 0.05)
        # XY plane + offset start, not the top face: a face sketch projects the face's outline, and with base
        # head room that outline lies exactly on the pockets' outer edges, so the dividers became profiles too
        skp = new_sketch(comp, XY, 'pockets %g' % dep)
        pp = Pen(skp, xy_map(0))
        firsts = []
        for p in pks:
            n0 = len(pp.curves)
            pp.rrect((p['x0'] + p['x1']) / 2, (p['y0'] + p['y1']) / 2, p['x1'] - p['x0'], p['y1'] - p['y0'], rp)
            firsts.append(pp.curves[n0])
        done(skp)
        profs = [pick_profile_by_curve(skp, cv) for cv in firsts]
        if any(pf is None for pf in profs):
            profs = [skp.profiles.item(i) for i in range(skp.profiles.count) if skp.profiles.item(i).profileLoops.count == 1]
        plan.append((dep, rs, coll(profs), skp))
    rs_used = {}
    for dep, rs, profs, skp in plan:
        cut = extrude(comp, skp, profs, dep, OP_CUT, (0, 0, -1), body, start=top)
        rs_used[dep] = rs
        if rs >= 0.3:
            edges = []
            for i in range(cut.endFaces.count):
                edges += face_edges(cut.endFaces.item(i), outer_only=False)
            if not try_fillet(comp, edges, rs):
                warn.append('%s: floor fillet (%.1f mm, depth %g) failed, left square.' % (sec['name'], rs, dep) + why())
    if sec['kind'] == 'base' and sec.get('head', 0) > 0 and sec['pockets'] and len(sec['pockets']) > 1:
        # head room: round the inside corner where each divider top meets the taller outer wall
        zt_, cw_ = top / 10.0, S['comp_wall']
        xw, yw = (Lf / 2 - cw_) / 10.0, (Wf / 2 - cw_) / 10.0
        on_wall = lambda m: abs(abs(m.x) - xw) < 0.005 or abs(abs(m.y) - yw) < 0.005
        joints = crease_edges(body, _edges(body), convex_only=False, concave_only=True,
                              keep=lambda e, m: abs(m.z - zt_) < 0.02 and on_wall(m))
        if not try_fillet(comp, joints, min(1.0, S['comp_div'])):
            warn.append('Base: divider-to-wall fillets in the head room failed, left square.' + why())

    # offset label tabs: sunk `tab_drop` below the top; one profile sketch per distinct tab shape,
    # placed per compartment with an offset extrude
    tt, drop = S['tab_thick'], S['tab_drop']
    shapes = {}
    for pk in sec['pockets']:
        if pk['style'] == 'offset':
            shapes.setdefault((round(pk['y1'], 3), round(pk['td'], 3)), []).append(pk)
    for (yb, td), pks in shapes.items():
        skt = new_sketch(comp, YZ, 'label tab')
        zt = top - drop
        Pen(skt, yz_map()).poly([(yb + 0.4, zt), (yb - td, zt), (yb - td, zt - tt), (yb, zt - tt - td),
                                 (yb + 0.4, zt - tt - td)])
        done(skt)
        for pk in pks:
            xs0, ln = tab_range(S, pk)
            extrude(comp, skt, all_profiles(skt), ln, OP_JOIN, (1, 0, 0), body, start=xs0)

    # label text, one XY sketch per height (placed with an offset extrude):
    #   offset tab -> letters raised by tab_drop as their own body, so they finish flush with the top
    #                 and can take another filament (AMS)
    #   floor      -> letters cut label_depth into the pocket floor
    flat = {}
    n_lbl = 0
    for pk in [p for p in sec['pockets'] if p['label']]:
        st, txt = pk['style'], pk['label']
        xs0, ln = tab_range(S, pk)
        try:
            if st == 'floor':
                zs = top - pk['depth']
                inset = rs_used.get(round(pk['depth'], 2), 0) + 1.0
                w, d = pk['x1'] - pk['x0'] - 2 * inset, pk['y1'] - pk['y0'] - 2 * inset
                hgt = text_height(S, txt, w, d * 0.5, 10.0)
                ctr = ((pk['x0'] + pk['x1']) / 2, (pk['y0'] + pk['y1']) / 2, 0.0)
            else:
                zs = top - drop
                hgt = text_height(S, txt, ln, pk['td'] - 2.0, 7.0)
                ctr = (xs0 + ln / 2, pk['y1'] - pk['td'] / 2, 0.0)
            if hgt < 2.0:
                raise TBError('too long')
            key = round(zs, 3)
            if key not in flat:
                flat[key] = comp.sketches.add(XY)
                flat[key].name = 'labels'
            if st == 'floor':
                ok = place_text(comp, flat[key], body, S, txt, hgt, ctr, (1, 0, 0), (0, 1, 0), (0, 0, -1), start=zs)
            else:
                ok = place_text(comp, flat[key], body, S, txt, hgt, ctr, (1, 0, 0), (0, 1, 0), (0, 0, 1), cut=False)
                if ok:
                    ext = extrude(comp, flat[key], ok, drop, OP_NEW, (0, 0, 1), start=zs)
                    n_lbl += 1
                    nm = '%s label %d (%s)' % (sec['name'], n_lbl, txt)
                    letters = feature_bodies(ext)
                    merge_bodies(comp, letters, nm)
                    merged_survivors(letters, nm)
            if not ok:
                raise TBError('font')
        except Exception:
            warn.append('%s: label "%s" could not be placed (too long or no room).' % (pk['name'], txt))
    for skx in flat.values():
        skx.isVisible = False

    # handle (tray only): solid plate with a rounded top, sitting inside a divider wall (see place_handle)
    if sec['kind'] == 'tray' and sec.get('handle') == 'center':
        th_ = S['handle_t']
        ax, pos, c0, lh = sec['handle_axis'], sec['handle_pos'], sec['handle_c'], sec['handle_len']
        zb = z0 + sec['floor'] - 0.2
        zt = sec['handle_top']
        rr = max(0.5, min(6.0, lh / 2 - 0.1, (zt - zb) / 2 - 0.1))
        if ax == 'y':      # runs front-to-back: profile on YZ, thickness along X
            skh = new_sketch(comp, YZ, 'handle')
            ph = Pen(skh, yz_map())
            want = (1, 0, 0)
        else:              # runs side-to-side: profile on XZ, thickness along Y
            skh = new_sketch(comp, comp.xZConstructionPlane, 'handle')
            ph = Pen(skh, lambda u, v: (u, 0.0, v))
            want = (0, 1, 0)
        k = rr * (1 - math.sqrt(0.5))
        a_, b_ = c0 - lh / 2, c0 + lh / 2
        ph.move(a_, zb)
        ph.line(b_, zb)
        ph.line(b_, zt - rr)
        ph.arc(b_ - k, zt - k, b_ - rr, zt)
        ph.line(a_ + rr, zt)
        ph.arc(a_ + k, zt - k, a_, zt - rr)
        ph.line(a_, zb, close=True)
        done(skh)
        extrude(comp, skh, all_profiles(skh), th_, OP_JOIN, want, body, start=pos - th_ / 2)

        def plate_edges():
            lo_, hi_ = cm(pos - th_ / 2), cm(pos + th_ / 2)
            rlo, rhi = cm(a_) - 1e-4, cm(b_) + 1e-4
            out = []
            for i in range(body.faces.count):
                fc = body.faces.item(i)
                if not is_axis_plane(fc, ax == 'y' and 'x' or 'y'):
                    continue
                bb = fc.boundingBox
                if ax == 'y':
                    m, r0, r1 = (bb.minPoint.x + bb.maxPoint.x) / 2, bb.minPoint.y, bb.maxPoint.y
                else:
                    m, r0, r1 = (bb.minPoint.y + bb.maxPoint.y) / 2, bb.minPoint.x, bb.maxPoint.x
                if (abs(m - lo_) < 1e-4 or abs(m - hi_) < 1e-4) and r0 >= rlo and r1 <= rhi:
                    out += face_edges(fc, outer_only=False)
            return out
        ok1 = try_fillet(comp, crease_edges(body, plate_edges()), min(1.5, th_ / 2 - 0.3))
        ok2 = try_fillet(comp, crease_edges(body, plate_edges(), convex_only=False, concave_only=True), 1.0)
        if not (ok1 and ok2):
            warn.append('Tray: some handle fillets failed, left sharp.' + why())
    elif sec['kind'] == 'tray' and sec.get('handle') == 'notches':
        rn = min(12.0, h - sec['floor'] - 1.0)
        skn = new_sketch(comp, YZ, 'finger notch')
        Pen(skn, yz_map()).circle(sec.get('yc', 0.0), top, rn)
        done(skn)
        for x0 in (-Lf / 2 - 1.0, Lf / 2 - S['comp_wall'] - 0.5):
            extrude(comp, skn, all_profiles(skn), S['comp_wall'] + 1.5, OP_CUT, (1, 0, 0), body, start=x0)
    return body


# ----------------------------------------------------------------------------------------------
# Settings persistence (design attributes + User Parameters)
# ----------------------------------------------------------------------------------------------

def _fmt(v, unit):
    return ('%g mm' % v) if unit == 'mm' else ('%g' % v)


def merge_settings(saved):
    S = json.loads(json.dumps(DEFAULTS))
    for k, v in (saved or {}).items():
        if k in S:
            S[k] = v
    for k in INT_KEYS:
        S[k] = int(round(S[k]))
    return S


def load_settings(design):
    saved = {}
    try:
        a = None
        for g in (ATTR,) + OLD_ATTRS:
            a = design.attributes.itemByName(g, 'settings')
            if a:
                break
        if a:
            saved = json.loads(a.value)
    except Exception:
        pass
    S = merge_settings(saved)
    up = design.userParameters
    for k, unit in PARAM_KEYS.items():
        p = up.itemByName('tb_' + k)
        if p:
            S[k] = p.value * 10 if unit == 'mm' else p.value
    return merge_settings(S)


def save_settings(design, S):
    design.attributes.add(ATTR, 'settings', json.dumps(S))
    up = design.userParameters
    for k, unit in PARAM_KEYS.items():
        p = up.itemByName('tb_' + k)
        if p:
            p.expression = _fmt(S[k], unit)
        else:
            up.add('tb_' + k, adsk.core.ValueInput.createByString(_fmt(S[k], unit)), unit, 'ParametricStorageBox')


# ----------------------------------------------------------------------------------------------
# Top-level build
# ----------------------------------------------------------------------------------------------

def find_bore_face(body, y, z, xlo, xhi):
    """Cylindrical bolt-hole face on the X-parallel axis through (y, z) mm, within x range (mm)."""
    for i in range(body.faces.count):
        fc = body.faces.item(i)
        gm = fc.geometry
        if gm.objectType != adsk.core.Cylinder.classType() or abs(abs(gm.axis.x) - 1) > 1e-3:
            continue
        if math.hypot(gm.origin.y * 10 - y, gm.origin.z * 10 - z) > 0.05:
            continue
        bb = fc.boundingBox
        xm = (bb.minPoint.x + bb.maxPoint.x) * 5
        if xlo <= xm <= xhi:
            return fc
    return None


def add_revolute(top, occ_fixed, body_fixed, occ_moving, axis_yz, xr, name, probe, opens):
    """Revolute joint on a bolt-hole axis, limited to 0 (closed) .. 180 deg (open).
    Which sign opens is worked out from the joint's own axis (a positive turn is right-handed about its
    primary axis); nothing is moved during the build. (Nudging the joint to test it does nothing inside a
    running command, and forcing an update with doEvents froze Fusion.)"""
    face = find_bore_face(body_fixed, axis_yz[0], axis_yz[1], xr[0], xr[1])
    if face is None:
        raise TBError('bolt hole face not found')
    geo = adsk.fusion.JointGeometry.createByNonPlanarFace(face.createForAssemblyContext(occ_fixed),
                                                          adsk.fusion.JointKeyPointTypes.MiddleKeyPoint)
    ji = top.asBuiltJoints.createInput(occ_fixed, occ_moving, geo)
    ji.setAsRevoluteJointMotion(adsk.fusion.JointDirections.ZAxisJointDirection)
    j = top.asBuiltJoints.add(ji)
    j.name = name
    p0 = adsk.core.Point3D.create(cm(probe[0]), cm(probe[1]), cm(probe[2]))
    jg = j.geometry
    v = jg.primaryAxisVector.crossProduct(jg.origin.vectorTo(p0))     # where p0 goes for a small positive turn
    if v.length < 1e-9:
        raise TBError('joint axis passes through the test point; limits left at +/-180')
    v.scaleBy(0.01 / v.length)
    p1 = p0.copy()
    p1.translateBy(v)
    lim = j.jointMotion.rotationLimits
    lim.isMinimumValueEnabled = True
    lim.isMaximumValueEnabled = True
    # Fusion's positive rotation turns p0 the opposite way to the right-hand rule used for p1
    # (checked in 1.9.3: with the direct reading the lid opened downward and the latches inward)
    if opens(p0, p1):
        lim.minimumValue, lim.maximumValue = -math.pi, 0.0
    else:
        lim.minimumValue, lim.maximumValue = 0.0, math.pi
    return j


def add_slider(top, occ_fixed, occ_moving, name, travel_mm):
    """Slider joint that moves only along X, from home (0) out to +X by travel_mm, never past home.
    For a point joint the X/Y/Z directions follow the joint geometry's secondary/third/primary axes;
    keep the one that lies along model X and set the limits from its sign. Nothing is moved during the build."""
    comp = occ_fixed.component
    JD = adsk.fusion.JointDirections
    geo = adsk.fusion.JointGeometry.createByPoint(comp.originConstructionPoint.createForAssemblyContext(occ_fixed))
    for direction, pick in ((JD.XAxisJointDirection, 'secondaryAxisVector'),
                            (JD.YAxisJointDirection, 'thirdAxisVector'),
                            (JD.ZAxisJointDirection, 'primaryAxisVector')):
        ji = top.asBuiltJoints.createInput(occ_fixed, occ_moving, geo)
        ji.setAsSliderJointMotion(direction)
        j = top.asBuiltJoints.add(ji)
        vec = getattr(j.geometry, pick)
        if abs(abs(vec.x) - 1) < 1e-3:
            j.name = name
            lim = j.jointMotion.slideLimits
            lim.isMinimumValueEnabled = True
            lim.isMaximumValueEnabled = True
            if vec.x > 0:
                lim.minimumValue, lim.maximumValue = 0.0, cm(travel_mm)
            else:
                lim.minimumValue, lim.maximumValue = -cm(travel_mm), 0.0
            return j
        j.deleteMe()
    raise TBError('no joint axis lies along X, so the side-to-side slide was not added')


def build_all(S, part=None):
    """Build the whole toolbox, or only part='base' (shell + base compartments) / 'tray' for a quick preview."""
    _ops()
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if not design:
        raise TBError('Open a Fusion design first.')
    g = compute(S)
    if part == 'tray' and not any(s_['kind'] == 'tray' for s_ in g['sections']):
        raise TBError('There is no tray to preview: tick Tray compartment on the Compartments tab.')
    root = design.rootComponent
    for i in range(root.occurrences.count - 1, -1, -1):
        occ = root.occurrences.item(i)
        if any(occ.component.attributes.itemByName(g, 'root') for g in (ATTR,) + OLD_ATTRS):
            occ.deleteMe()
    top = root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component
    top.name = 'Toolbox %gx%gx%g' % (S['size_x'], S['size_y'], round(g['H'], 1))
    top.attributes.add(ATTR, 'root', '1')

    def sub(name):
        occ = top.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        occ.component.name = name
        return occ

    warn = g['warn']      # builders append to this list
    if part == 'tray':
        for sec in g['sections']:
            if sec['kind'] == 'tray':
                build_section(sub('Tray').component, S, g, sec, None, warn)
        return g
    base_occ = sub('Base')
    base = base_occ.component
    base_body = build_shell(base, S, g, 'base')
    if part == 'base':
        for sec in g['sections']:
            if sec['kind'] == 'base':
                build_section(base, S, g, sec, base_body, warn)
        return g
    lid_occ = sub('Lid')
    lid_body = build_shell(lid_occ.component, S, g, 'lid')
    move_lid(lid_occ.component, [lid_body] + g.get('lid_extra', []), g)
    if S['seal'] == 'gasket':
        try:
            build_gasket(sub('Gasket (print TPU)').component, S, g)
        except Exception as ex:
            warn.append('Gasket part failed (%s).' % str(ex).splitlines()[0][:80])
    latch_occs = []
    if int(S['make_latch']):
        lo = sub('Latch')
        build_latch(lo.component, S, g)
        latch_occs.append(lo)
        for xc in g['units'][1:]:        # one latch per position (copies of the same component)
            m = adsk.core.Matrix3D.create()
            m.translation = adsk.core.Vector3D.create(cm(xc - g['units'][0]), 0, 0)
            latch_occs.append(top.occurrences.addExistingComponent(lo.component, m))
    tray_occ = None
    for sec in g['sections']:
        if sec['kind'] == 'base':
            build_section(base, S, g, sec, base_body, warn)
        else:
            tray_occ = sub('Tray')
            build_section(tray_occ.component, S, g, sec, None, warn)

    # joints so the lid and latches can be swung open in Fusion (0 = closed .. 180 deg open)
    try:
        base_occ.isGrounded = True
    except Exception:
        pass
    hw = g['hw']
    span_ = hw['span']
    u0 = g['units'][0]
    try:
        add_revolute(top, base_occ, base_body, lid_occ, (g['yp_h'], g['Hb']), (u0 - span_ / 2, u0 + span_ / 2),
                     'Lid hinge', (u0, -S['size_y'] / 2, g['Hb'] + g['Hl'] / 2),
                     lambda a, b: b.z > a.z)                       # front of the lid rises
    except Exception as ex:
        warn.append('Hinge joint: %s' % str(ex).splitlines()[0][:200])
    for k, (lo, xc) in enumerate(zip(latch_occs, g['units'])):
        try:
            add_revolute(top, base_occ, base_body, lo, (-g['yp_l'], g['Hb'] - hw['dz']), (xc - span_ / 2, xc + span_ / 2),
                         'Latch %d pivot' % (k + 1), (xc, -g['yp_l'], g['Hb'] + hw['dz'] + 3),
                         lambda a, b: b.y < a.y)                   # top of the latch swings outward
        except Exception as ex:
            warn.append('Latch %d joint: %s' % (k + 1, str(ex).splitlines()[0][:200]))
    if tray_occ is not None:
        try:
            add_slider(top, base_occ, tray_occ, 'Tray slide', S['size_x'] + 2 * S['rim_ext'])
        except Exception as ex:
            warn.append('Tray joint: %s' % str(ex).splitlines()[0][:200])
    return g


# ----------------------------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------------------------

_handlers = []
_state = {'S': None, 'inputs': None, 'preview': False}
PREVIEW_BTNS = ('preview_once', 'preview_once2', 'preview_once3', 'preview_once4', 'preview_once5')
PART_BTNS = {'preview_base': 'base', 'preview_tray': 'tray'}
SETUP_BTNS = {'setup_save_%d' % n: (lambda inp, n=n: save_setup(inp, n)) for n in range(5)}
SETUP_BTNS.update({'setup_load_%d' % n: (lambda inp, n=n: load_setup(inp, n)) for n in range(5)})
SETUP_BTNS.update({'setup_delete_%d' % n: (lambda inp, n=n: delete_setup(inp, n)) for n in range(5)})
HELP_BTNS = ('help_btn', 'help_btn2', 'help_btn3', 'help_btn4', 'help_btn5', 'help_btn6')
WIKI = os.path.join(HERE, 'wiki', 'index.html')


def open_wiki(anchor=''):
    url = 'file:///' + WIKI.replace('\\', '/') + (('#' + anchor) if anchor else '')
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception:
        try:
            os.startfile(WIKI)
        except Exception:
            pass

TIPS = {
    'size_x': ('Width (X)', 'Outside width of the box body along the hinge side (rim and hinges stick out beyond this).'),
    'size_y': ('Depth (Y)', 'Outside depth of the box body, from the hinge side to the latch side.'),
    'size_z': ('Height (Z)', 'Outside height of the closed box, base floor to lid top (hinge knuckles not included). '
               'Greyed out while "Height generated automatically from contents" is ticked.'),
    'fit_height': ('Height generated automatically from contents',
                   'Ticked: Height is calculated for you = floor + base ribs + base head room + tray + tray head '
                   'room + lid top, so the box is exactly tall enough. Unticked: you type the Height; if the '
                   'contents add up to something different you get a warning (or an error if they don\'t fit). '
                   'See Help > Height.'),
    'seal': ('Seal', 'How the lid seals to the base. Tongue & groove: printed bead on the lid into a groove in the '
             'base. Gasket (TPU): a channel in the base rim plus a separate ring you print in TPU. None: flat rims.'),
    'lid_label': ('Lid label', 'Text on the outside of the lid top. Drag it in the preview below to place it.'),
    'lid_text_h': ('Text height', 'Height of the letters.'),
    'lid_x': ('Position X', 'Left/right from the centre of the lid (+ = right, seen from the front).'),
    'lid_y': ('Position Y', 'Front/back from the centre of the lid (+ = towards the hinges).'),
    'lid_rot': ('Rotation', 'Degrees, anticlockwise seen from above. 0 = reads from the front (latch side).'),
    'lid_style': ('Style', 'Engrave: the letters are cut into the lid top.\n'
                  'Inlay (2-colour, AMS): same cut, plus a separate body "Lid label (inlay)" that fills it flush so '
                  'you can print the letters in another filament.'),
    'lid_depth': ('Depth', 'How deep the letters are cut into the lid top.'),
    'gasket_squish': ('Gasket squish', 'How far the gasket stands above the rim; the lid compresses it by this much.'),
    'hinge_h': ('Hinge height', 'Height of the hinge pin above the bottom of the base. This is where the base '
                'meets the lid (the seam), so it sets how tall the base and lid each are. It must be at least as '
                'high as the base ribs (plus base head room when there is a tray).'),
    'wall': ('External wall thickness', 'Thickness of the outside walls of the base and lid.'),
    'floor': ('Base floor thickness', 'Thickness of the bottom of the base.'),
    'lid_top': ('Lid top thickness', 'Thickness of the top of the lid. A lid label is engraved or inlaid into it.'),
    'hw_count': ('Hinge/Latch count', 'Number of hinges along the back (same number of latches on the front). '
                 '0 = automatic: 2 for boxes under 260 mm long, otherwise 3.'),
    'hw_inset': ('Inset from ends', 'Distance from each end of the box to the outer hinge/latch.'),
    'bolt_len': ('Bolt length', 'Each hinge and latch is exactly this long, so the bolt passes all the way through. '
                 '3 bolts per hinge/latch pair.'),
    'latch_snap': ('Latch snap', 'How much the latch hook pinches the bolt before clicking over. More = firmer.'),
    'latch_tab': ('Latch thumb tab', 'Length of the lever above the hook that you flick to open the latch.'),
    'base_h': ('Base rib height', 'Height of the base dividers (ribs) above the base floor. 0 = no ribs.'),
    'base_head': ('Base head room (optional)', 'Space between the top of the base ribs and the bottom of the tray. '
                  'The base\'s outer walls carry on up to this height so the tray sits on them. Without a tray '
                  'it is simply open space above the ribs.'),
    'tray_on': ('Tray compartment', 'One lift-out tray sitting above the base compartment.'),
    'tray_floor': ('Tray floor thickness', 'Thickness of the tray\'s floor. It is part of the Tray rib height, so '
                   'a thicker floor makes the pockets shallower, not the tray taller.'),
    'tray_h': ('Tray rib height', 'Height of the tray from its bottom to the top of its walls and dividers '
               '(the tray floor is included).'),
    'tray_head': ('Tray head room', 'Space between the top of the tray and the inside of the lid.'),
    'handle_ext': ('Extend handle', 'How far the centre handle sticks up into the tray head room. Half tray head '
                   'room: halfway to the lid. Full height: just under the lid, so a closed lid holds the tray down.'),
    'setup_save': ('Save', 'Saves every setting in this dialog, including both layouts and the lid label, into '
                   'this slot. You are asked for a name; a used slot asks before it is replaced.'),
    'setup_load': ('Load', 'Fills the whole dialog with this saved project. Nothing is built until you preview '
                   'or press OK.'),
    'setup_delete': ('Delete', 'Empties this slot (asks first).'),
    'preview_once4': ('Complete', 'Builds the whole toolbox once so you can look at it.'),
    'preview_base': ('Base only', 'Builds just the base and its compartments, so you can check a layout '
                     'without waiting for the lid, latches and tray. Nothing is kept until you press OK.'),
    'preview_tray': ('Tray only', 'Builds just the removable tray, so you can check its layout quickly. '
                     'Nothing is kept until you press OK.'),
    'tray_lip': ('Tray lips', 'X1/P1 style: the tray\'s front (latch-side) wall is set in so the lid clears it as '
                 'it swings open, and short full-width lips (3.4 mm tall, outer 20% at each end) keep the tray '
                 'located in the box. The back stays full width: on the hinge side the lid moves away from the tray.'),
    'tray_lip_inset': ('Lip inset (see "Fit" below)', 'How far the tray\'s front wall is set in from the lips. The Fit box shows how '
                       'much the opening lid clears the tray by, or the inset needed if it would hit.'),
    'tab_w': ('Tab width', 'Width of Tab / Offset tab labels. 0 = full compartment width. Angled tabs are always full width.'),
    'tab_drop': ('Offset tab drop', 'How far an Offset tab sits below the top of the compartment. Its letters are '
                 'raised by the same amount (as a separate body for a second colour), so they finish flush.'),
    'label_depth': ('Floor label depth', 'How deep Floor labels are cut. 0.6 mm = 3 layers at 0.2 mm.'),
}


_STYLE_WORDS = {'regular', 'bold', 'italic', 'oblique', 'light', 'medium', 'thin', 'black', 'heavy', 'book',
                'semibold', 'demibold', 'extrabold', 'ultrabold', 'extralight', 'ultralight', 'hairline',
                'semilight', 'normal', 'roman', 'demi', 'extra', 'ultra', 'semi', 'variable', 'vf'}
_fonts_cache = []


def _family(name):
    s = re.sub(r'\s*\(.*?\)\s*$', '', name).strip()
    words = s.split()
    if words and '-' in words[-1]:                       # e.g. "Barlow-ExtraBoldItalic"
        head, tail = words[-1].rsplit('-', 1)
        if re.sub(r'(?i)(extra|ultra|semi|demi|bold|light|italic|oblique|black|medium|thin|regular|heavy|book)', '', tail) == '':
            words[-1] = head
    while len(words) > 1:
        w = words[-1].lower().replace('-', '')
        if w in _STYLE_WORDS or re.sub(r'(bold|light|italic|black|medium|thin)', '', w) == '' or w.endswith('italic'):
            words.pop()
        else:
            break
    return ' '.join(words)


def system_fonts(extra=()):
    """Installed font family names (Windows registry, machine + per-user; font folders on macOS)."""
    if not _fonts_cache:
        fams = set()
        try:
            import winreg
            key = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    k = winreg.OpenKey(hive, key)
                except OSError:
                    continue
                i = 0
                while True:
                    try:
                        name = winreg.EnumValue(k, i)[0]
                    except OSError:
                        break
                    i += 1
                    for part in name.split('&'):
                        f = _family(part)
                        if f and not f.startswith('@'):
                            fams.add(f)
        except ImportError:
            for d_ in ('/System/Library/Fonts', '/Library/Fonts', os.path.expanduser('~/Library/Fonts')):
                try:
                    for fn in os.listdir(d_):
                        base = os.path.splitext(fn)[0].replace('-', ' ').replace('_', ' ')
                        fams.add(_family(re.sub(r'([a-z])([A-Z])', r'\1 \2', base)))
                except OSError:
                    pass
        _fonts_cache.extend(sorted(fams, key=str.lower))
    out = list(_fonts_cache)
    for f in extra:
        if f and f not in out:
            out.append(f)
    return sorted(out, key=str.lower) or ['Arial']


def _font_dropdown(parent, id_, name, sel):
    dd = parent.addDropDownCommandInput(id_, name, adsk.core.DropDownStyles.TextListDropDownStyle)
    for f in system_fonts([sel, 'Arial']):
        dd.listItems.add(f, f == sel)
    if dd.selectedItem is None and dd.listItems.count:
        dd.listItems.item(0).isSelected = True
    return dd


LID_STYLE_TIPS = {
    'engrave': 'Engrave: the letters are cut into the lid top.',
    'inlay': 'Inlay: the letters are cut into the lid top and filled flush by a separate body, '
             '"Lid label (inlay)", so you can print it in another filament (AMS).',
}


def _tip(ci, key):
    if key in TIPS and ci is not None:
        try:
            ci.tooltip = TIPS[key][0]
            ci.tooltipDescription = TIPS[key][1]
        except Exception:
            pass
    return ci


def _add_value(parent, id_, name, mm):
    return _tip(parent.addValueInput(id_, name, 'mm', adsk.core.ValueInput.createByReal(cm(mm))), id_)


def _named_dropdown(parent, id_, name, names, sel):
    """Dropdown showing names.values(); read back with _named_value."""
    dd = parent.addDropDownCommandInput(id_, name, adsk.core.DropDownStyles.TextListDropDownStyle)
    for k, nm in names.items():
        dd.listItems.add(nm, k == sel)
    return _tip(dd, id_)


def _named_value(ci, names, default):
    it = ci.selectedItem if ci else None
    return {v: k for k, v in names.items()}.get(it.name, default) if it else default


def _preview_row(parent):
    """'Build preview once:  Complete | Base only | Tray only' on one row (Layout tab)."""
    try:
        tbl = parent.addTableCommandInput('preview_row', 'Build preview once', 4, '3:2:2:2')
        tbl.tablePresentationStyle = adsk.core.TablePresentationStyles.transparentBackgroundTablePresentationStyle
        tbl.hasGrid = False
        for prop in ('minimumVisibleRows', 'maximumVisibleRows'):
            try:
                setattr(tbl, prop, 1)
            except Exception:
                pass
        ci = tbl.commandInputs
        tbl.addCommandInput(ci.addTextBoxCommandInput('preview_lbl', '', 'Build preview once:', 1, True), 0, 0)
        for col, (id_, nm) in enumerate((('preview_once4', 'Complete'), ('preview_base', 'Base only'),
                                         ('preview_tray', 'Tray only')), 1):
            tbl.addCommandInput(_tip(ci.addBoolValueInput(id_, nm, False, '', False), id_), 0, col)
    except Exception:
        # older Fusion without tables: plain rows
        for id_, nm in (('preview_once4', 'Build preview once: Complete'), ('preview_base', 'Base only'),
                        ('preview_tray', 'Tray only')):
            _tip(parent.addBoolValueInput(id_, nm, False, '', False), id_)


def _dropdown(parent, id_, name, options, sel):
    dd = parent.addDropDownCommandInput(id_, name, adsk.core.DropDownStyles.TextListDropDownStyle)
    for o in options:
        dd.listItems.add(o, o == sel)
    return _tip(dd, id_)


def _check(parent, id_, name, val):
    return _tip(parent.addBoolValueInput(id_, name, True, '', bool(val)), id_)


BOX_VALUES = (('corner_R', 'Corner radius'), ('wall', 'External wall thickness'), ('floor', 'Base floor thickness'), ('lid_top', 'Lid top thickness'))
RIM_VALUES = (('rim_ext', 'Rim overhang'), ('rim_h', 'Rim height'), ('chamfer', 'Bottom chamfer'))
TONGUE_VALUES = (('groove_r', 'Groove radius (base)'), ('tongue_r', 'Tongue radius (lid)'))
GASKET_VALUES = (('gasket_w', 'Channel width'), ('gasket_d', 'Channel depth'),
                 ('gasket_squish', 'Gasket squish'), ('gasket_clear', 'Gasket side clearance'))
LABEL_VALUES = (('tab_w', 'Tab width (0 = full)'), ('tab_depth', 'Tab depth'), ('tab_thick', 'Tab thickness'),
                ('tab_drop', 'Offset tab drop'), ('label_h', 'Text height (0 = auto)'),
                ('label_depth', 'Floor label depth'))
WALL_VALUES = (('tray_clear', 'Tray clearance to box'), ('comp_wall', 'Outer wall / tray ledge'),
               ('comp_div', 'Divider'), ('pocket_r', 'Pocket corner radius'),
               ('scoop_r', 'Floor fillet (scoop)'), ('handle_t', 'Handle thickness'), ('handle_len', 'Handle length'))


def _top_buttons(parent, n):
    sfx = '' if n == 1 else str(n)
    parent.addBoolValueInput('preview_once' + sfx, 'Build preview once', False, '', False)
    parent.addBoolValueInput('help_btn' + sfx, 'Help (wiki)', False, '', False)


def build_dialog(inputs, S):
    tb = inputs.addTabCommandInput('tab_box', 'Box').children
    _top_buttons(tb, 1)
    _add_value(tb, 'size_x', 'Width (X, hinge side)', S['size_x'])
    _add_value(tb, 'size_y', 'Depth (Y, hinge to latch)', S['size_y'])
    _add_value(tb, 'size_z', 'Height (Z, closed)', S['size_z'])
    _check(tb, 'fit_height', 'Height generated automatically from contents', S['fit_height'])
    for k, nm in BOX_VALUES:
        _add_value(tb, k, nm, S[k])
    rim = tb.addGroupCommandInput('grp_rim', 'Rim / seal')
    rim.isExpanded = False
    rc = rim.children
    dd = rc.addDropDownCommandInput('seal', 'Seal', adsk.core.DropDownStyles.TextListDropDownStyle)
    for k in SEALS:
        dd.listItems.add(SEAL_NAMES[k], k == S['seal'])
    _tip(dd, 'seal')
    for k, nm in RIM_VALUES + TONGUE_VALUES + GASKET_VALUES:
        _add_value(rc, k, nm, S[k])
    tb.addTextBoxCommandInput('summary', 'Fit', '', 8, True)

    th = inputs.addTabCommandInput('tab_hw', 'Hinge / Latch').children
    _top_buttons(th, 2)
    _tip(th.addIntegerSpinnerCommandInput('hw_count', 'Hinge/Latch count (0 = auto)', 0, 6, 1, int(S['hw_count'])), 'hw_count')
    _add_value(th, 'hinge_h', 'Hinge height', S['hinge_h'])
    _add_value(th, 'hw_inset', 'Inset from ends', S['hw_inset'])
    _dropdown(th, 'bolt', 'Bolt', list(BOLTS.keys()), bolt_name(S['bolt_d']))
    _add_value(th, 'bolt_len', 'Bolt length', S['bolt_len'])
    _check(th, 'make_latch', 'Generate latch part', S['make_latch'])
    _add_value(th, 'latch_snap', 'Latch snap', S['latch_snap'])
    _add_value(th, 'latch_tab', 'Latch thumb tab', S['latch_tab'])
    th.addTextBoxCommandInput('hw_info', '', '', 3, True)

    tc = inputs.addTabCommandInput('tab_comp', 'Compartments').children
    _top_buttons(tc, 3)
    tc.addTextBoxCommandInput('base_title', '', '<b>Base compartment</b>', 1, True)
    _add_value(tc, 'base_h', 'Base rib height', S['base_h'])
    _add_value(tc, 'base_head', 'Base head room (optional)', S['base_head'])
    _check(tc, 'tray_on', 'Tray compartment', S['tray_on'])
    _add_value(tc, 'tray_floor', 'Tray floor thickness', S['tray_floor'])
    _add_value(tc, 'tray_h', 'Tray rib height', S['tray_h'])
    _add_value(tc, 'tray_head', 'Tray head room', S['tray_head'])
    dd = tc.addDropDownCommandInput('handle', 'Tray handle', adsk.core.DropDownStyles.TextListDropDownStyle)
    for k in HANDLE_STYLES:
        dd.listItems.add(HANDLE_NAMES[k], k == S['handle'])
    _named_dropdown(tc, 'handle_ext', 'Extend handle', HANDLE_EXT_NAMES, S['handle_ext'])
    _check(tc, 'tray_lip', 'Tray lips (lid clearance)', S['tray_lip'])
    _add_value(tc, 'tray_lip_inset', 'Lip inset (see "Fit" below)', S['tray_lip_inset'])
    wl = tc.addGroupCommandInput('grp_walls', 'Walls / fillets')
    wl.isExpanded = False
    for k, nm in WALL_VALUES:
        _add_value(wl.children, k, nm, S[k])
    tc.addTextBoxCommandInput('summary2', 'Fit', '', 6, True)

    # the compartment editor lives alone on its own tab (browser panels and collapsible groups
    # on the same tab break Fusion's dialog layout)
    tl = inputs.addTabCommandInput('tab_layout', 'Layout').children
    _preview_row(tl)
    tl.addBoolValueInput('help_btn4', 'Help (wiki)', False, '', False)
    html = os.path.join(HERE, 'editor', 'editor.html').replace('\\', '/')
    editor_ok = True
    try:
        tl.addBrowserCommandInput('editor', '', html, 380, 380)
    except Exception:
        try:
            tl.addBrowserCommandInput('editor', '', html, 380)
        except Exception:
            editor_ok = False
    for key, nm in (('base_layout', 'Base layout (raw)'), ('tray_layout', 'Tray layout (raw)')):
        ci = tl.addStringValueInput(key, nm, S[key])
        ci.isVisible = not editor_ok
    # label settings shared by every compartment (style + text are set per compartment in the editor);
    # plain inputs, not a group, because groups next to the browser panel break the layout
    tl.addTextBoxCommandInput('lbl_head', '', '<b>Label settings</b> (all compartments)', 1, True)
    _named_dropdown(tl, 'tab_align', 'Tab position', TAB_ALIGN_NAMES, S['tab_align'])
    for k, nm in LABEL_VALUES:
        _add_value(tl, k, nm, S[k])
    _font_dropdown(tl, 'font', 'Font', S['font'])

    # lid label: inputs + a drag-to-place preview (no collapsible groups on this tab, see above)
    tli = inputs.addTabCommandInput('tab_lid', 'Lid').children
    _top_buttons(tli, 5)
    _check(tli, 'lid_label', 'Lid label', S['lid_label'])
    tli.addStringValueInput('lid_text', 'Text', S['lid_text'])
    _font_dropdown(tli, 'lid_font', 'Font', S['lid_font'])
    tli.addBoolValueInput('lid_bold', 'Bold', True, '', bool(S['lid_bold']))
    tli.addBoolValueInput('lid_underline', 'Underline', True, '', bool(S['lid_underline']))
    _add_value(tli, 'lid_text_h', 'Text height', S['lid_text_h'])
    _add_value(tli, 'lid_x', 'Position X (from centre)', S['lid_x'])
    _add_value(tli, 'lid_y', 'Position Y (from centre)', S['lid_y'])
    _tip(tli.addFloatSpinnerCommandInput('lid_rot', 'Rotation (deg)', '', -180, 180, 15, S['lid_rot']), 'lid_rot')
    dd = tli.addDropDownCommandInput('lid_style', 'Style', adsk.core.DropDownStyles.TextListDropDownStyle)
    for k, nm in (('engrave', 'Engrave'), ('inlay', 'Inlay (2-colour, AMS)')):
        dd.listItems.add(nm, k == S['lid_style'])
    _tip(dd, 'lid_style')
    tli.addTextBoxCommandInput('lid_style_info', '', '', 2, True)
    _add_value(tli, 'lid_depth', 'Depth', S['lid_depth'])
    tli.addBoolValueInput('lid_center', 'Centre on lid', False, '', False)
    html2 = os.path.join(HERE, 'editor', 'lid.html').replace('\\', '/')
    try:
        tli.addBrowserCommandInput('lidview', '', html2, 290, 290)
    except Exception:
        try:
            tli.addBrowserCommandInput('lidview', '', html2, 290)
        except Exception:
            pass

    # ---- Saved Projects
    tsp = inputs.addTabCommandInput('tab_saved', 'Saved Projects').children
    tsp.addBoolValueInput('help_btn6', 'Help (wiki)', False, '', False)
    tsp.addTextBoxCommandInput('saved_info', '', 'Save your work on your local computer to continue work on it later, '
                               'or bring it up again to modify a compartment. Loads dialog, not component.', 3, True)
    _setup_rows(tsp)
    refresh_dialog(inputs, push=False)


# ----------------------------------------------------------------------------------------------
# Saved setups: up to 5 named setups kept outside any design, so they can be loaded into a new one
# ----------------------------------------------------------------------------------------------
SETUP_SLOTS = 5


def setups_path(folder='ParametricStorageBox'):
    root = os.environ.get('APPDATA') or os.path.join(os.path.expanduser('~'), 'Library', 'Application Support')
    return os.path.join(root, folder, 'saved_setups.json')


def read_setups():
    path = setups_path()
    if not os.path.exists(path):   # before 1.11.0 the file lived in a ToolboxDesigner folder
        old = setups_path('ToolboxDesigner')
        if os.path.exists(old):
            path = old
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        slots = data.get('slots', [])
    except Exception:
        slots = []
    slots = [s_ if isinstance(s_, dict) else None for s_ in slots][:SETUP_SLOTS]
    return slots + [None] * (SETUP_SLOTS - len(slots))


def write_setups(slots):
    path = setups_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump({'app': 'ParametricStorageBox', 'version': VERSION, 'slots': slots}, fh, indent=1)
    os.replace(tmp, path)


def setup_label(i, slot):
    if not slot:
        return '%d:  Unused' % (i + 1)
    return '%d:  %s  (%s)' % (i + 1, slot.get('name', 'Setup'), slot.get('saved', ''))


def refresh_setup_rows(inputs):
    """Re-label all 5 slots and grey out Load / Delete on unused ones."""
    slots = read_setups()
    for i, sl in enumerate(slots):
        lb = inputs.itemById('setup_lbl_%d' % i)
        if lb is not None:
            lb.text = setup_label(i, sl)
        for k in ('load', 'delete'):
            b = inputs.itemById('setup_%s_%d' % (k, i))
            if b is not None:
                b.isEnabled = bool(sl)


def _select_by_name(dd, name):
    if dd is None:
        return False
    for i in range(dd.listItems.count):
        it = dd.listItems.item(i)
        if it.name == name:
            it.isSelected = True
            return True
    return False


def apply_dialog(inputs, S):
    """Put a whole settings dict back into the dialog (the reverse of read_dialog)."""
    val = lambda i: inputs.itemById(i)
    _state['syncing'] = True
    try:
        for k, unit in PARAM_KEYS.items():
            ci = val(k)
            if ci is None or k not in S:
                continue
            try:
                if unit == 'mm':
                    ci.value = cm(S[k])
                elif k in INT_KEYS:
                    ci.value = bool(int(S[k])) if hasattr(ci, 'isCheckBox') or isinstance(ci.value, bool) else int(S[k])
                else:
                    ci.value = S[k]
            except Exception:
                pass
        for k, v_ in BOLTS.items():
            if abs(v_ - S['bolt_d']) < 1e-6:
                _select_by_name(val('bolt'), k)
        _select_by_name(val('seal'), SEAL_NAMES.get(S['seal'], ''))
        _select_by_name(val('handle'), HANDLE_NAMES.get(S['handle'], ''))
        _select_by_name(val('tab_align'), TAB_ALIGN_NAMES.get(S['tab_align'], 'Center'))
        _select_by_name(val('handle_ext'), HANDLE_EXT_NAMES.get(S['handle_ext'], 'Full height'))
        _select_by_name(val('font'), S['font'])
        _select_by_name(val('lid_font'), S['lid_font'])
        ls = val('lid_style')
        if ls is not None:
            for i in range(ls.listItems.count):
                it = ls.listItems.item(i)
                if it.name.lower().startswith(S['lid_style']):
                    it.isSelected = True
        for k in ('lid_text', 'base_layout', 'tray_layout'):
            if val(k) is not None:
                val(k).value = S[k]
    finally:
        _state['syncing'] = False
    _state['S'].update(S)
    refresh_dialog(inputs, push=True)


def save_setup(inputs, i):
    ui = adsk.core.Application.get().userInterface
    slots = read_setups()
    default = slots[i]['name'] if slots[i] else 'Project %d' % (i + 1)
    if slots[i]:
        r = ui.messageBox('Slot %d already holds "%s". Replace it with the current settings?' % (i + 1, slots[i].get('name')),
                          'Save project', adsk.core.MessageBoxButtonTypes.YesNoButtonType)
        if r != adsk.core.DialogResults.DialogYes:
            return
    res = ui.inputBox('Name for this project:', 'Save project', default)
    name, cancelled = (res[0], res[1]) if isinstance(res, (list, tuple)) else (res, False)
    if cancelled:
        return
    S = read_dialog(inputs, _state['S'])
    slots[i] = {'name': (name or default).strip()[:40], 'saved': time.strftime('%Y-%m-%d %H:%M'),
                'version': VERSION, 'settings': S}
    write_setups(slots)
    refresh_setup_rows(inputs)


def load_setup(inputs, i):
    sl = read_setups()[i]
    if not sl:
        return
    apply_dialog(inputs, merge_settings(sl.get('settings', {})))


def delete_setup(inputs, i):
    ui = adsk.core.Application.get().userInterface
    slots = read_setups()
    if not slots[i]:
        return
    r = ui.messageBox('Delete saved project "%s" (slot %d)? This cannot be undone.' % (slots[i].get('name'), i + 1),
                      'Delete project', adsk.core.MessageBoxButtonTypes.YesNoButtonType)
    if r != adsk.core.DialogResults.DialogYes:
        return
    slots[i] = None
    write_setups(slots)
    refresh_setup_rows(inputs)


def _setup_rows(parent):
    """All 5 slots, always listed, one line each: '#: Project title  [Save] [Load] [Delete]'.
    Each line is its own one-row table, the same as the Layout tab's preview row (proven in Fusion). A single
    5-row table failed in 1.10.1: minimumVisibleRows (5) was set above the default maximum, which left an empty
    table and dropped to the fallback, where every button showed its name twice."""
    slots = read_setups()
    btns = (('save', 'Save'), ('load', 'Load'), ('delete', 'Delete'))
    for i, sl in enumerate(slots):
        try:
            tbl = parent.addTableCommandInput('setup_row_%d' % i, '', 4, '6:2:2:2')
            tbl.tablePresentationStyle = adsk.core.TablePresentationStyles.transparentBackgroundTablePresentationStyle
            tbl.hasGrid = False
            # minimum first, then maximum (max below the default min raises '3 : invalid value');
            # these are cosmetic, so never let them stop the row being built
            for prop in ('minimumVisibleRows', 'maximumVisibleRows'):
                try:
                    setattr(tbl, prop, 1)
                except Exception:
                    pass
            ci = tbl.commandInputs
            tbl.addCommandInput(ci.addTextBoxCommandInput('setup_lbl_%d' % i, '', setup_label(i, sl), 1, True), 0, 0)
            for col, (k, nm) in enumerate(btns, 1):
                b = _tip(ci.addBoolValueInput('setup_%s_%d' % (k, i), nm, False, '', False), 'setup_' + k)
                b.isEnabled = k == 'save' or bool(sl)
                tbl.addCommandInput(b, 0, col)
        except Exception as ex:
            # say why on the tab, so a failure here can be fixed instead of guessed at
            info = parent.itemById('saved_info')
            if info is not None and 'Row layout failed' not in info.text:
                info.text = info.text + '\n[Row layout failed: %s]' % str(ex).strip().splitlines()[-1][:160]
            # no tables: label row, then one button per row with no separate name label
            if parent.itemById('setup_lbl_%d' % i) is None:
                parent.addTextBoxCommandInput('setup_lbl_%d' % i, '', setup_label(i, sl), 1, True)
            for k, nm in btns:
                if parent.itemById('setup_%s_%d' % (k, i)) is None:
                    b = _tip(parent.addBoolValueInput('setup_%s_%d' % (k, i), '', False, '', False), 'setup_' + k)
                    try:
                        b.text = nm
                    except Exception:
                        pass
                    b.isEnabled = k == 'save' or bool(sl)


def read_dialog(inputs, base):
    S = json.loads(json.dumps(base))
    val = lambda i: inputs.itemById(i)
    for k, unit in PARAM_KEYS.items():
        ci = val(k)
        if ci is None:
            continue
        if k in INT_KEYS:
            S[k] = int(ci.value)
        elif unit == 'mm':
            S[k] = ci.value * 10
        else:
            S[k] = ci.value
    S['bolt_d'] = BOLTS.get(val('bolt').selectedItem.name, 3.0)
    S['seal'] = {v: k for k, v in SEAL_NAMES.items()}.get(val('seal').selectedItem.name, 'tongue')
    S['handle'] = {v: k for k, v in HANDLE_NAMES.items()}.get(val('handle').selectedItem.name, 'none')
    S['tab_align'] = _named_value(val('tab_align'), TAB_ALIGN_NAMES, 'center')
    S['handle_ext'] = _named_value(val('handle_ext'), HANDLE_EXT_NAMES, 'full')
    S['font'] = val('font').selectedItem.name if val('font').selectedItem else 'Arial'
    S['lid_text'] = val('lid_text').value
    S['lid_font'] = val('lid_font').selectedItem.name if val('lid_font').selectedItem else 'Arial'
    S['lid_style'] = 'inlay' if val('lid_style').selectedItem.name.startswith('Inlay') else 'engrave'
    S['base_layout'] = val('base_layout').value
    S['tray_layout'] = val('tray_layout').value
    return S


def editor_state(S):
    """What the HTML compartment editor needs for each section."""
    L, Wd, R, t, cw = S['size_x'], S['size_y'], S['corner_R'], S['wall'], S['comp_wall']
    ct = S['tray_clear']
    secs = []
    for key, name, on, Lf, Wf, full in (
            ('base', 'Base', S['base_h'] > 0, L - 2 * t, Wd - 2 * t, S['base_h']),
            ('tray', 'Tray', S['tray_on'], L - 2 * t - 2 * ct,
             Wd - 2 * t - 2 * ct - (S['tray_lip_inset'] if int(S['tray_lip']) else 0), S['tray_h'] - S['tray_floor'])):
        secs.append({'key': key, 'name': name, 'on': bool(on), 'L': Lf - 2 * cw, 'W': Wf - 2 * cw,
                     'full': full, 'div': S['comp_div'], 'layout': S[key + '_layout']})
    return {'sections': secs, 'tabDepth': S['tab_depth'], 'tabW': S['tab_w'], 'tabAlign': S['tab_align']}


def lid_state(S):
    return {'on': bool(int(S['lid_label'])), 'L': S['size_x'], 'W': S['size_y'], 'R': S['corner_R'],
            'e': S['rim_ext'], 'c': S['chamfer'], 'text': S['lid_text'], 'font': S['lid_font'],
            'h': S['lid_text_h'], 'x': S['lid_x'], 'y': S['lid_y'], 'rot': S['lid_rot'],
            'bold': bool(int(S['lid_bold'])), 'underline': bool(int(S['lid_underline']))}


def push_lid(inputs, S):
    bi = inputs.itemById('lidview')
    if bi is None:
        return
    try:
        bi.sendInfoToHTML('lidstate', json.dumps(lid_state(S)))
    except Exception:
        pass


def push_editor(inputs, S):
    bi = inputs.itemById('editor')
    if bi is None:
        return
    try:
        bi.sendInfoToHTML('state', json.dumps(editor_state(S)))
    except Exception:
        pass


def refresh_dialog(inputs, push=True):
    v = lambda i: inputs.itemById(i)
    tray = v('tray_on').value
    seal = {vv: k for k, vv in SEAL_NAMES.items()}.get(v('seal').selectedItem.name, 'tongue')
    for k, _ in TONGUE_VALUES:
        v(k).isVisible = seal == 'tongue'
    for k, _ in GASKET_VALUES:
        v(k).isVisible = seal == 'gasket'
    fit = v('fit_height').value
    v('size_z').isEnabled = not fit
    ls = v('lid_style')
    v('lid_style_info').text = (LID_STYLE_TIPS['inlay'] if ls.selectedItem.name.startswith('Inlay')
                                else LID_STYLE_TIPS['engrave'])
    centre = v('handle').selectedItem.name == HANDLE_NAMES['center']
    for k in ('tray_floor', 'tray_h', 'tray_head', 'handle', 'tray_lip'):
        v(k).isVisible = tray
    v('tray_lip_inset').isVisible = tray and v('tray_lip').value
    v('handle_ext').isVisible = tray and centre
    S = None
    try:
        S = read_dialog(inputs, _state['S'])
        g = compute(S)
        txt = summary_text(S, g)
        if fit and abs(v('size_z').value - cm(g['H'])) > 1e-6:
            _state['syncing'] = True
            v('size_z').value = cm(g['H'])          # show the fitted height in the greyed field
            _state['syncing'] = False
        hw = g['hw']
        v('hw_info').text = ('Holes: arms %.2f (self-thread), turning parts %.2f mm | knuckle %.1f mm\n'
                             'Lid knuckle / latch width %.1f mm | %d bolts'
                             % (hw['hole'], hw['hole_mid'], 2 * hw['kr'], hw['mid'], 3 * len(g['units'])))
    except Exception as ex:
        txt = 'ERROR: %s' % ex
    v('summary').text = txt
    v('summary2').text = txt
    on = v('lid_label').value
    for k in ('lid_text', 'lid_font', 'lid_bold', 'lid_underline', 'lid_text_h', 'lid_x', 'lid_y', 'lid_rot',
              'lid_style', 'lid_style_info', 'lid_depth', 'lid_center'):
        v(k).isVisible = on
    if push and S is not None:
        push_editor(inputs, S)
    if S is not None:
        push_lid(inputs, S)


class CreatedHandler(adsk.core.CommandCreatedEventHandler if HAVE_ADSK else object):
    def notify(self, args):
        try:
            cmd = args.command
            design = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
            _state['S'] = load_settings(design)
            _state['inputs'] = cmd.commandInputs
            _state['preview'] = False
            cmd.setDialogInitialSize(440, 800)
            build_dialog(cmd.commandInputs, _state['S'])
            events = [(cmd.inputChanged, ChangedHandler), (cmd.execute, ExecuteHandler),
                      (cmd.executePreview, PreviewHandler), (cmd.validateInputs, ValidateHandler)]
            if hasattr(cmd, 'incomingFromHTML'):
                events.append((cmd.incomingFromHTML, HTMLHandler))
            for ev, H in events:
                h = H()
                ev.add(h)
                _handlers.append(h)
        except Exception:
            adsk.core.Application.get().userInterface.messageBox(traceback.format_exc())


class HTMLHandler(adsk.core.HTMLEventHandler if HAVE_ADSK else object):
    """Messages from the compartment editor."""
    def notify(self, args):
        try:
            inputs = _state['inputs']
            if args.action == 'ready':
                args.returnData = json.dumps(editor_state(read_dialog(inputs, _state['S'])))
            elif args.action == 'lid_ready':
                args.returnData = json.dumps(lid_state(read_dialog(inputs, _state['S'])))
            elif args.action == 'lid_metrics':
                _state['S']['lid_ratio'] = float(json.loads(args.data)['ratio'])
                args.returnData = 'OK'
            elif args.action == 'lid_pos':
                d = json.loads(args.data)
                inputs.itemById('lid_x').value = cm(float(d['x']))
                inputs.itemById('lid_y').value = cm(float(d['y']))
                refresh_dialog(inputs, push=False)
                args.returnData = 'OK'
            elif args.action == 'layout':
                d = json.loads(args.data)
                ci = inputs.itemById('%s_layout' % ('base' if d['sec'] == 'base' else 'tray'))
                if ci is not None and ci.value != d['layout']:
                    ci.value = d['layout']
                    refresh_dialog(inputs, push=False)
                args.returnData = 'OK'
        except Exception:
            try:
                args.returnData = ''
            except Exception:
                pass


class ChangedHandler(adsk.core.InputChangedEventHandler if HAVE_ADSK else object):
    def notify(self, args):
        try:
            inputs = args.input.parentCommand.commandInputs
            iid = args.input.id
            if iid in ('summary', 'summary2', 'hw_info', 'editor', 'lidview', 'lid_style_info', 'lbl_head',
                       'base_title', 'preview_lbl', 'preview_row', 'saved_info') \
                    or iid.startswith('setup_lbl_') or iid.startswith('setup_row_'):
                return
            if iid == 'lid_center':
                inputs.itemById('lid_x').value = 0.0
                inputs.itemById('lid_y').value = 0.0
                refresh_dialog(inputs, push=False)
                return
            if iid in SETUP_BTNS:
                try:
                    SETUP_BTNS[iid](inputs)
                except Exception as ex:
                    adsk.core.Application.get().userInterface.messageBox('Saved projects: %s' % ex)
                return
            if iid in PREVIEW_BTNS or iid in PART_BTNS:
                _state['preview'] = True     # the executePreview that follows builds once
                _state['part'] = PART_BTNS.get(iid)
                return
            if iid in HELP_BTNS:
                tab = {'help_btn': 'box', 'help_btn2': 'hinge', 'help_btn3': 'compartments', 'help_btn4': 'layout',
                       'help_btn5': 'lid', 'help_btn6': 'setups'}
                open_wiki(tab.get(iid, ''))
                return
            if _state.get('syncing'):
                return
            refresh_dialog(inputs, push=not iid.endswith('_layout'))
        except Exception:
            pass


class ValidateHandler(adsk.core.ValidateInputsEventHandler if HAVE_ADSK else object):
    def notify(self, args):
        try:
            compute(read_dialog(args.firingEvent.sender.commandInputs, _state['S']))
            args.areInputsValid = True
        except Exception:
            args.areInputsValid = False


class PreviewHandler(adsk.core.CommandEventHandler if HAVE_ADSK else object):
    """Only builds when 'Build preview once' was clicked; any later edit drops the preview."""
    def notify(self, args):
        if not _state['preview']:
            return
        _state['preview'] = False
        try:
            build_all(read_dialog(args.command.commandInputs, _state['S']), _state.pop('part', None))
            args.isValidResult = False
        except Exception as ex:
            for sid in ('summary', 'summary2'):         # show it on the Box and Compartments tabs
                try:
                    args.command.commandInputs.itemById(sid).text = 'PREVIEW FAILED: %s' % ex
                except Exception:
                    pass


class ExecuteHandler(adsk.core.CommandEventHandler if HAVE_ADSK else object):
    def notify(self, args):
        ui = adsk.core.Application.get().userInterface
        try:
            design = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
            S = read_dialog(args.command.commandInputs, _state['S'])
            save_settings(design, S)
            g = build_all(S)
            if g['warn']:
                ui.messageBox('Toolbox built with notes:\n\n' + '\n'.join('- ' + w for w in g['warn']))
        except TBError as ex:
            ui.messageBox(str(ex))
        except Exception:
            ui.messageBox('Toolbox build failed:\n' + traceback.format_exc())


def _resource(name):
    p = os.path.join(HERE, 'resources', name)
    return p if os.path.isdir(p) else ''


def _remove_cmd(ui, cid):
    panel = ui.allToolbarPanels.itemById(PANEL_ID)
    c = panel.controls.itemById(cid) if panel else None
    if c:
        c.deleteMe()
    d = ui.commandDefinitions.itemById(cid)
    if d:
        d.deleteMe()


def run(context):
    ui = None
    try:
        ui = adsk.core.Application.get().userInterface
        for cid in (CMD_ID,) + OLD_CMD_IDS:
            _remove_cmd(ui, cid)
        d = ui.commandDefinitions.addButtonDefinition(
            CMD_ID, 'Parametric Storage Box', 'Hinged toolbox with built-in compartments and a removable tray (v%s)' % VERSION,
            _resource('main'))
        h = CreatedHandler()
        d.commandCreated.add(h)
        _handlers.append(h)
        ui.allToolbarPanels.itemById(PANEL_ID).controls.addCommand(d)
    except Exception:
        if ui:
            ui.messageBox('ParametricStorageBox failed to start:\n' + traceback.format_exc())


def stop(context):
    try:
        ui = adsk.core.Application.get().userInterface
        for cid in (CMD_ID,) + OLD_CMD_IDS:
            _remove_cmd(ui, cid)
    except Exception:
        pass
