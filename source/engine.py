"""Leaf-stroke engine: Hobby spline spine + swelling width -> compatible cubic outlines."""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d

SUB = 2      # outline pieces per spine segment
SMOOTH = 26  # units


def _rho(a, b):
    return (2 + np.sqrt(2) * (np.sin(a) - np.sin(b) / 16) * (np.sin(b) - np.sin(a) / 16)
            * (np.cos(a) - np.cos(b))) / (3 * (1 + .5 * (np.sqrt(5) - 1) * np.cos(a)
                                               + .5 * (3 - np.sqrt(5)) * np.cos(b)))


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def _hobby(z, d0, d1):
    n = len(z) - 1
    dz = np.diff(z)
    d, ang = np.abs(dz), np.angle(dz)
    psi = np.zeros(n + 1)
    for k in range(1, n):
        psi[k] = _wrap(ang[k] - ang[k - 1])
    A, b = np.zeros((n + 1, n + 1)), np.zeros(n + 1)
    if d0 is None:
        A[0, 0] = A[0, 1] = 1
        b[0] = -psi[1]
    else:
        A[0, 0] = 1
        b[0] = _wrap(d0 - ang[0])
    if d1 is None:
        A[n, n - 1] = A[n, n] = 1
    else:
        A[n, n] = 1
        b[n] = _wrap(d1 - ang[-1])
    for k in range(1, n):
        A[k, k - 1] = 1 / d[k - 1]
        A[k, k] = 2 / d[k - 1] + 2 / d[k]
        A[k, k + 1] = 1 / d[k]
        b[k] = -2 * psi[k] / d[k - 1] - psi[k + 1] / d[k]
    th = np.linalg.lstsq(A, b, rcond=None)[0]
    out = []
    for k in range(n):
        t, p = th[k], -psi[k + 1] - th[k + 1]
        out.append((z[k], z[k] + dz[k] * np.exp(1j * t) * _rho(t, p),
                    z[k + 1] - dz[k] * np.exp(-1j * p) * _rho(p, t), z[k + 1]))
    return out


def spine(nodes):
    """nodes: (x, y, width[, direction in degrees])"""
    z = [complex(n[0], n[1]) for n in nodes]
    dr = [np.radians(n[3]) if len(n) > 3 else None for n in nodes]
    segs, i = [], 0
    for j in range(1, len(z)):
        if dr[j] is not None or j == len(z) - 1:
            segs += _hobby(np.array(z[i:j + 1]), dr[i], dr[j])
            i = j
    return segs


def leaf(nodes, side):
    """side 'C': centred. 'L'/'R': nodes describe the calm outer edge and the
    whole width swells to the left / right of the direction of travel."""
    raw, nodes = nodes, [n for n in nodes if n[0] != 'w']
    segs = spine(nodes)
    T = np.linspace(0, 1, 41)

    def P(s, t):
        a, b, c, d = s
        return a*(1-t)**3 + 3*b*t*(1-t)**2 + 3*c*t*t*(1-t) + d*t**3

    def D(s, t):
        a, b, c, d = s
        return 3*(b-a)*(1-t)**2 + 6*(c-b)*t*(1-t) + 3*(d-c)*t*t

    cums = []
    L = 0
    lens = [0]
    for s in segs:
        sp = np.abs(D(s, T))
        c = np.concatenate([[0], np.cumsum((sp[1:] + sp[:-1]) / 2 * (T[1] - T[0]))])
        cums.append(L + c)
        L += c[-1]
        lens.append(L)
    keys, i = [], -1
    for n in raw:              # ('w', f, width): width key between two nodes
        if n[0] == 'w':
            keys.append((lens[i] + n[1] * (lens[i + 1] - lens[i]), n[2]))
        else:
            i += 1
            keys.append((lens[i], n[2]))
    # low-pass the width profile so the swelling edge has continuous curvature
    pch, m = PchipInterpolator(*zip(*keys)), 801
    u = np.linspace(0, L, m)
    y = gaussian_filter1d(np.pad(pch(u), m // 2, mode='reflect', reflect_type='odd'),
                          min(SMOOTH, L / 14) / (L / (m - 1)))[m // 2:-(m // 2)]
    W = CubicSpline(u, y)
    arc = [CubicSpline(T, c) for c in cums]
    kl, kr = {'C': (.5, .5), 'L': (1, 0), 'R': (0, 1)}[side]

    def off(i, t, k):
        s = segs[i]
        d = D(s, t)
        return P(s, t) + k * W(arc[i](t)) * 1j * d / abs(d)

    def edge(k):
        pcs = []
        for i in range(len(segs)):
            for j in range(SUB):
                a, b = j / SUB, (j + 1) / SUB
                e = 1e-3
                da = (off(i, a + e, k) - off(i, a, k)) / e
                db = (off(i, b, k) - off(i, b - e, k)) / e
                p, q = off(i, a, k), off(i, b, k)
                h = (b - a) / 3
                pcs.append((p, p + da * h, q - db * h, q))
        return pcs

    def cap(p, q, d):
        """round cap from p to q, bulging along direction d"""
        r = abs(q - p) / 2
        d = d * .45            # flattened, so tips stay crisp instead of ball-shaped
        m = (p + q) / 2 + d * r
        u = (q - p) / abs(q - p)
        c = .5523 * r
        return [(p, p + d * c, m - u * c, m), (m, m + u * c, q + d * c, q)]

    lft, rgt = edge(kl), edge(-kr)
    d1, d0 = D(segs[-1], 1), D(segs[0], 0)
    return (lft + cap(lft[-1][3], rgt[-1][3], d1 / abs(d1))
            + [s[::-1] for s in rgt[::-1]]
            + cap(rgt[0][0], lft[0][0], -d0 / abs(d0)))
