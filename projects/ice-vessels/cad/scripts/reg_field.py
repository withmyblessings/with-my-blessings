# SPDX-License-Identifier: CC0-1.0
"""reg_field.py: the ice shape of a concept design as triangles, from its relief data (numpy only).

Every concept is a relief on the plain 65 mm egg or ball: a grid of depths in mm, 1400 rows from the edge of the base
flat (row 0) to the tip, by 2800 columns round the axis, with the front in the middle column. Positive depths are carved
into the ice, negative ones stand out of it, both along the normal of the plain outline.
A relief file is a .npy grid named <design>__egg.npy or <design>__ball.npy. A version on an outline of its own has that
outline beside it, as <design>__egg.json.
"""
import json
import math
import os

import numpy as np


def outline(shape, profile=None):
    """(t, z, r) of the plain outline from the edge of the base flat to the tip; t runs from 0 to 1 along the surface."""
    if shape == 'ball':
        ball, flat = 32.5, 10.0
        th = np.linspace(math.asin(flat / ball), math.pi, 1441)
        z = math.sqrt(ball ** 2 - flat ** 2) - ball * np.cos(th)
        r = ball * np.sin(th)
        r[-1] = 0.0
    else:
        with open(profile, encoding='utf-8') as f:
            p = json.load(f)
        z, r = np.array(p['z'], float), np.array(p['r'], float)
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(z), np.diff(r)))])
    return s / s[-1], z, r


def lookup(D, t, phi):
    """bilinear depth at t (0 to 1) and phi (-pi to pi, 0 is the front)"""
    nt, npt = D.shape
    x = np.clip(t * nt - 0.5, 0, nt - 1.001)
    y = (phi + np.pi) / (2 * np.pi) * npt - 0.5
    i = np.floor(x).astype(np.int32); fx = x - i
    j = np.floor(y).astype(np.int32); fy = y - j
    j0 = j % npt; j1 = (j + 1) % npt
    return (D[i, j0] * (1 - fy) + D[i, j1] * fy) * (1 - fx) + (D[i + 1, j0] * (1 - fy) + D[i + 1, j1] * fy) * fx


def mesh(path, profile=None, rows=900, cols=1500):
    """triangles (n, 3, 3), z up, standing on the base, front facing -y, every face wound outwards"""
    D = np.load(path).astype(np.float64)
    shape = 'ball' if os.path.basename(path).endswith('__ball.npy') else 'egg'
    own = path[:-4] + '.json'                        # a version drawn on an outline of its own has it beside its grid
    ot, oz, or_ = outline(shape, own if os.path.exists(own) else profile)
    t = np.linspace(0, 1, rows + 1)
    ph = np.linspace(-np.pi, np.pi, cols, endpoint=False)
    z = np.interp(t, ot, oz); r = np.interp(t, ot, or_)
    dz = np.gradient(z, t); dr = np.gradient(r, t); ln = np.hypot(dz, dr)
    nr, nz = dz / ln, -dr / ln                       # outward normal of the outline in the (r, z) plane
    T, P = np.meshgrid(t, ph, indexing='ij')
    d = lookup(D, T, P)
    d[-1] = d[-1].mean()
    rho = np.maximum(r[:, None] - nr[:, None] * d, 0)
    zz = z[:, None] - nz[:, None] * d
    zz -= min(0.0, float(zz.min()))
    zz[0][zz[0] < 0.35] = 0.0                        # the base is level; the grid starts at its edge
    V = np.stack([rho * np.sin(P), -rho * np.cos(P), zz], -1)
    W = np.roll(V, -1, axis=1)
    a, b, c, e = V[:-1], W[:-1], W[1:], V[1:]
    mid = np.zeros_like(V[0]); mid[:, 2] = V[0, :, 2].mean()
    return np.concatenate([np.stack([a, b, c], -2).reshape(-1, 3, 3), np.stack([a, c, e], -2).reshape(-1, 3, 3),
                           np.stack([mid, W[0], V[0]], -2)])
