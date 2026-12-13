#!/usr/bin/env python3
"""
Turns a single photo into the 66,000-dot relief portrait used by the hero.

    python3 tools/make_portrait.py

Reads  tools/source-photo.png
Writes portrait.bin   (the file the page downloads, about 0.7 MB)
       portrait.js    (the same data as base64, used only when the page is opened from disk)
       tools/preview.png (a flat preview so you can check the result)

How it works
  1. GrabCut cuts the person out of the background. The HINTS below tell it where the
     background is for THIS photo. For a new photo, edit them (x0, x1, y0, y1 in pixels).
  2. The cut-out is inflated into a relief: a rounded height map from the distance to the
     silhouette, a bump for the head, and fine detail from the photo's own brightness.
  3. 66,000 dots are scattered over the person. Each keeps its position, surface normal,
     ridge/thin values for the shader and a tone value (local-contrast brightness of the photo).

This is a relief made from one flat photo, not a 3D scan. Turning the head shows parallax,
not the back of the head.
"""
import base64, struct, sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = HERE / "source-photo.png"

N = 66000                      # number of dots, matches the "66,000 dots" loader label
SEED = 1115

# Crop box in photo pixels (x0, x1, y0, y1). Dots fade out softly at the left, right and bottom.
CROP = (58, 232, 30, 190)
FADE_SIDE, FADE_BOTTOM = 18.0, 40.0

# World placement. Hair top lands at Y_TOP, the head centre at x = 0.
SCALE = 0.03                   # world units per photo pixel
HEAD_X = 167.0                 # photo x of the head centre
HEAD_TOP_PX = 34.0             # photo y of the top of the hair
Y_TOP = 2.0
Z_OFFSET_PX = 12.0             # shifts the relief so the face sits near z = 0

# Relief shape (photo pixels)
R_CAP = 26.0                   # roundness radius of the body
FACE_C, FACE_SIG, FACE_AMP = (167.0, 80.0), (20.0, 28.0), 12.0
DETAIL_AMP = 1.4

# Background hints for this photo: (y0, y1, x0, x1, "bg" | "fg")
HINTS = [
    (20, 400, 45, 245, "pr_bg"),
    (25, 400, 60, 235, "pr_fg"),
    (150, 260, 125, 210, "fg"),      # torso
    (28, 100, 90, 137, "bg"),        # lit wall left of the head
    (28, 100, 198, 215, "bg"),       # right of the head
    (247, 260, 116, 131, "bg"),      # grass under the hand
    (84, 100, 136, 147, "bg"),       # beside the left jaw
    (74, 100, 191, 201, "bg"),       # beside the right jaw
    (88, 104, 185, 196, "pr_bg"),    # blue speck under the right ear
    (150, 176, 97, 110, "pr_bg"),    # gap between arm and torso
]
# Definite-foreground ellipses (cx, cy, rx, ry): hair, forehead and face, without the corners a box would grab
FG_ELLIPSES = [(167, 62, 23, 28), (167, 86, 17, 22)]


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def load_photo():
    im = Image.open(SRC).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    return np.array(bg.convert("RGB"))[:, :, ::-1].copy()


def cut_out(bgr):
    h, w = bgr.shape[:2]
    code = {"bg": cv2.GC_BGD, "pr_bg": cv2.GC_PR_BGD, "pr_fg": cv2.GC_PR_FGD, "fg": cv2.GC_FGD}
    mask = np.full((h, w), cv2.GC_BGD, np.uint8)
    for y0, y1, x0, x1, kind in HINTS:
        mask[y0:min(y1, h), x0:min(x1, w)] = code[kind]
    for cx, cy, rx, ry in FG_ELLIPSES:
        cv2.ellipse(mask, (cx, cy), (rx, ry), 0, 0, 360, int(cv2.GC_FGD), -1)
    bgd = np.zeros((1, 65)); fgd = np.zeros((1, 65))
    cv2.grabCut(bgr, mask, None, bgd, fgd, 8, cv2.GC_INIT_WITH_MASK)
    m = ((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        m = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # fill only tiny holes, keep real gaps such as the space between arm and body
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(1 - m, connectivity=4)
    for k in range(1, n2):
        x, y, ww, hh, area = st2[k]
        touches = x == 0 or y == 0 or x + ww == w or y + hh == h
        if not touches and area < 150:
            m[lab2 == k] = 1
    return m


def build_relief(bgr, m):
    h, w = m.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    q = np.clip(dt / R_CAP, 0, 1)
    base = R_CAP * np.sqrt(np.clip(1 - (1 - q) ** 2, 0, 1))
    base *= 1 - 0.35 * smoothstep(100, 125, yy)                       # shoulders sit lower than the head
    face = FACE_AMP * np.exp(-(((xx - FACE_C[0]) / FACE_SIG[0]) ** 2 + ((yy - FACE_C[1]) / FACE_SIG[1]) ** 2))
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(6, 6)).apply(gray).astype(np.float32) / 255.0
    hp = ndi.gaussian_filter(clahe, 1.0) - ndi.gaussian_filter(clahe, 5.0)
    inside = m > 0
    hp = hp / (hp[inside].std() + 1e-6)
    z = (base + face + DETAIL_AMP * hp) * m
    z = ndi.gaussian_filter(z, 1.3)
    # tone: mostly the photo's real brightness (dark hair, lighter skin), a little local contrast on top,
    # and dimmer on the shirt so the face leads
    glob = (gray.astype(np.float32) / 255.0) ** 0.75
    lo, hi = np.percentile(glob[inside], [2, 98])
    tone_g = np.clip((glob - lo) / (hi - lo + 1e-6), 0, 1)
    lo, hi = np.percentile(clahe[inside], [3, 97])
    tone_c = np.clip((clahe - lo) / (hi - lo + 1e-6), 0, 1)
    tone = 0.7 * tone_g + 0.3 * tone_c
    tone = ndi.gaussian_filter(tone, 0.6) * (1 - 0.3 * smoothstep(95, 150, yy))
    lap = ndi.laplace(ndi.gaussian_filter(z, 2.0))
    ridge = -lap
    ridge = np.clip(ridge / (np.percentile(np.abs(ridge[inside]), 90) + 1e-6), -1, 1)
    thin = (1 - np.clip(dt / 4.0, 0, 1)) * 0.7
    gy, gx = np.gradient(z)
    return dict(z=z, tone=tone, ridge=ridge, thin=thin, gx=gx, gy=gy, dt=dt)


def relax(pts, msoft, rng, rounds=7):
    """Pushes neighbouring dots apart a little (like blue noise) so tone reads without clumps."""
    from scipy.spatial import cKDTree
    area = float((msoft > 0.5).sum()) or 1.0
    r0 = (area / len(pts)) ** 0.5
    rad = 1.5 * r0
    for _ in range(rounds):
        tree = cKDTree(pts)
        d, idx = tree.query(pts, k=7)
        push = np.zeros_like(pts)
        for j in range(1, 7):
            diff = pts - pts[idx[:, j]]
            dist = np.maximum(d[:, j:j + 1], 1e-4)
            w = np.clip((rad - dist) / rad, 0, 1)
            push += diff / dist * w * rad * 0.35
        cand = pts + push
        ok = ndi.map_coordinates(msoft, [cand[:, 1], cand[:, 0]], order=1, mode="nearest") > 0.4
        pts = np.where(ok[:, None], cand, pts)
    return pts.astype(np.float32)


def sample_dots(m, R):
    rng = np.random.default_rng(SEED)
    x0, x1, y0, y1 = CROP
    msoft = ndi.gaussian_filter(m.astype(np.float32), 0.8)
    pts = []
    have = 0
    while have < N:
        cx = rng.uniform(x0, x1, 400000).astype(np.float32)
        cy = rng.uniform(y0, y1, 400000).astype(np.float32)
        ms = ndi.map_coordinates(msoft, [cy, cx], order=1, mode="nearest")
        fade = smoothstep(x0, x0 + FADE_SIDE, cx) * smoothstep(x1, x1 - FADE_SIDE, cx) * smoothstep(y1, y1 - FADE_BOTTOM, cy)
        p = np.clip((ms - 0.35) / 0.3, 0, 1) * fade
        keep = rng.random(cx.shape[0]) < p
        pts.append(np.stack([cx[keep], cy[keep]], 1)); have += int(keep.sum())
    pts = np.concatenate(pts)[:N]
    pts = relax(pts, msoft, rng)
    px, py = pts[:, 0], pts[:, 1]

    def at(a):
        return ndi.map_coordinates(a, [py, px], order=1, mode="nearest")

    z = at(R["z"]); gx = at(R["gx"]); gy = at(R["gy"])
    n = np.stack([-gx, gy, np.ones_like(gx)], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    pos = np.stack([(px - HEAD_X) * SCALE, Y_TOP - (py - HEAD_TOP_PX) * SCALE, (z - Z_OFFSET_PX) * SCALE], 1)
    return dict(pos=pos.astype(np.float32), nrm=n.astype(np.float32), ridge=at(R["ridge"]),
                thin=at(R["thin"]), tone=at(R["tone"]), px=px, py=py)


def encode(d):
    pos16 = np.clip(np.round(d["pos"] * 8192), -32767, 32767).astype("<i2")
    nxy = np.clip(np.round(d["nrm"][:, :2] * 127), -127, 127).astype("i1")
    shade = np.stack([np.clip(np.round(d["ridge"] * 127), -127, 127),
                      np.clip(np.round(d["thin"] * 127), 0, 127)], 1).astype("i1")
    tone = np.clip(np.round(d["tone"] * 255), 0, 255).astype("u1")
    head = b"PDOT" + struct.pack("<If", N, 8192.0)
    return head + pos16.tobytes() + nxy.tobytes() + shade.tobytes() + tone.tobytes()


def preview(d, path):
    W, H = 900, 900
    img = np.zeros((H, W, 3), np.float32)
    sx = W / 6.0
    for (x, y, z), n, t in zip(d["pos"], d["nrm"], d["tone"]):
        u = int(W / 2 + x * sx * 1.0); v = int(H * 0.17 + (Y_TOP - y) * sx)
        if 0 <= u < W and 0 <= v < H:
            lit = max(n[0] * -0.5 + n[1] * 0.6 + n[2] * 0.7, 0) / 1.04
            img[v, u] += (0.35 + lit * 0.5) * (0.25 + 1.1 * t)
    img = cv2.GaussianBlur(img, (0, 0), 1.1) * 4.0
    cv2.imwrite(str(path), np.clip(img * np.array([0.72, 0.83, 0.79]) * 255, 0, 255).astype(np.uint8))


def main():
    bgr = load_photo()
    m = cut_out(bgr)
    vis = bgr.copy(); vis[m == 0] = (vis[m == 0] * 0.2).astype(np.uint8)
    cv2.imwrite(str(HERE / "mask-check.png"), cv2.resize(vis, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))
    R = build_relief(bgr, m)
    d = sample_dots(m, R)
    blob = encode(d)
    (ROOT / "portrait.bin").write_bytes(blob)
    b64 = base64.b64encode(blob).decode("ascii")
    (ROOT / "portrait.js").write_text("window.PORTRAIT_B64=\"" + b64 + "\";\n")
    preview(d, HERE / "preview.png")
    print("dots", len(d["pos"]), "bytes", len(blob))
    print("world x", d["pos"][:, 0].min().round(2), d["pos"][:, 0].max().round(2),
          "y", d["pos"][:, 1].min().round(2), d["pos"][:, 1].max().round(2),
          "z", d["pos"][:, 2].min().round(2), d["pos"][:, 2].max().round(2))


if __name__ == "__main__":
    sys.exit(main())
