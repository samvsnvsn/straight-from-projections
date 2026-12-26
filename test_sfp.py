"""made-up helical scans with known densities: position, density at every radius, both sides of the axis, any pitch, and a mesh with a hole   python test_sfp.py"""
import numpy as np, torch, sfp


class Fake:
    """photographs computed from plain geometry, not with the program's own formulas for angle and height"""
    rows, cols, per_turn, pixel, sign, middle = 96, 256, 720, .01, 1, 0.
    def __init__(s, balls, axis, pitch=80, turns=4, angle0=17.):
        s.balls, s.axis, s.turns, s.angle0, s.n = balls, axis, turns, angle0, turns * s.per_turn; s.z0, s.z1 = -pitch * turns / 2 * s.pixel, pitch * turns / 2 * s.pixel; i = np.arange(s.n); s.true_angle = angle0 + i / 2.; s.true_height = (i + .5) * pitch / 720 - pitch * turns / 2
    angle = sfp.Scan.angle; height = sfp.Scan.height
    def fields(s): return [torch.full((s.rows, s.cols), v, device=sfp.DEV) for v in (100., 60000., 0.)]
    def frame(s, kind, i, r0, r1):
        t = np.deg2rad(s.true_angle[i]); r, u = np.mgrid[r0:r1, 0:s.cols].astype(float); P = np.zeros(r.shape)
        for (z, y, x), a, d, tall in s.balls: h = (r - 47.5 + s.true_height[i] - z) * (not tall); w = u - s.axis - (x * np.cos(t) + y * np.sin(t)); P += d * 2 * np.sqrt(np.maximum(a * a - h * h - w * w, 0))
        return (100 + 59900 * np.exp(-P)).round().astype('<u2')


def look(s, points, **more):
    v, c = sfp.build(s, np.array(points, float), {**dict(axis=s.axis, mirror=1, turn=0., z=0., cy=0., cx=0., up=1), **more}, phase=0.); return v, c


def test():
    A = [((0., 0., 40.), 9., .02, False), ((6., -55., -20.), 7., .03, False), ((-9., 30., 70.), 8., .025, False)]
    for axis in (170., 84.6):                                                                  # the axis right and left of the middle
        s = Fake(A, axis); v, c = look(s, [b[0] for b in A] + [(0, 0, 0), (3, 60, -50)]); assert (abs(c - 1) < .01).all(), c
        for k, (_, _, d, _) in enumerate(A): assert (abs(v[:, k] / d - 1) < .05).all(), (axis, k, v[:, k], d)
        assert abs(v[:, 3:]).max() < .0015, v[:, 3:]; assert look(s, [A[0][0]], mirror=-1)[0].mean() < .3 * .02
        for x in (0., 40., 84., 100., 135., 150.):                                             # the same rod at every radius, also where only one of two opposite views exists
            v = look(Fake([((0., 0., x), 9., .02, True)], axis), [(0., 0., x)])[0]; assert (abs(v / .02 - 1) < .03).all(), (axis, x, v)
        v = look(Fake([((0., 0., 0.), 120., .004, True)], axis), [(0., 0., 0.), (0., 60., 0.), (0., 0., 100.)])[0]; assert (abs(v / .004 - 1) < .03).all(), (axis, v)       # wider than the short side of the picture
    for pitch in (40, 63, 80, 94): v, c = look(Fake(A[:1], 170., pitch, 8), [A[0][0]]); assert (abs(v / .02 - 1) < .05).all() and abs(c - 1).max() < .01, (pitch, v, c)
    assert look(Fake(A[:1], 170.), [(-158., 0., 40.)])[1][0] < .9                               # at the end of the helix a part of the turn is missing, and the program says so
    y, x = np.mgrid[0:60, 0:90]; p = np.stack([10. + y * 0, 100. + y * 20., 50. + x * 20.], -1); p[:, 10] = np.nan; P, n, m = sfp.dense(p, (20., 20.), 400, 600, 100, 500); assert m.any() and not m.all() and (abs(n[m] - [n[m][0, 0], 0, 0]) < 1e-6).all() and abs(n[m][0, 0]) > .999      # a hole does not bend the normals beside it
    assert np.allclose(P[m][:, 1:], (np.stack(np.mgrid[400:600, 100:500], -1) + [100, 50])[m]); print('ok')


if __name__ == '__main__': test()
