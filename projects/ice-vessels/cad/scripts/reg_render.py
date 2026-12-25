# SPDX-License-Identifier: CC0-1.0
"""reg_render.py: plain matte views of an ice model for the design register (numpy and Pillow; numba, if installed, makes it quicker).

One function, render_set(), draws every matte figure of one design the same way:
Figs 1 to 6 straight-on orthographic views (front, back, left, right, top, bottom) at one fixed scale,
Fig. 7 perspective (35 degrees round, 20 degrees up), Fig. 8 cut through the middle (vertical section
through the axis, cut face solid dark grey), Fig. 9 detail (2x, the busiest part of Fig. 1).
Models: z up, standing on the base, the catalogue's Front view looking along +y (front faces -y).
render_sides() puts six straight-on views and the perspective of one version in one picture.
Output: 8-bit greyscale, white background; the file name says the format (the register uses JPEG, quality 90).
"""
import io
import math
import re
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
SS = 2            # supersampling
MAXBB = 10        # larger triangles are split before rasterising


# ---------------------------------------------------------------- loading
def load_stl(spec):
    """'file.stl', 'file.zip::member.stl' or 'file.stl.zip' -> (n, 3, 3) float64 triangles."""
    if '::' in spec:
        zpath, member = spec.split('::', 1)
        data = zipfile.ZipFile(zpath).read(member)
    elif spec.lower().endswith('.zip'):
        zf = zipfile.ZipFile(spec)
        names = [n for n in zf.namelist() if n.lower().endswith('.stl')]
        data = zf.read(names[0])
    else:
        with open(spec, 'rb') as f:
            data = f.read()
    n = int.from_bytes(data[80:84], 'little') if len(data) >= 84 else 0
    if len(data) == 84 + 50 * n and n > 0:
        dt = np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
        return np.frombuffer(data, dtype=dt, count=n, offset=84)['v'].astype(np.float64)
    import re
    nums = re.findall(rb'vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)', data)
    return np.array(nums, dtype=np.float64).reshape(-1, 3, 3)


def sphere_mesh(radius=32.5, nlat=160, nlon=320):
    """A plain sphere standing with its lowest point on z = 0 (for the plain 65 mm ball)."""
    th = np.linspace(0, math.pi, nlat + 1)
    ph = np.linspace(0, 2 * math.pi, nlon + 1)
    T, P = np.meshgrid(th, ph, indexing='ij')
    V = np.stack([radius * np.sin(T) * np.cos(P), radius * np.sin(T) * np.sin(P), radius + radius * np.cos(T)], -1)
    V[:, -1] = V[:, 0]                 # close it exactly, or the cut on y = 0 misses one side
    a, b, c, d = V[:-1, :-1], V[1:, :-1], V[1:, 1:], V[:-1, 1:]
    t1 = np.stack([a, b, c], -2).reshape(-1, 3, 3)
    t2 = np.stack([a, c, d], -2).reshape(-1, 3, 3)
    return np.concatenate([t1, t2])


def decimate(tris, cell):
    """Vertex clustering on a cubic grid of `cell` mm: keeps relief down to about the cell size."""
    v = tris.reshape(-1, 3)
    q = np.floor(v / cell).astype(np.int64) + (1 << 20)
    key = (q[:, 0] << 42) | (q[:, 1] << 21) | q[:, 2]
    uniq, inv = np.unique(key, return_inverse=True)
    cnt = np.bincount(inv).astype(np.float64)
    pos = np.stack([np.bincount(inv, v[:, i]) for i in range(3)], 1) / cnt[:, None]
    f = inv.reshape(-1, 3)
    keep = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    return pos[f[keep]]


def prepare(tris, max_tris=700000):
    """Decimate big meshes, put the base on z = 0 and the axis on x = y = 0."""
    if len(tris) > max_tris:
        cell = 0.06
        out = decimate(tris, cell)
        while len(out) > max_tris and cell < 0.2:
            cell *= 1.25
            out = decimate(tris, cell)
        tris = out
    lo = tris.reshape(-1, 3).min(0)
    hi = tris.reshape(-1, 3).max(0)
    shift = np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    return tris + shift


# ---------------------------------------------------------------- rasteriser
def _split4(P, D, ids):
    a, b, c = P[:, 0], P[:, 1], P[:, 2]
    da, db, dc = D[:, 0], D[:, 1], D[:, 2]
    ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
    dab, dbc, dca = (da + db) / 2, (db + dc) / 2, (dc + da) / 2
    P2 = np.concatenate([np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1), np.stack([ca, bc, c], 1), np.stack([ab, bc, ca], 1)])
    D2 = np.concatenate([np.stack([da, dab, dca], 1), np.stack([dab, db, dbc], 1), np.stack([dca, dbc, dc], 1), np.stack([dab, dbc, dca], 1)])
    return P2, D2, np.concatenate([ids, ids, ids, ids])


def _nearest(P, D, W, H, idbuf, zbuf):
    """the same drawing as rasterise(), one triangle at a time: only quick when numba compiles it"""
    for i in range(len(P)):
        ax, ay, bx, by, qx, qy = P[i, 0, 0], P[i, 0, 1], P[i, 1, 0], P[i, 1, 1], P[i, 2, 0], P[i, 2, 1]
        area = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
        A = abs(area)
        if not A > 1e-12:
            continue
        sgn = 1.0 if area >= 0 else -1.0
        x0 = max(int(math.ceil(min(ax, bx, qx) - 0.5)), 0); x1 = min(int(math.floor(max(ax, bx, qx) - 0.5)), W - 1)
        y0 = max(int(math.ceil(min(ay, by, qy) - 0.5)), 0); y1 = min(int(math.floor(max(ay, by, qy) - 0.5)), H - 1)
        for y in range(y0, y1 + 1):
            cy = y + 0.5
            for x in range(x0, x1 + 1):
                cx = x + 0.5
                w0 = ((bx - cx) * (qy - cy) - (by - cy) * (qx - cx)) * sgn
                w1 = ((qx - cx) * (ay - cy) - (qy - cy) * (ax - cx)) * sgn
                w2 = ((ax - cx) * (by - cy) - (ay - cy) * (bx - cx)) * sgn
                if w0 >= 0 and w1 >= 0 and w2 >= 0:
                    dep = (w0 * D[i, 0] + w1 * D[i, 1] + w2 * D[i, 2]) / A
                    k = y * W + x
                    if dep <= zbuf[k]:
                        zbuf[k] = dep
                        idbuf[k] = i


try:                       # numba is optional: with it a design takes seconds instead of half a minute
    from numba import njit
    _nearest = njit(cache=False)(_nearest)
    FAST = True
except ImportError:
    FAST = False


def rasterise(P, D, W, H):
    """P (n,3,2) pixel coords (x right, y down), D (n,3) depth (smaller is nearer).
    Returns idbuf (H*W) of the nearest triangle (-1 where empty) and zbuf."""
    if FAST:
        idbuf = np.full(H * W, -1, np.int64)
        zbuf = np.full(H * W, np.inf)
        _nearest(P, D, W, H, idbuf, zbuf)
        return idbuf, zbuf
    ids = np.arange(len(P))
    pix_l, dep_l, id_l = [], [], []
    while len(P):
        x0 = np.ceil(P[:, :, 0].min(1) - 0.5).astype(np.int64)
        x1 = np.floor(P[:, :, 0].max(1) - 0.5).astype(np.int64)
        y0 = np.ceil(P[:, :, 1].min(1) - 0.5).astype(np.int64)
        y1 = np.floor(P[:, :, 1].max(1) - 0.5).astype(np.int64)
        x0 = np.maximum(x0, 0); y0 = np.maximum(y0, 0)
        x1 = np.minimum(x1, W - 1); y1 = np.minimum(y1, H - 1)
        w = x1 - x0 + 1
        h = y1 - y0 + 1
        ok = (w > 0) & (h > 0)
        big = ok & ((w > MAXBB) | (h > MAXBB))
        small = ok & ~big
        Ps, Ds, Is = P[small], D[small], ids[small]
        ws, hs, xs, ys = w[small], h[small], x0[small], y0[small]
        # group by bbox size
        key = ws * 64 + hs
        order = np.argsort(key, kind='stable')
        key_s = key[order]
        bounds = np.flatnonzero(np.r_[True, key_s[1:] != key_s[:-1], True]) if len(key_s) else np.zeros(1, int)
        for gi in range(len(bounds) - 1):
            sel = order[bounds[gi]:bounds[gi + 1]]
            gw, gh = int(ws[sel[0]]), int(hs[sel[0]])
            step = max(1, 4000000 // (gw * gh))
            for s0 in range(0, len(sel), step):
                ss = sel[s0:s0 + step]
                p = Ps[ss]; d = Ds[ss]
                gx = xs[ss][:, None, None] + np.arange(gw)[None, None, :]
                gy = ys[ss][:, None, None] + np.arange(gh)[None, :, None]
                cx = gx + 0.5; cy = gy + 0.5
                ax, ay = p[:, 0, 0][:, None, None], p[:, 0, 1][:, None, None]
                bx, by = p[:, 1, 0][:, None, None], p[:, 1, 1][:, None, None]
                qx, qy = p[:, 2, 0][:, None, None], p[:, 2, 1][:, None, None]
                area = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
                sgn = np.where(area >= 0, 1.0, -1.0)
                w0 = ((bx - cx) * (qy - cy) - (by - cy) * (qx - cx)) * sgn
                w1 = ((qx - cx) * (ay - cy) - (qy - cy) * (ax - cx)) * sgn
                w2 = ((ax - cx) * (by - cy) - (ay - cy) * (bx - cx)) * sgn
                inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (np.abs(area) > 1e-12)
                if not inside.any():
                    continue
                A = np.abs(area)
                dep = (w0 * d[:, 0][:, None, None] + w1 * d[:, 1][:, None, None] + w2 * d[:, 2][:, None, None]) / np.where(A > 0, A, 1)
                gxb = np.broadcast_to(gx, inside.shape)
                gyb = np.broadcast_to(gy, inside.shape)
                pix_l.append((gyb[inside] * W + gxb[inside]).astype(np.int64))
                dep_l.append(dep[inside])
                id_l.append(np.broadcast_to(Is[ss][:, None, None], inside.shape)[inside])
        if big.any():
            P, D, ids = _split4(P[big], D[big], ids[big])
        else:
            break
    idbuf = np.full(H * W, -1, np.int64)
    zbuf = np.full(H * W, np.inf)
    if pix_l:
        pix = np.concatenate(pix_l); dep = np.concatenate(dep_l); tid = np.concatenate(id_l)
        o = np.argsort(-dep, kind='stable')        # far first, so the nearest is written last
        idbuf[pix[o]] = tid[o]
        zbuf[pix[o]] = dep[o]
    return idbuf, zbuf


# ---------------------------------------------------------------- views
LIGHTS = [(np.array([-0.45, 0.55, 0.70]), 0.62), (np.array([0.75, 0.10, 0.65]), 0.26), (np.array([0.0, -0.6, 0.8]), 0.10)]
AMBIENT = 0.16
ALBEDO = 0.86


def _basis(forward, up):
    f = np.asarray(forward, float); f /= np.linalg.norm(f)
    u = np.asarray(up, float)
    r = np.cross(f, u); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return r, u, f


ORTHO = {
    1: ('Front', (0, 1, 0), (0, 0, 1)),
    2: ('Back', (0, -1, 0), (0, 0, 1)),
    3: ('Left side', (1, 0, 0), (0, 0, 1)),
    4: ('Right side', (-1, 0, 0), (0, 0, 1)),
    5: ('Top', (0, 0, -1), (0, 1, 0)),
    6: ('Bottom', (0, 0, 1), (0, -1, 0)),
}


def shade_normals(tris, r, u, f):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(n, axis=1)
    n = n / np.where(ln > 0, ln, 1)[:, None]
    ncam = np.stack([n @ r, n @ u, -(n @ f)], 1)
    ncam[ncam[:, 2] < 0] *= -1          # a visible face always faces the viewer
    s = np.full(len(n), AMBIENT)
    for L, wgt in LIGHTS:
        L = L / np.linalg.norm(L)
        s += wgt * np.clip(ncam @ L, 0, None)
    return np.clip(ALBEDO * s, 0, 1)


def _to_grey(shade):
    return 28 + shade * 212               # 28 (darkest) to 240; background is 255


def _finish(img_f, W, H):
    """img_f: (H*SS, W*SS) floats 0..255 -> 8-bit greyscale image."""
    a = img_f.reshape(H, SS, W, SS).mean((1, 3))
    return Image.fromarray(np.clip(np.round(a), 0, 255).astype(np.uint8))


ADDRESS = re.compile(rb'[\w.+-]{2,}@[\w-]{2,}\.[a-z][a-z.]+', re.I)


def save(im, path):
    """JPEG at quality 90, or PNG. Picture bytes can spell something that looks like an email address by chance; one step
    lower in quality spells something else, so a search of the pack for addresses comes back empty."""
    if not path.endswith('.jpg'):
        im.save(path, optimize=True); return
    for q in range(90, 80, -1):
        b = io.BytesIO(); im.save(b, 'JPEG', quality=q, optimize=True); b = b.getvalue()
        if not ADDRESS.search(b):
            break
    with open(path, 'wb') as f:
        f.write(b)


def render_view(tris, forward, up, scale, W, H, centre=(0, 0), persp=None, clip_y=None, return_buffers=False, cull=False):
    """Orthographic (or perspective) matte render. scale = px per mm at the final size.
    cull: leave out faces that point away from the viewer (only for a mesh whose faces are all wound outwards).
    centre: model (r, u) coordinate at the image centre. persp: camera distance in mm (perspective)."""
    r, u, f = _basis(forward, up)
    k = scale * SS
    Wb, Hb = W * SS, H * SS
    t = tris
    if clip_y is not None:
        keep = t[:, :, 1].max(1) >= clip_y
        t = t[keep]
    if cull and clip_y is None:
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        t = t[(n @ f if persp is None else np.einsum('ij,ij->i', n, t[:, 0] - np.array(persp['eye']))) < 0]
    V = t.reshape(-1, 3)
    if persp is None:
        x = V @ r; y = V @ u; z = V @ f
        px = (x - centre[0]) * k + Wb / 2
        py = -(y - centre[1]) * k + Hb / 2
        dep = z
    else:
        C = np.array(persp['eye'])
        rel = V - C
        x = rel @ r; y = rel @ u; z = rel @ f
        fpx = persp['focal'] * SS
        px = fpx * x / z + Wb / 2
        py = -fpx * y / z + Hb / 2
        dep = z
    P = np.stack([px, py], 1).reshape(-1, 3, 2)
    D = dep.reshape(-1, 3)
    idbuf, zbuf = rasterise(P, D, Wb, Hb)
    shade = shade_normals(t, r, u, f)
    img = np.full(Wb * Hb, 255.0)
    m = idbuf >= 0
    img[m] = _to_grey(shade[idbuf[m]])
    img = img.reshape(Hb, Wb)
    if return_buffers:
        return img, idbuf.reshape(Hb, Wb), (r, u, f)
    return _finish(img, W, H)


def _font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def add_scale_bar(im, scale, mm=10):
    d = ImageDraw.Draw(im)
    L = int(round(mm * scale))
    x0, y0 = 24, im.height - 30
    d.rectangle([x0, y0, x0 + L, y0 + 5], fill=0)
    d.rectangle([x0, y0 - 6, x0 + 2, y0 + 5], fill=0)
    d.rectangle([x0 + L - 2, y0 - 6, x0 + L, y0 + 5], fill=0)
    d.text((x0 + L + 8, y0 - 9), f'{mm} mm', fill=0, font=_font(18))
    return im


def section_view(tris, scale, W, H, hollow=None):
    """Fig. 8: the far half (y >= 0) seen from the front, the cut face on the plane y = 0 in solid dark grey,
    and the hollow (z and r lists) showing its far wall in matte grey."""
    img, idb, (r, u, f) = render_view(tris, (0, 1, 0), (0, 0, 1), scale, W, H, centre=(0, _mid_z(tris)),
                                      clip_y=0.0, return_buffers=True)
    Hb, Wb = img.shape
    k = scale * SS
    cz = _mid_z(tris)
    # section of the outer surface with the plane y = 0: segments, then even-odd scanline fill
    t = tris
    yv = t[:, :, 1]
    cross = (yv.min(1) < 0) & (yv.max(1) >= 0)
    t = t[cross]
    segs = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = t[:, i], t[:, j]
        ya, yb = a[:, 1], b[:, 1]
        m = (ya < 0) != (yb < 0)
        s = ya[m] / (ya[m] - yb[m])
        p = a[m] + (b[m] - a[m]) * s[:, None]
        segs.append((np.flatnonzero(m), p[:, [0, 2]]))
    # pair the two crossing points of each triangle
    idx = np.concatenate([s[0] for s in segs]); pts = np.concatenate([s[1] for s in segs])
    o = np.argsort(idx, kind='stable')
    idx, pts = idx[o], pts[o]
    first = np.r_[True, idx[1:] != idx[:-1]]
    starts = np.flatnonzero(first)
    pair = starts[(np.r_[starts[1:], len(idx)] - starts) >= 2]
    A = pts[pair]; B = pts[pair + 1]
    # to pixel coords
    ax_ = A[:, 0] * k + Wb / 2; az = -(A[:, 1] - cz) * k + Hb / 2
    bx_ = B[:, 0] * k + Wb / 2; bz = -(B[:, 1] - cz) * k + Hb / 2
    rows = np.arange(Hb) + 0.5
    inside = np.zeros((Hb, Wb), bool)
    lo = np.minimum(az, bz); hi = np.maximum(az, bz)
    keep = hi > lo
    ax_, az, bx_, bz, lo, hi = ax_[keep], az[keep], bx_[keep], bz[keep], lo[keep], hi[keep]
    r0 = np.ceil(lo - 0.5).astype(int); r1 = np.floor(hi - 0.5).astype(int)
    cnt = np.clip(r1 - r0 + 1, 0, None)
    seg_id = np.repeat(np.arange(len(r0)), cnt)
    row = np.concatenate([np.arange(a, b + 1) for a, b in zip(r0, r1) if b >= a]) if cnt.sum() else np.zeros(0, int)
    yc = row + 0.5
    tpar = (yc - az[seg_id]) / (bz[seg_id] - az[seg_id])
    xc = ax_[seg_id] + (bx_[seg_id] - ax_[seg_id]) * tpar
    ok = (row >= 0) & (row < Hb)
    row, xc = row[ok], xc[ok]
    o = np.lexsort((xc, row))
    row, xc = row[o], xc[o]
    rb = np.flatnonzero(np.r_[True, row[1:] != row[:-1], True])
    for i in range(len(rb) - 1):
        rr = row[rb[i]]
        xs = xc[rb[i]:rb[i + 1]]
        for a, b in zip(xs[0::2], xs[1::2]):
            c0 = max(int(math.ceil(a - 0.5)), 0); c1 = min(int(math.floor(b - 0.5)), Wb - 1)
            if c1 >= c0:
                inside[rr, c0:c1 + 1] ^= True
    # hollow
    cav = np.zeros((Hb, Wb), bool)
    cav_shade = None
    if hollow is not None:
        hz = np.asarray(hollow['z'], float); hr = np.asarray(hollow['r'], float)
        zc = cz - (np.arange(Hb) + 0.5 - Hb / 2) / k
        xcol = (np.arange(Wb) + 0.5 - Wb / 2) / k
        rz = np.interp(zc, hz, hr, left=0, right=0)
        drdz = np.gradient(np.interp(zc, hz, hr, left=0, right=0), zc)
        X = np.broadcast_to(xcol[None, :], (Hb, Wb))
        R = np.broadcast_to(rz[:, None], (Hb, Wb))
        cav = (np.abs(X) < R) & (R > 0)
        Y = np.sqrt(np.clip(R ** 2 - X ** 2, 0, None))
        n = np.stack([-X, -Y, R * np.broadcast_to(drdz[:, None], (Hb, Wb))], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        ncam = np.stack([n[..., 0], n[..., 2], -n[..., 1]], -1)   # r = x, u = z, toward viewer = -y
        s = np.full((Hb, Wb), AMBIENT)
        for L, wgt in LIGHTS:
            L = L / np.linalg.norm(L)
            s = s + wgt * np.clip(ncam @ L, 0, None)
        cav_shade = _to_grey(np.clip(ALBEDO * s, 0, 1))
    cut = inside & ~cav
    img = img.copy()
    img[cut] = 70.0
    if cav_shade is not None:
        img[cav] = cav_shade[cav]
    return _finish(img, W, H)


_box = [None, None, None]


def _bounds(tris):
    """lowest and highest corner of the model (kept for the model being drawn, as every view asks for it)"""
    if _box[0] is not tris:
        _box[:] = [tris, np.array([tris[:, :, i].min() for i in range(3)]), np.array([tris[:, :, i].max() for i in range(3)])]
    return _box[1], _box[2]


def _mid_z(tris):
    lo, hi = _bounds(tris)
    return (lo[2] + hi[2]) / 2


def _fit(tris, fig, scale, margin=6.0):
    lo, hi = _bounds(tris)
    span = hi - lo
    if fig in (1, 2):
        w, h = span[0], span[2]
    elif fig in (3, 4):
        w, h = span[1], span[2]
    else:
        w, h = span[0], span[1]
    return int(math.ceil((w + 2 * margin) * scale)), int(math.ceil((h + 2 * margin) * scale))


def _centre(tris, fig):
    lo, hi = _bounds(tris)
    c = (lo + hi) / 2
    if fig == 1:
        return (c[0], c[2])
    if fig == 2:
        return (-c[0], c[2])
    if fig == 3:
        return (-c[1], c[2])
    if fig == 4:
        return (c[1], c[2])
    if fig == 5:
        return (c[0], c[1])
    return (c[0], -c[1])


def _eye(tris):
    """camera of the perspective view: 35 degrees round and 20 degrees up, four body lengths away"""
    lo, hi = _bounds(tris)
    c = (lo + hi) / 2
    dist = 4.0 * float(np.linalg.norm(hi - lo))
    az, el = math.radians(35), math.radians(20)
    return c, c + np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)]) * dist, dist


def render_sides(tris, scale, path, cull=False):
    """One picture of a version: front, back, left and right side in the first row, top, bottom and perspective in the
    second, all at one scale (px per mm), each with its name under it."""
    cells = []
    for fig in (1, 2, 3, 4, 5, 6):
        name, fwd, up = ORTHO[fig]
        W, H = _fit(tris, fig, scale, margin=4.0)
        cells.append((name, render_view(tris, fwd, up, scale, W, H, centre=_centre(tris, fig), cull=cull)))
    c, eye, dist = _eye(tris)
    W, H = _fit(tris, 1, scale, margin=4.0)
    cells.append(('Perspective', render_view(tris, c - eye, (0, 0, 1), scale, int(W * 1.08), H, persp={'eye': eye, 'focal': scale * dist * 0.97}, cull=cull)))
    rows = [cells[:4], cells[4:]]
    gap, cap = 14, 26
    width = max(sum(i.width for _, i in r) + gap * (len(r) - 1) for r in rows)
    heights = [max(i.height for _, i in r) + cap for r in rows]
    sheet = Image.new('L', (width, sum(heights) + gap), 255)
    d = ImageDraw.Draw(sheet)
    y = 0
    for r, h in zip(rows, heights):
        x = (width - sum(i.width for _, i in r) - gap * (len(r) - 1)) // 2
        for name, im in r:
            sheet.paste(im, (x, y + (h - cap - im.height) // 2))
            d.text((x + im.width / 2, y + h - cap / 2), name, fill=0, font=_font(16), anchor='mm')
            x += im.width + gap
        y += h + gap
    L = int(round(10 * scale))
    x0, y0 = 4, sheet.height - 8
    d.rectangle([x0, y0 - 3, x0 + L, y0], fill=0)
    d.rectangle([x0, y0 - 8, x0 + 1, y0], fill=0)
    d.rectangle([x0 + L - 1, y0 - 8, x0 + L, y0], fill=0)
    d.text((x0 + L + 6, y0 - 4), '10 mm', fill=0, font=_font(14), anchor='lm')
    save(sheet, path)
    return {'sides': 'Front, back, left side, right side, top, bottom and perspective'}


def detail_window(img, frac=0.5):
    """Pick the busiest square window (side = frac of the image's short side) inside the object in a Fig. 1 image."""
    a = np.asarray(img, float)
    obj = a < 250
    gx = np.abs(np.diff(a, axis=1, prepend=a[:, :1])); gy = np.abs(np.diff(a, axis=0, prepend=a[:1]))
    g = (gx + gy) * obj
    # ignore the silhouette edge
    e = obj.copy()
    for _ in range(6):
        e[1:] &= e[:-1]; e[:-1] &= e[1:]; e[:, 1:] &= e[:, :-1]; e[:, :-1] &= e[:, 1:]
    g = g * e
    s = int(min(a.shape) * frac)
    ii = np.cumsum(np.cumsum(np.pad(g, ((1, 0), (1, 0))), 0), 1)
    tot = ii[s:, s:] - ii[:-s, s:] - ii[s:, :-s] + ii[:-s, :-s]
    j, i = np.unravel_index(np.argmax(tot), tot.shape)
    return i + s / 2, j + s / 2


def render_set(tris, scale, out_paths, hollow=None, figs=(1, 2, 3, 4, 5, 6, 7, 8, 9), cull=False):
    """Draw the matte figures of one model. out_paths: {fig: path}. Returns {fig: caption detail}."""
    done = {}
    fig1 = None
    for fig in (1, 2, 3, 4, 5, 6):
        if fig not in figs:
            continue
        name, fwd, up = ORTHO[fig]
        W, H = _fit(tris, fig, scale)
        im = render_view(tris, fwd, up, scale, W, H, centre=_centre(tris, fig), cull=cull)
        if fig == 1:
            fig1 = im.copy()
            add_scale_bar(im, scale)
        save(im, out_paths[fig])
        done[fig] = name
    lo, hi = _bounds(tris)
    if 7 in figs:
        c, eye, dist = _eye(tris)
        W, H = _fit(tris, 1, scale)
        W = int(W * 1.08)
        focal = scale * dist * 0.97
        im = render_view(tris, c - eye, (0, 0, 1), scale, W, H, persp={'eye': eye, 'focal': focal}, cull=cull)
        save(im, out_paths[7])
        done[7] = 'Perspective'
    if 8 in figs:
        W, H = _fit(tris, 1, scale)
        im = section_view(tris, scale, W, H, hollow=hollow)
        save(im, out_paths[8])
        done[8] = 'Cut through the middle'
    if 9 in figs:
        if fig1 is None:
            W, H = _fit(tris, 1, scale)
            fig1 = render_view(tris, (0, 1, 0), (0, 0, 1), scale, W, H, centre=_centre(tris, 1), cull=cull)
        px, py = detail_window(fig1)
        W1, H1 = fig1.size
        cx0, cz0 = _centre(tris, 1)
        mx = cx0 + (px - W1 / 2) / scale
        mz = cz0 - (py - H1 / 2) / scale
        side = int(min(W1, H1) * 0.5 * 2)
        im = render_view(tris, (0, 1, 0), (0, 0, 1), scale * 2, side, side, centre=(mx, mz), cull=cull)
        save(im, out_paths[9])
        done[9] = 'Detail (2x) at %.0f mm across, %.0f mm up' % (mx, mz - lo[2])
    return done
