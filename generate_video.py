#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic — video generator.

Everything in the video is drawn from scratch with Pillow: nebula skies,
star fields, chrome geometry, glowing sigils and an original hooded
traveller character. No stock footage, no borrowed images, no existing
music. The synth-pad soundtrack is synthesised with ffmpeg oscillators
(sine waves + filtered noise), not a recording.

Pipeline:
  1. Draw 8 distinct 1080x1920 shots with PIL (one per story beat).
  2. Give each shot slow Ken Burns motion with ffmpeg zoompan.
  3. Crossfade the shots into one ~58 s vertical video.
  4. Mix a 6-oscillator synth pad underneath and mux H.264 + AAC.

Run:  python3 generate_video.py [--out video.mp4]
"""

import math
import os
import random
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 24
SHOT_LEN = 8.0          # seconds per shot
XFADE = 0.8             # crossfade seconds between shots
N_SHOTS = 8

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


# ---------------------------------------------------------------- palette
# 80s New Age airbrush palettes: deep space base + two neon accents each.
PALETTES = [
    ((8, 4, 32), (88, 28, 140), (255, 90, 200), (80, 220, 255)),    # violet/magenta/cyan
    ((4, 10, 36), (16, 60, 120), (255, 170, 60), (90, 240, 220)),   # deep blue/gold/teal
    ((12, 4, 40), (120, 20, 110), (255, 120, 160), (180, 140, 255)),# magenta/violet
    ((4, 16, 30), (10, 80, 90), (120, 255, 220), (255, 210, 90)),   # teal/gold
    ((16, 4, 34), (100, 16, 90), (255, 80, 140), (140, 200, 255)),  # crimson/cyan
    ((6, 8, 40), (24, 40, 130), (90, 160, 255), (255, 140, 220)),   # indigo/pink
    ((10, 4, 30), (90, 30, 130), (200, 120, 255), (255, 200, 80)),  # purple/gold
    ((6, 10, 34), (40, 24, 120), (255, 150, 90), (120, 230, 255)),  # dawn: orange/cyan
]


def nebula_base(rng, top, mid, c1, c2):
    """Vertical gradient sky with soft blurred colour clouds (low-res, upscaled)."""
    sw, sh = 270, 480
    small = Image.new("RGB", (sw, sh))
    px = small.load()
    for y in range(sh):
        t = y / sh
        r = int(top[0] + (mid[0] - top[0]) * t)
        g = int(top[1] + (mid[1] - top[1]) * t)
        b = int(top[2] + (mid[2] - top[2]) * t)
        for x in range(sw):
            px[x, y] = (r, g, b)
    clouds = Image.new("RGB", (sw, sh), (0, 0, 0))
    cd = ImageDraw.Draw(clouds)
    for _ in range(26):
        cx, cy = rng.uniform(0, sw), rng.uniform(0, sh * 0.85)
        rad = rng.uniform(18, 70)
        col = rng.choice([c1, c2, mid])
        cd.ellipse([cx - rad, cy - rad * 0.6, cx + rad, cy + rad * 0.6],
                   fill=tuple(int(v * rng.uniform(0.35, 0.9)) for v in col))
    clouds = clouds.filter(ImageFilter.GaussianBlur(16))
    img = Image.blend(small, Image.blend(small, clouds, 0.55), 1.0)
    return img.resize((W, H), Image.LANCZOS)


def add_stars(img, rng, n=420):
    """Star field with a few bright cross-flare stars, on a glow layer."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(n):
        x, y = rng.uniform(0, W), rng.uniform(0, H * 0.92)
        r = rng.uniform(0.6, 2.6)
        bright = rng.random()
        col = (255, 255, 255, int(90 + 165 * bright))
        if bright > 0.92:
            col = rng.choice([(255, 255, 255, 255), (160, 220, 255, 255),
                              (255, 200, 230, 255)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if bright > 0.97:  # cross flare
            L = r * 7
            d.line([x - L, y, x + L, y], fill=col, width=1)
            d.line([x, y - L, x, y + L], fill=col, width=1)
    glow = layer.filter(ImageFilter.GaussianBlur(1.2))
    img.alpha_composite(glow)
    return img


def glow_disc(img, cx, cy, rad, colour, alpha=200):
    """Soft radial glow disc."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad],
              fill=colour + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(rad * 0.55))
    img.alpha_composite(layer)


def sigil(img, cx, cy, rad, colour, rng, ticks=24):
    """Glowing magic circle: concentric rings, radial ticks, rune dashes."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for rr, wdt in ((rad, 5), (rad * 0.78, 3), (rad * 0.45, 3)):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  outline=colour + (230,), width=wdt)
    for k in range(ticks):
        a = 2 * math.pi * k / ticks
        x1 = cx + math.cos(a) * rad * 0.78
        y1 = cy + math.sin(a) * rad * 0.78
        x2 = cx + math.cos(a) * rad * 0.98
        y2 = cy + math.sin(a) * rad * 0.98
        d.line([x1, y1, x2, y2], fill=colour + (200,), width=3)
    for k in range(8):  # rune dashes on the middle ring
        a = 2 * math.pi * (k + 0.5) / 8
        mx, my = cx + math.cos(a) * rad * 0.61, cy + math.sin(a) * rad * 0.61
        d.line([mx - 14, my, mx + 14, my], fill=colour + (255,), width=5)
        d.line([mx, my - 14, mx, my + 14], fill=colour + (255,), width=5)
    # inner star
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = rad * 0.42 if k % 2 == 0 else rad * 0.18
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, outline=colour + (255,), width=3)
    layer = layer.filter(ImageFilter.GaussianBlur(1.5))
    img.alpha_composite(layer)
    glow_disc(img, cx, cy, rad * 0.5, colour, alpha=70)


def chrome_ring(img, cx, cy, rx, ry, colour, width=10):
    """A chrome ellipse: bright rim + dark inner edge, slight glow."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
              outline=(20, 20, 40, 255), width=width + 6)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
              outline=colour + (255,), width=width)
    d.arc([cx - rx, cy - ry, cx + rx, cy + ry], start=200, end=340,
          fill=(255, 255, 255, 255), width=4)
    layer = layer.filter(ImageFilter.GaussianBlur(1.0))
    img.alpha_composite(layer)


def planet(img, cx, cy, rad, base, ring_col):
    """Ringed planet: shaded disc + tilted chrome ring."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=base + (255,))
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(0, 0, 10, 150))
    sd.ellipse([cx - rad * 0.85, cy - rad * 1.05, cx + rad * 0.9, cy + rad * 0.7],
               fill=(255, 255, 255, 60))
    shade = shade.filter(ImageFilter.GaussianBlur(30))
    layer.alpha_composite(shade)
    # band
    d2 = ImageDraw.Draw(layer)
    d2.arc([cx - rad, cy - rad * 0.4, cx + rad, cy + rad * 0.4],
           start=0, end=180, fill=(255, 255, 255, 70), width=int(rad * 0.16))
    img.alpha_composite(layer)
    chrome_ring(img, cx, cy, int(rad * 1.7), int(rad * 0.42), ring_col, width=12)
    chrome_ring(img, cx, cy, int(rad * 1.95), int(rad * 0.48), ring_col, width=5)


def ground(img, y0, colour):
    """Dark reflective dune / floor with a chrome horizon line."""
    d = ImageDraw.Draw(img)
    d.polygon([(0, H), (0, y0 + 60), (W * 0.35, y0), (W * 0.7, y0 + 40),
               (W, y0 - 20), (W, H)], fill=colour + (255,))
    d.line([0, y0 + 30, W, y0 - 10], fill=(200, 220, 255, 160), width=3)


def crystals(img, rng, y_base, colour, n=7):
    """Cluster of glowing crystal shards rising from the ground."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(n):
        cx = rng.uniform(60, W - 60)
        hgt = rng.uniform(280, 680)
        wd = rng.uniform(45, 110)
        lean = rng.uniform(-90, 90)
        pts = [(cx - wd / 2, y_base), (cx + lean, y_base - hgt),
               (cx + wd / 2, y_base)]
        d.polygon(pts, fill=tuple(int(v * 0.55) for v in colour) + (255,))
        d.line([cx - wd / 2, y_base, cx + lean, y_base - hgt],
               fill=(255, 255, 255, 220), width=3)
        d.line([cx + wd / 2, y_base, cx + lean, y_base - hgt],
               fill=colour + (200,), width=3)
    layer = layer.filter(ImageFilter.GaussianBlur(1.0))
    img.alpha_composite(layer)
    for _ in range(n):
        pass
    glow_disc(img, W // 2, y_base - 160, 260, colour, alpha=50)


def traveller(img, cx, feet_y, scale=1.0, rim=(140, 230, 255), back=False):
    """Original hooded traveller: cloak silhouette, hood, staff, glowing orb.

    scale ~ height in px / 900. back=True draws the figure from behind
    (no face glow), used for the closing shot.
    """
    hgt = 900 * scale
    wdt = 300 * scale
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    top_y = feet_y - hgt
    # cloak: flowing bell shape, slightly asymmetric hem
    cloak = [(cx - wdt * 0.32, top_y + hgt * 0.30),
             (cx - wdt * 0.52, feet_y - hgt * 0.06),
             (cx - wdt * 0.30, feet_y),
             (cx + wdt * 0.05, feet_y - hgt * 0.03),
             (cx + wdt * 0.42, feet_y - hgt * 0.08),
             (cx + wdt * 0.55, feet_y - hgt * 0.18),
             (cx + wdt * 0.38, top_y + hgt * 0.28)]
    d.polygon(cloak, fill=(18, 14, 46, 255))
    # inner panel: a slightly lighter fold so the cloak is not a flat slab
    d.polygon([(cx - wdt * 0.10, top_y + hgt * 0.34),
               (cx + wdt * 0.10, top_y + hgt * 0.34),
               (cx + wdt * 0.16, feet_y - hgt * 0.04),
               (cx - wdt * 0.16, feet_y - hgt * 0.04)],
              fill=(34, 26, 72, 255))
    # glowing belt at the waist
    d.line([cx - wdt * 0.34, top_y + hgt * 0.52,
            cx + wdt * 0.34, top_y + hgt * 0.52],
           fill=rim + (200,), width=int(4 * scale))
    # shoulders / hood
    d.ellipse([cx - wdt * 0.30, top_y, cx + wdt * 0.30, top_y + hgt * 0.34],
              fill=(18, 14, 46, 255))
    d.polygon([(cx - wdt * 0.26, top_y + hgt * 0.16),
               (cx, top_y - hgt * 0.06),
               (cx + wdt * 0.26, top_y + hgt * 0.16)],
              fill=(18, 14, 46, 255))
    # face shadow
    d.ellipse([cx - wdt * 0.16, top_y + hgt * 0.06,
               cx + wdt * 0.16, top_y + hgt * 0.26], fill=(2, 2, 8, 255))
    # staff (right side), held upright — bright chrome so it reads at a glance
    sx = cx + wdt * 0.52
    d.line([sx, top_y + hgt * 0.22, sx + 20 * scale, feet_y - hgt * 0.05],
           fill=(190, 210, 255, 255), width=int(10 * scale))
    # rim light along the cloak's lit edge
    d.line([cx + wdt * 0.38, top_y + hgt * 0.28,
            cx + wdt * 0.55, feet_y - hgt * 0.18],
           fill=rim + (255,), width=int(6 * scale))
    d.arc([cx - wdt * 0.30, top_y, cx + wdt * 0.30, top_y + hgt * 0.34],
          start=300, end=60, fill=rim + (255,), width=int(5 * scale))
    img.alpha_composite(layer)
    # glowing orb on the staff tip
    ox, oy = sx + 20 * scale, top_y + hgt * 0.20
    glow_disc(img, int(ox), int(oy), int(90 * scale), rim, alpha=200)
    d2 = ImageDraw.Draw(img)
    d2.ellipse([ox - 34 * scale, oy - 34 * scale, ox + 34 * scale, oy + 34 * scale],
               fill=(255, 255, 255, 255))
    if not back:
        # two faint star-eyes inside the hood shadow
        for ex in (-0.07, 0.07):
            exx, eyy = cx + wdt * ex, top_y + hgt * 0.16
            glow_disc(img, int(exx), int(eyy), int(16 * scale), rim, alpha=160)


def _fit(text, f, spacing, max_w=940):
    """Shrink letter-spacing (then font size) until the text fits max_w."""
    while True:
        widths = [f.getlength(ch) for ch in text]
        total = sum(widths) + spacing * (len(text) - 1)
        if total <= max_w or (spacing <= 2 and f.size <= 28):
            return f, spacing, total
        if spacing > 4:
            spacing -= 2
        else:
            f = font(int(f.size * 0.92))


def caption(img, text, y, size=54, colour=(255, 255, 255, 235)):
    """Small letterspaced caption near the bottom, with soft shadow."""
    f, spacing, total = _fit(text, font(size), 14)
    x = (W - total) / 2
    d = ImageDraw.Draw(img)
    for ch in text:
        wd = f.getlength(ch)
        d.text((x + 2, y + 3), ch, font=f, fill=(0, 0, 0, 160))
        d.text((x, y), ch, font=f, fill=colour)
        x += wd + spacing


def title(img, text, y, size=150):
    f, spacing, total = _fit(text, font(size), 26)
    x = (W - total) / 2
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gx = x
    for ch in text:
        wd = f.getlength(ch)
        gd.text((gx, y), ch, font=f, fill=(255, 120, 220, 255))
        gx += wd + spacing
    glow = glow.filter(ImageFilter.GaussianBlur(6))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)
    x2 = x
    for ch in text:
        wd = f.getlength(ch)
        d.text((x2, y), ch, font=f, fill=(255, 255, 255, 255))
        x2 += wd + spacing


# ------------------------------------------------------------------- shots
def shot(i, rng):
    top, mid, c1, c2 = PALETTES[i]
    img = nebula_base(rng, top, mid, c1, c2).convert("RGBA")
    img = add_stars(img, rng, n=380 + i * 20)

    if i == 0:  # Opening: traveller on a dune under a ringed planet
        planet(img, 540, 560, 300, (150, 90, 190), (200, 230, 255))
        sigil(img, 820, 300, 100, c2, rng)
        ground(img, 1420, (14, 10, 34))
        glow_disc(img, 540, 1150, 420, c1, alpha=70)
        traveller(img, 540, 1680, scale=0.95, rim=c2)
        title(img, "ASTRAL AGE", 300, size=132)
        caption(img, "A PILOT IN EIGHT VISIONS", 1740, size=44)
    elif i == 1:  # The signal: floating chrome pyramid, sigil in the sky
        sigil(img, 540, 480, 210, c1, rng)
        glow_disc(img, 540, 480, 300, c1, alpha=60)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.polygon([(540, 900), (300, 1330), (780, 1330)], fill=(24, 20, 60, 255))
        d.polygon([(540, 900), (300, 1330), (540, 1330)], fill=(90, 100, 160, 255))
        d.polygon([(540, 900), (780, 1330), (540, 1330)], fill=(16, 14, 44, 255))
        d.line([540, 900, 300, 1330], fill=(255, 255, 255, 230), width=5)
        d.line([540, 900, 780, 1330], fill=c2 + (230,), width=5)
        d.line([300, 1330, 780, 1330], fill=(255, 255, 255, 180), width=4)
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.8)))
        ground(img, 1500, (12, 12, 36))
        traveller(img, 700, 1500, scale=0.30, rim=c2)
        caption(img, "I · THE SIGNAL", 1740)
    elif i == 2:  # Crystal field, traveller walking small in the distance
        crystals(img, rng, 1500, c2, n=11)
        ground(img, 1500, (12, 10, 32))
        glow_disc(img, 700, 1250, 200, c2, alpha=70)
        traveller(img, 700, 1520, scale=0.52, rim=c2)
        caption(img, "II · THE CRYSTALS SING", 1740)
    elif i == 3:  # The gate: giant chrome torus, traveller approaching
        chrome_ring(img, 540, 820, 420, 560, c1, width=26)
        chrome_ring(img, 540, 820, 330, 440, c2, width=10)
        sigil(img, 540, 820, 200, c2, rng)
        ground(img, 1480, (12, 10, 34))
        traveller(img, 540, 1700, scale=0.62, rim=c2)
        caption(img, "III · THE GATE OPENS", 1740)
    elif i == 4:  # Close-up: the hooded traveller, sigil on the palm
        glow_disc(img, 540, 800, 520, c1, alpha=90)
        sigil(img, 540, 780, 330, c2, rng, ticks=32)
        traveller(img, 540, 1750, scale=1.15, rim=c1)
        caption(img, "IV · THE TRAVELLER", 1740)
    elif i == 5:  # Chrome city: floating geometry stairway of light
        for k, (yy, rr) in enumerate([(420, 150), (700, 110), (980, 80), (1240, 55)]):
            chrome_ring(img, 540, yy, rr * 2, int(rr * 0.55), c1 if k % 2 == 0 else c2,
                        width=8)
            glow_disc(img, 540, yy, rr, c2, alpha=50)
        # Chrome ziggurat: stacked slabs rising to a glowing platform.
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for k in range(5):
            wsl = 620 - k * 90
            ysl = 1560 - k * 95
            d.polygon([(540 - wsl / 2, ysl), (540 + wsl / 2, ysl),
                       (540 + wsl / 2 - 40, ysl + 55), (540 - wsl / 2 + 40, ysl + 55)],
                      fill=(110 + k * 12, 130 + k * 10, 200, 255),
                      outline=(255, 255, 255, 220))
        img.alpha_composite(layer)
        glow_disc(img, 540, 1080, 200, c2, alpha=60)
        ground(img, 1560, (10, 12, 36))
        traveller(img, 820, 1560, scale=0.45, rim=c2)
        caption(img, "V · THE CITY OF CHROME", 1740)
    elif i == 6:  # The threshold: swirling portal vortex
        for k in range(9):
            rr = 560 - k * 52
            col = c1 if k % 2 == 0 else c2
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            d.arc([540 - rr, 850 - rr, 540 + rr, 850 + rr],
                  start=k * 40, end=k * 40 + 250, fill=col + (220,), width=14)
            img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(2)))
        glow_disc(img, 540, 850, 260, (255, 255, 255), alpha=110)
        ground(img, 1500, (12, 10, 34))
        traveller(img, 300, 1620, scale=0.55, rim=c2)
        caption(img, "VI · THE THRESHOLD", 1740)
    else:  # Closing: traveller from behind, dawn nebula, planet returns
        planet(img, 540, 520, 260, (190, 110, 120), (255, 220, 160))
        sigil(img, 540, 1050, 150, c2, rng)
        ground(img, 1440, (16, 10, 32))
        traveller(img, 540, 1700, scale=0.95, rim=c2, back=True)
        caption(img, "THE JOURNEY REMEMBERS YOU", 1700, size=46)
        caption(img, "ASTRAL AGE", 1770, size=40, colour=(255, 190, 230, 220))

    return img.convert("RGB")


# ------------------------------------------------------------------- build
def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "video.mp4"
    work = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_frames")
    os.makedirs(work, exist_ok=True)

    frames = []
    for i in range(N_SHOTS):
        rng = random.Random(20261207 + i * 977)
        path = os.path.join(work, f"shot-{i}.png")
        print(f"drawing shot {i + 1}/{N_SHOTS} ...")
        shot(i, rng).save(path)
        frames.append(path)

    # Per-shot slow zoom/pan, then crossfades into one video.
    inputs, filters = [], []
    for i, p in enumerate(frames):
        inputs += ["-i", p]  # single still; zoompan generates all frames
        zoom = "zoom+0.00045" if i % 2 == 0 else "max(1.12-0.00045*on,1.0)"
        start_z = "1.0" if i % 2 == 0 else "1.12"
        filters.append(
            f"[{i}:v]scale=2160:3840,zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':"
            f"y='ih/2-(ih/zoom/2)':d={int(SHOT_LEN * FPS)}:s=1080x1920:fps={FPS},"
            f"format=yuv420p,settb=AVTB[v{i}]"
        )
    # Build the xfade chain: each shot fades into the next.
    chain_prev = "v0"
    for i in range(1, N_SHOTS):
        off = SHOT_LEN * i - XFADE * i
        filters.append(
            f"[{chain_prev}][v{i}]xfade=transition=fade:duration={XFADE}:"
            f"offset={off:.3f}[x{i}]"
        )
        chain_prev = f"x{i}"
    filters.append(f"[{chain_prev}]format=yuv420p[vout]")
    fc = ";".join(filters)

    # Synth pad: six detuned sine oscillators + soft filtered noise.
    pad = (
        "sine=frequency=55:duration=70,volume=0.20[a];"
        "sine=frequency=110:duration=70,volume=0.16[b];"
        "sine=frequency=164.81:duration=70,volume=0.12[c];"
        "sine=frequency=220:duration=70,volume=0.12[d];"
        "sine=frequency=277.18:duration=70,volume=0.08[e];"
        "sine=frequency=329.63:duration=70,volume=0.07[f];"
        "anoisesrc=duration=70:color=pink,lowpass=f=400,volume=0.05[g];"
        "[a][b][c][d][e][f][g]amix=inputs=7:normalize=0,"
        "afade=t=in:st=0:d=3,afade=t=out:st=55:d=4,volume=0.5[aout]"
    )
    total = SHOT_LEN * N_SHOTS - XFADE * (N_SHOTS - 1)
    run(["ffmpeg", "-y"] + inputs + [
        "-filter_complex", fc + ";" + pad,
        "-map", "[vout]", "-map", "[aout]",
        "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k",
        out,
    ])
    print(out)


if __name__ == "__main__":
    main()
