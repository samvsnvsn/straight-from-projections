"""Where does the old 9 um volume of a scroll differ from the new one (vctomo-pag1000, December 2026)?  Block by block, by distance from the rotation axis. No labels, no ink model.

  python compare_volumes.py SCROLL OUT.json [--blocks 240] [--jobs 6]        measure one scroll (some 5 GB of reading, a few minutes)
  python compare_volumes.py --table OUT.json ..                              the table of the README
  python compare_volumes.py --figure PICTURE.png OUT.json ..                 its picture (needs matplotlib)

Blocks of 128 voxels inside the papyrus are drawn evenly over the distance from the axis. The new volume is laid on them (a straight line along z for the whole scroll, then each block to a part of a
voxel), and the two are compared by size of detail: r8_12 is their correlation in details of 8 to 12 voxels, p8_12 the strength of those details in the old volume over that in the new one.
Every scan is made of a half-scan around the axis (HA) and a ring outside it (TA). From which radius on the ring takes part is read from the headers of the raw projections.

Needs numpy, urllib3, h5py and vc-delta3d (the codec of the new volumes); torch only because sfp.py is imported for reading the headers."""
import argparse, json, re, threading
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
import numpy as np, urllib3

S3 = 'https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/'
OLD = dict(PHerc0125='20250821151825', PHerc0139='20250728140407', PHerc0191='20250821151635', PHerc0211='20250821151803', PHerc0257='20250821151750', PHerc0268='20251110183117',
           PHerc0358='20250821151737', PHerc0813='20250821151723', PHerc0814='20250804134230', PHerc1203='20250820131727', PHerc1218='20250521120456', PHerc1447='20250521151220')
BANDS = [(4, 6), (6, 8), (8, 12), (12, 16), (16, 24), (24, 40)]          # sizes of detail, voxels
B = 128
WEB = {}


def connect():                                                             # threads and connections do not live through a fork: every process makes its own
    WEB.update(pool=urllib3.PoolManager(maxsize=16, retries=urllib3.Retry(5, backoff_factor=.5)), hands=ThreadPoolExecutor(8))


def get(key, span=None):
    r = WEB['pool'].request('GET', S3 + key, headers={'Range': f'bytes={span}'} if span else {})
    if r.status in (403, 404): return None
    if r.status not in (200, 206): raise OSError(f'{r.status} for {key}')
    return r.data


def folders(prefix): return re.findall(r'<Prefix>([^<]+/)</Prefix>', get(f'?list-type=2&prefix={prefix}&delimiter=/').decode().split('<CommonPrefixes>', 1)[-1])


class Volume:
    def box(self, lo, size):
        lo = np.asarray(lo); out = np.zeros((size,) * 3, 'u1'); c = self.c; K = [lo // c + k for k in np.ndindex(*((lo + size - 1) // c - lo // c + 1))]
        for k, v in zip(K, WEB['hands'].map(self.piece, K)):
            if v is None: continue
            o = k * c; a, b = np.maximum(lo, o), np.minimum(lo + size, o + c); out[tuple(slice(*q) for q in zip(a - lo, b - lo))] = v[tuple(slice(*q) for q in zip(a - o, b - o))]
        return out


class Old(Volume):                                                         # Zarr 2, plain chunks
    def __init__(self, key, level): self.key = f'{key}/{level}'; z = json.loads(get(self.key + '/.zarray')); self.shape, self.c, self.sep = np.array(z['shape']), z['chunks'][0], z.get('dimension_separator', '.'); assert z['compressor'] is None
    def piece(self, k): b = get(self.key + '/' + self.sep.join(str(int(a)) for a in k)) if min(k) >= 0 else None; return None if b is None else np.frombuffer(b, 'u1').reshape((self.c,) * 3)


class New(Volume):                                                         # Zarr 3, shards with an index at the end, codec vc-delta3d
    def __init__(self, key, level): self.key = f'{key}/{level}'; z = json.loads(get(self.key + '/zarr.json')); self.shape = np.array(z['shape']); self.c = z['codecs'][0]['configuration']['chunk_shape'][0]; self.n = z['chunk_grid']['configuration']['chunk_shape'][0] // self.c; self.index, self.lock = {}, threading.Lock()
    def piece(self, k):
        import vc_delta3d
        if min(k) < 0: return None
        s = tuple(int(a) // self.n for a in k); key = f'{self.key}/c/{s[0]}/{s[1]}/{s[2]}'
        with self.lock:
            if s not in self.index: size = self.n ** 3 * 16 + 4; d = get(key, f'-{size}'); self.index[s] = None if d is None else np.frombuffer(d[-size:-4], '<u8').reshape((self.n,) * 3 + (2,))
        if self.index[s] is None: return None
        at, size = (int(a) for a in self.index[s][tuple(int(a) % self.n for a in k)]); return None if at == 2 ** 64 - 1 else np.frombuffer(vc_delta3d.decompress(get(key, f'{at}-{at + size - 1}'), self.c ** 3), 'u1').reshape((self.c,) * 3)


def spectrum(v): w = np.hanning(B).astype('f4'); return np.fft.rfftn((v.astype('f4') - v.mean()) * w[:, None, None] * w[None, :, None] * w[None, None, :])
FZ, FY, FX = np.fft.fftfreq(B)[:, None, None], np.fft.fftfreq(B)[None, :, None], np.fft.rfftfreq(B)[None, None, :]; F = np.sqrt(FZ ** 2 + FY ** 2 + FX ** 2); W = np.where((FX == 0) | (FX == .5), 1, 2) * np.ones_like(F)


def shift(P, Q, reach=B // 2):
    """d with q(x + d) = p(x), to a part of a voxel, by phase correlation of coarse detail"""
    X = Q * np.conj(P); X /= np.maximum(abs(X), 1e-9); x = np.fft.irfftn(X * np.exp(-F ** 2 / .15 ** 2), s=(B, B, B), axes=(0, 1, 2)); i = np.minimum(np.arange(B), B - np.arange(B)) <= reach
    k = np.array(np.unravel_index(np.where(i[:, None, None] & i[None, :, None] & i[None, None, :], x, -9).argmax(), x.shape)); d = []
    for a in range(3): u = [x[tuple((k + np.eye(3, dtype=int)[a] * j) % B)] for j in (-1, 0, 1)]; d.append((k[a] + B // 2) % B - B // 2 + (u[0] - u[2]) / (2 * (u[0] - 2 * u[1] + u[2]) + 1e-12))
    return np.array(d)


def start(old, new, line): connect(); WEB.update(old=Old(old, 0), new=New(new, 0), line=line)
def block(c):
    old, new = WEB['old'], WEB['new']; lo = np.array(c) * B; a = old.box(lo, B)
    if a.std() < 12 or (a > 0).mean() < .99: return None                   # air, or the edge of the mask
    s = np.round([np.polyval(p, lo[0] + B / 2) for p in WEB['line']]).astype(int); b = new.box(lo + s, B)
    if (b > 0).mean() < .99: return None
    P, Q = spectrum(a), spectrum(b); d = shift(P, Q, 16); Q = Q * np.exp(2j * np.pi * (FZ * d[0] + FY * d[1] + FX * d[2])); mid = lo + B // 2
    r = dict(z=int(mid[0]), y=int(mid[1]), x=int(mid[2]), radius=round(float(np.hypot(mid[1] - old.shape[1] / 2, mid[2] - old.shape[2] / 2)), 1), shift=[round(float(v), 2) for v in s + d])
    for p, q in BANDS: m = (F <= 1 / p) & (F > 1 / q); u, v = (W * abs(P) ** 2)[m].sum(), (W * abs(Q) ** 2)[m].sum(); r[f'r{p}_{q}'] = round(float((W * (P * np.conj(Q)).real)[m].sum() / np.sqrt(u * v)), 5); r[f'p{p}_{q}'] = round(float(np.sqrt(u / v)), 3)
    return r


def rings(scroll):
    """from which radius to which each half-scan sees the scroll: half the detector on either side of its middle, which stands off the axis"""
    import h5py; from sfp import Remote; out = []
    for ring in [r for run in folders(f'{scroll}/projections/') for r in folders(run)]:
        base = folders(ring)[0]; name = base.rstrip('/').rsplit('/', 1)[-1]; m = h5py.File(Remote(f'{base}{name}.h5'), 'r'); pixel = float(m['1.1/instrument/mrtomo_config/sample_pixel_size'][()]) * 1e-3; best = None
        for k in m:
            if 'instrument/positioners_start/yrot' not in m[k]: continue
            for v in m[k]['instrument'].values():
                if hasattr(v, 'keys') and 'data' in v and getattr(v['data'], 'ndim', 0) == 3 and (best is None or v['data'].shape[0] > best[1]): best = abs(float(m[k]['instrument/positioners_start/yrot'][()])) / pixel, v['data'].shape[0], v['data'].shape[2]
        off, n, w = best; out.append(dict(ring=ring.rstrip('/').rsplit('/', 1)[-1], scan=name, sees_from=round(max(0, off - w / 2)), sees_to=round(off + w / 2)))
    return out


def measure(scroll, out, blocks, jobs):
    connect(); keys = [k.rstrip('/') for k in folders(f'{scroll}/volumes/')]; old = next(k for k in keys if OLD[scroll] in k and k.endswith('masked.zarr')); new = sorted(k for k in keys if 'vctomo-pag1000' in k and k.endswith('.vcd3d.zarr'))[-1]; a, b = Old(old, 2), New(new, 2); full = Old(old, 0).shape; Z, D = [], []
    print(scroll, old, new, sep='\n  ', flush=True)
    for f in np.linspace(.08, .92, 9):                                     # how the new volume lies on the old one: blocks of the volumes at a quarter of the size
        for dy, dx in ((0, 0), (.12, 0), (0, -.12)):
            c = (np.array([f, .5 + dy, .5 + dx]) * a.shape).astype(int) - B // 2; p, q = a.box(c, B), b.box(c, B)
            if p.std() > 8 and q.std() > 4: Z.append((c[0] + B // 2) * 4); D.append(shift(spectrum(p), spectrum(q)) * 4)
    Z, D, line = np.array(Z), np.array(D), []
    for k in range(3):
        good = np.ones(len(Z), bool)
        for _ in range(6): p = np.polyfit(Z[good], D[good, k], 1); e = abs(np.polyval(p, Z) - D[:, k]); good = e < max(2.5 * np.median(e), 3)
        line.append(p.tolist()); print(f'  along {"zyx"[k]}: {np.polyval(p, full[0] / 2):+.1f} voxels in the middle, {p[0] * 1000:+.3f} for every 1,000 in height ({good.sum()} of {len(Z)} places, {np.median(e[good]):.2f} left over)', flush=True)
    g = np.random.default_rng(0); R, seen, T = full[1] / 2, [], []
    while len(seen) < blocks * 6:
        r, t, z = g.uniform(0, R * .98), g.uniform(0, 2 * np.pi), g.uniform(.05, .95) * full[0]; c = int(z // B), int((R + r * np.sin(t)) // B), int((full[2] / 2 + r * np.cos(t)) // B)
        if c not in seen: seen.append(c)
    with Pool(jobs, start, (old, new, line)) as P:
        for t in P.imap_unordered(block, seen, chunksize=2):
            if t: T.append(t)
            if len(T) >= blocks: P.terminate(); break
    json.dump(dict(scroll=scroll, old=old, new=new, shape=full.tolist(), line=line, rings=rings(scroll), blocks=T), open(out, 'w')); table([out])


def split(d, band='r8_12'):
    """distance from the axis, share of the detail that the two volumes do not have in common, how far each block lies from its place, and where the outer half-scan begins"""
    B = d['blocks']; r, z, S = (np.array([b[k] for b in B]) for k in ('radius', 'z', 'shift')); ring = min(q['sees_from'] for q in d['rings'] if q['ring'].startswith('TA')); inside, outside = r < ring - B_, r > ring + B_
    for k in range(3):                                                     # the place: a straight line along z through the blocks of the inner half-scan
        good = inside.copy()
        for _ in range(6): p = np.polyfit(z[good], S[good, k], 1); e = abs(S[:, k] - np.polyval(p, z)); good = inside & (e < max(3 * np.median(e[good]), .15))
        S[:, k] -= np.polyval(p, z)
    return r, 1 - np.array([b[band] for b in B]), np.linalg.norm(S, axis=1), ring, inside, outside


B_ = B / 2 ** .5                                                           # half a block, across


def table(files):
    print('| scroll | the outer half-scan begins at | the volumes differ inside | and outside | the outer part is out of place by |\n|---|---|---|---|---|')
    for d in (json.load(open(f)) for f in files):
        r, y, off, ring, i, o = split(d)
        print(f"| PHerc. {int(d['scroll'][5:])} | {ring:,} | {100 * np.median(y[i]):.1f} % ({i.sum()} blocks) | {100 * np.median(y[o]):.1f} % ({o.sum()}) | {np.median(off[o]):.1f} voxels |")


def figure(out, files):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#cccccc', 'xtick.color': '#666666', 'ytick.color': '#666666'})
    n = len(files); rows = -(-n // 4); fig, axes = plt.subplots(rows, 4, figsize=(12.2, 2.3 * rows + .4), sharex=True, sharey=True, squeeze=False)
    for a, f in zip(axes.ravel(), files):
        d = json.load(open(f)); r, y, off, ring, i, o = split(d); a.scatter(r, np.clip(100 * y, .05, 60), s=6, color='#257de0', alpha=.45, linewidths=0); a.set(yscale='log', ylim=(.05, 60), xlim=(0, 4400)); a.minorticks_off()
        a.set_title(f"PHerc. {int(d['scroll'][5:])}" + (' (our own rebuild)' if d['new'] == 'own' else ''), loc='left', color='#191919', fontsize=10.5); a.axvline(ring, color='#999999', lw=1); a.text(ring + 70, 36, f'{ring:,}', color='#666666', fontsize=8.5, va='center', bbox=dict(fc='white', ec='none', pad=1, alpha=.8))
        a.grid(axis='y', color='#eeeeee', lw=.8); a.set_axisbelow(True); a.spines[['top', 'right']].set_visible(False); a.set_yticks([.1, 1, 10], ['0.1 %', '1 %', '10 %']); a.set_xticks([0, 1000, 2000, 3000, 4000], ['0', '1,000', '2,000', '3,000', '4,000'])
    for a in axes.ravel()[n:]: a.axis('off')
    for a in axes.ravel()[max(0, n - 4):n]: a.set_xlabel('voxels from the rotation axis', color='#666666'); a.tick_params(labelbottom=True)
    fig.tight_layout(); fig.savefig(out, dpi=140, facecolor='white')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('names', nargs='+'); p.add_argument('--table', action='store_true'); p.add_argument('--figure', metavar='PICTURE.png'); p.add_argument('--blocks', type=int, default=240); p.add_argument('--jobs', type=int, default=6); a = p.parse_args()
    if a.table: table(a.names)
    elif a.figure: figure(a.figure, a.names)
    elif len(a.names) == 2 and a.names[0] in OLD: measure(*a.names, a.blocks, a.jobs)
    else: p.error('SCROLL OUT.json, where SCROLL is one of ' + ' '.join(sorted(OLD)))
