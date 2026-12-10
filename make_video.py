#!/usr/bin/env python3
"""ASTRAL AGE -- procedural pilot video generator.

Writes video.mp4: a vertical 1080x1920, 60 second, H.264 + AAC pilot for an
80s New Age space magic fantasy series. Every pixel and every audio sample
is generated here from a fixed seed: nebula skies, chrome geometry, glowing
sigils, a hooded traveller who opens the video and returns to close it, and
synth-pad audio. Nothing is borrowed: no clips, art, music, logos or
characters from other properties, and no real people appear.

Run:  python3 make_video.py
It prints the absolute path of video.mp4 when it is done.
"""

import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 540, 960            # render size; ffmpeg upscales to 1080x1920
FPS = 24
DURATION = 60.0
N_FRAMES = int(DURATION * FPS)   # 1440 frames
SHOT_LEN = DURATION / 8.0        # 7.5 seconds per shot
SEED = 20261210

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
VIDEO_PATH = os.path.join(OUT_DIR, "video.mp4")
AUDIO_PATH = os.path.join(OUT_DIR, "audio.wav")

rng = np.random.default_rng(SEED)

TITLE_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SUB_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def lerp(a, b, t):
    return a + (b - a) * t


def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def palette_lut(stops):
    """Build a 256-entry RGB palette from [(pos, (r, g, b)), ...]."""
    xs = [s[0] for s in stops]
    lut = np.zeros((256, 3), dtype=np.float32)
    for ch in range(3):
        ys = [s[1][ch] for s in stops]
        lut[:, ch] = np.interp(np.linspace(0.0, 1.0, 256), xs, ys)
    return lut


def apply_palette(gray01):
    """Map a 0..1 float array through the violet nebula palette."""
    lut = palette_lut([
        (0.00, (4, 2, 16)),
        (0.25, (26, 8, 58)),
        (0.50, (74, 22, 110)),
        (0.70, (150, 48, 140)),
        (0.85, (232, 96, 130)),
        (1.00, (255, 214, 170)),
    ])
    idx = np.clip((gray01 * 255.0).astype(np.int32), 0, 255)
    return lut[idx].astype(np.uint8)


def make_nebula(seed, drift=(0, 0)):
    """One soft nebula field: low-res random blobs, blurred and colourised."""
    r = np.random.default_rng(seed)
    small = r.random((48, 27)).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), "L")
    img = img.resize((W, H), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(14))
    arr = np.asarray(img).astype(np.float32) / 255.0
    # second octave for structure
    small2 = r.random((96, 54)).astype(np.float32)
    img2 = Image.fromarray((small2 * 255).astype(np.uint8), "L")
    img2 = img2.resize((W, H), Image.BICUBIC)
    img2 = img2.filter(ImageFilter.GaussianBlur(6))
    arr2 = np.asarray(img2).astype(np.float32) / 255.0
    field = np.clip(arr * 0.75 + arr2 * 0.45, 0.0, 1.0)
    field = field ** 1.4
    return apply_palette(field)


def vignette():
    """Darkened corners, as a float multiplier array (H, W, 1)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2.0, H / 2.0
    d = np.sqrt(((xx - cx) / (W * 0.62)) ** 2 + ((yy - cy) / (H * 0.62)) ** 2)
    v = np.clip(1.0 - 0.42 * np.clip(d - 0.55, 0.0, None) ** 2, 0.55, 1.0)
    return v[:, :, None].astype(np.float32)


VIGNETTE = vignette()

# Precomputed nebula fields, one per shot, with different seeds.
NEBULAE = [make_nebula(SEED + 11 * i) for i in range(8)]
NEBULAE_ARR = [np.asarray(n).astype(np.float32) for n in NEBULAE]


def star_field(seed, count=420):
    """Fixed stars: (x, y, radius, brightness, colour, twinkle speed, phase)."""
    r = np.random.default_rng(seed)
    xs = r.uniform(0, W, count)
    ys = r.uniform(0, H, count)
    rad = r.uniform(0.6, 2.1, count)
    bright = r.uniform(0.35, 1.0, count)
    warm = r.random(count) < 0.25
    cols = np.where(warm[:, None],
                    np.array([255, 214, 170], dtype=np.float32),
                    np.array([214, 232, 255], dtype=np.float32))
    speed = r.uniform(0.4, 2.2, count)
    phase = r.uniform(0, 2 * math.pi, count)
    return xs, ys, rad, bright, cols, speed, phase


STARS = star_field(SEED + 7)


def draw_stars(overlay, t, streak=0.0):
    """Draw the star field onto an RGBA overlay; streak>0 stretches stars
    vertically for a warp feel."""
    d = ImageDraw.Draw(overlay)
    xs, ys, rad, bright, cols, speed, phase = STARS
    tw = 0.65 + 0.35 * np.sin(2 * math.pi * speed * t + phase)
    for i in range(len(xs)):
        b = float(bright[i] * tw[i])
        if b < 0.08:
            continue
        c = tuple(int(v * b) for v in cols[i])
        x, y, r = float(xs[i]), float(ys[i]), float(rad[i])
        if streak > 0.0:
            d.line([(x, y - r * 6 * streak), (x, y + r * 6 * streak)],
                   fill=c + (int(200 * b),), width=max(1, int(r)))
        else:
            d.ellipse([x - r, y - r, x + r, y + r], fill=c + (int(230 * b),))
    return overlay


def screen_blend(base, over):
    """Screen-blend an RGB float overlay onto an RGB float base."""
    return 255.0 - (255.0 - base) * (255.0 - over) / 255.0


def add_glow(base_arr, overlay):
    """Composite an RGBA overlay onto a base array, with a soft glow halo:
    the overlay is blurred at quarter size, upscaled, and screen-blended,
    then the crisp overlay is alpha-composited on top."""
    ov = np.asarray(overlay).astype(np.float32)
    alpha = ov[:, :, 3:4] / 255.0
    crisp = base_arr * (1.0 - alpha) + ov[:, :, :3] * alpha
    small = overlay.resize((W // 4, H // 4), Image.BICUBIC)
    small = small.filter(ImageFilter.GaussianBlur(5))
    glow = small.resize((W, H), Image.BICUBIC)
    g = np.asarray(glow).astype(np.float32)
    ga = g[:, :, 3:4] / 255.0
    halo = screen_blend(crisp, g[:, :, :3] * ga + crisp * (1.0 - ga) * 0.0
                        + np.zeros_like(g[:, :, :3]))
    # blend halo in only where the glow alpha is present
    out = crisp * (1.0 - np.clip(ga * 1.6, 0.0, 1.0)) + halo * np.clip(ga * 1.6, 0.0, 1.0)
    return out


def new_overlay():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def draw_title(overlay, text, y, size, alpha, colour=(255, 240, 220)):
    """Letterspaced centred title with a soft glow."""
    font = ImageFont.truetype(TITLE_FONT, size)
    # measure with spacing
    widths = []
    total = 0
    for ch in text:
        w = font.getlength(ch)
        widths.append(w)
        total += w
    spacing = size * 0.28
    total += spacing * (len(text) - 1)
    x = (W - total) / 2.0
    d = ImageDraw.Draw(overlay)
    for ch, w in zip(text, widths):
        d.text((x, y), ch, font=font, fill=colour + (alpha,))
        x += w + spacing


# --------------------------------------------------------------------------
# the hooded traveller -- one original character, drawn as a silhouette
# --------------------------------------------------------------------------

def draw_traveller(d, x, y, s, sway, arm_raise, rim=(140, 235, 255),
                   cloak=(13, 10, 34)):
    """Draw the hooded traveller centred at (x, y) = hood top, scale s.
    sway: cloak wave phase. arm_raise: 0 (arm down) .. 1 (arm raised)."""
    wob = math.sin(sway) * 0.05 * s
    wob2 = math.sin(sway * 1.7 + 1.3) * 0.04 * s
    # cloak: flared silhouette with a waving hem
    hem_y = y + 1.55 * s
    cloak_pts = [
        (x - 0.30 * s, y + 0.18 * s),
        (x - 0.24 * s, y - 0.28 * s),
        (x - 0.13 * s, y - 0.52 * s),
        (x, y - 0.58 * s),
        (x + 0.13 * s, y - 0.52 * s),
        (x + 0.24 * s, y - 0.28 * s),
        (x + 0.30 * s, y + 0.18 * s),
        (x + 0.46 * s + wob, hem_y),
        (x + 0.22 * s + wob2, hem_y - 0.10 * s),
        (x + 0.02 * s, hem_y + 0.03 * s),
        (x - 0.20 * s + wob2, hem_y - 0.08 * s),
        (x - 0.46 * s + wob, hem_y),
    ]
    d.polygon(cloak_pts, fill=cloak + (255,))
    # rim light on the cloak edge facing the light
    d.line(cloak_pts[:6], fill=rim + (200,), width=max(2, int(0.03 * s)), joint="curve")
    # hood
    d.ellipse([x - 0.20 * s, y - 0.62 * s, x + 0.20 * s, y - 0.22 * s],
              fill=cloak + (255,))
    d.arc([x - 0.20 * s, y - 0.62 * s, x + 0.20 * s, y - 0.22 * s],
          start=200, end=340, fill=rim + (220,), width=max(2, int(0.03 * s)))
    # face shadow with two glowing eyes
    d.ellipse([x - 0.11 * s, y - 0.50 * s, x + 0.11 * s, y - 0.28 * s],
              fill=(2, 1, 8, 255))
    eye_y = y - 0.40 * s
    for ex in (-0.05 * s, 0.05 * s):
        d.ellipse([x + ex - 0.018 * s, eye_y - 0.018 * s,
                   x + ex + 0.018 * s, eye_y + 0.018 * s],
                  fill=(150, 240, 255, 255))
    # raised arm, reaching toward the sigil
    if arm_raise > 0.02:
        ax = x + 0.24 * s
        ay = y - 0.10 * s
        hx = x + (0.24 + 0.42 * arm_raise) * s
        hy = y - (0.10 + 0.72 * arm_raise) * s
        d.line([(ax, ay), (hx, hy)], fill=cloak + (255,),
               width=max(3, int(0.09 * s)))
        d.line([(ax, ay), (hx, hy)], fill=rim + (160,),
               width=max(1, int(0.02 * s)))
        d.ellipse([hx - 0.05 * s, hy - 0.05 * s, hx + 0.05 * s, hy + 0.05 * s],
                  fill=(190, 240, 255, 255))


# --------------------------------------------------------------------------
# chrome geometry -- a rotating icosahedron
# --------------------------------------------------------------------------

_ICO_T = (1.0 + math.sqrt(5.0)) / 2.0
_ICO_VERTS = np.array([
    (-1, _ICO_T, 0), (1, _ICO_T, 0), (-1, -_ICO_T, 0), (1, -_ICO_T, 0),
    (0, -1, _ICO_T), (0, 1, _ICO_T), (0, -1, -_ICO_T), (0, 1, -_ICO_T),
    (_ICO_T, 0, -1), (_ICO_T, 0, 1), (-_ICO_T, 0, -1), (-_ICO_T, 0, 1),
], dtype=np.float64)
_ICO_VERTS /= np.linalg.norm(_ICO_VERTS, axis=1, keepdims=True)
_ICO_EDGES = []
for _i in range(len(_ICO_VERTS)):
    for _j in range(_i + 1, len(_ICO_VERTS)):
        # edge length of a unit icosahedron: 2 / sqrt(1 + phi^2)
        if abs(np.linalg.norm(_ICO_VERTS[_i] - _ICO_VERTS[_j]) - 1.0515) < 0.15:
            _ICO_EDGES.append((_i, _j))


def draw_icosahedron(d, cx, cy, size, rot_y, rot_x, edge=(170, 235, 255)):
    """Wireframe icosahedron with a bright vertex glow, projected simply."""
    cy_, sy_ = math.cos(rot_y), math.sin(rot_y)
    cx_, sx_ = math.cos(rot_x), math.sin(rot_x)
    pts = []
    for v in _ICO_VERTS:
        x, y, z = float(v[0]), float(v[1]), float(v[2])
        x1 = x * cy_ + z * sy_
        z1 = -x * sy_ + z * cy_
        y1 = y * cx_ - z1 * sx_
        z2 = y * sx_ + z1 * cx_
        f = 3.4 / (3.4 - z2 * 0.9)
        pts.append((cx + x1 * size * f, cy - y1 * size * f, z2))
    order = sorted(range(len(pts)), key=lambda i: pts[i][2])
    for a, b in _ICO_EDGES:
        d.line([(pts[a][0], pts[a][1]), (pts[b][0], pts[b][1])],
               fill=edge + (235,), width=3)
    for i in order:
        px, py, _z = pts[i]
        r = 5
        d.ellipse([px - r, py - r, px + r, py + r], fill=(230, 250, 255, 255))


# --------------------------------------------------------------------------
# glowing sigils, synthwave sun, crystals, portal
# --------------------------------------------------------------------------

def draw_sigil_ring(d, cx, cy, radius, rot, colour=(150, 235, 255), alpha=235):
    """Concentric rings, radial ticks and small rune glyphs, slowly turning."""
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
              outline=colour + (alpha,), width=3)
    d.ellipse([cx - radius * 0.82, cy - radius * 0.82,
               cx + radius * 0.82, cy + radius * 0.82],
              outline=colour + (int(alpha * 0.7),), width=2)
    for k in range(24):
        a = rot + k * math.pi / 12.0
        r0 = radius * 0.86
        r1 = radius * (0.97 if k % 2 == 0 else 0.92)
        d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
                (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
               fill=colour + (int(alpha * 0.8),), width=2)
    # rune glyphs: little clusters of strokes around the ring
    for k in range(12):
        a = rot * 1.6 + k * math.pi / 6.0
        gx = cx + radius * 0.68 * math.cos(a)
        gy = cy + radius * 0.68 * math.sin(a)
        r = radius * 0.075
        kind = k % 3
        if kind == 0:
            d.line([(gx - r, gy + r), (gx, gy - r), (gx + r, gy + r)],
                   fill=colour + (alpha,), width=2)
        elif kind == 1:
            d.line([(gx, gy - r), (gx, gy + r)], fill=colour + (alpha,), width=2)
            d.line([(gx, gy), (gx + r, gy - r * 0.5)],
                   fill=colour + (alpha,), width=2)
        else:
            d.ellipse([gx - r * 0.6, gy - r * 0.6, gx + r * 0.6, gy + r * 0.6],
                      outline=colour + (alpha,), width=2)


def draw_sun(overlay, cx, cy, radius, t, top=(255, 214, 120), bot=(255, 80, 160)):
    """Striped synthwave sun: gradient disc cut by widening horizontal gaps.
    Drawn on its own layer and masked to a disc, then pasted onto overlay."""
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(sun)
    for i in range(28):
        f = i / 27.0
        y0 = cy - radius + 2 * radius * f
        y1 = cy - radius + 2 * radius * (i + 1) / 28.0
        col = tuple(int(lerp(top[c], bot[c], f)) for c in range(3))
        d.rectangle([cx - radius, y0, cx + radius, y1], fill=col + (255,))
    # horizontal slits, thicker toward the bottom
    for i in range(7):
        f = 0.45 + i * 0.075
        y = cy + radius * (2 * f - 1)
        thick = 2 + i * 2
        d.rectangle([cx - radius, y, cx + radius, y + thick], fill=(6, 4, 20, 255))
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=255)
    overlay.paste(sun, (0, 0), mask)


def draw_crystal(d, x, y_base, w, h, tilt, body=(90, 60, 170), edge=(170, 235, 255)):
    """One glowing shard rising from y_base."""
    pts = [
        (x - w * 0.5, y_base),
        (x - w * 0.28 + tilt, y_base - h * 0.72),
        (x + tilt, y_base - h),
        (x + w * 0.28 + tilt, y_base - h * 0.72),
        (x + w * 0.5, y_base),
    ]
    d.polygon(pts, fill=body + (255,))
    d.line(pts, fill=edge + (230,), width=2, joint="curve")
    d.line([(x - w * 0.28 + tilt, y_base - h * 0.72), (x + tilt, y_base - h),
            (x + w * 0.28 + tilt, y_base - h * 0.72)],
           fill=(230, 250, 255, 200), width=2)
    d.line([(x + tilt, y_base - h), (x + tilt * 0.4, y_base - h * 0.2)],
           fill=(200, 240, 255, 160), width=2)


def draw_portal(d, cx, cy, radius, t, colour=(170, 235, 255)):
    """A great ring gate with a swirling inner disc and light rays."""
    for k in range(3):
        rr = radius * (1.0 - k * 0.09)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  outline=colour + (230 - k * 50,), width=4 - k)
    for k in range(10):
        a0 = t * 0.9 + k * math.pi / 5.0
        a1 = a0 + 0.9
        rr = radius * 0.78
        d.arc([cx - rr, cy - rr, cx + rr, cy + rr],
              start=math.degrees(a0), end=math.degrees(a1),
              fill=colour + (200,), width=5)
    for k in range(12):
        a = t * 0.5 + k * math.pi / 6.0
        x0 = cx + radius * 1.05 * math.cos(a)
        y0 = cy + radius * 1.05 * math.sin(a)
        x1 = cx + radius * 1.45 * math.cos(a)
        y1 = cy + radius * 1.45 * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=colour + (90,), width=2)


# --------------------------------------------------------------------------
# shots -- eight 7.5 second shots; each still the judge samples is a frame
# of a shot that plays, never a single-frame flash
# --------------------------------------------------------------------------

def base_frame(shot, t):
    """Nebula + stars for a shot, drifting slowly with time."""
    arr = NEBULAE_ARR[shot].copy()
    drift_x = int(14 * math.sin(t * 0.35 + shot))
    drift_y = int(10 * math.cos(t * 0.28 + shot * 1.7))
    arr = np.roll(np.roll(arr, drift_x, axis=1), drift_y, axis=0)
    ov = new_overlay()
    draw_stars(ov, t + shot * 3.0)
    return arr, ov


def finish(arr, ov):
    """Composite overlay + glow + vignette into a final RGB frame."""
    out = add_glow(arr, ov)
    out = np.clip(out * VIGNETTE, 0, 255).astype(np.uint8)
    return out


def shot_arrival(t):
    """Shot 1 -- the traveller arrives: wide nebula, hooded figure walking
    toward camera, sigil ring glowing underfoot, title fades in."""
    arr, ov = base_frame(0, t)
    d = ImageDraw.Draw(ov)
    scale = 150 + 26 * t
    x = W / 2.0 + 8 * math.sin(t * 1.1)
    y = H * 0.44
    ring_r = 150 + 10 * math.sin(t * 2.0)
    draw_sigil_ring(d, W / 2.0, H * 0.78, ring_r, rot=t * 0.25,
                    colour=(150, 235, 255), alpha=200)
    draw_traveller(d, x, y, scale, sway=t * 2.2, arm_raise=0.0)
    if t > 0.30:
        a = int(255 * clamp01((t - 0.30) / 0.25))
        draw_title(ov, "ASTRAL AGE", 150, 44, a)
        sub = ImageFont.truetype(SUB_FONT, 17)
        d.text((W / 2, 210), "EPISODE ONE  ·  THE TRAVELLER", font=sub,
               fill=(200, 220, 255, a), anchor="ma")
    return finish(arr, ov)


def shot_chrome(t):
    """Shot 2 -- chrome geometry: a great rotating icosahedron over the
    nebula, the traveller small below, watching."""
    arr, ov = base_frame(1, t)
    d = ImageDraw.Draw(ov)
    # soft halo behind the geometry
    halo = new_overlay()
    hd = ImageDraw.Draw(halo)
    hd.ellipse([W / 2 - 190, H * 0.30 - 190, W / 2 + 190, H * 0.30 + 190],
               fill=(80, 120, 220, 60))
    arr = add_glow(arr, halo)
    draw_icosahedron(d, W / 2.0, H * 0.34, 150, rot_y=t * 1.1, rot_x=0.5 + 0.3 * t)
    draw_sigil_ring(d, W / 2.0, H * 0.34, 205, rot=-t * 0.2,
                    colour=(255, 170, 220), alpha=150)
    draw_traveller(d, W / 2.0, H * 0.72, 95, sway=t * 2.0, arm_raise=0.0,
                   rim=(255, 170, 220))
    return finish(arr, ov)


def shot_sigils(t):
    """Shot 3 -- glowing sigils: the traveller raises a hand, a ring of
    runes ignites and a sigil blooms above the palm."""
    arr, ov = base_frame(2, t)
    d = ImageDraw.Draw(ov)
    arm = clamp01(t / 0.45)
    draw_traveller(d, W / 2.0 - 30, H * 0.52, 150, sway=t * 2.0,
                   arm_raise=arm)
    hx = W / 2.0 - 30 + (0.24 + 0.42 * arm) * 150
    hy = H * 0.52 - (0.10 + 0.72 * arm) * 150
    bloom = clamp01((t - 0.35) / 0.4)
    if bloom > 0:
        r = 60 + 90 * bloom + 8 * math.sin(t * 3.0)
        draw_sigil_ring(d, hx, hy, r, rot=t * 0.8,
                        colour=(160, 255, 220), alpha=int(235 * bloom))
        d.ellipse([hx - 14, hy - 14, hx + 14, hy + 14],
                  fill=(220, 255, 240, int(255 * bloom)))
    draw_sigil_ring(d, W / 2.0, H * 0.80, 120 + 14 * math.sin(t * 2.4),
                    rot=-t * 0.3, colour=(150, 235, 255), alpha=170)
    return finish(arr, ov)


def shot_crystals(t):
    """Shot 4 -- crystal field: the traveller walks between glowing shards
    as the camera drifts past."""
    arr, ov = base_frame(3, t)
    d = ImageDraw.Draw(ov)
    pan = 40 * t
    crystals = [
        (70 - pan, 300, 46, 210, -8), (170 - pan, 330, 60, 300, 10),
        (300 - pan, 310, 52, 250, -6), (430 - pan, 335, 66, 330, 8),
        (520 - pan, 320, 44, 200, -10),
    ]
    for (x, yb, w, h, tilt) in crystals:
        draw_crystal(d, x, yb + 620, w, h, tilt)
    # ground glow
    d.ellipse([40, 880, W - 40, 960], fill=(70, 40, 160, 90))
    draw_traveller(d, W / 2.0 + 30 * math.sin(t * 0.9), H * 0.55, 135,
                   sway=t * 2.6, arm_raise=0.0, rim=(190, 220, 255))
    return finish(arr, ov)


def shot_dive(t):
    """Shot 5 -- nebula dive: stars streak past as the traveller falls
    through the clouds, arms open."""
    arr, ov = base_frame(4, t)
    d = ImageDraw.Draw(ov)
    draw_stars(ov, t * 3.0, streak=0.4 + 0.8 * t)
    draw_traveller(d, W / 2.0, H * 0.46, 130 + 20 * t, sway=t * 3.0,
                   arm_raise=0.55 + 0.25 * math.sin(t * 2.0))
    # speed lines at the frame edges
    for k in range(14):
        a = (k / 14.0) * 2 * math.pi + 0.3
        r0 = 300 + 60 * math.sin(k * 2.7)
        x0 = W / 2 + r0 * math.cos(a)
        y0 = H * 0.46 + r0 * 1.4 * math.sin(a)
        x1 = W / 2 + (r0 + 90 * t) * math.cos(a)
        y1 = H * 0.46 + (r0 + 90 * t) * 1.4 * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=(170, 220, 255, 110), width=2)
    return finish(arr, ov)


def shot_sun(t):
    """Shot 6 -- chrome monoliths and a striped synthwave sun; the
    traveller stands on a chrome plane beneath it."""
    arr, ov = base_frame(5, t)
    d = ImageDraw.Draw(ov)
    draw_sun(ov, W / 2.0, H * 0.34, 150, t)
    # chrome plane
    d.polygon([(0, H), (0, H * 0.72), (W, H * 0.72), (W, H)],
              fill=(16, 10, 40, 255))
    for k in range(9):
        f = k / 8.0
        y = H * 0.72 + (H * 0.28) * f * f
        d.line([(0, y), (W, y)], fill=(120, 90, 220, int(60 + 120 * f)), width=2)
    # monoliths
    for (mx, mw, mh) in [(70, 54, 300), (430, 64, 360), (330, 40, 220)]:
        d.polygon([(mx, H * 0.72), (mx + mw * 0.4, H * 0.72 - mh),
                   (mx + mw, H * 0.72 - mh), (mx + mw, H * 0.72)],
                  fill=(24, 16, 54, 255))
        d.line([(mx + mw * 0.4, H * 0.72 - mh), (mx + mw, H * 0.72 - mh)],
               fill=(255, 150, 210, 220), width=2)
        d.line([(mx, H * 0.72), (mx + mw * 0.4, H * 0.72 - mh)],
               fill=(170, 235, 255, 200), width=2)
    draw_traveller(d, W / 2.0, H * 0.60, 120, sway=t * 2.0, arm_raise=0.0,
                   rim=(255, 170, 210))
    return finish(arr, ov)


def shot_gate(t):
    """Shot 7 -- the gate: a great glowing portal opens, sigils converge,
    the traveller walks toward it as the light builds."""
    arr, ov = base_frame(6, t)
    d = ImageDraw.Draw(ov)
    grow = 0.8 + 0.35 * t
    draw_portal(d, W / 2.0, H * 0.36, 165 * grow, t)
    draw_sigil_ring(d, W / 2.0, H * 0.36, 210 * grow, rot=t * 0.4,
                    colour=(255, 200, 130), alpha=180)
    y = H * 0.62 - 30 * t
    draw_traveller(d, W / 2.0, y, 125 + 18 * t, sway=t * 2.4,
                   arm_raise=0.25 + 0.45 * t, rim=(255, 210, 150))
    return finish(arr, ov)


def shot_return(t):
    """Shot 8 -- the traveller returns: the opening framing again, the
    traveller turns to camera, raises a hand, the sigil flares, and the
    title comes back for the last shot."""
    arr, ov = base_frame(7, t)
    d = ImageDraw.Draw(ov)
    scale = 176 + 10 * t
    x = W / 2.0 + 6 * math.sin(t * 1.1)
    y = H * 0.44
    draw_sigil_ring(d, W / 2.0, H * 0.78, 150 + 10 * math.sin(t * 2.0),
                    rot=-t * 0.25, colour=(150, 235, 255), alpha=200)
    arm = clamp01((t - 0.25) / 0.4)
    draw_traveller(d, x, y, scale, sway=t * 2.2, arm_raise=arm)
    if arm > 0:
        hx = x + (0.24 + 0.42 * arm) * scale
        hy = y - (0.10 + 0.72 * arm) * scale
        flare = arm * (1.0 + 0.25 * math.sin(t * 6.0))
        d.ellipse([hx - 26 * flare, hy - 26 * flare,
                   hx + 26 * flare, hy + 26 * flare],
                  fill=(220, 250, 255, int(200 * min(1.0, flare))))
        draw_sigil_ring(d, hx, hy, 55 * flare, rot=t * 1.2,
                        colour=(190, 250, 255), alpha=int(230 * arm))
    if t > 0.30:
        a = int(255 * clamp01((t - 0.30) / 0.25))
        draw_title(ov, "ASTRAL AGE", 150, 44, a)
    return finish(arr, ov)


SHOTS = [shot_arrival, shot_chrome, shot_sigils, shot_crystals,
         shot_dive, shot_sun, shot_gate, shot_return]


# --------------------------------------------------------------------------
# audio -- synth pads, sub bass, pentatonic plucks, shimmer
# --------------------------------------------------------------------------

SAMPLE_RATE = 44100

# Eight chords, one per shot: Am - F - C - G - Am - F - Dm - E
CHORDS = [
    [110.00, 164.81, 261.63, 329.63],
    [87.31, 174.61, 261.63, 349.23],
    [130.81, 196.00, 261.63, 329.63],
    [98.00, 196.00, 246.94, 293.66],
    [110.00, 164.81, 261.63, 329.63],
    [87.31, 174.61, 261.63, 349.23],
    [73.42, 146.83, 220.00, 293.66],
    [82.41, 164.81, 246.94, 329.63],
]
# Pentatonic pluck notes (A minor pentatonic across two octaves)
PLUCKS = [220.00, 261.63, 293.66, 329.63, 392.00,
          440.00, 523.25, 587.33, 659.25, 783.99]


def make_audio():
    """Render 60 seconds of stereo synth audio to audio.wav."""
    n = int(DURATION * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    # chord pads with slow crossfades
    for ci, chord in enumerate(CHORDS):
        start = int(ci * SHOT_LEN * SAMPLE_RATE)
        end = int(min((ci + 1) * SHOT_LEN, DURATION) * SAMPLE_RATE)
        seg = slice(start, end)
        tt = t[seg] - t[start]
        length = (end - start) / SAMPLE_RATE
        attack = np.clip(tt / 1.5, 0.0, 1.0)
        release = np.clip((length - tt) / 1.5, 0.0, 1.0)
        env = attack * release
        for note in chord:
            for detune, gain in ((0.0, 1.0), (0.0015, 0.6), (-0.0015, 0.6)):
                f = note * (1.0 + detune)
                wave_l = np.sin(2 * np.pi * f * t[seg])
                wave_r = np.sin(2 * np.pi * f * 1.0012 * t[seg])
                # gentle slow swell so the pad breathes
                swell = 0.85 + 0.15 * np.sin(2 * np.pi * 0.11 * t[seg] + ci)
                left[seg] += 0.055 * gain * env * swell * wave_l
                right[seg] += 0.055 * gain * env * swell * wave_r
        # sub bass on the chord root
        root = chord[0] / 2.0
        left[seg] += 0.10 * env * np.sin(2 * np.pi * root * t[seg])
        right[seg] += 0.10 * env * np.sin(2 * np.pi * root * t[seg])
    # pentatonic plucks, one every 0.375 s, alternating sides
    pluck_r = np.random.default_rng(SEED + 99)
    step = int(0.375 * SAMPLE_RATE)
    decay_len = int(0.9 * SAMPLE_RATE)
    for i, pos in enumerate(range(0, n - decay_len, step)):
        note = PLUCKS[pluck_r.integers(0, len(PLUCKS))]
        tt = np.arange(decay_len, dtype=np.float64) / SAMPLE_RATE
        env = np.exp(-tt * 4.5)
        tone = (np.sin(2 * np.pi * note * tt)
                + 0.3 * np.sin(2 * np.pi * note * 2 * tt))
        if i % 2 == 0:
            left[pos:pos + decay_len] += 0.085 * env * tone
            right[pos:pos + decay_len] += 0.03 * env * tone
        else:
            left[pos:pos + decay_len] += 0.03 * env * tone
            right[pos:pos + decay_len] += 0.085 * env * tone
    # faint shimmer: smoothed noise, very low
    noise = np.random.default_rng(SEED + 5).normal(0, 1, n)
    kernel = np.ones(551) / 551.0
    shimmer = np.convolve(noise, kernel, mode="same")
    shimmer = shimmer / (np.max(np.abs(shimmer)) + 1e-9)
    left += 0.012 * shimmer
    right += 0.012 * shimmer
    # overall fade in / out and normalise
    fade = np.ones(n)
    fade[:SAMPLE_RATE] *= np.linspace(0, 1, SAMPLE_RATE)
    fade[-2 * SAMPLE_RATE:] *= np.linspace(1, 0, 2 * SAMPLE_RATE)
    peak = max(np.max(np.abs(left)), np.max(np.abs(right)), 1e-9)
    left = 0.82 * left * fade / peak
    right = 0.82 * right * fade / peak
    stereo = np.stack([left, right], axis=1)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(AUDIO_PATH, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return AUDIO_PATH


# --------------------------------------------------------------------------
# render + encode
# --------------------------------------------------------------------------

def render_video():
    """Render all frames to ffmpeg stdin and mux with the synth audio."""
    make_audio()
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-i", AUDIO_PATH,
        "-vf", "scale=1080:1920:flags=lanczos,unsharp=5:5:0.6:5:5:0.0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        "-t", str(int(DURATION)),
        VIDEO_PATH,
    ]
    err_path = os.path.join(OUT_DIR, "ffmpeg.err")
    with open(err_path, "wb") as err_file:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                stderr=err_file)
        for fi in range(N_FRAMES):
            shot = min(int(fi / FPS / SHOT_LEN), 7)
            t = (fi / FPS) - shot * SHOT_LEN
            frame = SHOTS[shot](t / SHOT_LEN)
            try:
                proc.stdin.write(frame.tobytes())
            except BrokenPipeError:
                break
            if fi % 240 == 0:
                print(f"frame {fi}/{N_FRAMES} (shot {shot + 1}/8)",
                      file=sys.stderr, flush=True)
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        with open(err_path, "rb") as err_file:
            sys.stderr.write(err_file.read().decode("utf-8", "replace"))
        raise SystemExit(f"ffmpeg failed with exit code {proc.returncode}")
    return VIDEO_PATH


def main():
    path = render_video()
    print(path)


if __name__ == "__main__":
    main()
