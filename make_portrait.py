#!/usr/bin/env python3
"""
Turns a single photo into the 66,000-dot relief portrait used by the hero.

    python3 tools/make_portrait.py

Reads  tools/source-photo.jpg
Writes portrait.bin   (the file the page downloads, about 0.7 MB)
       portrait.js    (the same data as base64, used only when the page is opened from disk)
       tools/preview.png and tools/mask-check.png (pictures to check the result)

How it works
  1. GrabCut cuts the person out of the background, guided by the rough outlines HEAD and BODY below.
  2. The cut-out is inflated into a relief: a rounded height map from the distance to the silhouette,
     a bump for the face, and fine detail from the photo's own brightness.
  3. 66,000 dots are scattered over the person, more where the photo is bright. Each dot keeps its
     position, surface normal, ridge/thin values for the shader and a tone value.

This is a relief made from one flat photo, not a 3D scan. Turning the head shows parallax,
not the back of the head.

To use another photo
  - Put it at tools/source-photo.jpg.
  - Measure three things on the ORIGINAL photo, in its own pixels: HAIR_TOP (y of the top of the hair),
    CHIN (y of the chin) and HEAD_CX (x of the middle of the head).
  - Edit HEAD and BODY: rough outlines of the head and of the neck, shoulders and arms.
    It does not need to be exact. GrabCut finds the real edge within MARGIN pixels of it.
  - Run the script and look at tools/mask-check.png. Everything outside the person should be dark.
Needs numpy, scipy, pillow and opencv-python.
"""
import base64, struct, sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = next((p for p in (HERE / "source-photo.jpg", HERE / "source-photo.png") if p.exists()), HERE / "source-photo.jpg")

N = 66000                      # number of dots, matches the "66,000 dots" loader label
SEED = 1115

# --- Measured on the ORIGINAL photo, in its own pixels -------------------------------------------------
HAIR_TOP, CHIN, HEAD_CX = 677, 969, 1111
WORK_HEAD_PX = 130             # head height in the working copy: bigger = finer detail, slower
HEAD = [                       # rough outline of the head, clockwise from the top of the hair
    (1111, 677), (1200, 705), (1243, 760), (1232, 860), (1195, 945), (1111, 975), (1030, 940), (998, 870),
    (990, 780), (1040, 690),
]
BODY = [                       # neck, shoulders and arms, clockwise from under the left jaw
    (1062, 940), (1040, 985), (985, 1027), (889, 1082), (833, 1182), (828, 1271), (850, 1338), (848, 1600),
    (1418, 1600), (1416, 1338), (1422, 1288), (1437, 1227), (1367, 1060), (1256, 1004), (1185, 990), (1160, 940),
]
OUTLINE = [HEAD, BODY]
MARGIN = 38                    # GrabCut decides the edge within this many original pixels of the outline

# --- Layout in "reference units": the numbers below were tuned on a head 66 units tall -----------------
REF_HEAD, REF_TOP, REF_CX = 66.0, 34.0, 167.0
CROP = (77, 257, 30, 232)      # x0, x1, y0, y1 in reference units; dots fade out at the left, right and bottom
FADE_SIDE, FADE_BOTTOM = 18.0, 40.0
SCALE_REF = 0.03               # world units per reference unit
Y_TOP = 2.0                    # world height of the top of the hair
R_CAP = 26.0                   # roundness radius of the body
FACE_C, FACE_SIG, FACE_AMP = (167.0, 80.0), (20.0, 28.0), 12.0
DETAIL_AMP = 0.7
Z_OFFSET = 12.0

s = WORK_HEAD_PX / float(CHIN - HAIR_TOP)                    # original pixels -> working pixels
K = WORK_HEAD_PX / REF_HEAD                                  # reference units -> working pixels
CXW, TOPW = HEAD_CX * s, HAIR_TOP * s
SCALE = SCALE_REF / K                                        # world units per working pixel


def RX(x): return CXW + (x - REF_CX) * K
def RY(y): return TOPW + (y - REF_TOP) * K


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def load_photo():
    im = Image.open(SRC).convert("RGB")
    w, h = im.size
    im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
    return np.array(im)[:, :, ::-1].copy()


def cut_out(bgr):
    h, w = bgr.shape[:2]
    polys = [np.array([(x * s, y * s) for x, y in poly], np.int32) for poly in OUTLINE]
    base = np.zeros((h, w), np.uint8)
    cv2.fillPoly(base, polys, 1)
    mrg = max(3, int(MARGIN * s))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * mrg + 1, 2 * mrg + 1))
    loose = cv2.dilate(base, k)
    tight = cv2.erode(base, k)
    mask = np.full((h, w), cv2.GC_BGD, np.uint8)
    mask[loose > 0] = cv2.GC_PR_BGD
    mask[base > 0] = cv2.GC_PR_FGD
    mask[tight > 0] = cv2.GC_FGD
    ys, xs = np.where(loose > 0)
    y0, y1, x0, x1 = max(ys.min() - 4, 0), ys.max() + 5, max(xs.min() - 4, 0), xs.max() + 5
    roi, rmask = bgr[y0:y1, x0:x1].copy(), mask[y0:y1, x0:x1].copy()
    bgd = np.zeros((1, 65)); fgd = np.zeros((1, 65))
    cv2.grabCut(roi, rmask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    m = np.zeros((h, w), np.uint8)
    m[y0:y1, x0:x1] = ((rmask == cv2.GC_FGD) | (rmask == cv2.GC_PR_FGD)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        m = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    e = max(1, int(round(K * 1.2)))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((2 * e + 1, 2 * e + 1), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((e + 1, e + 1), np.uint8))
    # fill only tiny holes, keep real gaps
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(1 - m, connectivity=4)
    for j in range(1, n2):
        x, y, ww, hh, area = st2[j]
        touches = x == 0 or y == 0 or x + ww == w or y + hh == h
        if not touches and area < 150 * K * K:
            m[lab2 == j] = 1
    return m


def build_relief(bgr, m):
    h, w = m.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    q = np.clip(dt / (R_CAP * K), 0, 1)
    base = R_CAP * K * np.sqrt(np.clip(1 - (1 - q) ** 2, 0, 1))
    base *= 1 - 0.35 * smoothstep(RY(100), RY(125), yy)                 # shoulders sit lower than the head
    face = FACE_AMP * K * np.exp(-(((xx - RX(FACE_C[0])) / (FACE_SIG[0] * K)) ** 2
                                   + ((yy - RY(FACE_C[1])) / (FACE_SIG[1] * K)) ** 2))
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(6, 6)).apply(gray).astype(np.float32) / 255.0
    hp = ndi.gaussian_filter(clahe, 1.0 * K) - ndi.gaussian_filter(clahe, 5.0 * K)
    inside = m > 0
    hp = hp / (hp[inside].std() + 1e-6)
    z = (base + face + DETAIL_AMP * K * hp) * m
    z = ndi.gaussian_filter(z, 1.3 * K)
    # tone: the photo's brightness, centred on the skin level so the face sits mid-tone and features have room to show.
    # Saturated colours (headband, lanyard, ID card) get a boost so they stand out from dark hair and clothes.
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32) / 255.0
    lum = (gray.astype(np.float32) / 255.0) ** 0.75
    lum = 0.7 * lum + 0.3 * clahe
    lum = lum + 0.4 * hsv[:, :, 1] * hsv[:, :, 2]
    fcx, fcy = RX(167), RY(86)
    face_zone = ((xx - fcx) / (15 * K)) ** 2 + ((yy - fcy) / (18 * K)) ** 2 < 1
    skin = float(np.median(lum[face_zone & inside])) if (face_zone & inside).any() else float(np.median(lum[inside]))
    delta = lum - skin
    tone_n = np.clip(0.42 + 1.5 * np.where(delta > 0, delta, delta * 0.8), 0, 1)   # shadows a little softer than highlights
    tone = 0.18 + 0.82 * tone_n                                     # never fully black, so a dark shirt keeps its shape
    tone = ndi.gaussian_filter(tone, 0.6 * K) * (1 - 0.3 * smoothstep(RY(95), RY(150), yy))
    # dot density follows the light: more dots where the photo is bright, fewer on dark clothes
    dens = (0.35 + 0.65 * ndi.gaussian_filter(tone_n, 1.5 * K)) * (1 - 0.4 * smoothstep(RY(95), RY(135), yy))
    lap = ndi.laplace(ndi.gaussian_filter(z, 2.0 * K))
    ridge = -lap
    ridge = np.clip(ridge / (np.percentile(np.abs(ridge[inside]), 90) + 1e-6), -1, 1)
    thin = (1 - np.clip(dt / (4.0 * K), 0, 1)) * 0.7
    gy, gx = np.gradient(z)
    return dict(z=z, tone=tone, ridge=ridge, thin=thin, gx=gx, gy=gy, dt=dt, dens=dens)


def relax(pts, msoft, rounds=7):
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
            wgt = np.clip((rad - dist) / rad, 0, 1)
            push += diff / dist * wgt * rad * 0.35
        cand = pts + push
        ok = ndi.map_coordinates(msoft, [cand[:, 1], cand[:, 0]], order=1, mode="nearest") > 0.4
        pts = np.where(ok[:, None], cand, pts)
    return pts.astype(np.float32)


def sample_dots(m, R):
    rng = np.random.default_rng(SEED)
    x0, x1, y0, y1 = RX(CROP[0]), RX(CROP[1]), RY(CROP[2]), RY(CROP[3])
    fs, fb = FADE_SIDE * K, FADE_BOTTOM * K
    msoft = ndi.gaussian_filter(m.astype(np.float32), 0.8 * K)
    pts, have = [], 0
    while have < N:
        cx = rng.uniform(x0, x1, 400000).astype(np.float32)
        cy = rng.uniform(y0, y1, 400000).astype(np.float32)
        ms = ndi.map_coordinates(msoft, [cy, cx], order=1, mode="nearest")
        dn = ndi.map_coordinates(R["dens"], [cy, cx], order=1, mode="nearest")
        fade = smoothstep(x0, x0 + fs, cx) * smoothstep(x1, x1 - fs, cx) * smoothstep(y1, y1 - fb, cy)
        p = np.clip((ms - 0.35) / 0.3, 0, 1) * fade * dn
        keep = rng.random(cx.shape[0]) < p
        pts.append(np.stack([cx[keep], cy[keep]], 1)); have += int(keep.sum())
    pts = np.concatenate(pts)[:N]
    pts = relax(pts, msoft)
    px, py = pts[:, 0], pts[:, 1]

    def at(a):
        return ndi.map_coordinates(a, [py, px], order=1, mode="nearest")

    z = at(R["z"]); gx = at(R["gx"]); gy = at(R["gy"])
    n = np.stack([-gx, gy, np.ones_like(gx)], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    pos = np.stack([(px - CXW) * SCALE, Y_TOP - (py - TOPW) * SCALE, (z - Z_OFFSET * K) * SCALE], 1)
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
    sx = W / 7.0
    for (x, y, z), n, t in zip(d["pos"], d["nrm"], d["tone"]):
        u = int(W / 2 + x * sx); v = int(H * 0.12 + (Y_TOP - y) * sx)
        if 0 <= u < W and 0 <= v < H:
            lit = max(n[0] * -0.5 + n[1] * 0.6 + n[2] * 0.7, 0) / 1.04
            img[v, u] += (0.35 + lit * 0.5) * (0.12 + 1.35 * t)
    img = cv2.GaussianBlur(img, (0, 0), 1.0) * 4.0
    cv2.imwrite(str(path), np.clip(img * np.array([0.72, 0.83, 0.79]) * 255, 0, 255).astype(np.uint8))


def main():
    bgr = load_photo()
    m = cut_out(bgr)
    vis = bgr.copy(); vis[m == 0] = (vis[m == 0] * 0.2).astype(np.uint8)
    cv2.imwrite(str(HERE / "mask-check.png"), vis)
    R = build_relief(bgr, m)
    d = sample_dots(m, R)
    blob = encode(d)
    (ROOT / "portrait.bin").write_bytes(blob)
    b64 = base64.b64encode(blob).decode("ascii")
    (ROOT / "portrait.js").write_text("window.PORTRAIT_B64=\"" + b64 + "\";\n")
    preview(d, HERE / "preview.png")
    print("dots", len(d["pos"]), "bytes", len(blob), "working image", bgr.shape[1], "x", bgr.shape[0], "K", round(K, 2))
    print("world x", d["pos"][:, 0].min().round(2), d["pos"][:, 0].max().round(2),
          "y", d["pos"][:, 1].min().round(2), d["pos"][:, 1].max().round(2),
          "z", d["pos"][:, 2].min().round(2), d["pos"][:, 2].max().round(2))


if __name__ == "__main__":
    sys.exit(main())
