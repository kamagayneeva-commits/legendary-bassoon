#!/usr/bin/env python3
"""Собирает PDF-открытку «Тёте Лиле — 50» (A4, фото + текст на «ты»)."""
import pathlib
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from reportlab.lib.utils import ImageReader

BASE = pathlib.Path(__file__).resolve().parent
FOTO = BASE / "foto"
OUT = BASE.parent / "liliya-50-otkrytka.pdf"

pdfmetrics.registerFont(TTFont("Serif", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"))
pdfmetrics.registerFont(TTFont("Serif-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))

W, H = A4
WINE = HexColor("#7d1226")
WINE_DARK = HexColor("#5d0d1d")
GOLD = HexColor("#c19a49")
GOLD_LIGHT = HexColor("#e8cf9a")
CREAM = HexColor("#fffaf2")
PAPER = HexColor("#fffdf8")
INK = HexColor("#46332f")
MUTED = HexColor("#7a6560")
SHADOW = HexColor("#e9dcc8")

MX = 57            # поля
CW = W - 2 * MX    # ширина контента

def st(name, **kw):
    base = dict(fontName="Serif", fontSize=11.5, leading=16.5, textColor=INK)
    base.update(kw)
    return ParagraphStyle(name, **base)

S_STEP = st("step", fontName="Sans-Bold", fontSize=9.5, leading=12, textColor=GOLD, alignment=TA_CENTER, spaceAfter=4)
S_TITLE = st("title", fontName="Serif-Bold", fontSize=19, leading=27, textColor=WINE, alignment=TA_CENTER, spaceAfter=10)
S_CAP = st("cap", fontSize=11, leading=15.5, alignment=TA_JUSTIFY)
S_BODY = st("body", fontSize=11.2, leading=16.2, alignment=TA_JUSTIFY, spaceAfter=9)
S_BODY_FIRST = st("bodyfirst", fontSize=12.3, leading=18, alignment=TA_JUSTIFY, spaceAfter=10)
S_EYE = st("eye", fontName="Sans-Bold", fontSize=12, leading=16, textColor=WINE, alignment=TA_CENTER, spaceAfter=6)
S_SUB = st("sub", fontSize=17, leading=24, alignment=TA_CENTER, spaceAfter=6)
S_SMALL = st("small", fontSize=10.5, leading=15, textColor=MUTED, alignment=TA_CENTER)
S_WISH_T = st("wisht", fontName="Serif-Bold", fontSize=15, leading=19, textColor=WINE_DARK, spaceAfter=6)
S_WISH = st("wish", fontSize=11, leading=15.5, alignment=TA_JUSTIFY)

c = canvas.Canvas(str(OUT), pagesize=A4)
c.setTitle("Тёте Лиле — 50! С юбилеем!")
c.setAuthor("С любовью и благодарностью")
page_no = 0

def decorate(footer=True):
    global page_no
    page_no += 1
    c.setFillColor(CREAM)
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setStrokeColor(GOLD); c.setLineWidth(1.1)
    c.roundRect(22, 22, W - 44, H - 44, 14, stroke=1, fill=0)
    c.setStrokeColor(GOLD_LIGHT); c.setLineWidth(0.6)
    c.roundRect(28, 28, W - 56, H - 56, 10, stroke=1, fill=0)
    if footer:
        c.setFillColor(MUTED); c.setFont("Serif", 9.5)
        c.drawCentredString(W / 2, 40, f"Тёте Лиле — 50!   ·   стр. {page_no}")

def new_page(footer=True):
    c.showPage()
    decorate(footer)

def para(text, style, y_top, x=MX, w=CW):
    p = Paragraph(text, style)
    pw, ph = p.wrap(w, 10000)
    p.drawOn(c, x, y_top - ph)
    return y_top - ph

def photo_fit(path, y_top, max_w, max_h):
    """Фото целиком (без обрезки) в рамке, по центру. Возвращает низ рамки."""
    img = ImageReader(str(path))
    iw, ih = img.getSize()
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    x = (W - w) / 2
    y = y_top - h
    pad = 6
    c.setFillColor(SHADOW)
    c.roundRect(x - pad + 3, y - pad - 3, w + 2 * pad, h + 2 * pad, 10, stroke=0, fill=1)
    c.setFillColor(PAPER); c.setStrokeColor(GOLD_LIGHT); c.setLineWidth(0.8)
    c.roundRect(x - pad, y - pad, w + 2 * pad, h + 2 * pad, 10, stroke=1, fill=1)
    c.drawImage(img, x, y, w, h, preserveAspectRatio=True, anchor="c", mask="auto")
    return y - pad

# ---------------- Обложка ----------------
decorate(footer=False)
y = H - 78
y = para("♥ &nbsp; ♥ &nbsp; ♥", st("orn", fontSize=19, leading=24, textColor=GOLD, alignment=TA_CENTER), y)
y -= 6
y = para("С ЮБИЛЕЕМ, ДОРОГАЯ ТЁТЯ", S_EYE, y)
c.setFillColor(WINE); c.setFont("Serif-Bold", 76)
name = "Лилия"
c.drawCentredString(W / 2, y - 84, name)
y -= 108
# круг «50»
cx, cy, r = W / 2, y - 46, 47
c.setFillColor(WINE); c.setStrokeColor(GOLD_LIGHT); c.setLineWidth(3)
c.circle(cx, cy, r, stroke=1, fill=1)
c.setFillColor(HexColor("#ffffff")); c.setFont("Serif-Bold", 42)
c.drawCentredString(cx, cy - 15, "50")
y = cy - r - 14
y = para("Пятьдесят прекрасных лет —<br/>и вся жизнь впереди", S_SUB, y)
y -= 10
y = photo_fit(FOTO / "08-segodnya.jpg", y, 300, 330)
y -= 14
para("Та же добрая улыбка — только мудрее и красивее", S_SMALL, y)

# ---------------- История: парами на странице ----------------
STORY = [
    ("01-malyshka-s-kukloy.jpg", "СНАЧАЛА БЫЛО ДЕТСТВО", "Малышка с куклой",
     "Крошечная девочка с большим бантом крепко прижимает к себе куклу — будто уже тогда ты знала самое главное в жизни: беречь и заботиться о тех, кто рядом."),
    ("02-devochka-s-bantom.jpg", "ПОТОМ — ШКОЛЬНЫЕ ГОДЫ", "Девочка с огромным бантом",
     "Бант в горошек — почти больше тебя самой — и совершенно серьёзный, внимательный взгляд. Такой взгляд, что сразу понятно: человек растёт надёжный и по-настоящему добрый."),
    ("03-yunost.jpg", "ДАЛЬШЕ — ЮНОСТЬ", "Спокойная улыбка и вся жизнь впереди",
     "Юная, собранная, с лёгкой доброй улыбкой. Впереди — учёба, мечты, первые дороги. И уже тогда в тебе чувствуется то спокойствие, с которым ты будешь поддерживать близких всю жизнь."),
    ("04-svadba.jpg", "ПОТОМ БЫЛА СВАДЬБА", "Самая красивая невеста",
     "Белое кружевное платье, букет белых роз и рука любимого человека — твоя рука в его руке. Всё как в сказке, только по-настоящему. И именно так, рука в руке, ты и пошла дальше — по жизни."),
    ("05-bolshaya-semya.jpg", "РЯДОМ ВСЕГДА РОДНЫЕ", "Большая семья — большое тепло",
     "А потом — вся семья в одном кадре: родные плечом к плечу, малыши на руках, и ты — в самом центре этого тепла. Потому что дом — это не стены. Дом — это ты. Именно создавать такой дом, где каждому хорошо, ты и умеешь всю жизнь."),
    ("06-s-tsvetami.jpg", "ВЗРОСЛАЯ ЖИЗНЬ", "Цветы и близкие люди",
     "Годы идут, а рядом с тобой всегда те, кто дорог, — и столько же цветов, сколько любви ты отдаёшь людям. Потому что дарить тепло — это про тебя, с самого детства и до сегодняшнего дня."),
    ("07-s-blizkimi.jpg", "И СНОВА — ОГРОМНЫЙ БАНТ", "Бант из детства снова с тобой",
     "На этом совсем недавнем фото ты — в нежном розовом костюме, с огромным бантом на плече, в окружении близких. Тот самый бант из детства вернулся! Только теперь ты носишь его так, как умеют только взрослые женщины: смело, красиво и с улыбкой."),
    ("08-segodnya.jpg", "СЕГОДНЯ — 50", "Женщина, в которой всё сошлось",
     "Элегантное красное платье, та же улыбка, тот же взгляд. Только к ним прибавились мудрость и тихая сила — то самое чувство дома, которое появляется везде, где ты. Ты прекрасна во все времена — и в этом весь секрет."),
]

for i in range(0, len(STORY), 2):
    new_page()
    y = H - 70
    y = para("Одна счастливая жизнь", st("h2", fontName="Serif-Bold", fontSize=24, leading=29,
                                       textColor=WINE_DARK, alignment=TA_CENTER, spaceAfter=4), y)
    y = para("50 лет — это не просто цифра, а целая жизнь, прожитая с любовью к людям.",
             st("lead", fontSize=12, leading=17, textColor=MUTED, alignment=TA_CENTER), y)
    y -= 10
    for fname, step, title, cap in STORY[i:i+2]:
        y = para(step, S_STEP, y)
        y = para(title, S_TITLE, y)
        y -= 12
        y = photo_fit(FOTO / fname, y, CW - 30, 186)
        y -= 8
        y = para(cap, S_CAP, y)
        y -= 16

# ---------------- Пожелания ----------------
new_page()
y = H - 70
y = para("Чего мы тебе желаем", st("h2b", fontName="Serif-Bold", fontSize=24, leading=29,
                                  textColor=WINE_DARK, alignment=TA_CENTER, spaceAfter=4), y)
y = para("Самое простое и самое главное — от всего сердца.",
         st("lead2", fontSize=12, leading=17, textColor=MUTED, alignment=TA_CENTER), y)
y -= 26
WISHES = [
    ("Крепкого здоровья", "Надёжного, на долгие-долгие годы — чтобы хватило сил на всё, что задумано, и ещё на многое сверх того."),
    ("Спокойных и светлых дней", "Пусть меньше будет поводов волноваться и больше — тихо радоваться. Пусть в доме будет мир, а на душе — покой."),
    ("Цветов не только по праздникам", "Пусть их дарят просто так, в обычный день, — потому что ты этого заслуживаешь. И пусть каждый букет напоминает: ты очень любима."),
    ("Близких — всегда рядом", "Пусть семья собирается за одним столом как можно чаще, звучит смех, и каждый знает: мы рядом, мы с тобой, мы тебя любим."),
]
bw, bh, gap = (CW - 16) / 2, 196, 16
top = y
for idx, (t, b) in enumerate(WISHES):
    col, row = idx % 2, idx // 2
    x = MX + col * (bw + gap)
    yb = top - (row + 1) * bh - row * gap
    c.setFillColor(PAPER); c.setStrokeColor(GOLD_LIGHT); c.setLineWidth(0.8)
    c.roundRect(x, yb, bw, bh, 12, stroke=1, fill=1)
    para("♥", st(f"ico{idx}", fontSize=16, leading=20, textColor=GOLD), yb + bh - 14, x + 16, bw - 32)
    ty = para(t, S_WISH_T, yb + bh - 40, x + 16, bw - 32)
    para(b, S_WISH, ty - 4, x + 16, bw - 32)

# ---------------- Письмо ----------------
new_page()
y = H - 70
y = para("♥", st("orn2", fontSize=18, leading=22, textColor=GOLD, alignment=TA_CENTER), y)
y = para("Дорогая наша тётя Лилия!", st("letterh", fontName="Serif-Bold", fontSize=23, leading=28,
                                         textColor=WINE, alignment=TA_CENTER, spaceAfter=14), y)
y -= 4
LETTER = [
    "Сегодня тебе — 50. И когда смотришь на твои фотографии, вдруг понимаешь: это не просто красивая цифра. Это целая жизнь — длинная, тёплая и по-настоящему счастливая, потому что прожита она с любовью к людям.",
    "Сначала была малышка, которая крепко прижимает к себе куклу, — будто уже тогда ты знала главное: заботиться о тех, кто рядом. Потом — девочка с огромным бантом в горошек, почти больше её самой, и совершенно серьёзным, внимательным взглядом. Потом — юная девушка с гладко убранными волосами и спокойной, доброй улыбкой. Потом — самая красивая невеста в белом кружевном платье, которая держит за руку любимого человека. А потом — большая семья рядом: родные плечом к плечу, дети на руках и ты — в самом центре этого тепла.",
    "А сегодня — элегантная женщина в красивом красном платье. И на совсем недавнем фото — ты в розовом костюме с огромным бантом на плече, в кругу близких людей. Представляешь? Тот самый огромный бант из детства снова с тобой — только теперь ты его носишь так, как умеют только взрослые женщины: смело, красиво и с улыбкой.",
    "И знаешь, что удивительно? За все эти годы ты почти не изменилась. Тот же взгляд. Та же улыбка. Только к ним прибавились мудрость, тепло и та тихая сила, с которой ты столько лет держишь рядом с собой всю семью.",
    "Для нас ты всегда была больше, чем тётя. Ты — как вторая мама. Та, к кому можно прийти и с радостью, и с бедой. Кто выслушает, поддержит, согреет и поймёт без лишних слов. Рядом с тобой спокойно и уютно — как дома. И это, наверное, самый большой твой дар — умение делать дом там, где ты есть.",
    "Спасибо тебе за всё: за заботу и терпение, за советы, за праздники, за тепло твоих рук и твоего сердца. За то, что в нашей жизни есть ты.",
    "Пятьдесят — это не возраст. Это богатство: богатство прожитых лет, добрых дел, близких людей и той любви, которую ты отдаёшь другим и которая обязательно к тебе возвращается.",
    "От всей души желаем тебе здоровья — крепкого и надёжного. Пусть близкие будут рядом, пусть в доме звучит смех, пусть цветы дарят не только по праздникам, а просто так. Пусть будет время и для радости, и для отдыха, и для тебя самой — не только для всех остальных. Пусть впереди будет много светлых, спокойных и счастливых лет.",
    "Оставайся такой же — родной, любимой, незаменимой. Мы тебя очень любим и бесконечно благодарны судьбе за то, что ты у нас есть.",
    "<b>С юбилеем, дорогая тётя Лилия! С твоими прекрасными пятьюдесятью!</b>",
]
for i, text in enumerate(LETTER):
    style = S_BODY_FIRST if i == 0 else S_BODY
    p = Paragraph(text, style)
    _, ph = p.wrap(CW, 10000)
    if y - ph < 64:
        new_page()
        y = H - 70
        y = para("Дорогая наша тётя Лилия! <font color='#7a6560'>(продолжение)</font>",
                 st("cont", fontSize=12, leading=16, textColor=MUTED, alignment=TA_CENTER, spaceAfter=12), y)
        y -= 6
    y = para(text, style, y)

if y < 92:
    new_page()
    y = H - 150
y -= 6
c.setStrokeColor(GOLD); c.setLineWidth(0.8)
# подпись: строка справа
sx = MX + CW - 250
c.line(sx, y - 26, MX + CW, y - 26)
c.setFillColor(MUTED); c.setFont("Serif", 11.5)
c.drawString(sx, y - 4, "С любовью и благодарностью,")
c.setFillColor(MUTED); c.setFont("Serif", 9.5)
c.drawCentredString(sx + 125, y - 38, "(подпись)")

c.showPage()
c.save()
print(f"PDF готов: {OUT} ({OUT.stat().st_size/1024:.0f} KB), страниц: {page_no}")
