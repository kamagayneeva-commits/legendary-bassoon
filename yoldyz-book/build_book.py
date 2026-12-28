#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Йолдызның татарча хәзинәсе — v2, формат А5 (148x210 мм).
Каждая страница: иллюстрация во весь лист, татарский текст вписан в композицию
(мягкая кремовая «бумажная» зона поверх резерва в картинке, как на референсах).
Выход: 1) последовательный A5 PDF, 2) imposed A4 landscape 2-up для печати
на А4 с фальцовкой пополам (16 страниц = 4 листа).
"""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(ROOT, "images")
OUT = os.path.join(ROOT, "pages")
os.makedirs(OUT, exist_ok=True)

W, H = 1748, 2480  # A5 @300dpi
IVORY = (250, 244, 227)
GOLD = (176, 141, 60)
GREEN = (52, 110, 62)
DARKGREEN = (18, 64, 42)
RED = (158, 27, 32)
BROWN = (92, 64, 40)

SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SERIFB = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANSB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def font(path, size):
    return ImageFont.truetype(path, int(size))

def fit(draw, text, max_w, start, path=SERIFB, min_size=40):
    s = start
    while s > min_size:
        f = font(path, s)
        if draw.textlength(text, font=f) <= max_w:
            return f, s
        s -= 4
    return font(path, min_size), min_size

def centered(draw, cx, y, text, fnt, fill):
    draw.text((cx, y), text, font=fnt, fill=fill, anchor="ma")

def wrap_text(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def flower_motif(draw, cx, cy, r=40):
    for dx in (-r*1.9, r*1.9):
        draw.ellipse((cx+dx-r*0.55, cy+6-r*0.28, cx+dx+r*0.55, cy+6+r*0.28), fill=GREEN)
        draw.arc((cx+dx-r*1.1, cy-r*0.75, cx+dx-r*0.1, cy+r*0.25), 200, 360, fill=GREEN, width=6)
        draw.arc((cx+dx+r*0.1, cy-r*0.75, cx+dx+r*1.1, cy+r*0.25), 180, 340, fill=GREEN, width=6)
    for a in range(6):
        ang = math.radians(a*60 - 90)
        px, py = cx + r*0.62*math.cos(ang), cy + r*0.62*math.sin(ang)
        draw.ellipse((px-r*0.42, py-r*0.42, px+r*0.42, py+r*0.42), fill=RED)
    draw.ellipse((cx-r*0.34, cy-r*0.34, cx+r*0.34, cy+r*0.34), fill=(232, 184, 64))
    draw.line((cx-r*3.1, cy+8, cx-r*1.15, cy+8), fill=GOLD, width=5)
    draw.line((cx+r*1.15, cy+8, cx+r*3.1, cy+8), fill=GOLD, width=5)

def fill_crop(im, box_w, box_h, fx=0.5, fy=0.5):
    target = box_w / box_h
    w, h = im.size
    if w / h > target:
        nw, nh = int(h * target), h
        x0, y0 = int((w - nw) * fx), 0
    else:
        nw, nh = w, int(w / target)
        x0, y0 = 0, int((h - nh) * fy)
    x0 = max(0, min(x0, w - nw)); y0 = max(0, min(y0, h - nh))
    return im.crop((x0, y0, x0 + nw, y0 + nh)).resize((box_w, box_h), Image.LANCZOS)

def draw_border(d):
    d.rectangle((46, 46, W - 46, H - 46), outline=GOLD, width=4)
    d.rectangle((62, 62, W - 62, H - 62), outline=GREEN, width=2)

def diamonds_trim(d):
    for y in (88, H - 88):
        x, i = 150, 0
        while x < W - 150:
            c = RED if i % 2 == 0 else GREEN
            s = 12
            d.polygon([(x, y - s), (x + s, y), (x, y + s), (x - s, y)], fill=c)
            x += 64; i += 1

def pageno(d, n):
    cx = W // 2
    d.ellipse((cx - 96, H - 150, cx + 96, H - 54), fill=IVORY, outline=GOLD, width=5)
    d.text((cx, H - 126), str(n), font=font(SERIFB, 50), fill=RED, anchor="mm")

# ---------- text block measurement ----------
def measure(d, cfg, pw):
    inner = pw - 120
    title_sizes = [fit(d, t, inner, 104, SERIFB, 58)[1] for t in cfg["title"]]
    all_lines = [ln for st in cfg["stanza"] for ln in st]
    common = 58
    for ln in all_lines:
        common = min(common, fit(d, ln, inner, 58, SERIF, 40)[1])
    # must mirror the drawing cursor in interior_page exactly
    h = 46 + (68 if cfg.get("label") else 0)
    h += sum(int(s * 1.14) + 4 for s in title_sizes)
    h += 10 + 86  # divider area
    h += len(all_lines) * int(common * 1.38) + len(cfg["stanza"]) * 26
    if cfg.get("caption"):
        h += 10 + len(wrap_text(d, cfg["caption"], font(SERIF, 44), inner)) * 62
    if cfg.get("extra"):
        h += 8 + len(wrap_text(d, cfg["extra"], font(SANSB, 42), inner)) * 58
    if cfg.get("place"):
        h += 8 + 48
    h += 50
    return h, title_sizes, common

def interior_page(cfg, number):
    src = Image.open(os.path.join(IMG, cfg["img"])).convert("RGB")
    im = fill_crop(src, W, H, cfg.get("fx", 0.5), cfg.get("fy", 0.5))
    d = ImageDraw.Draw(im)
    draw_border(d)

    pw = cfg.get("pw", 1020)
    pos = cfg.get("pos", "tr")
    margin = 92
    if pos == "tr":   px = W - margin - pw
    elif pos == "tl": px = margin
    else:             px = (W - pw) // 2
    py = margin + cfg.get("dy", 0)
    ph, title_sizes, common = measure(d, cfg, pw)
    if ph > 1000:
        print(f"WARN page {number} text block tall: {ph}px")
    cx = px + pw // 2

    alpha = cfg.get("alpha", 245)
    if alpha > 0:
        tile = Image.new("RGB", (pw, ph), IVORY)
        mask = Image.new("L", (pw, ph), 0)
        md = ImageDraw.Draw(mask)
        md.rounded_rectangle([26, 26, pw - 26, ph - 26], radius=40, fill=alpha)
        mask = mask.filter(ImageFilter.GaussianBlur(22))
        im.paste(tile, (px, py), mask)
        d = ImageDraw.Draw(im)
        draw_border(d)

    y = py + 46
    if cfg.get("label"):
        centered(d, cx, y, cfg["label"].upper(), font(SANSB, 34), GREEN); y += 68
    for t, s in zip(cfg["title"], title_sizes):
        centered(d, cx, y, t, font(SERIFB, s), RED); y += int(s * 1.14) + 4
    y += 10
    flower_motif(d, cx, y + 36, 36); y += 86
    f_poem = font(SERIF, common)
    for si, stanza in enumerate(cfg["stanza"]):
        for line in stanza:
            centered(d, cx, y, line, f_poem, DARKGREEN); y += int(common * 1.38)
        y += 26
    if cfg.get("caption"):
        y += 10
        f = font(SERIF, 44)
        for ln in wrap_text(d, cfg["caption"], f, pw - 120):
            centered(d, cx, y, ln, f, BROWN); y += 62
    if cfg.get("extra"):
        y += 8
        f = font(SANSB, 42)
        for ln in wrap_text(d, cfg["extra"], f, pw - 120):
            centered(d, cx, y, ln, f, RED); y += 58
    if cfg.get("place"):
        y += 8
        centered(d, cx, y, cfg["place"], font(SANSB, 34), GREEN)
    pageno(d, number)
    return im

def cover_page():
    src = Image.open(os.path.join(IMG, "01_cover.jpg")).convert("RGB")
    im = fill_crop(src, W, H, 0.5, 0.42).copy()
    cx = W // 2
    # title with soft gold shadow for a decorative feel (compact: subtitle must end above the girl's cap)
    y = 150
    for txt, col in [("Йолдызның", DARKGREEN), ("татарча", RED), ("хәзинәсе", RED)]:
        f, s = fit(ImageDraw.Draw(im), txt, 1420, 158, SERIFB, 80)
        d = ImageDraw.Draw(im, "RGBA")
        d.text((cx + 5, y + 5), txt, font=f, fill=(150, 115, 40, 170), anchor="ma")
        d.text((cx, y), txt, font=f, fill=col, anchor="ma")
        y += int(s * 1.06)
    d = ImageDraw.Draw(im)
    y += 14
    flower_motif(d, cx, y + 38, 40); y += 128
    for txt in ["Йолдыз өчен", "татар халык иҗаты", "һәм балалар уеннары"]:
        f, s = fit(d, txt, 1200, 54, SERIFB, 40)
        centered(d, cx, y, txt, f, (24, 58, 40)); y += int(s * 1.28)
    # motto ribbon
    d = ImageDraw.Draw(im, "RGBA")
    f = font(SERIFB, 60)
    txt = "Ике авыл — бер гаилә"
    tw = d.textlength(txt, font=f); cw = int(tw + 150)
    x0, y0 = cx - cw // 2, H - 330
    d.rounded_rectangle((x0, y0, x0 + cw, y0 + 122), radius=61, fill=(250, 244, 227, 228), outline=(176, 141, 60, 255), width=4)
    d.text((cx, y0 + 28), txt, font=f, fill=DARKGREEN, anchor="ma")
    return im

def paper_bg():
    im = Image.new("RGB", (W, H), IVORY)
    d = ImageDraw.Draw(im)
    draw_border(d); diamonds_trim(d)
    return im, d

def parents_page(items):
    im, d = paper_bg()
    cx = W // 2
    y = 165
    centered(d, cx, y, "Ата-аналар өчен", font(SERIFB, 78), RED); y += 104
    centered(d, cx, y, "Для родителей: переводы", font(SANS, 42), BROWN); y += 64
    flower_motif(d, cx, y + 34, 38); y += 116
    ft, fb = font(SERIFB, 44), font(SANS, 38)
    cols = [(100, 745), (903, 745)]
    half = (len(items) + 1) // 2
    col_y = [y, y]
    for idx, (tat, rus) in enumerate(items):
        c = 0 if idx < half else 1
        x0, cw = cols[c]
        ccx = x0 + cw // 2
        yy = col_y[c]
        centered(d, ccx, yy, tat, ft, DARKGREEN)
        ry = yy + 62
        for ln in wrap_text(d, rus, fb, cw - 16):
            centered(d, ccx, ry, ln, fb, (60, 52, 40)); ry += 52
        col_y[c] = ry + 26
    return im

def back_page():
    im, d = paper_bg()
    cx = W // 2; y = 300
    f = font(SERIFB, 98)
    for t in ["Ике авыл —", "бер гаилә"]:
        centered(d, cx, y, t, f, RED); y += 122
    y += 30; flower_motif(d, cx, y + 42, 52); y += 170
    for t in ["Йолдыз", "Әни · Әти",
              "Әби белән Бабай — Азнакайда",
              "Әби белән Бабай — Ленино-Кокушкино",
              "Марта · Ярман · Максик"]:
        ff, ss = fit(d, t, 1450, 62, SERIFB, 38)
        centered(d, cx, y, t, ff, DARKGREEN); y += int(ss * 1.45)
    y += 46
    centered(d, cx, y, "Йолдыз өчен", font(SERIF, 52), BROWN)
    flower_motif(d, cx, 1520, 56)
    flower_motif(d, cx, 1860, 40)
    flower_motif(d, cx, 2160, 56)
    return im

PAGES = [
 dict(img="02_kunak.jpg", label="Такмаклар", title=["Кунак бар"], pos="tc", pw=1150, alpha=0, dy=-20,
      stanza=[["Карга әйтә:", "«Кар, кар!", "Мичтә бәлеш бар, бар!", "Мичтән бәлеш алыр идем,", "Өйдә кунак бар, бар!»"]],
      caption="Татар халык такмагы.", place="Азнакайда"),
 dict(img="03_chebiler.jpg", label="Шигырь", title=["Чебиләр"], pos="tc", pw=1150, alpha=0, dy=-30,
      stanza=[["Өй алдында чебиләр:", "«Чип-чип-чип!» — дип йөриләр.", "Кечкенә канатлары,", "Муеннары сап-сары."]],
      caption="Мәхмүт Хөсәен.", place="Азнакайда"),
 dict(img="14_kuyannar.jpg", label="Безнең гаилә", title=["Куяннар"], pos="tc", pw=1150, alpha=0, dy=-80,
      stanza=[["Әбидә куяннар бар,", "Песиләр дә бар, бар.", "Йолдыз аларны ярата,", "Куяннар да Йолдызны ярата."]],
      caption="Әби куяннарны карый.", place="Азнакайда"),
 dict(img="04_babay_car.jpg", label="Безнең гаилә", title=["Бабай машина йөртә"], pos="tc", pw=1150, alpha=0,
      stanza=[["Бабай машина йөртә,", "Йолдыз капкада көтә.", "Бабай кулын болгый, көлә,", "Йолдыз да кулын болгый, көлә."]],
      caption="Бабай элек машина йөртүче булган.", place="Азнакайда"),
 dict(img="05_abi_teacher.jpg", label="Безнең гаилә", title=["Әби китап укый"], pos="tc", pw=1150, alpha=0, dy=-40,
      stanza=[["Әби китап укый,", "Йолдыз аны тыңлый.", "Әби әкият сөйли,", "Йолдыз көлә, җырлый."]],
      caption="Әби — укытучы.", place="Ленино-Кокушкино"),
 dict(img="06_bakcha.jpg", label="Бакча", title=["Бакчада"], pos="tc", pw=1150, alpha=0,
      stanza=[["Бакчада кыяр бар, бар,", "Кишер бар, кәбестә бар.", "Помидор да бар, бар,", "Бәрәңге дә бар, бар!"]],
      caption="Марта · Ярман · Максик", place="Ленино-Кокушкино"),
 dict(img="13_tukran.jpg", label="Шигырь", title=["Тукран"], pos="tc", pw=1150, alpha=0,
      stanza=[["Тук, тук, тукран,", "Тукылдатып утырам.", "Мичтә бәлеш пешәме?", "Шуны көтеп утырам."]],
      caption="Мәхмүт Хөсәен.", place="Ленино-Кокушкино"),
 dict(img="07_ani_resem.jpg", label="Безнең гаилә", title=["Әни рәсем ясый"], pos="tc", pw=1150, alpha=0, fx=0.55, dy=-20,
      stanza=[["Әни рәсем ясый,", "Рәсемдә кояш — бик матур.", "Йолдыз да рәсем ясый,", "Йолдызның рәсеме — матур."]],
      caption="Әни — рәссам.", place="Өйдә"),
 dict(img="08_ati_mashina.jpg", label="", title=["Әти машина төзәтә"], pos="tc", pw=1150, alpha=0, dy=-50,
      stanza=[["Әти машина төзәтә,", "Йолдыз аңа ярдәм итә.", "Әти көлә — Йолдыз көлә,", "Йолдыз көлә — әти көлә!"]],
      caption="Әти — автомеханик."),
 dict(img="09_sanau.jpg", label="Санамыш", title=["Санау"], pos="tc", pw=1150, alpha=0,
      stanza=[["Бер, ике, өч, дүрт, биш —", "Зур аю, матур аю!", "Бер, ике, өч, дүрт, биш —", "Зур аю, матур аю!"]],
      caption="Татар халык санамышы.", extra="1 бер · 2 ике · 3 өч · 4 дүрт · 5 биш", place="Өйдә"),
 dict(img="10_pesi.jpg", label="Уен", title=["Песи уены"], pos="tc", pw=900, alpha=0, dy=-40,
      stanza=[["Песи, песи, пес итәр,", "Ана песи сөт эчәр,", "Ана песи сөт эчкәндә,", "Ата песи күз кысар.", "Ал дигәндә алмасаң,", "Лап итәр дә шап итәр!"]],
      caption="Максик — песи.", place="Өйдә"),
 dict(img="11_gaila.jpg", label="Бармак уены", title=["Гаилә"], pos="tc", pw=1150, alpha=0, dy=-20,
      stanza=[["Бу бармак бабай,", "Бу бармак әби,", "Бу бармак әти,", "Бу бармак әни,", "Бу бармак кыз."]],
      caption="Татар халык бармак уены.", place="Ике авылда"),
 dict(img="12_yokla.jpg", label="Бишек җыры", title=["Йом күзең, йолдызым"], pos="tc", pw=1150, alpha=0, dy=-20,
      stanza=[["Йом, йом күзең, йолдызым,", "Әлли-бәлли көйләрем.", "Хикәятләр сөйләрем,", "Бәхетле бул, диярем."]],
      caption="Г. Тукай. «Бишек җыры».", place="Өйдә"),
]

TRANSLATIONS = [
 ("Кунак бар", "«Ворона говорит: кар, кар! В печи бәлеш есть, есть! Взяла бы бәлеш из печи — дома гость есть, есть!»"),
 ("Чебиләр", "«Перед домом цыплята: „Чип-чип-чип!“ — так ходят. Маленькие крылышки у них, шейки совсем жёлтые»."),
 ("Куяннар", "«У бабушки есть кролики, есть и котята. Йолдыз любит их, кролики тоже любят Йолдыз»."),
 ("Бабай машина йөртә", "«Дедушка водит машину, Йолдыз у ворот ждёт. Дедушка машет рукой и смеётся, Йолдыз тоже машет рукой и смеётся»."),
 ("Әби китап укый", "«Бабушка читает книгу, Йолдыз её слушает. Бабушка рассказывает сказку, Йолдыз смеётся и поёт»."),
 ("Бакчада", "«В саду есть огурцы, морковь и капуста, помидоры и картошка! Марта, Ярман и Максик — тут же, рядом»."),
 ("Тукран", "«Тук-тук, дятел, тук-тук! Сижу и стучу. Не печётся ли в печи бәлеш? Его и жду»."),
 ("Әни рәсем ясый", "«Мама рисует рисунок — на рисунке солнце, очень красиво. Йолдыз тоже рисует рисунок — рисунок Йолдыз красивый»."),
 ("Әти машина төзәтә", "«Папа чинит машину, Йолдыз помогает ему. Папа смеётся — Йолдыз смеётся, Йолдыз смеётся — папа смеётся!»"),
 ("Санау", "«Один, два, три, четыре, пять — большой медведь, красивый медведь!» Четыре мишки в ряд — и пятый спрятался на полке!"),
 ("Песи уены", "«Кисонька мурлычет, мама-кошка молоко пьёт, а папа-кот щурится. Не возьмёшь вовремя — лапкой хлопнет!»"),
 ("Гаилә", "«Этот пальчик — дедушка, этот пальчик — бабушка, этот — папа, этот — мама, а этот пальчик — девочка» (Йолдыз)."),
 ("Йом күзең, йолдызым", "«Закрой глазки, моя звёздочка, я спою тебе баю-бай. Я расскажу сказки, пожелаю тебе счастья» (Г. Тукай)."),
]

def main():
    seq = [("cover", cover_page())]
    for i, cfg in enumerate(PAGES, start=1):
        seq.append((f"p{i:02d}", interior_page(cfg, i)))
    seq.append(("parents", parents_page(TRANSLATIONS)))
    seq.append(("back", back_page()))
    assert len(seq) == 16, f"expected 16 pages, got {len(seq)}"

    paths = []
    for name, im in seq:
        p = os.path.join(OUT, f"seq_{name}.jpg")
        im.save(p, quality=90)
        im.resize((640, int(640 * H / W)), Image.LANCZOS).save(
            os.path.join(OUT, f"preview_{name}.jpg"), quality=82)
        paths.append(p)
        print("page", name)

    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    # 1) Sequential A5
    pdf_a5 = os.path.join(ROOT, "Yoldyz_Tatar_Book_A5.pdf")
    c = canvas.Canvas(pdf_a5, pagesize=(148 * mm, 210 * mm))
    for p in paths:
        c.drawImage(p, 0, 0, width=148 * mm, height=210 * mm)
        c.showPage()
    c.save()
    print("A5 PDF:", pdf_a5, os.path.getsize(pdf_a5) // 1024, "KB")

    # 2) Imposed A4 landscape, 2-up for folding in half (4 sheets, 8 sides)
    N = len(paths)
    sheets = []
    for s in range(N // 4):
        front = (N - 1 - 2 * s, 2 * s)
        back = (2 * s + 1, N - 2 - 2 * s)
        sheets += [front, back]
    pdf_imp = os.path.join(ROOT, "Yoldyz_Tatar_Book_A4_fold_2up.pdf")
    c = canvas.Canvas(pdf_imp, pagesize=(297 * mm, 210 * mm))
    for li, ri in sheets:
        left = Image.open(paths[li]); right = Image.open(paths[ri])
        sheet = Image.new("RGB", (2 * W, H), (255, 255, 255))
        sheet.paste(left, (0, 0)); sheet.paste(right, (W, 0))
        sp = os.path.join(OUT, f"sheet_{li}_{ri}.jpg")
        sheet.save(sp, quality=90)
        c.drawImage(sp, 0, 0, width=297 * mm, height=210 * mm)
        c.showPage()
    c.save()
    print("A4 fold PDF:", pdf_imp, os.path.getsize(pdf_imp) // 1024, "KB, sides:", len(sheets))

if __name__ == "__main__":
    main()
