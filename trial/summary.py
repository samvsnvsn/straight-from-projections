"""The held-out test: far fields against near fields, chosen by recipe before anything of ours was looked at.   python trial/summary.py trial/PHerc0139 trial/PHerc0841
CT = the published 9 um volume, ours P = rebuilt from the projections with phase filter P, new volume = the team's reconstruction of 23 December 2026 (PHerc. 139 only)"""
import json, os, sys, numpy as np
from math import comb
g = np.random.default_rng(0); ci = lambda d: np.percentile([d[g.integers(len(d), size=len(d))].mean() for _ in range(10000)], [2.5, 97.5]); sign = lambda k, n: sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n
for O in sys.argv[1:]:
    T = json.load(open(f'{O}/table.json')); T += json.load(open(f'{O}/table_new_volume.json')) if os.path.exists(f'{O}/table_new_volume.json') else []; F = {f"{f['kind']}{f['height']}_{f['wrap']}": f for f in json.load(open(f'{O}/fields.json'))}; V = {(q['slab'] + '_' + q['wrap'], q['net'], q['what']): q for q in T}; names = sorted({k[0] for k in V}); print(f'\n{O}: {len(names)} of {len(F)} fields read')
    for kind in ('far', 'near'):
        N = [n for n in names if F[n]['kind'] == kind and V[(n, 'reader3', 'CT, twice')]['ink'] > .01]; print(f'  {kind}: {len(N)} fields, radius {min(F[n]["radius"] for n in N):.0f}..{max(F[n]["radius"] for n in N):.0f}' if N else f'  {kind}: none')
        for net in ('reader3', 'argus', 'team43'):
            if not N: continue
            b = np.array([V[(n, net, 'CT, twice')]['ap'] for n in N]); print(f'    {net}: published read twice, mean AP {b.mean():.4f}')
            for k in ('new volume, twice', 'CT + new volume', 'ours 0.7, twice', 'ours 5, twice', 'CT + ours 0.7', 'halves 5: mean', 'CT blurred 0.6, twice', 'CT sharpened 0.5, twice', 'CT once'):
                if (N[0], net, k) not in V: continue
                d = np.array([V[(n, net, k)]['ap'] for n in N]) - b; lo, hi = ci(d); print(f'      {k:26s} gain {d.mean():+.4f} (95 % {lo:+.4f} .. {hi:+.4f}), median {np.median(d):+.4f}, better on {(d > 0).sum()} of {len(d)} (sign test p = {sign(int((d > 0).sum()), len(d)):.4f})')
    new = (names[0], 'argus', 'new volume, twice') in V; print('  field by field (radius | ink in truth | truth fit | published reader-v3, argus-v3 | gain ours 0.7 | gain ours 5' + ' | gain new volume' * new + '):')
    for n in sorted(names, key=lambda n: F[n]['radius']): b = {t: V[(n, t, 'CT, twice')] for t in ('reader3', 'argus')}; print(f"    {n:16s} {F[n]['radius']:5.0f} | {b['reader3']['ink']:.3f} | {b['reader3']['place']:.2f} | {b['reader3']['ap']:.3f} {b['argus']['ap']:.3f} | " + ' '.join(f"{V[(n, t, 'ours 0.7, twice')]['ap'] - b[t]['ap']:+.3f}" for t in b) + ' | ' + ' '.join(f"{V[(n, t, 'ours 5, twice')]['ap'] - b[t]['ap']:+.3f}" for t in b) + (' | ' + ' '.join(f"{V[(n, t, 'new volume, twice')]['ap'] - b[t]['ap']:+.3f}" for t in b) if new else ''))
