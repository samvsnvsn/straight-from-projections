"""Ink from the published volume, from our reconstruction, and from both, read with a public ink model on the same sheet.

  python ink_demo.py OUT.npz MESH R0 R1 C0 C1 MODEL.pth TILE VILLA PICTURE.png [--back]
     PICTURE.png             the picture; the ink maps themselves go to PICTURE_ink.npz
     OUT.npz MESH R0 .. C1   as given to `sfp.py sheet`
     MODEL.pth TILE          for example reader-v3.pth 384 (huggingface.co/domenicor046/reader-v3) or argus-v3.pth 256
     VILLA                   the folder vesuvius/src/vesuvius of a checkout of github.com/ScrollPrize/villa (the network is defined there)
     --back                  the writing faces the other way along the normal of the mesh

Every source is read twice, as it lies and turned by a quarter, and the two are averaged: 'both' is one look at each, so it costs the same as two looks at one."""
import json, os, sys, types
import numpy as np, torch
from PIL import Image, ImageDraw
import sfp

DEV = sfp.DEV


def load(path, villa):
    """the hybrid 3D-2D network of villa; parts of the package that it does not need are left out, so that only torch is required"""
    for n in ('vesuvius', 'vesuvius.ink_detection', 'vesuvius.ink_detection.models'):
        m = types.ModuleType(n); m.__path__ = [os.path.join(villa, *n.split('.')[1:])]; sys.modules[n] = m
    m = types.ModuleType('primus'); m.PrimusEncoder = m.PrimusDecoder = None; sys.modules['vesuvius.models.build.primus_wrapper'] = m
    for n in ('vesuvius.models.build.pretrained_backbones', 'vesuvius.models.build.pretrained_backbones.dinov2'):
        m = types.ModuleType(n); m.__path__ = []; m.build_dinov2_backbone = m.build_dinov2_decoder = None; sys.modules[n] = m
    from vesuvius.models.build.build_network_from_config import NetworkFromConfig
    from vesuvius.ink_detection.models.hybrid_3d2d import Local3DStem2DUNet
    d = torch.load(path, map_location='cpu', weights_only=True); c = d['config']; mc = dict(c['model_config']); ch = mc.pop('stem_channels'); mc.update(z_projection_mode='none', spacing=[1., 1.])
    man = types.SimpleNamespace(model_config=mc, train_patch_size=tuple(c['patch_size'][1:]), train_batch_size=1, in_channels=2 * ch, model_name='ink', autoconfigure=bool(mc.get('autoconfigure', True)), spacing=[1., 1.], targets={k: {**v, 'z_projection_mode': 'none'} for k, v in c['targets'].items()}, enable_deep_supervision=False, op_dims=2)
    net = Local3DStem2DUNet(NetworkFromConfig(man), input_depth=17, stem_channels=ch); net.load_state_dict(d['model']); return net.eval().to(DEV)


def level(x):
    """a tile in units of its own spread: median and median deviation, after cutting the darkest and brightest percent"""
    f = x.flatten(1).float(); lo, med, hi = (torch.stack([q[::7].quantile(p) for q in f])[:, None] for p in (.01, .5, .99)); f = f.clamp(lo, hi) - med; s = f.abs().median(1, keepdim=True).values.clamp(min=1) * 1.4826; return (f / s).view(x.shape)


@torch.inference_mode()
def read(net, tile, layers, mask, back=False):
    """layers: 21 x H x W in grey steps, layer 0 on the side of -normal -> ink, 0 .. 1; four mirror images averaged, tiles overlap by half"""
    v = torch.from_numpy(np.clip(layers, 0, 255).round().astype('u1')).to(DEV); c = v.shape[0] // 2 - 8; v = v[c:c + 17]; v = v if back else v.flip(0); H, W = mask.shape; ph, pw = max(0, tile - H), max(0, tile - W); v = torch.nn.functional.pad(v, (0, pw, 0, ph)); h, w = v.shape[1:]
    at = lambda n: sorted({*range(0, n - tile + 1, tile // 2), n - tile}); win = torch.hann_window(tile + 2, periodic=False, device=DEV)[1:-1]; win = win[:, None] * win[None] + 1e-3; s, z = torch.zeros(h, w, device=DEV), torch.zeros(h, w, device=DEV)
    for y in at(h):
        for x in at(w):
            if mask[y:y + tile:4, x:x + tile:4].mean() < .03: continue
            t = level(v[None, :, y:y + tile, x:x + tile])[:, None]; o = 0
            for f in ((), (-1,), (-2,), (-1, -2)):
                with torch.autocast('cuda', dtype=torch.bfloat16, enabled=DEV == 'cuda'): r = net(torch.flip(t, f) if f else t)
                r = r['ink'] if isinstance(r, dict) else r; r = torch.sigmoid((r[0] if isinstance(r, (list, tuple)) else r).float())[0, 0]; o = o + (torch.flip(r, f) if f else r) / 4
            s[y:y + tile, x:x + tile] += o * win; z[y:y + tile, x:x + tile] += win
    return np.where(mask, (s / z.clamp(min=1e-9)).cpu().numpy()[:H, :W], 0)


def looks(net, tile, layers, mask, back=False):
    return read(net, tile, layers, mask, back), np.rot90(read(net, tile, np.rot90(layers, 1, (1, 2)).copy(), np.rot90(mask).copy(), back), -1)


def published(scroll, place, r0, r1, c0, c1, depth=21):
    """the published volume at the very same points, straight lines between its voxels"""
    g = sfp.mesh(place); P, n, m = sfp.dense(g, sfp.spacing(place, g), r0, r1, c0, c1); vol = sfp.Volume(scroll); out = np.zeros((depth, *m.shape), 'f4')
    for i, l in enumerate(np.arange(depth) - depth // 2):
        q = P[m] + l * n[m]; f = np.floor(q).astype(int); w = q - f; v = 0.
        for o in np.ndindex(2, 2, 2): v = v + vol.at(f + o) * np.prod(np.where(o, w, 1 - w), 1)
        out[i][m] = v
    return out


def main():
    A = sys.argv[1:]; back = '--back' in A; A = [a for a in A if a != '--back']
    if len(A) != 10: sys.exit(__doc__)
    z = np.load(A[0]); part = [int(a) for a in A[2:6]]; notes = json.load(open(A[0][:-4] + '.zarr/.zattrs')); m = z['mask']; ours = np.where(m, (z['even'] + z['odd']) / 2 * z['grey_scale'] + z['grey_offset'], 0); pub = published(notes['scroll'], A[1], *part); net, tile = load(A[6], A[8]), int(A[7])
    a, b = looks(net, tile, pub, m, back), looks(net, tile, ours, m, back); I = {'published volume': (a[0] + a[1]) / 2, 'our reconstruction': (b[0] + b[1]) / 2, 'one look at each': (a[0] + b[1]) / 2}; lo, hi = np.percentile(I['published volume'][m], [55, 99.3]); T = []
    for k, x in I.items(): im = Image.fromarray((np.where(m, 1 - np.clip((x - lo) / (hi - lo), 0, 1), .5) * 255).astype('u1')); ImageDraw.Draw(im).text((8, 6), f'ink from {k}' if 'look' not in k else 'ink, one look at each', fill=0); T += [np.asarray(im), np.zeros((6, im.width), 'u1')]
    Image.fromarray(np.vstack(T[:-1])).save(A[9]); np.savez(A[9].rsplit('.', 1)[0] + '_ink.npz', **{k.replace(' ', '_'): x.astype('f4') for k, x in I.items()}, mask=m); print('published with ours: r =', round(float(np.corrcoef(I['published volume'][m], I['our reconstruction'][m])[0, 1]), 3), '->', A[9])


if __name__ == '__main__':
    main()
