"""Straight from the projections: any traced sheet of a Vesuvius Challenge scroll, rebuilt from the raw ESRF BM18 photographs without downloading them.

The raw projections of the 9 um scrolls are public (about 2.4 TB a scroll). A frame is stored uncompressed at a known place of its file, so the few rows of pixels
that look at a piece of papyrus can be fetched with HTTP range requests, filtered, and back-projected onto the points of a tifxyz mesh. Nothing is written to disk but the result.

  python sfp.py scan   SCROLL                          what the scan is: turns, angles, heights, detector            -> work/SCROLL/scan.json
  python sfp.py flats  SCROLL                          dark and flat field, and the fixed pattern of the detector    -> work/SCROLL/*.npy
  python sfp.py align  SCROLL                          the geometry, found against the published volume              -> work/SCROLL/geometry.json
  python sfp.py sheet  SCROLL MESH R0 R1 C0 C1 OUT [MESH R0 R1 C0 C1 OUT ..] [--phase 5]
                                                       layers along a tifxyz mesh (folder or address; rows R0..R1, columns C0..C1 in voxels of the flattened sheet), once from the even and once
                                                       from the odd photographs  -> OUT.npz, OUT.zarr. Several sheets at one height share the photographs: give them in one call

Two halves of the photographs share the papyrus but not the noise: what shows in both is not noise (it can still be an error the halves share)."""
import json, os, queue, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, torch, urllib3

S3 = 'https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/'
WORK = os.environ.get('SFP_WORK', 'work'); DEV = os.environ.get('SFP_DEVICE', 'cuda' if torch.cuda.is_available() else 'cpu')
POOL = urllib3.PoolManager(maxsize=96, timeout=urllib3.Timeout(connect=15, read=60), retries=urllib3.Retry(8, backoff_factor=.3, status_forcelist=(429, 500, 502, 503, 504))); HANDS = ThreadPoolExecutor(int(os.environ.get('SFP_THREADS', 64)))


# ---------------------------------------------------------------- the public bucket
def get(key, lo=None, hi=None):
    h = {'Range': f'bytes={lo}-{hi - 1}'} if lo is not None else {}
    r = POOL.request('GET', S3 + key, headers=h)
    if r.status != (200 if lo is None else 206): raise OSError(f'{r.status} for {key}')
    if lo is not None and (len(r.data) != hi - lo or not r.headers.get('Content-Range', '').startswith(f'bytes {lo}-{hi - 1}/')): raise OSError(f'not the bytes that were asked for: {key} {lo}-{hi}')
    return r.data


def folder(prefix):
    r = POOL.request('GET', S3, fields={'list-type': '2', 'prefix': prefix, 'delimiter': '/', 'max-keys': '1000'}).data.decode()
    return re.findall(r'<CommonPrefixes><Prefix>([^<]+)</Prefix>', r)


class Remote:
    """a file in the bucket that h5py can open; only the blocks that are read are fetched"""
    def __init__(self, key): self.key, self.at, self.held = key, 0, {}; self.size = int(POOL.request('HEAD', S3 + key).headers['Content-Length'])
    def seekable(self): return True
    def readable(self): return True
    def writable(self): return False
    def tell(self): return self.at
    def seek(self, o, w=0): self.at = o if w == 0 else self.at + o if w == 1 else self.size + o; return self.at
    def flush(self): pass
    def read(self, n=-1):
        n = self.size - self.at if n < 0 else min(n, self.size - self.at); B = 1 << 20; out = b''; a = self.at
        while len(out) < n:
            k = a // B
            if k not in self.held: self.held[k] = get(self.key, k * B, min(self.size, (k + 1) * B))
            q = self.held[k][a - k * B:a - k * B + n - len(out)]; out += q; a += len(q)
        self.at = a; return out
    def readinto(self, b): d = self.read(len(b)); b[:len(d)] = d; return len(d)


class Scan:
    """one helical scan (HA = the ring around the axis) as it was taken"""
    def __init__(self, scroll):
        self.scroll, self.dir = scroll, f'{WORK}/{scroll}'; os.makedirs(self.dir, exist_ok=True); f = f'{self.dir}/scan.json'
        if not os.path.exists(f): json.dump(self.look(), open(f, 'w'), indent=1)
        self.__dict__.update(json.load(open(f))); self.n = self.turns * self.per_turn

    def look(self):
        import h5py
        base = folder(folder(f'{self.scroll}/projections/')[0] + 'HA/')[0]; name = base.rstrip('/').rsplit('/', 1)[-1]; m = h5py.File(Remote(f'{base}{name}.h5'), 'r'); num = lambda e, k: float(m[e][f'instrument/{k}'][()]); kinds = {}
        for e in m:
            t = m[e]['title'][()].decode() if 'title' in m[e] else ''
            if 'instrument/det3/image' in m[e]: kinds.setdefault(t.split()[0], []).append(e)
        long = max(kinds['projections'], key=lambda e: m[e]['instrument/det3/image'].shape[0]); first = [min(kinds[k], key=lambda e: float(e)) for k in ('dark', 'flat')]; image = m[long]['instrument/det3/image']; n, h, w = image.shape
        angle = lambda s: num(long, f'positioners_{s}/srot'); height = lambda s: num(long, f'positioners_{s}/sz'); turns = round(abs(angle('end') - angle('start')) / 360); src = {k: m[e]['instrument/det3/image'].virtual_sources()[0].file_name for k, e in (('long', long), ('dark', first[0]), ('flat', first[1]))}
        off = {}
        for k, f in src.items():
            d = h5py.File(Remote(base + f), 'r')['/entry_0000/instrument/det3/data']; c = [d.id.get_chunk_info(i) for i in range(d.id.get_num_chunks())]
            if d.chunks != (1, h, w) or d.dtype != np.dtype('<u2') or d.id.get_create_plist().get_nfilters() or any(q.size != h * w * 2 for q in c): raise ValueError(f'{f}: frames are not stored plainly, this program cannot read them')
            off[k] = [int(q.byte_offset) for q in sorted(c, key=lambda q: q.chunk_offset[0])]
        if n % turns: raise ValueError(f'{n} photographs do not divide into {turns} turns')
        return dict(base=base, turns=turns, per_turn=n // turns, rows=h, cols=w, pixel=num('1.1', 'mrtomo_config/sample_pixel_size') * 1e-3, off_axis=num(long, 'positioners_start/yrot'), angle0=angle('start') + float(m[long]['instrument/mrsrot/value'][0]), sign=int(np.sign(angle('end') - angle('start'))),
                    z0=height('start'), z1=height('end'), per_file={k: len(v) for k, v in off.items()}, offsets=off, folders={k: v.split('/')[0] for k, v in src.items()}, counts={k: int(m[e]['instrument/det3/image'].shape[0]) for k, e in (('dark', first[0]), ('flat', first[1]))})

    angle = lambda s, i: s.angle0 + s.sign * np.asarray(i) * 360. / s.per_turn
    height = lambda s, i: s.z0 + (np.asarray(i) + .5) / s.n * (s.z1 - s.z0)
    middle = property(lambda s: (s.z0 + s.z1) / 2)

    def frame(self, kind, i, r0=0, r1=None):
        r1 = self.rows if r1 is None else r1; p = self.per_file[kind]; a = self.offsets[kind][i % p]; w = self.cols * 2
        return np.frombuffer(get(f'{self.base}{self.folders[kind]}/det3_{i // p:04d}.h5', int(a + r0 * w), int(a + r1 * w)), '<u2').reshape(r1 - r0, self.cols)

    def check(self, tries=6):
        """a few whole photographs read the slow way, by h5py, must be the same as by byte range"""
        import h5py
        for k, i in [('dark', self.counts['dark'] - 1), ('flat', self.counts['flat'] // 2)] + [('long', int(i)) for i in np.random.default_rng(0).integers(self.n, size=tries)]:
            p = self.per_file[k]; d = h5py.File(Remote(f'{self.base}{self.folders[k]}/det3_{i // p:04d}.h5'), 'r')['/entry_0000/instrument/det3/data'][i % p]
            if not np.array_equal(d, self.frame(k, i)): raise ValueError(f'{k} {i}: the byte range is not the photograph')
        return True

    def fields(self):
        """light and dark of the detector, and its fixed pattern: what 600 photographs from the whole scan share at the same pixel, minus everything smooth"""
        from scipy.ndimage import gaussian_filter
        F = {k: f'{self.dir}/{k}.npy' for k in ('dark', 'flat', 'pattern')}
        if not os.path.exists(F['pattern']):
            mean = lambda k, n: np.mean(np.stack([np.mean(list(HANDS.map(lambda i: self.frame(k, int(i)).astype('f4'), c)), 0) for c in np.array_split(np.linspace(0, self.counts[k] - 1, n).astype(int), max(1, n // 40))]), 0); dark, flat = mean('dark', 50), mean('flat', 200); L = np.maximum(flat - dark, 1); I = np.linspace(3, self.n - 5, 600).astype(int); s = 0.
            for c in np.array_split(I, 12): s = s + np.sum(list(HANDS.map(lambda i: -np.log(np.clip((self.frame('long', int(i)) - dark) / L, 1e-3, None)), c)), 0, dtype='f8')
            s = (s / len(I)).astype('f4'); [np.save(F[k], v.astype('f4')) for k, v in (('dark', dark), ('flat', flat), ('pattern', s - gaussian_filter(s, 5)))]
        return [torch.from_numpy(np.load(F[k])).to(DEV) for k in ('dark', 'flat', 'pattern')]


# ---------------------------------------------------------------- filtering and back-projection
def ramp(x, axis, phase):
    """x: rows x columns of -log transmission -> weighted and filtered.
    The axis stands off the middle, so a line near it is seen twice in a turn and a line further out once. The two views get weights that add up to one, BEFORE the ramp:
    then the filtered halves add up to the filtered whole, and the short side, where the picture is cut off, has faded to nothing.
    The ramp has long tails: on the short side they are kept beyond the edge of the picture, as far as the other side reaches (-> picture, columns added on the left). Ramp along the row, phase filter 1 / (1 + phase k^2) in both directions; one picture for every value in `phase`."""
    h, w = x.shape; near = min(axis, w - 1 - axis); more = int(abs(2 * axis - (w - 1))) + 3; pad, py = max(1024, more + 64), min(32, h - 1); side = 1. if axis >= (w - 1) / 2 else -1.; s = torch.arange(w, device=x.device) - axis; x = x * (.5 + .5 * torch.sin((-side * s / near).clamp(-1, 1) * np.pi / 2))
    kx = torch.fft.rfftfreq(w + 2 * pad, device=x.device) * 2 * np.pi; ky = torch.fft.fftfreq(h + 2 * py, device=x.device) * 2 * np.pi; x = torch.nn.functional.pad(x[None, None], (pad, pad, py, py), mode='replicate')[0, 0]
    k2 = kx ** 2 + ky[:, None] ** 2; F = torch.fft.rfft2(x) * (kx / (2 * np.pi)); y = torch.stack([torch.fft.irfft2(F / (1 + q * k2), s=x.shape)[py:h + py, pad - more * (side < 0):w + pad + more * (side > 0)] for q in phase]); return y, more * (side < 0)


def turn_weight(r, rows, pitch):
    """how much a detector row counts: from turn to turn the same point comes back pitch rows further, and its weights add up to one for every direction, whatever the pitch"""
    over = rows - 1 - pitch
    if over <= 0: raise ValueError('the turns of this helix do not overlap')
    f = lambda q: (torch.minimum(q, rows - 1 - q) / min(over, (rows - 1) / 2)).clamp(0, 1); n = int((rows - 1) // pitch) + 1; return f(r) / sum(f(r + k * pitch) for k in range(-n, n + 1)).clamp(min=1e-6)


def build(scan, points, geo, step=1, phase=5., say=None):
    """points: N x 3 (z, y, x in voxels of the published volume) -> 2 x N: attenuation per voxel from the even and from the odd photographs, and the share of a full turn that saw each point (1 = all directions).
    `phase` may be a list: every filter from the same photographs, len(phase) x 2 x N. Points of many sheets at one height cost hardly more than one sheet: they look at the same rows of the same photographs."""
    many = not np.isscalar(phase); phases = list(phase) if many else [phase]
    dark, flat, pattern = scan.fields(); L = (flat - dark).clamp(min=1); p = np.asarray(points, 'f8'); order = np.argsort(p[:, 0], kind='stable'); p = p[order]; hz = scan.middle + geo['up'] * (p[:, 0] - geo['z']) * scan.pixel; flip = hz[0] > hz[-1]
    if flip: hz, p, order = hz[::-1].copy(), p[::-1].copy(), order[::-1].copy()
    yy, xx = p[:, 1] - geo['cy'], geo['mirror'] * (p[:, 2] - geo['cx']); rho, phi = np.hypot(yy, xx), np.arctan2(yy, xx) - np.deg2rad(geo['turn']); cs, sn = (torch.from_numpy((rho * f(phi)).astype('f4')).to(DEV) for f in (np.cos, np.sin)); hs = torch.from_numpy((hz - scan.middle).astype('f4')).to(DEV)
    H, W, mid = scan.rows, scan.cols, (scan.rows - 1) / 2; pitch = abs(scan.z1 - scan.z0) / scan.turns / scan.pixel; I = np.arange(0, scan.n, step); lo = mid + (hz[0] - scan.height(I)) / scan.pixel; hi = mid + (hz[-1] - scan.height(I)) / scan.pixel; k = (hi > 0) & (lo < H - 1); I, lo, hi = I[k], lo[k], hi[k]
    r0, r1 = np.clip(np.floor(lo) - 40, 0, H - 64).astype(int), np.clip(np.ceil(hi) + 40, 64, H).astype(int); V, S = torch.zeros(len(phases), 2, len(p), device=DEV), torch.zeros(2, len(p), device=DEV); t0 = time.time(); Q = queue.Queue(4); stop = threading.Event()
    if say: print(f'{len(I)} photographs, {float((r1 - r0).sum()) * W * 2 / 1e9:.1f} GB to look at', flush=True)

    def give(x):
        while not stop.is_set():
            try: Q.put(x, timeout=1); return
            except queue.Full: pass

    def supply():
        try:
            for a in range(0, len(I), 48):
                if stop.is_set(): return
                give((a, list(HANDS.map(lambda j: scan.frame('long', int(I[j]), int(r0[j]), int(r1[j])), range(a, min(a + 48, len(I)))))))
            give(None)
        except Exception as e: give(e)
    threading.Thread(target=supply, daemon=True).start(); th = np.deg2rad(scan.angle(I) % 360); sz = scan.height(I)
    try:
        while (e := Q.get()) is not None:
            if isinstance(e, Exception): raise e
            for j, x in enumerate(e[1], e[0]):
                a, b = int(r0[j]), int(r1[j]); x = torch.from_numpy(x.astype('i4')).to(DEV).float(); x = ramp(-torch.log(((x - dark[a:b]) / L[a:b]).clamp(min=1e-3)) - pattern[a:b], geo['axis'], phases); x, add = x; i0, i1 = np.searchsorted(hz, (sz[j] - mid * scan.pixel, sz[j] + (H - 1 - mid) * scan.pixel)); t = slice(int(i0), int(i1))
                if i1 <= i0: continue
                r = mid + (hs[t] - float(sz[j] - scan.middle)) / scan.pixel; u = cs[t] * float(np.cos(th[j])) + sn[t] * float(np.sin(th[j])) + geo['axis']; u = u + add; w = turn_weight(r, H, pitch); wide = x.shape[2] - 1; seen = (u >= 0) & (u <= wide); g = torch.stack([u / wide * 2 - 1, (r - a) / (b - a - 1) * 2 - 1], -1)[None, None]; h = int(I[j]) // step % 2         # even and odd by the number of the photograph, whatever part of the scan is looked at
                V[:, h, t] += torch.nn.functional.grid_sample(x[None], g, mode='bilinear', padding_mode='border', align_corners=True)[0, :, 0] * w * seen; S[h, t] += w
            if say and e[0] // 48 % 100 == 0: print(f'  {e[0]} of {len(I)}, {time.time() - t0:.0f} s', flush=True)
    finally: stop.set()
    # every direction of a full turn has weight one; a view that misses the detector has its partner on the other side at full weight, so the divisor does not depend on it
    full = scan.per_turn / step / 2; out = np.empty(V.shape, 'f4'); out[..., order] = (V / full * 2 * np.pi).cpu().numpy(); cover = np.empty(len(p), 'f4'); cover[order] = (S.amin(0) / full).cpu().numpy(); return (out if many else out[0]), cover


# ---------------------------------------------------------------- the published volume and the geometry
class Volume:
    def __init__(self, scroll, level=0):
        v = [x for x in folder(f'{scroll}/volumes/') if '9.3' in x and x.endswith('masked.zarr/')][0]; self.key = f'{v}{level}'; z = json.loads(get(self.key + '/.zarray')); self.shape, self.chunk, self.sep, self.codec, self.held, self.lock = np.array(z['shape']), np.array(z['chunks']), z.get('dimension_separator', '.'), z['compressor'], {}, threading.Lock()
    def piece(self, k):
        with self.lock:
            if k in self.held: return self.held[k]
        r = POOL.request('GET', S3 + self.key + '/' + self.sep.join(map(str, k))); v = None
        if r.status == 200:
            d = r.data
            if self.codec: from numcodecs import get_codec; d = get_codec(self.codec).decode(d)
            v = np.frombuffer(d, 'u1').reshape(self.chunk)
        elif r.status not in (403, 404): raise OSError(r.status)
        with self.lock: self.held[k] = v
        return v
    def at(self, q):
        """nearest voxels at whole coordinates N x 3, chunk by chunk"""
        k = q // self.chunk; key = np.ravel_multi_index(k.T, tuple(self.shape // self.chunk + 1)); order = np.argsort(key, kind='stable'); cut = np.flatnonzero(np.diff(key[order])) + 1; out = np.zeros(len(q), 'f4')
        for g, v in zip(np.split(order, cut), HANDS.map(self.piece, [tuple(int(x) for x in k[g[0]]) for g in np.split(order, cut)])):
            if v is not None: out[g] = v[tuple((q[g] - k[g] * self.chunk).T)]
        return out
    def box(self, lo, hi):
        lo, hi = np.maximum(lo, 0).astype(int), np.minimum(hi, self.shape).astype(int); out = np.zeros(hi - lo, 'u1'); K = [(a, b, c) for a in range(lo[0] // self.chunk[0], (hi[0] - 1) // self.chunk[0] + 1) for b in range(lo[1] // self.chunk[1], (hi[1] - 1) // self.chunk[1] + 1) for c in range(lo[2] // self.chunk[2], (hi[2] - 1) // self.chunk[2] + 1)]
        for k, v in zip(K, HANDS.map(self.piece, K)):
            if v is None: continue
            o = np.array(k) * self.chunk; a, b = np.maximum(lo, o), np.minimum(hi, o + self.chunk); out[tuple(slice(*q) for q in zip(a - lo, b - lo))] = v[tuple(slice(*q) for q in zip(a - o, b - o))]
        return out


def align(scan):
    """1. whole slices at three heights, coarse, against every height and turn of the published volume; 2. blocks at full sharpness, all numbers together"""
    from scipy.ndimage import gaussian_filter, map_coordinates
    vol, small = Volume(scan.scroll), Volume(scan.scroll, 3); nz, ny, nx = vol.shape; off = scan.off_axis / scan.pixel; f = lambda a: gaussian_filter(a, 1.) - gaussian_filter(a, 6.); T, Rr = 1440, np.linspace(20, 400, 160); t = np.arange(T) / T * 2 * np.pi; best = None
    def polar(im, k, cy, cx): q = map_coordinates(f(im.astype('f4')), [cy + Rr[:, None] * k * np.sin(t), cx + Rr[:, None] * k * np.cos(t)], order=1); q = q - q.mean(1, keepdims=True); return q / (q.std(1, keepdims=True) + 1e-9)
    n = 900; g = (np.arange(n) - (n - 1) / 2) * 4; yy, xx = np.meshgrid(g, g, indexing='ij'); own = dict(cy=0., cx=0., mirror=1, turn=0., up=1, z=0.)
    wide = 12 + int(np.ceil(abs(abs(scan.z1 - scan.z0) / scan.pixel + scan.rows - nz) / 2 / 8))      # a published volume may be cut at either end: its middle is then not the middle of the photographs
    print(f'heights tried: {8 * wide} voxels up and down from the middle', flush=True)
    for side in (1, -1):
        d = build(scan, np.stack([np.zeros(n * n), yy.ravel(), xx.ravel()], 1), {**own, 'axis': (scan.cols - 1) / 2 + side * off}, step=6)[0].mean(0).reshape(n, n); A = np.fft.rfft(polar(d, 1, (n - 1) / 2, (n - 1) / 2), axis=1)
        for k in range(max(0, small.shape[0] // 2 - wide), min(small.shape[0], small.shape[0] // 2 + wide + 1)):
            im = small.box((k, 0, 0), (k + 1, *small.shape[1:]))[0]
            for mirror in (1, -1): B = np.fft.rfft(polar(im[:, ::mirror], .5, (small.shape[1] - 1) / 2, (small.shape[2] - 1) / 2), axis=1); c = np.fft.irfft((np.conj(A) * B).sum(0), n=T) / (len(Rr) * T); s = float(c.max()), side, mirror, k, int(c.argmax()) / T * 360; best = max(best or s, s)
        print(f'axis {"right" if side > 0 else "left"} of the detector: best so far {best[0]:.3f}', flush=True)
    s, side, mirror, k, turn = best; geo = dict(axis=(scan.cols - 1) / 2 + side * off, mirror=mirror, turn=turn, z=k * 8 + 3.5, cy=(ny - 1) / 2, cx=(nx - 1) / 2, up=1, coarse=round(s, 3)); print('coarse', geo, flush=True); far = max(geo['axis'], scan.cols - 1 - geo['axis'])
    def block(z, a, rad, size=(8, 40, 40)): c = np.array([z, geo['cy'] + rad * far * np.sin(a), geo['cx'] + rad * far * np.cos(a)]); q = np.stack(np.meshgrid(*[np.arange(s) - s // 2 for s in size], indexing='ij'), -1).reshape(-1, 3) + np.round(c); lo = q.min(0).astype(int); b = vol.box(lo, lo + size); return q, b.reshape(-1).astype('f4')
    same = lambda a, b: float(np.corrcoef(a, b)[0, 1]); G = [block(z, a + rad * 4 + i, rad) for i, z in enumerate((.38 * nz, .5 * nz, .62 * nz)) for rad in (.3, .55, .75, .93) for a in (0., 1.57, 3.14, 4.71)]; G = [(q, b) for q, b in G if len(q) == len(b) and b.std() > 5]
    if len(G) < 4: raise ValueError('too little papyrus at the places where the geometry is tried')
    P, ref, cut = np.concatenate([q for q, _ in G]), [b for _, b in G], np.cumsum([0] + [len(q) for q, _ in G]); fast = [Rows(scan, P, geo, ups=(1, -1), step=24)]; score = lambda g: float(np.mean([same(v, b) for v, b in zip(np.split(fast[0](g), cut[1:-1]), ref)]))
    now = max((score({**geo, 'up': u}), u) for u in (1, -1)); geo['up'] = int(now[1]); fast[0] = None; fast[0] = Rows(scan, P, geo); now = score(geo); print(f'at full sharpness, before fitting: {now:.3f}', flush=True)
    for steps in (dict(z=4., axis=2., turn=.1, cy=2., cx=2.), dict(z=1., axis=.5, turn=.03, cy=.5, cx=.5), dict(z=.25, axis=.15, turn=.008, cy=.15, cx=.15), dict(z=.1, axis=.05, turn=.003, cy=.05, cx=.05)):
        for _ in range(2):
            for name, d in steps.items():
                for sg in (1, -1):
                    while (s := score({**geo, name: geo[name] + sg * d})) > now: geo[name] += sg * d; now = s
        print({k: round(float(v), 3) for k, v in geo.items()}, f'-> {now:.3f}', flush=True); fast[0] = None; fast[0] = Rows(scan, P, geo); now = score(geo)        # the weights around the axis follow the axis
    if not np.isfinite(now) or now < .4: raise ValueError(f'no geometry found (best agreement {now:.2f})')
    geo['fine'] = round(now, 4); json.dump({k: float(v) for k, v in geo.items()}, open(f'{scan.dir}/geometry.json', 'w'), indent=1); return geo


class Rows:
    """the photographs around a few blocks, kept filtered in memory so that the geometry can be tried many times"""
    def __init__(self, scan, points, geo, ups=None, step=8):
        self.scan, self.p = scan, points; dark, flat, pattern = scan.fields(); L = (flat - dark).clamp(min=1); self.parts = []; z = points[:, 0]; groups = np.unique(np.round(z / 200)); self.groups = []
        for g in groups:
            k = np.round(z / 200) == g
            for up in ups or (geo['up'],):
                h0 = scan.middle + up * (z[k].mean() - geo['z']) * scan.pixel; I = np.arange(0, scan.n, step); r = (scan.rows - 1) / 2 + (h0 - scan.height(I)) / scan.pixel; j = (r > 60) & (r < scan.rows - 61); I, a = I[j], (r[j] - 56).astype(int); F = [ramp(-torch.log(((torch.from_numpy(x.astype('i4')).to(DEV).float() - dark[q:q + 112]) / L[q:q + 112]).clamp(min=1e-3)) - pattern[q:q + 112], geo['axis'], [5.]) for q, x in zip(a, HANDS.map(lambda e: scan.frame('long', int(I[e]), int(a[e]), int(a[e]) + 112), range(len(I))))]; self.groups.append((k, up, I, a, torch.stack([f[0].half() for f, _ in F]), F[0][1]))
    def __call__(self, geo):
        s = self.scan; out = np.zeros(len(self.p), 'f4'); mid = (s.rows - 1) / 2; pitch = abs(s.z1 - s.z0) / s.turns / s.pixel
        for k, up, I, a, F, add in self.groups:
            if up != geo['up']: continue
            q = torch.from_numpy(self.p[k]).to(DEV).float(); yy, xx = q[:, 1] - geo['cy'], geo['mirror'] * (q[:, 2] - geo['cx']); rho, phi = torch.hypot(yy, xx), torch.atan2(yy, xx) - np.deg2rad(geo['turn']); V, W = torch.zeros(len(q), device=DEV), torch.zeros(len(q), device=DEV); th = torch.from_numpy(np.deg2rad(s.angle(I) % 360)).to(DEV).float(); hh = geo['up'] * (q[:, 0] - geo['z'])
            for c in range(0, len(I), 64):
                sz = torch.from_numpy((s.height(I[c:c + 64]) - s.middle) / s.pixel).to(DEV).float()[:, None]; r = mid + hh[None] - sz; u = rho[None] * torch.cos(phi[None] - th[c:c + 64, None]) + geo['axis'] + add; w = turn_weight(r, s.rows, pitch); o = torch.from_numpy(a[c:c + 64]).to(DEV).float()[:, None]; g = torch.stack([u / (F.shape[-1] - 1) * 2 - 1, (r - o) / 111 * 2 - 1], -1)[:, None]; w = w * (g[..., 1].abs()[:, 0] <= 1); seen = g[..., 0].abs()[:, 0] <= 1; v = torch.nn.functional.grid_sample(F[c:c + 64, None].float(), g, align_corners=True)[:, 0, 0]; V += (v * w * seen).sum(0); W += w.sum(0)
            out[k] = (V / W.clamp(min=1e-3)).cpu().numpy()
        return out


# ---------------------------------------------------------------- a sheet
def fetch(place):
    """a file from a folder or from an address"""
    if not place.startswith('http'):
        with open(place, 'rb') as f: return f.read()
    r = POOL.request('GET', place)
    if r.status != 200: raise OSError(f'{r.status} for {place}')
    return r.data


def mesh(place):
    """a tifxyz folder, here or at an address -> points (z, y, x) on the grid of the mesh, nan where there is none"""
    import io, tifffile
    p = np.stack([tifffile.imread(io.BytesIO(fetch(f'{place.rstrip("/")}/{a}.tif'))).astype('f8') for a in 'zyx'], -1); p[~(p > 0).all(-1)] = np.nan; return p


def spacing(place, g):
    """voxels between two nodes, down and across: 1 / scale of the mesh's own meta.json, or SFP_STEP, or measured"""
    if os.environ.get('SFP_STEP'): return (float(os.environ['SFP_STEP']),) * 2
    try: s = json.loads(fetch(f'{place.rstrip("/")}/meta.json')).get('scale')
    except OSError: s = None
    if s: s = s if isinstance(s, list) else [s, s]; return 1 / s[1], 1 / s[0]                    # the format gives across, down
    return tuple(float(np.nanmedian(np.linalg.norm(np.diff(g, axis=a), axis=-1))) for a in (0, 1))


def geometry(scroll):
    """found by `align` on this computer, or the one that comes with the program"""
    for f in (f'{WORK}/{scroll}/geometry.json', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'geometry', f'{scroll}.json')):
        if os.path.exists(f): return json.load(open(f))
    raise SystemExit(f'no geometry for {scroll} yet: python sfp.py align {scroll}')


def write_zarr(place, arrays, notes):
    """a plain Zarr v2 group (uint8, chunks of the full depth x 128 x 128, not compressed): what the ink programs read"""
    os.makedirs(place, exist_ok=True); put = lambda f, d: open(f, 'w').write(json.dumps(d, indent=1)); put(f'{place}/.zgroup', dict(zarr_format=2)); put(f'{place}/.zattrs', notes)
    for name, a in arrays.items():
        d = f'{place}/{name}'; os.makedirs(d, exist_ok=True); c = (*a.shape[:-2], 128, 128); put(f'{d}/.zarray', dict(zarr_format=2, shape=list(a.shape), chunks=list(c), dtype='|u1', order='C', compressor=None, filters=None, fill_value=0, dimension_separator='.'))
        for y in range(0, a.shape[-2], 128):
            for x in range(0, a.shape[-1], 128): b = np.zeros(c, 'u1'); q = a[..., y:y + 128, x:x + 128]; b[..., :q.shape[-2], :q.shape[-1]] = q; b.tofile(f'{d}/' + '.'.join(['0'] * (a.ndim - 2) + [str(y // 128), str(x // 128)]))


def dense(p, step, r0, r1, c0, c1):
    """points and normals at every voxel of the part of the mesh; a hole takes its nearest neighbours' place, has no say in the normals and is masked"""
    from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
    e = 24; R0, R1, C0, C1 = r0 - e, r1 + e, c0 - e, c1 + e; a, b, c, d = max(0, int(R0 / step[0]) - 3), int(R1 / step[0]) + 4, max(0, int(C0 / step[1]) - 3), int(C1 / step[1]) + 4; q = p[a:b, c:d]; ok = np.isfinite(q).all(-1)
    if not ok.any(): raise ValueError('no papyrus in this part of the mesh')
    f = q[tuple(distance_transform_edt(~ok, return_distances=False, return_indices=True))]; y, x = np.mgrid[R0:R1, C0:C1]; at = [y / step[0] - a, x / step[1] - c]; m = map_coordinates(ok.astype(float), at, order=1, cval=0) > .999; P = np.stack([map_coordinates(f[..., i], at, order=1, mode='nearest') for i in range(3)], -1)
    n = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); w = m.astype(float); n = np.stack([gaussian_filter(n[..., i] * w, 4) for i in range(3)], -1); l = np.linalg.norm(n, axis=-1); m &= l > 1e-6; s = slice(e, -e), slice(e, -e); return P[s], (n / np.maximum(l, 1e-9)[..., None])[s], m[s]


def sheets(scan, geo, jobs, depth=21, phase=5.):
    """jobs: (mesh, r0, r1, c0, c1, out) -> out.npz (even, odd: depth x rows x columns, attenuation per voxel; mask; grey_scale, grey_offset to the grey steps of the published volume) and out.zarr (mean, even, odd, mask in those grey steps).
    Sheets at one height look at the same photographs: give them together, they cost hardly more than one."""
    from scipy.ndimage import gaussian_filter
    vol = Volume(scan.scroll); reach = max(geo['axis'], scan.cols - 1 - geo['axis']); L = (np.arange(depth) - depth // 2)[:, None, None]; T = []
    for place, r0, r1, c0, c1, out in jobs:
        g = mesh(place); step = spacing(place, g); P, n, m = dense(g, step, r0, r1, c0, c1); q = np.round(P).astype(int); m &= (np.hypot(P[..., 1] - geo['cy'], P[..., 2] - geo['cx']) < reach - 30) & ((q >= 0) & (q < vol.shape)).all(-1); print(f'{out}: nodes every {step[0]:.2f} x {step[1]:.2f} voxels; {m.mean():.0%} of the piece is papyrus that this series sees from all sides', flush=True)
        if not m.any(): raise ValueError(f'{out}: nothing of this part lies where the inner series sees all directions')
        T.append((P, n, m, q))
    V, cover = build(scan, np.concatenate([(P[m][None] + L * n[m][None]).reshape(-1, 3) for P, n, m, _ in T]), geo, phase=phase, say=True); at = 0; R = []
    for (place, r0, r1, c0, c1, out), (P, n, m, q) in zip(jobs, T):
        s = slice(at, at + depth * int(m.sum())); at = s.stop; full = np.zeros((2, depth, *m.shape), 'f4'); full[:, :, m] = V[:, s].reshape(2, depth, -1); c = np.zeros(m.shape, 'f4'); c[m] = cover[s].reshape(depth, -1).min(0); k = m & (c > .98)
        if not k.any(): raise ValueError(f'{out}: no point of it was seen by a full turn')
        ref = vol.at(q[k]); mid = full[:, depth // 2][:, k]; corr = lambda a, b: float(np.corrcoef(a, b)[0, 1]); fine = lambda x: (x - gaussian_filter(np.where(k, x, 0), 16) / np.maximum(gaussian_filter(k.astype('f4'), 16), 1e-3))[k]; r = dict(halves=corr(full[0][:, k].ravel(), full[1][:, k].ravel()), halves_fine=corr(fine(full[0, depth // 2]), fine(full[1, depth // 2])), published=corr(mid.mean(0), ref)); a, b = np.polyfit(mid.mean(0)[::7], ref[::7], 1)
        print(f'{out}: {k[m].mean():.1%} of it seen by a full turn; even with odd photographs: all layers {r["halves"]:.4f}, middle layer without its slow changes {r["halves_fine"]:.4f}; with the published volume (nearest voxel) {r["published"]:.4f}', flush=True); out = out[:-4] if out.endswith('.npz') else out; full = np.where(k, full, 0); notes = {key: float(v) for key, v in geo.items()}
        np.savez(out + '.npz', even=full[0], odd=full[1], mask=k, grey_scale=a, grey_offset=b, geometry=json.dumps(notes), **r); grey = lambda x: np.where(k, np.clip(np.rint(x * a + b), 0, 255), 0).astype('u1')
        write_zarr(out + '.zarr', dict(mean=grey(full.mean(0)), even=grey(full[0]), odd=grey(full[1]), mask=k.astype('u1')), dict(scroll=scan.scroll, photographs=scan.base, mesh=place, rows=[r0, r1], columns=[c0, c1], axes=['depth along the normal d/drow x d/dcolumn, one voxel a step, the mesh in the middle', 'rows', 'columns'], voxel_um=scan.pixel * 1000, phase=float(phase), grey_scale=float(a), grey_offset=float(b), geometry=notes, agreement=r)); R.append(r)
    return R


if __name__ == '__main__':
    A = sys.argv[1:]
    if len(A) < 2: sys.exit(__doc__)
    scan = Scan(A[1])
    if A[0] == 'scan': print(json.dumps({k: v for k, v in scan.__dict__.items() if k != 'offsets' and not isinstance(v, np.ndarray)}, indent=1))
    if A[0] == 'flats': print('byte ranges checked against h5py:', scan.check()); print([tuple(x.shape) for x in scan.fields()])
    if A[0] == 'align': align(scan)
    if A[0] == 'sheet':
        phase = float(A.pop(A.index('--phase') + 1)) if '--phase' in A else 5.; A = [a for a in A[2:] if a != '--phase']
        if not A or len(A) % 6: sys.exit(__doc__)
        sheets(scan, geometry(scan.scroll), [(A[i], *map(int, A[i + 1:i + 5]), A[i + 5]) for i in range(0, len(A), 6)], phase=phase)
