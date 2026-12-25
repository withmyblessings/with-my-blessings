# SPDX-License-Identifier: CC0-1.0
"""reg_outline.py: simple black outline drawings of the early ideas whose models were not kept
(05 dragon scale egg, 06 jewelled belt egg, 09 quartz crystal point, 01 tennis ball, 08 quartz point ball,
10 world map globe), drawn from their written specifications. Every side is drawn: Figs 1 to 6 straight on and
Fig. 7 from 35 degrees round and 20 degrees up. Front faces -y, z up, as in reg_render.py.
Only lines that face the viewer are drawn (no hidden or dotted lines)."""
import json
import math

import numpy as np
from PIL import Image, ImageDraw

SS = 3
PX = 880
R = 32.5
EGG_H = 84.4
BASE_R = 10.0


# ---------------------------------------------------------------- views
AZ, EL = math.radians(35), math.radians(20)
VIEWS = {1: ('Front', (0, 1, 0), (0, 0, 1)), 2: ('Back', (0, -1, 0), (0, 0, 1)), 3: ('Left side', (1, 0, 0), (0, 0, 1)),
         4: ('Right side', (-1, 0, 0), (0, 0, 1)), 5: ('Top', (0, 0, -1), (0, 1, 0)), 6: ('Bottom', (0, 0, 1), (0, -1, 0)),
         7: ('Perspective', (-math.sin(AZ) * math.cos(EL), math.cos(AZ) * math.cos(EL), -math.sin(EL)), (0, 0, 1))}


def basis(n):
    """(right, up, forward) of a view"""
    f = np.array(VIEWS[n][1], float)
    r = np.cross(f, np.array(VIEWS[n][2], float))
    r /= np.linalg.norm(r)
    return r, np.cross(r, f), f


def hull(p):
    """outline of a cloud of flat points, going round once"""
    p = sorted(map(tuple, np.round(p, 6)))

    def half(q):
        h = []
        for a in q:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (a[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (a[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(a)
        return h[:-1]
    h = half(p) + half(p[::-1])
    return h + h[:1]


class Canvas:
    def __init__(self, lo, hi, scale):
        self.k, self.scale = scale * SS, scale
        self.W, self.H = (int(math.ceil((b - a + 12) * scale)) for a, b in zip(lo, hi))
        self.cx, self.cy = ((a + b) / 2 for a, b in zip(lo, hi))
        self.im = Image.new('L', (self.W * SS, self.H * SS), 255)
        self.d = ImageDraw.Draw(self.im)

    def line(self, pts, width):
        pts = [((x - self.cx) * self.k + self.W * SS / 2, -(y - self.cy) * self.k + self.H * SS / 2) for x, y in pts]
        if len(pts) > 1:
            self.d.line(pts, fill=0, width=max(1, int(width * SS)), joint='curve')

    def save(self, path, bar=False):
        im = self.im.resize((self.W, self.H), Image.LANCZOS)
        if bar:
            d = ImageDraw.Draw(im)
            L = int(round(10 * self.scale))
            x0, y0 = 24, im.height - 30
            d.rectangle([x0, y0, x0 + L, y0 + 5], fill=0)
            d.rectangle([x0, y0 - 6, x0 + 2, y0 + 5], fill=0)
            d.rectangle([x0 + L - 2, y0 - 6, x0 + L, y0 + 5], fill=0)
        im.save(path, optimize=True)


def draw_all(body, lines, scale, out, base, what, names=None):
    """body: points on the convex body (its outline is drawn round them). lines: (points, outward normals, width); a piece
    of a line is drawn where its normal faces the viewer. what: caption text. names: another name for a view."""
    res = []
    for n in VIEWS:
        r, u, f = basis(n)
        B = np.stack([body @ r, body @ u], 1)
        c = Canvas(B.min(0), B.max(0), scale)
        for P, N, width in lines:
            see = np.broadcast_to(N, P.shape) @ f < -1e-6
            q = np.stack([P @ r, P @ u], 1)
            cut = np.flatnonzero(np.diff(see.astype(int))) + 1
            for a, b in zip(np.r_[0, cut], np.r_[cut, len(P)]):
                if see[a]:
                    c.line(q[a:b], width)
        c.line(hull(B), 2.2)
        fn = f'{base}-fig-{n}.png'
        c.save(out + fn, bar=n == 1)
        res.append((n, f'{(names or {}).get(n, VIEWS[n][0])}: {what}', fn))
    return res


# ---------------------------------------------------------------- the egg
class Egg:
    """points and outward normals on the plain egg, th = 0 at the front and growing towards the viewer's right"""
    def __init__(self, profile):
        import reg_field
        t, self.z, self.rad = reg_field.outline('egg', profile)
        dz, dr = np.gradient(self.z, t), np.gradient(self.rad, t)
        self.nr, self.nz = dz / np.hypot(dz, dr), -dr / np.hypot(dz, dr)
        self.widest = float(self.z[np.argmax(self.rad)])
        a = np.linspace(0, 2 * math.pi, 240)
        self.body = np.stack([np.outer(self.rad, np.sin(a)), np.outer(self.rad, -np.cos(a)), np.outer(self.z, 0 * a + 1)], -1).reshape(-1, 3)

    def r(self, z):
        return np.interp(z, self.z, self.rad)

    def height(self, r):
        """height of the circle of this radius near the tip"""
        k = np.argmax(self.rad)
        return float(np.interp(-r, -self.rad[k:], self.z[k:]))

    def at(self, th, z):
        th, z = np.broadcast_arrays(np.asarray(th, float), np.asarray(z, float))
        r, nr, nz = self.r(z), np.interp(z, self.z, self.nr), np.interp(z, self.z, self.nz)
        return np.stack([r * np.sin(th), -r * np.cos(th), z], -1), np.stack([nr * np.sin(th), -nr * np.cos(th), nz], -1)

    def flat(self):
        a = np.linspace(0, 2 * math.pi, 200)
        return np.stack([BASE_R * np.sin(a), -BASE_R * np.cos(a), 0 * a], 1), np.array([0, 0, -1.0]), 1.6


EGG_SCALE = PX / (EGG_H + 12)
BALL_SCALE = PX / (65 + 12) * 0.92


# ---------------------------------------------------------------- 05 dragon scale egg
def dragon(profile, out, base):
    e = Egg(profile)
    zc = e.height(7.0)                                        # crown edge, 14 mm across
    rows = np.linspace(2.6, zc - 1.0, 22)
    L = [e.flat()]
    for i in range(21):
        z0, z1 = rows[i], rows[i + 1]
        for j in range(16):
            phi = np.linspace(-math.pi / 2, math.pi / 2, 40)
            th = 2 * math.pi * j / 16 + (math.pi / 16 if i % 2 else 0) + math.pi / 16 * np.sin(phi)
            L.append((*e.at(th, z0 + (z1 - z0) * 1.15 * (1 - np.cos(phi))), 1.1))
    th = np.linspace(0, 2 * math.pi, 400)
    L.append((*e.at(th, zc - 1.0 * np.abs(np.sin(8 * th))), 1.4))
    return draw_all(e.body, L, EGG_SCALE, out, base, 'overlapping scales, 16 to a row in 21 rows, and the scalloped crown',
                    {6: 'Bottom (the plain flat in the middle)'})


# ---------------------------------------------------------------- 06 jewelled belt egg
def lox(e, th0, sign, z0=38.8, z1=82.0):
    """a line climbing the egg at a constant angle"""
    z = np.linspace(z0, z1, 300)
    r = e.r(z)
    ds = np.sqrt(1 + np.gradient(r, z) ** 2)
    k = math.tan(math.radians(38))
    return th0 + sign * np.concatenate([[0], np.cumsum(k * ds[1:] / np.maximum(r[1:], 2.0) * np.diff(z))]), z


def jewelled(profile, out, base):
    e = Egg(profile)
    th = np.linspace(0, 2 * math.pi, 600)
    ph = np.linspace(0, 2 * math.pi, 30)
    L = [e.flat()]
    for zl in (28.2, 38.3, 30.0, 36.5):                       # belt edges and pearl channels
        L.append((*e.at(th, zl), 1.4 if zl in (28.2, 38.3) else 0.8))
    for j in range(32):
        a0 = 2 * math.pi * j / 32
        rx, hz = (2.4 / R, 1.7) if j % 2 == 0 else (0.95 / R, 0.95)     # cabochons on the belt, alternating oval and round
        L.append((*e.at(a0 + rx * np.cos(ph), 33.3 + hz * np.sin(ph)), 0.9))
        L.append((*e.at(a0, np.linspace(2.5, 27.2, 40)), 0.9))          # flutes on the lower body
        L.append((*e.at(a0 + math.pi / 32 + 0.03 * np.cos(ph), 2.4 + 1.0 * np.sin(ph)), 0.8))   # bead ring near the foot
    for s in (1, -1):                                         # spiral trellis, 16 each way
        for j in range(16):
            L.append((*e.at(*lox(e, 2 * math.pi * j / 16 + math.pi / 32, s)), 1.1))
    zc = e.height(5.25)
    L.append((*e.at(th, zc), 1.2))                            # rose-cut crown gem
    for j in range(8):
        L.append((*e.at(2 * math.pi * j / 8, np.linspace(zc, EGG_H, 12)), 0.9))
    return draw_all(e.body, L, EGG_SCALE, out, base, 'jewelled belt, spiral trellis, flutes and the crown gem')


# ---------------------------------------------------------------- 09 quartz crystal point
def quartz_point(profile, out, base):
    c = np.array([(R * math.cos(math.radians(a)), R * math.sin(math.radians(a))) for a in range(0, 360, 60)])
    tops = [49.4 if i % 2 == 0 else 55.4 for i in range(6)]
    V = np.array([[x, y, 0.0] for x, y in c] + [[x, y, t] for (x, y), t in zip(c, tops)] + [[0, 0, EGG_H]])
    faces = [[i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i] for i in range(6)] + [[6 + i, 6 + (i + 1) % 6, 12] for i in range(6)] + [[5, 4, 3, 2, 1, 0]]
    zs = np.cumsum(np.random.default_rng(9).uniform(1.0, 2.1, 40)) + 4.5
    L = []
    for k, fc in enumerate(faces):
        P = V[fc]
        n = np.cross(P[1] - P[0], P[2] - P[0])
        n = n / np.linalg.norm(n) * (1 if n @ (P.mean(0) - [0, 0, EGG_H / 2]) > 0 else -1)
        L.append((np.vstack([P, P[:1]]), n, 1.3))
        if k < 6:                                             # fine grooves across the sides of the prism
            for z in zs[zs < 48]:
                a, b = P[0] * [1, 1, 0] + [0, 0, z], P[1] * [1, 1, 0] + [0, 0, z]
                L.append((np.array([a + (b - a) * 0.06, b - (b - a) * 0.06]), n, 0.5))
    return draw_all(V, L, EGG_SCALE, out, base, 'six-sided prism with fine grooves across its sides, and the six-faced point', {6: 'Bottom (the plain flat base)'})


# ---------------------------------------------------------------- balls
def ball_body():
    a, b = np.meshgrid(np.linspace(0, 2 * math.pi, 361), np.linspace(-math.pi / 2, math.pi / 2, 181))
    return R * np.stack([np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), np.sin(b)], -1).reshape(-1, 3)


def tennis(profile, out, base):
    t = np.linspace(0, 2 * math.pi, 1500)
    b = 0.44
    a = 1 - b
    P = np.stack([a * np.cos(t) + b * np.cos(3 * t), a * np.sin(t) - b * np.sin(3 * t), 2 * math.sqrt(a * b) * np.sin(2 * t)], 1)
    P /= np.linalg.norm(P, axis=1)[:, None]
    T = np.gradient(P, axis=0)
    B = np.cross(P, T / np.linalg.norm(T, axis=1)[:, None])
    L = []
    for s in (1, -1):
        Q = P * R + s * 2.0 * B
        N = Q / np.linalg.norm(Q, axis=1)[:, None]
        L.append((N * R, N, 1.3))
    return draw_all(ball_body(), L, BALL_SCALE, out, base, 'the seam groove, 4 mm wide')


def fib_sphere(n):
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n)
    th = math.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)


def quartz_ball(profile, out, base):
    L = []
    for p in fib_sphere(252):
        u = np.cross(p, [0.3, 0.5, 0.81]); u /= np.linalg.norm(u)
        v = np.cross(p, u)
        L.append((np.array([p * 29.6 + 3.6 * (math.cos(a) * u + math.sin(a) * v) for a in np.linspace(0, 2 * math.pi, 7)]), p, 0.9))
    return draw_all(ball_body(), L, BALL_SCALE, out, base, 'six-sided quartz points all over (layout drawn approximately)')


def globe(out, base, geo):
    L = []
    for f in json.load(open(geo, encoding='utf-8'))['features']:
        geom = f['geometry']
        for poly in geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]:
            for ring in poly:
                lon, lat = np.radians(np.array(ring)).T
                N = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], 1)
                L.append((N * R, N, 1.0))
    return draw_all(ball_body(), L, BALL_SCALE, out, base, 'coastlines of the raised land',
                    {1: 'Front (north up)', 2: 'Back', 3: 'Left side', 4: 'Right side', 5: 'Top', 6: 'Bottom'})


def draw(no, out, base, profile, geo):
    if no == '10':
        return globe(out, base, geo)
    f = {'05': dragon, '06': jewelled, '09': quartz_point, '01': tennis, '08': quartz_ball}.get(no)
    return f(profile, out, base) if f else []
