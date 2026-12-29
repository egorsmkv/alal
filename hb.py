"""Shape RTL text with HarfBuzz and return SVG path data."""
import re
import uharfbuzz as hb

_c = {}


def font(path):
    if path not in _c:
        _c[path] = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
    return _c[path]


LAT = 'A-Za-z\u00c0-\u024f\u0400-\u052f\u1e80-\u1ef9'


def _runs(text, base='rtl'):
    """visual-order (text, direction, script) runs; a small stand-in for full bidi"""
    if base == 'ltr':
        return [(p, 'rtl', 'Hebr') if '\u0590' <= p[0] <= '\u05ff' else (p, 'ltr', 'Latn')
                for p in re.findall('[\u0590-\u05ff](?:[^%s]*[\u0590-\u05ff])?|[^\u0590-\u05ff]+' % LAT, text)]
    pat = '[%s](?:[^\u0590-\u05ff]*[%s0-9])?|[0-9]+(?:[.,:/][0-9]+)*%%?|[^0-9%s]+' % (LAT, LAT, LAT)
    return [(p, 'ltr' if re.match('[0-9%s]' % LAT, p) else 'rtl', 'Latn' if re.match('[%s]' % LAT, p) else 'Hebr')
            for p in re.findall(pat, text)][::-1]


def shape(path, text, base='rtl'):
    f, x, out = font(path), 0, []
    for run, d, sc in _runs(text, base):
        b = hb.Buffer()
        b.add_str(run)
        b.direction, b.script, b.language = d, sc, 'he' if sc == 'Hebr' else 'en'
        hb.shape(f, b)
        for i, p in zip(b.glyph_infos, b.glyph_positions):
            out.append((i.codepoint, x + p.x_offset, p.y_offset))
            x += p.x_advance
    return out, x


def svg(path, text, x, y, size, fill='#000', align='right', max_w=None, base='rtl'):
    """returns svg fragment; x is the right edge / centre / left edge"""
    f = font(path)
    gl, w = shape(path, text, base)
    k = size / f.face.upem
    if max_w and w * k > max_w:
        k = max_w / w
    x0 = {'right': x - w * k, 'center': x - w * k / 2, 'left': x}[align]
    s = []
    for gid, gx, gy in gl:
        d = []
        fn = hb.DrawFuncs()
        fn.set_move_to_func(lambda a, b, c: d.append(f'M{a} {b}'))
        fn.set_line_to_func(lambda a, b, c: d.append(f'L{a} {b}'))
        fn.set_quadratic_to_func(lambda a, b, c, e, _: d.append(f'Q{a} {b} {c} {e}'))
        fn.set_cubic_to_func(lambda a, b, c, e, g, h, _: d.append(f'C{a} {b} {c} {e} {g} {h}'))
        fn.set_close_path_func(lambda c: d.append('Z'))
        f.draw_glyph(gid, fn)
        if d:
            s.append(f'<path transform="translate({x0+gx*k:.2f} {y-gy*k:.2f}) scale({k:.5f} {-k:.5f})" d="{"".join(d)}"/>')
    return f'<g fill="{fill}">{"".join(s)}</g>'
