"""Render the specimen sheets (PNG + one PDF).   python3 specimen.py"""
import os
import cairosvg
from fontTools.ttLib import TTFont
from hb import svg
import io
W, HT = 1600, 2000
INK, SAGE, LEAF, RED, WHITE = '#16261C', '#D3E0CB', '#4F7A4B', '#E2412B', '#F7FAF4'
F = lambda w: f'fonts/Alal-{w}.ttf'
R = W - 110


def page(bg, *b):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{HT}" viewBox="0 0 {W} {HT}">'
            f'<rect width="{W}" height="{HT}" fill="{bg}"/>{"".join(b)}</svg>')


def cover():
    return page(INK,
        svg(F('ExtraBold'), 'עלעל', R, 640, 800, SAGE, max_w=W - 220),
        svg(F('Light'), 'גופן עברי שצמח מעלה אחד', R, 900, 118, WHITE, max_w=W - 220),
        svg(F('ExtraBold'), 'ש', R + 10, 1720, 1000, RED),
        svg(F('Regular'), 'קצה מחודד,', 800, 1240, 96, SAGE),
        svg(F('Regular'), 'גב רגוע,', 800, 1375, 96, SAGE),
        svg(F('Regular'), 'ובטן שמתעבה', 800, 1510, 96, SAGE),
        svg(F('Regular'), 'אל תוך האות.', 800, 1645, 96, SAGE),
        svg(F('Bold'), '❧', 110, 1980, 420, LEAF, 'left'))


def chart():
    b, letters = [], 'אבגדהוזחטיכךלמםנןסעפףצץקרשת'
    cw, ch = (W - 220) / 6, 236
    for i, c in enumerate(letters):
        r, k = divmod(i, 6)
        b.append(svg(F('Regular'), c, R - cw * (k + .5), 250 + r * ch, 225,
                     RED if c in 'ךםןףץ' else INK, 'center'))
    b.append(svg(F('Regular'), '0123456789', R, 1490, 170, LEAF, max_w=1000))
    b.append(svg(F('Regular'), '₪%*', 110, 1490, 170, LEAF, 'left'))
    b.append(svg(F('Regular'), '.,:;!?״׳־-–()[]/+=•', R, 1700, 130, INK, max_w=W - 220))
    b.append(svg(F('Light'), 'אותיות סופיות באדום', R, 1880, 60, RED))
    return page(SAGE, *b)


def use():
    b, y = [], 175
    for w, n in (('Light', 'דק'), ('Regular', 'רגיל'), ('Bold', 'עבה'), ('ExtraBold', 'שמן')):
        b.append(svg(F(w), 'עטלף אבק נס דרך מזגן', R, y, 128, INK))
        b.append(svg(F(w), n, 110, y, 62, LEAF, 'left'))
        y += 150
    y += 60
    for t in ('כִּי הִנֵּה הַסְּתָו עָבָר,', 'הַגֶּשֶׁם חָלַף הָלַךְ לוֹ.', 'הַנִּצָּנִים נִרְאוּ בָאָרֶץ,', 'עֵת הַזָּמִיר הִגִּיעַ.'):
        b.append(svg(F('Bold'), t, R, y, 124, RED))
        y += 172
    b.append(svg(F('Light'), 'שיר השירים ב׳, 11–12', R, y - 36, 48, LEAF))
    y += 90
    for t in ('בבוקר חורף אחד נשר עלה זית על דף ריק, ולידו עוד אחד. מישהי הזיזה אותם',
              'באצבע, ופתאום הייתה שם האות למ״ד. כך התחיל העניין: אם שני עלים הם אות,',
              'כמה עלים הם מילה? עד הערב התמלא השולחן, והחלון נשאר פתוח לרווחה.'):
        b.append(svg(F('Regular'), t, R, y, 46, INK))
        y += 70
    b.append(svg(F('Bold'), 'שוק האיכרים, יום שישי 08:30, זיתים ב־24 ₪', R, y + 60, 64, INK, max_w=W - 220))
    return page(WHITE, *b)


def L(w, t, y, size, fill, **k):
    return svg(F(w), t, 110, y, size, fill, 'left', W - 220, 'ltr') if not k else svg(F(w), t, base='ltr', y=y, size=size, fill=fill, **k)


def latin():
    b, y = [], 270
    for t in ('ABCDEFGHI', 'JKLMNOPQR', 'STUVWXYZ&'):
        b.append(L('Regular', t, y, 250, INK))
        y += 232
    y += 40
    for t in ('abcdefghijklm', 'nopqrstuvwxyz'):
        b.append(L('Regular', t, y, 190, RED))
        y += 212
    b.append(L('Regular', 'ßæœøðþđłŋ ÆŒØÐÞŁ', y + 60, 110, LEAF))
    b.append(L('Regular', 'àéîõüåšçęőżģďñ ÀÉÎÕÜÅŠÇĘŐŻ', y + 220, 110, LEAF))
    b.append(L('Regular', '@#$€£ «‹{}›» “” ‘’ ¿¡ © × ÷ ~', y + 385, 96, INK))
    return page(SAGE, *b)


def bilingual():
    b = [svg(F('ExtraBold'), 'עלה', R, 500, 560, SAGE, max_w=880),
         L('ExtraBold', 'Leaf', 960, 560, RED),
         svg(F('Regular'), 'הגופן Alal מדבר עברית וגם English', R, 1165, 100, WHITE, max_w=W - 220)]
    y = 1320
    for t in ('A leaf falls on a blank page. A second lands beside it,', 'and suddenly there is a letter. If two leaves make a letter,', 'how many leaves make a word?'):
        b.append(L('Light', t, y, 58, SAGE))
        y += 84
    y += 60
    for w, t in (('Regular', 'Příliš žluťoučký kůň'), ('Bold', 'Zażółć gęślą jaźń, façade'), ('ExtraBold', 'Größe, Ångström, Çeşme')):
        b.append(L(w, t, y, 92, LEAF if w == 'Regular' else SAGE))
        y += 122
    return page(INK, *b)


def cyrillic():
    b, y = [], 230
    for t in ('АБВГҐДЕЄЖЗИ', 'ІЇЙКЛМНОПРС', 'ТУФХЦЧШЩЪ', 'ЫЬЭЮЯ № ₴ ₽'):
        b.append(L('Regular', t, y, 212, SAGE))
        y += 200
    y += 10
    for t in ('абвгґдеєжзиіїйклмн', 'опрстуфхцчшщъыьэюя'):
        b.append(L('Regular', t, y, 142, RED))
        y += 160
    b.append(L('Light', 'ЂЉЊЋЏЃЌЅЎЁ ђљњћџѓќѕўё', y + 10, 92, LEAF))
    y += 175
    for w, t in (('Regular', 'Гей, хлопці, не вспію, на ґанку'), ('Regular', 'ваша файна їжа знищується бурундучком.'),
                 ('Bold', 'Съешь же ещё этих мягких булок.'), ('ExtraBold', 'Фина ђачка џуџа: Љубљана, Њива.')):
        b.append(L(w, t, y, 78, WHITE))
        y += 108
    return page(INK, *b)


if __name__ == '__main__':
    os.makedirs('samples', exist_ok=True)
    from pypdf import PdfWriter
    pdf = PdfWriter()
    for n, p in (('1-cover', cover()), ('2-letters', chart()), ('3-in-use', use()), ('4-latin', latin()), ('5-bilingual', bilingual()), ('6-cyrillic', cyrillic())):
        cairosvg.svg2png(p.encode(), write_to=f'samples/alal-{n}.png')
        pdf.append(io.BytesIO(cairosvg.svg2pdf(p.encode())))
    pdf.write('samples/alal-specimen.pdf')
