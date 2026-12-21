#!/usr/bin/env python3
"""Render the animated birthday congratulation video for Liliya (50).

Characters are animated: blinking (AI-generated closed-eye variants),
head sway, breathing, figure parallax, floating collage tiles, pulsing titles.
"""
import math
import os
import random
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
W, H = 1080, 1920
FPS = 30
DUR = 58.0
N_FRAMES = int(round(DUR * FPS))
FADE = 1.0

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

_fc = {}


def font(sz, bold=True):
    k = (sz, bold)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONT_BOLD if bold else FONT_REG, sz)
    return _fc[k]


def lerp(a, b, u):
    return a + (b - a) * u


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smooth(u):
    u = clamp(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def fit_font(text, max_w, size, bold=True, min_size=20):
    while size > min_size:
        f = font(size, bold)
        if f.getlength(text) <= max_w:
            return f
        size -= 2
    return font(min_size, bold)


def load_rgb(path):
    return Image.open(path).convert("RGB")


def load_cover(path):
    img = load_rgb(path)
    s = max(W / img.width, H / img.height)
    return img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)


def crop_zoom(base, z, cx, cy):
    cw, ch = W / z, H / z
    x0 = clamp((base.width - cw) * cx, 0, base.width - cw)
    y0 = clamp((base.height - ch) * cy, 0, base.height - ch)
    return base.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))


def vgrad(top, bot, w=W, h=H):
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    arr = np.array(top, np.float32) * (1 - yy) + np.array(bot, np.float32) * yy
    arr = np.repeat(arr[:, None, :], w, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def make_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    a = np.clip((d - 0.70) / 0.8, 0, 1) * 140
    v = Image.new("RGBA", (W, H), (10, 5, 0, 255))
    v.putalpha(Image.fromarray(a.astype(np.uint8), "L"))
    return v


def make_caption(text, size=62):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(size)
    tw = d.textlength(text, font=f)
    x, y = (W - tw) / 2, 1690
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2)):
        d.text((x + dx, y + dy), text, font=f, fill=(0, 0, 0, 190))
    d.text((x, y), text, font=f, fill=(255, 255, 255, 255))
    return layer


def layer_alpha(layer, a):
    if a <= 0.01:
        return None
    if a >= 0.99:
        return layer
    l = layer.copy()
    l.putalpha(l.getchannel("A").point(lambda v: int(v * a)))
    return l


# ----------------------------------------------------------------- warps
def affine_coeffs(theta_deg=0.0, scale=1.0, anchor=(0.0, 0.0), dx=0.0, dy=0.0):
    """PIL AFFINE coeffs (output->input): rotate by theta about anchor,
    uniform scale about anchor, then translate content by (dx, dy)."""
    th = math.radians(theta_deg)
    c, s = math.cos(th), math.sin(th)
    ax, ay = anchor
    ox, oy = ax + dx, ay + dy
    a = c / scale
    b = s / scale
    cc = ax - (c * ox + s * oy) / scale
    d = -s / scale
    e = c / scale
    f = ay - (-s * ox + c * oy) / scale
    return (a, b, cc, d, e, f)


def warp_image(img, coeffs):
    """Affine warp of an RGB/RGBA image without transparent-edge color bleed."""
    if img.mode != "RGBA":
        return img.transform(img.size, Image.AFFINE, coeffs, resample=Image.BICUBIC)
    arr = np.asarray(img).astype(np.float32)
    al = arr[..., 3:4] / 255.0
    pm = np.concatenate([arr[..., :3] * al, arr[..., 3:4]], axis=2)
    src = Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA")
    out = np.asarray(
        src.transform(img.size, Image.AFFINE, coeffs, resample=Image.BICUBIC)
    ).astype(np.float32)
    a2 = out[..., 3:4] / 255.0
    rgb = np.where(a2 > 0.02, out[..., :3] / np.maximum(a2, 1e-3), 0.0)
    res = np.concatenate([rgb, out[..., 3:4]], axis=2)
    return Image.fromarray(np.clip(res, 0, 255).astype(np.uint8), "RGBA")


def ellipse_mask(size, box, feather):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).ellipse(box, fill=255)
    return m.filter(ImageFilter.GaussianBlur(feather))


def band_mask(size, top, feather):
    w, h = size
    col = np.clip((np.arange(h) - top) / feather, 0, 1)
    arr = (col[:, None] * np.ones((1, w)) * 255.0).astype(np.uint8)
    return Image.fromarray(arr, "L")


# ----------------------------------------------------------------- blinking
def blink_alpha(t, times, dur=0.26):
    for bt in times:
        if bt <= t < bt + dur:
            p = (t - bt) / dur
            return math.sin(math.pi * p) ** 0.8
    return 0.0


def make_eye_mask(base, closed, band_frac, thr=16):
    a = np.asarray(base).astype(np.int16)
    b = np.asarray(closed).astype(np.int16)
    d = np.abs(a - b).mean(axis=2)
    h, w = d.shape
    x0, y0, x1, y1 = (
        int(band_frac[0] * w),
        int(band_frac[1] * h),
        int(band_frac[2] * w),
        int(band_frac[3] * h),
    )
    m = np.zeros((h, w), np.uint8)
    m[y0:y1, x0:x1] = ((d[y0:y1, x0:x1] > thr) * 255).astype(np.uint8)
    m = cv2.dilate(m, np.ones((21, 21), np.uint8))
    m = cv2.GaussianBlur(m, (0, 0), 7)
    if m.max() > 0:
        m = np.clip(m.astype(np.float32) * (255.0 / m.max()), 0, 255).astype(np.uint8)
    print(f"  eye mask coverage: {int((m > 128).sum())} px")
    return Image.fromarray(m, "L")


def apply_blink(base_rgba, closed, eye_mask, a):
    if a <= 0.02:
        return base_rgba
    al = eye_mask.point(lambda v: int(v * a))
    layer = closed.copy()
    layer.putalpha(al)
    return Image.alpha_composite(base_rgba, layer)


def load_blink_pair(name, band_frac):
    base = load_rgb(os.path.join(ASSETS, f"{name}.png"))
    closed = load_rgb(os.path.join(ASSETS, f"{name}_closed.png"))
    if closed.size != base.size:
        closed = closed.resize(base.size, Image.LANCZOS)
    print(f"building eye mask for {name}...")
    mask = make_eye_mask(base, closed, band_frac)
    s = max(W / base.width, H / base.height)
    cov = (round(base.width * s), round(base.height * s))
    base = base.resize(cov, Image.LANCZOS).convert("RGBA")
    closed = closed.resize(cov, Image.LANCZOS)
    mask = mask.resize(cov, Image.LANCZOS)
    return base, closed, mask


# ----------------------------------------------------------------- figure (youth)
def get_person_mask(name):
    cache = os.path.join(ASSETS, f"{name}_mask.png")
    if os.path.exists(cache):
        return np.asarray(Image.open(cache).convert("L"))
    img = np.asarray(load_rgb(os.path.join(ASSETS, f"{name}.png")))
    h, w = img.shape[:2]
    gc_mask = np.zeros((h, w), np.uint8)
    rect = (int(0.22 * w), int(0.03 * h), int(0.56 * w), int(0.96 * h))
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img, gc_mask, rect, bgd, fgd, 8, cv2.GC_INIT_WITH_RECT)
    m = np.where((gc_mask == 2) | (gc_mask == 0), 0, 255).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    Image.fromarray(m, "L").save(cache)
    return m


def inpaint_background(base, mask):
    bgr = cv2.cvtColor(np.asarray(base), cv2.COLOR_RGB2BGR)
    hole = cv2.dilate(255 - mask, np.ones((9, 9), np.uint8))
    bg = cv2.inpaint(bgr, hole, 8, cv2.INPAINT_TELEA)
    return Image.fromarray(cv2.cvtColor(bg, cv2.COLOR_BGR2RGB), "RGB").convert("RGBA")


# ----------------------------------------------------------------- bokeh
def make_bokeh(seed, n=9):
    rng = random.Random(seed)
    return [
        dict(
            x0=rng.uniform(0, W),
            y0=rng.uniform(0, H),
            v=rng.uniform(12, 30),
            r=rng.randint(14, 44),
            a=rng.uniform(0.10, 0.30),
            fq=rng.uniform(0.15, 0.5),
            ph=rng.uniform(0, 6.28),
        )
        for _ in range(n)
    ]


def make_disc():
    s = Image.new("L", (128, 128), 0)
    ImageDraw.Draw(s).ellipse((8, 8, 120, 120), fill=255)
    s = s.filter(ImageFilter.GaussianBlur(24))
    d = Image.new("RGBA", (128, 128), (255, 245, 225, 255))
    d.putalpha(s)
    return d


DISC = None


def draw_bokeh(im, ps, t):
    global DISC
    if DISC is None:
        DISC = make_disc()
    for p in ps:
        y = (p["y0"] - p["v"] * t) % (H + 160) - 80
        x = p["x0"] + math.sin(2 * math.pi * p["fq"] * t + p["ph"]) * 30
        r = p["r"]
        sp = DISC.resize((2 * r, 2 * r), Image.BILINEAR)
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * p["a"])))
        im.alpha_composite(sp, (int(x - r), int(y - r)))
    return im


# ----------------------------------------------------------------- photo scenes
def photo_scene_ellipse(name, kb, caption, start, end, vig, blinks,
                        ellipse, anchor, feather, sway_amp, sway_per, sway_ph,
                        band_top, breath_amp, breath_per, bokeh_seed):
    base_rgba, closed, eye_mask = load_blink_pair(name, EYE_BANDS[name])
    w, h = base_rgba.size
    cx, cy, rx, ry = ellipse
    head_m = ellipse_mask(
        (w, h), ((cx - rx) * w, (cy - ry) * h, (cx + rx) * w, (cy + ry) * h), feather
    )
    band_m = band_mask((w, h), band_top * h, 150)
    cap = make_caption(caption)
    bokeh = make_bokeh(bokeh_seed)
    anc = (anchor[0] * w, anchor[1] * h)

    def render(t):
        u = smooth((t - start) / (end - start))
        z = lerp(kb["z0"], kb["z1"], u)
        kcx = lerp(kb["cx0"], kb["cx1"], u)
        kcy = lerp(kb["cy0"], kb["cy1"], u)
        lt = t - start

        img = apply_blink(base_rgba, closed, eye_mask, blink_alpha(t, blinks))
        th = sway_amp * math.sin(2 * math.pi * lt / sway_per + sway_ph)
        rot = warp_image(img, affine_coeffs(theta_deg=th, anchor=anc))
        img = Image.composite(rot, img, head_m)
        br = 1 + breath_amp * (0.5 + 0.5 * math.sin(2 * math.pi * lt / breath_per))
        scaled = warp_image(img, affine_coeffs(scale=br, anchor=(w / 2.0, float(h))))
        img = Image.composite(scaled, img, band_m)

        frame = crop_zoom(img, z, kcx, kcy)
        frame = draw_bokeh(frame, bokeh, t)
        frame = Image.alpha_composite(frame, vig)
        a = min(
            clamp((t - (start + 0.8)) / 0.7, 0, 1),
            clamp(((end - 1.3) - t) / 0.7, 0, 1),
        )
        cl = layer_alpha(cap, a)
        if cl is not None:
            frame = Image.alpha_composite(frame, cl)
        return frame.convert("RGB")

    return render


def photo_scene_figure(name, kb, caption, start, end, vig, blinks, bokeh_seed):
    base_rgba, closed, eye_mask = load_blink_pair(name, EYE_BANDS[name])
    orig = load_rgb(os.path.join(ASSETS, f"{name}.png"))
    mask = get_person_mask(name)
    bg = inpaint_background(orig, mask)
    s = max(W / orig.width, H / orig.height)
    cov = (round(orig.width * s), round(orig.height * s))
    bg = bg.resize(cov, Image.LANCZOS)
    person_alpha = (
        Image.fromarray(mask, "L").resize(cov, Image.LANCZOS).filter(ImageFilter.GaussianBlur(2))
    )
    w, h = base_rgba.size
    cap = make_caption(caption)
    bokeh = make_bokeh(bokeh_seed)
    anc = (0.50 * w, 0.965 * h)
    head_y = 0.14 * h

    def render(t):
        u = smooth((t - start) / (end - start))
        z = lerp(kb["z0"], kb["z1"], u)
        kcx = lerp(kb["cx0"], kb["cx1"], u)
        kcy = lerp(kb["cy0"], kb["cy1"], u)
        lt = t - start

        img = apply_blink(base_rgba, closed, eye_mask, blink_alpha(t, blinks))
        person = img.copy()
        person.putalpha(person_alpha)

        th = 0.6 * math.sin(2 * math.pi * lt / 6.8 + 0.4)
        br = 1 + 0.006 * (0.5 + 0.5 * math.sin(2 * math.pi * lt / 4.0))
        bob = 2.5 * math.sin(2 * math.pi * lt / 4.0 + 0.9)
        person_t = warp_image(person, affine_coeffs(theta_deg=th, scale=br, anchor=anc, dy=bob))

        lateral = math.sin(math.radians(th)) * (anc[1] - head_y)
        bgdx = 3.0 * math.sin(2 * math.pi * lt / 9.0)
        bgdy = 2.0 * math.sin(2 * math.pi * lt / 11.0 + 1.0)
        bg_t = warp_image(
            bg,
            affine_coeffs(
                scale=1.035,
                anchor=(w / 2.0, h / 2.0),
                dx=-0.4 * lateral + bgdx,
                dy=-0.4 * bob + bgdy,
            ),
        )
        comp = Image.alpha_composite(bg_t, person_t)

        frame = crop_zoom(comp, z, kcx, kcy)
        frame = draw_bokeh(frame, bokeh, t)
        frame = Image.alpha_composite(frame, vig)
        a = min(
            clamp((t - (start + 0.8)) / 0.7, 0, 1),
            clamp(((end - 1.3) - t) / 0.7, 0, 1),
        )
        cl = layer_alpha(cap, a)
        if cl is not None:
            frame = Image.alpha_composite(frame, cl)
        return frame.convert("RGB")

    return render


EYE_BANDS = {
    "child": (0.30, 0.41, 0.72, 0.51),
    "youth": (0.43, 0.10, 0.59, 0.155),
    "today": (0.30, 0.26, 0.72, 0.342),
}

FACE_SPEC = {
    "child": (0.50, 0.455, 0.64),
    "youth": (0.50, 0.155, 0.34),
    "today": (0.48, 0.30, 0.60),
}


# ----------------------------------------------------------------- confetti
CONF_COLORS = [
    (232, 93, 117),
    (244, 196, 74),
    (255, 255, 255),
    (142, 44, 60),
    (255, 168, 196),
    (126, 178, 155),
]


def make_confetti(n, seed):
    rng = random.Random(seed)
    ps = []
    for i in range(n):
        ps.append(
            dict(
                x0=rng.uniform(-20, W + 20),
                y0=rng.uniform(0, H),
                v=rng.uniform(70, 170),
                amp=rng.uniform(10, 45),
                fq=rng.uniform(0.3, 0.9),
                ph=rng.uniform(0, 6.28),
                w=rng.uniform(9, 18),
                ar=rng.uniform(0.45, 0.75),
                rs=rng.uniform(-140, 140),
                r0=rng.uniform(0, 360),
                c=CONF_COLORS[i % len(CONF_COLORS)],
            )
        )
    return ps


def draw_confetti(im, ps, t):
    d = ImageDraw.Draw(im, "RGBA")
    for p in ps:
        y = (p["y0"] + p["v"] * t) % (H + 60) - 30
        x = p["x0"] + math.sin(2 * math.pi * p["fq"] * t + p["ph"]) * p["amp"]
        ang = math.radians(p["r0"] + p["rs"] * t)
        hw, hh = p["w"] / 2, p["w"] * p["ar"] / 2
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
        d.polygon(pts, fill=p["c"] + (235,))
    return im


def heart_points(cx, cy, s, n=64):
    pts = []
    for i in range(n):
        th = i / n * 2 * math.pi
        x = 16 * math.sin(th) ** 3
        y = 13 * math.cos(th) - 5 * math.cos(2 * th) - 2 * math.cos(3 * th) - math.cos(4 * th)
        pts.append((cx + x * s / 16.0, cy - y * s / 16.0))
    return pts


def text_layer(text, f, fill, stroke_width=0, stroke_fill=None, pad=30):
    tmp = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    tw = tmp.textlength(text, font=f)
    bbox = f.getbbox(text)
    w = int(tw) + 2 * pad + stroke_width * 2
    h = (bbox[3] - bbox[1]) + 2 * pad + stroke_width * 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text(
        (pad - bbox[0] + stroke_width, pad - bbox[1] + stroke_width),
        text,
        font=f,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill,
    )
    return layer


def paste_center(im, layer, cx, cy, scale=1.0):
    nw = max(4, int(round(layer.width * scale)))
    nh = max(4, int(round(layer.height * scale)))
    l2 = layer.resize((nw, nh), Image.LANCZOS) if scale != 1.0 else layer
    im.alpha_composite(l2, (int(round(cx - nw / 2)), int(round(cy - nh / 2))))


# ----------------------------------------------------------------- collage
def make_tile_frame(inner=280):
    pad, off = 8, 16
    bw = inner + 2 * pad
    canvas = Image.new("RGBA", (off + bw + 16, off + bw + 30), (0, 0, 0, 0))
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        (off, off + 10, off + bw, off + bw + 10), radius=22, fill=(60, 30, 20, 95)
    )
    canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(9)))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((off, off, off + bw, off + bw), radius=22, fill=(255, 255, 255, 255))
    return canvas, (off + pad, off + pad)


def face_crop_box(img, name, inner=280):
    cx, cy, fr = FACE_SPEC[name]
    side = min(int(img.width * fr), img.height)
    x0 = clamp(cx * img.width - side / 2, 0, img.width - side)
    y0 = clamp(cy * img.height - side / 2, 0, img.height - side)
    return (int(x0), int(y0), int(x0) + side, int(y0) + side)


def build_collage_bg():
    bg = vgrad((255, 247, 238), (252, 229, 207))
    d = ImageDraw.Draw(bg, "RGBA")
    title = "Три возраста — одна Лилия"
    f = fit_font(title, W - 120, 64)
    tw = d.textlength(title, font=f)
    d.text(((W - tw) / 2 + 2, 172), title, font=f, fill=(120, 40, 55, 70))
    d.text(((W - tw) / 2, 170), title, font=f, fill=(142, 44, 60, 255))
    d.line((W // 2 - 180, 300, W // 2 + 180, 300), fill=(212, 160, 60, 255), width=3)

    f3 = font(46, False)
    tag = "и впереди — самое лучшее!"
    tw3 = d.textlength(tag, font=f3)
    d.text(((W - tw3) / 2, 1240), tag, font=f3, fill=(150, 95, 70, 255))

    for i in range(5):
        hx = W / 2 + (i - 2) * 90
        d.polygon(heart_points(hx, 1470, 42), fill=(206, 96, 116, 210))

    labels = ["детство", "молодость", "сегодня"]
    fl = font(34, False)
    inner, gap = 280, 20
    tw_tile = inner + 48
    margin = (W - (3 * tw_tile + 2 * gap)) // 2
    for i, lab in enumerate(labels):
        x = margin + i * (tw_tile + gap)
        lw = d.textlength(lab, font=fl)
        d.text((x + 16 + (inner + 16) / 2 - lw / 2, 792), lab, font=fl, fill=(130, 85, 60, 255))
    return bg


def collage_scene():
    bg = build_collage_bg()
    conf = make_confetti(110, seed=42)
    names = ["child", "youth", "today"]
    tile_frame, tile_pad = make_tile_frame(280)
    pairs = {n: load_blink_pair(n, EYE_BANDS[n]) for n in names}
    boxes = {n: face_crop_box(pairs[n][0], n) for n in names}
    inner, gap = 280, 20
    tw_tile = inner + 48
    margin = (W - (3 * tw_tile + 2 * gap)) // 2
    xs = [margin + i * (tw_tile + gap) for i in range(3)]
    round_mask = Image.new("L", (inner, inner), 0)
    ImageDraw.Draw(round_mask).rounded_rectangle(
        (0, 0, inner - 1, inner - 1), radius=14, fill=255
    )
    sched = {"child": [37.4, 43.9], "youth": [40.6, 47.6], "today": [39.0, 45.5]}
    layer50 = text_layer(
        "50 лет", font(180), (216, 164, 56, 255),
        stroke_width=5, stroke_fill=(146, 96, 30, 255),
    )

    def render(t):
        frame = bg.copy().convert("RGBA")
        for i, n in enumerate(names):
            base_rgba, closed, eye_mask = pairs[n]
            a = blink_alpha(t, sched[n])
            img = apply_blink(base_rgba, closed, eye_mask, a)
            crop = img.convert("RGB").crop(boxes[n]).resize((inner, inner), Image.LANCZOS)
            y = 380 + int(round(6 * math.sin(2 * math.pi * t / 5 + i * 2.1)))
            tf = tile_frame.copy()
            tf.paste(crop.convert("RGBA"), tile_pad, round_mask)
            frame.alpha_composite(tf, (xs[i], y))
        paste_center(
            frame, layer50, W / 2, 1058,
            1 + 0.015 * math.sin(2 * math.pi * (t - 36) / 3.6),
        )
        draw_confetti(frame, conf, t)
        return frame.convert("RGB")

    return render


# ----------------------------------------------------------------- final card
def build_final():
    bg = vgrad((70, 18, 32), (130, 46, 62)).convert("RGB")
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.exp(-(((xx - W / 2) ** 2) / (2 * 460 ** 2) + ((yy - 780) ** 2) / (2 * 620 ** 2)))
    arr = np.asarray(bg).astype(np.float32) + g[:, :, None] * np.array([70, 52, 30], np.float32)
    bg = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(bg, "RGBA")

    f1 = font(68)
    t1 = "С днём рождения,"
    w1 = d.textlength(t1, font=f1)
    d.text(((W - w1) / 2, 590), t1, font=f1, fill=(245, 215, 140, 255))

    d.line((W // 2 - 230, 950, W // 2 + 230, 950), fill=(230, 190, 110, 255), width=3)

    f3 = font(62)
    t3 = "С юбилеем!"
    w3 = d.textlength(t3, font=f3)
    d.text(((W - w3) / 2, 1000), t3, font=f3, fill=(240, 205, 130, 255))

    f4 = font(46, False)
    t4 = "С любовью"
    w4 = d.textlength(t4, font=f4)
    d.text(((W - w4) / 2, 1730), t4, font=f4, fill=(240, 220, 190, 240))
    return bg


def final_scene():
    bg = build_final()
    layer_l = text_layer(
        "Лилия!", font(150), (250, 230, 170, 255),
        stroke_width=2, stroke_fill=(140, 70, 40, 255),
    )
    rng = random.Random(11)
    hearts = [
        dict(
            x0=rng.uniform(80, W - 80),
            y0=rng.uniform(0, H),
            v=rng.uniform(45, 95),
            s=rng.uniform(34, 74),
            fq=rng.uniform(0.2, 0.6),
            ph=rng.uniform(0, 6.28),
            c=rng.choice([(235, 120, 140), (245, 175, 190), (230, 90, 110)]),
        )
        for _ in range(8)
    ]
    sparks = [
        dict(
            x=rng.uniform(30, W - 30),
            y=rng.uniform(30, H - 30),
            r=rng.uniform(2, 5),
            fq=rng.uniform(0.4, 1.4),
            ph=rng.uniform(0, 6.28),
        )
        for _ in range(55)
    ]

    def render(t):
        im = bg.copy().convert("RGBA")
        paste_center(
            im, layer_l, W / 2, 795,
            1 + 0.02 * math.sin(2 * math.pi * (t - 49) / 3.2),
        )
        d = ImageDraw.Draw(im, "RGBA")
        for s in sparks:
            a = int(255 * (0.25 + 0.75 * (0.5 + 0.5 * math.sin(2 * math.pi * s["fq"] * t + s["ph"]))))
            d.ellipse((s["x"] - s["r"], s["y"] - s["r"], s["x"] + s["r"], s["y"] + s["r"]),
                      fill=(255, 225, 160, a))
        for h in hearts:
            y = H + 90 - ((h["y0"] + h["v"] * t) % (H + 180))
            x = h["x0"] + math.sin(2 * math.pi * h["fq"] * t + h["ph"]) * 36
            a = int(160 + 70 * math.sin(2 * math.pi * h["fq"] * t + h["ph"]))
            d.polygon(heart_points(x, y, h["s"]), fill=h["c"] + (max(60, min(235, a)),))
        return im.convert("RGB")

    return render


# ----------------------------------------------------------------- timeline
def build_scenes():
    vig = make_vignette()
    return [
        dict(start=0, end=13, render=photo_scene_ellipse(
            "child",
            dict(z0=1.03, z1=1.16, cx0=0.5, cx1=0.5, cy0=0.44, cy1=0.47),
            "Детство", 0, 13, vig, [2.2, 5.7, 9.2, 11.5],
            ellipse=(0.50, 0.34, 0.44, 0.34), anchor=(0.50, 0.68), feather=55,
            sway_amp=1.1, sway_per=7.0, sway_ph=0.0,
            band_top=0.55, breath_amp=0.007, breath_per=4.4, bokeh_seed=1)),
        dict(start=12, end=25, render=photo_scene_figure(
            "youth",
            dict(z0=1.14, z1=1.03, cx0=0.5, cx1=0.5, cy0=0.32, cy1=0.45),
            "Молодость", 12, 25, vig, [14.3, 18.0, 21.4, 23.7], bokeh_seed=2)),
        dict(start=24, end=37, render=photo_scene_ellipse(
            "today",
            dict(z0=1.03, z1=1.17, cx0=0.52, cx1=0.48, cy0=0.35, cy1=0.30),
            "Лилия сегодня", 24, 37, vig, [25.9, 29.5, 33.0, 35.6],
            ellipse=(0.48, 0.30, 0.46, 0.34), anchor=(0.48, 0.66), feather=60,
            sway_amp=1.0, sway_per=6.2, sway_ph=1.3,
            band_top=0.58, breath_amp=0.006, breath_per=4.0, bokeh_seed=3)),
        dict(start=36, end=50, render=collage_scene()),
        dict(start=49, end=58, render=final_scene()),
    ]


BLACK = Image.new("RGB", (W, H), (0, 0, 0))


def make_frame_at(scenes):
    def frame_at(t):
        act = [i for i, s in enumerate(scenes) if s["start"] <= t < s["end"]]
        if not act:
            return BLACK.copy()
        imgs = [scenes[i]["render"](t) for i in act]
        if len(imgs) == 2:
            u = smooth((t - scenes[act[1]]["start"]) / FADE)
            frame = Image.blend(imgs[0], imgs[1], u)
        else:
            frame = imgs[0]
        f = 1.0
        if t < 1.0:
            f *= smooth(t / 1.0)
        if t > DUR - 1.5:
            f *= smooth((DUR - t) / 1.5)
        if f < 0.999:
            frame = Image.blend(BLACK, frame, f)
        return frame

    return frame_at


def get_ffmpeg():
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def diff_stats(a, b):
    d = np.abs(np.asarray(a).astype(np.int16) - np.asarray(b).astype(np.int16))
    per_px = d.max(axis=2)
    return float(d.mean()), int((per_px > 25).sum())


def precheck():
    scenes = build_scenes()
    pairs = [
        ("child blink+sway", 0, 2.33, 5.0, 1500),
        ("youth blink+parallax", 1, 14.43, 17.5, 1500),
        ("today blink+sway", 2, 29.63, 33.0, 1500),
        ("collage motion", 3, 43.0, 43.5, 800),
        ("final motion", 4, 53.0, 53.5, 300),
    ]
    ok = True
    for label, si, t1, t2, thr in pairs:
        fa = scenes[si]["render"](t1)
        fb = scenes[si]["render"](t2)
        mean, cnt = diff_stats(fa, fb)
        status = "OK" if cnt >= thr else "WEAK"
        if cnt < thr:
            ok = False
        print(f"{label}: mean={mean:.2f} changed_px={cnt} (need>={thr}) {status}")
    print("PRECHECK", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


def main():
    if "--precheck" in sys.argv:
        sys.exit(precheck())

    scenes = build_scenes()
    frame_at = make_frame_at(scenes)
    out = os.path.join(BASE, "liliya_50_silent.mp4")
    cmd = [
        get_ffmpeg(), "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18",
        "-movflags", "+faststart", out,
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N_FRAMES):
        t = i / FPS
        p.stdin.write(frame_at(t).tobytes())
        if i % 300 == 0:
            print(f"frame {i}/{N_FRAMES}", flush=True)
    p.stdin.close()
    rc = p.wait()
    if rc != 0:
        sys.exit(f"ffmpeg failed rc={rc}")
    print("wrote", out)


if __name__ == "__main__":
    main()
