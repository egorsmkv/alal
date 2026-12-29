"""Build the Alal family: variable font + 4 static weights.   python3 build.py"""
import os
import pathops
from fontTools.cu2qu import curves_to_quadratic
from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, InstanceDescriptor, SourceDescriptor
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.varLib import build as varbuild
from fontTools.varLib.instancer import instantiateVariableFont

from engine import leaf
from glyphs import A, G, M, SHIN, SIN
from latin import LATIN_KERN, kern_class, name
from cyrillic import CYR_KERN

OUT = 'fonts'
FAMILY = 'Alal'
VERSION = '1.200'
K = 4   # font units per drawing unit (4000/em keeps large sizes smooth)
# master: width scale, extra tip, horizontal stretch, side-bearing scale, mark scale
MASTERS = {300: (.50, 3, .97, 1.0, .74), 800: (1.34, 1, 1.13, .76, 1.16)}
KERN = [  # (right-hand letters, left-hand letters, value) in logical (reading) order
    ('resh dalet', 'alef ayin tsadi', -18), ('vav zayin yod', 'alef ayin', -6),
    ('lamed', 'alef ayin', -10), ('resh dalet vav', 'gimel nun', -14)]


def contours(strokes, m, xs=None):
    ws, tip, stretch, _, ms = MASTERS[m]
    out = []
    for s in strokes:
        side, ws = s[0][0], MASTERS[m][0]
        if s[0].endswith('*') and ws > 1:     # small inner stroke: gains less weight
            ws = 1 + (ws - 1) * .1
        if xs:  # mark: scale the whole drawing around its origin
            nodes = [(n[0] * (1 + (ms - 1) * .55), n[1] * (1 + (ms - 1) * .3), n[2] * ms, *n[3:]) for n in s[1:]]
        else:
            nodes = [('w', n[1], n[2] * ws) if n[0] == 'w' else (n[0] * stretch, n[1], n[2] * ws + tip * (n[2] < 30), *n[3:]) for n in s[1:]]
        if s[0].endswith('+') and not xs:     # dots grow in length as well as in width
            k, mx, my = ws ** .6, nodes[1][0], nodes[1][1]
            nodes = [(mx + (n[0] - mx) * k, my + (n[1] - my) * k, *n[2:]) for n in nodes]
        out.append(leaf(nodes, side))
    return out


def bounds(cs):
    from fontTools.misc.bezierTools import calcCubicBounds
    bs = [calcCubicBounds(*[(p.real, p.imag) for p in seg]) for c in cs for seg in c]
    return min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)


def draw_all():
    """compatible quadratic outlines for both masters"""
    ms = list(MASTERS)
    glyphs = {m: {} for m in ms}
    adv = {m: {} for m in ms}
    shift = {m: {} for m in ms}
    for name, d in {**G, **M}.items():
        mark = name in M
        cs = {m: contours(d['strokes'], m, xs=mark) for m in ms}
        for m in ms:
            if mark:
                adv[m][name], shift[m][name] = 0, 0
            else:
                b, k = bounds(cs[m][:d.get('n')]), MASTERS[m][3]
                shift[m][name] = d['l'] * k - b[0]
                adv[m][name] = round(K * (b[2] - b[0] + (d['l'] + d['r']) * k))
        pens = {m: TTGlyphPen(None) for m in ms}
        for ci in range(len(d['strokes'])):
            for si in range(len(cs[ms[0]][ci])):
                segs = [[(K * (p.real + shift[m][name]), K * p.imag) for p in cs[m][ci][si]] for m in ms]
                if si == 0:
                    for m, s in zip(ms, segs):
                        pens[m].moveTo(tuple(map(round, s[0])))
                for m, q in zip(ms, curves_to_quadratic(segs, [1.2] * len(ms))):
                    pens[m].qCurveTo(*[tuple(map(round, p)) for p in q[1:]])
            for m in ms:
                pens[m].closePath()
        for m in ms:
            glyphs[m][name] = pens[m].glyph(dropImpliedOnCurves=False)
    return glyphs, adv, shift


def features(m, shift):
    st = MASTERS[m][2]
    f = ['languagesystem DFLT dflt;', 'languagesystem hebr dflt;', 'languagesystem latn dflt;', 'languagesystem cyrl dflt;']
    for n, d in M.items():
        f.append(f'markClass {n} <anchor 0 0> @{d["cls"]};')
    f.append('feature mark {')
    idx = {'bot': (0, 1), 'mid': (2, 3), 'top': (4, 5)}
    for cls in ('bot', 'mid', 'top', 'topc', 'shin', 'sin'):
        f.append(f'lookup m_{cls} {{')
        for n, a in A.items():
            if cls in idx:
                p = (a[idx[cls][0]], a[idx[cls][1]])
            elif cls == 'topc':
                p = (a[0], 730)
            elif n == 'shin':
                p = SHIN if cls == 'shin' else SIN
            else:
                continue
            f.append(f'  pos base {n} <anchor {round(K * (p[0]*st + shift[n]))} {round(K * p[1])}> mark @{cls};')
        f.append(f'}} m_{cls};')
    f.append('} mark;')
    f.append('feature kern { lookupflag IgnoreMarks;')
    for a, b, v in KERN:
        if v:
            # RTL: adjust advance and placement together
            f.append(f'  enum pos [{a}] <{v*K} 0 {v*K} 0> [{b}];')
    for a, c, v in LATIN_KERN + CYR_KERN:
        f.append(f'  pos [{kern_class(a)}] [{kern_class(c)}] {v*K};')
    f.append('} kern;')
    f.append('table GDEF { GlyphClassDef [%s],,[%s],; } GDEF;' % (' '.join(G), ' '.join(M)))
    return '\n'.join(f)


def master(m, glyphs, adv, shift):
    order = ['.notdef', 'space', 'nbspace', *G, *M]
    fb = FontBuilder(1000 * K, isTTF=True)
    fb.setupGlyphOrder(order)
    cmap = {0x20: 'space', 0xA0: 'nbspace', **{d['uni']: n for n, d in {**G, **M}.items()}}
    cmap.update({0x2BC: name(0x2019), 0x2010: 'hyphen', 0x2212: 'endash'})
    fb.setupCharacterMap(cmap)
    nd = TTGlyphPen(None)
    for pts in ([(50, 0), (50, 620), (450, 620), (450, 0)], [(90, 40), (410, 40), (410, 580), (90, 580)]):
        pts = [(K * x, K * y) for x, y in pts]
        nd.moveTo(pts[0])
        [nd.lineTo(p) for p in pts[1:]]
        nd.closePath()
    gl = {'.notdef': nd.glyph(), 'space': TTGlyphPen(None).glyph(), 'nbspace': TTGlyphPen(None).glyph(), **glyphs}
    fb.setupGlyf(gl)
    glyf = fb.font['glyf']
    ad = {'.notdef': 500 * K, 'space': 215 * K, 'nbspace': 215 * K, **adv}
    fb.setupHorizontalMetrics({n: (ad[n], getattr(glyf[n], 'xMin', 0) or 0) for n in order})
    fb.setupHorizontalHeader(ascent=960 * K, descent=-330 * K)
    fb.setupNameTable(dict(familyName=FAMILY, styleName='Regular', uniqueFontIdentifier=f'{FAMILY}-{m}-{VERSION}',
                           fullName=FAMILY, version=f'Version {VERSION}', psName=f'{FAMILY}-Regular',
                           description='Hebrew, Latin and Cyrillic typeface whose every stroke is a leaf.'))
    fb.setupOS2(version=4, sTypoAscender=960 * K, sTypoDescender=-330 * K, sTypoLineGap=0, usWinAscent=1000 * K, usWinDescent=340 * K,
                sxHeight=470 * K, sCapHeight=640 * K, usWeightClass=m, fsSelection=0xC0, achVendID='ALAL',
                ulUnicodeRange1=7 | (1 << 9) | (1 << 11), ulCodePageRange1=0b10110111)
    fb.setupPost(underlinePosition=-110 * K, underlineThickness=40 * K)
    o = fb.font['OS/2']
    o.yStrikeoutPosition, o.yStrikeoutSize = 300 * K, 40 * K
    addOpenTypeFeaturesFromString(fb.font, features(m, shift))
    p = f'build/master-{m}.ttf'
    fb.save(p)
    return p


def rename(f, style, w):
    nm, ps = f['name'], f'{FAMILY}-{style}'
    ribbi = style in ('Regular', 'Bold')
    for i, s in {1: FAMILY if ribbi else f'{FAMILY} {style}', 2: style if ribbi else 'Regular',
                 3: f'{ps}-{VERSION}', 4: f'{FAMILY} {style}', 6: ps}.items():
        nm.setName(s, i, 3, 1, 0x409)
        nm.setName(s, i, 1, 0, 0)
    if not ribbi:
        nm.setName(FAMILY, 16, 3, 1, 0x409)
        nm.setName(style, 17, 3, 1, 0x409)
    o = f['OS/2']
    o.usWeightClass = w
    o.fsSelection = 0x80 | (0x20 if style == 'Bold' else 0x40)
    f['head'].macStyle = 1 if style == 'Bold' else 0


def main():
    os.makedirs('build', exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    glyphs, adv, shift = draw_all()
    ds = DesignSpaceDocument()
    ds.addAxis(AxisDescriptor(tag='wght', name='Weight', minimum=300, default=300, maximum=800,
                              map=[(300, 300), (400, 470), (700, 695), (800, 800)]))
    for m in MASTERS:
        ds.addSource(SourceDescriptor(path=master(m, glyphs[m], adv[m], shift[m]), location={'Weight': m},
                                      familyName=FAMILY))
    styles = {'Light': 300, 'Regular': 400, 'Bold': 700, 'ExtraBold': 800}
    for s, w in styles.items():
        ds.addInstance(InstanceDescriptor(familyName=FAMILY, styleName=s, location={'Weight': {400: 470, 700: 695}.get(w, w)}))
    vf, _, _ = varbuild(ds)
    for g in vf['glyf'].glyphs.values():   # overlapping leaves are intentional
        if g.numberOfContours > 0:
            g.flags[0] |= 0x40
    vf.save(f'{OUT}/{FAMILY}-Variable.ttf')
    vf.flavor = 'woff2'
    vf.save(f'{OUT}/{FAMILY}-Variable.woff2')
    for s, w in styles.items():
        f = instantiateVariableFont(TTFont(f'{OUT}/{FAMILY}-Variable.ttf'), {'wght': w})
        removeOverlaps(f)
        rename(f, s, w)
        f.save(f'{OUT}/{FAMILY}-{s}.ttf')
        print(s, len(f.getGlyphOrder()), 'glyphs')


if __name__ == '__main__':
    main()
