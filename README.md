# Straight from the projections

**The old 9 µm volumes lose fine detail in the outer part of the scroll, and with it the ink. The new volumes bring it back. This page shows where, scroll by scroll, and what it does to the letters.**

![Letters from the outer part of PHerc. 139, read on the old and on the new volume](letters.png)

*Letters of PHerc. 139 in the outer part of the scroll, read by the same ink model (argus-v3) on the old and on the new volume; darker is more ink, the number is the AUC against the label. Picked by rank among the 119: the five that gain most, then those at a quarter, a half and three quarters of the ranking, and the one that loses most. Labels: [GreenTomato5](https://huggingface.co/datasets/GreenTomato5/herculaneum-strips).*

Every 9 µm scan is made of two half-scans (three for PHerc. 268): one sees the inside of the scroll, the other a ring around it. We held the old volumes against the team's new ones of 23 December 2026, block by block and without any ink model. On most scrolls they are the same inside, and part where the outer half-scan begins. On PHerc. 139 we could measure what that means for reading. So whoever has read one of these scrolls on the old volume can see here which part to read again.

The small program that led to this is here too: it rebuilds the layers along any traced sheet (tifxyz) straight from the raw ESRF BM18 projections, without downloading them.

## Where to read again

![How much old and new volume differ, by distance from the rotation axis, for twelve scrolls](volumes.png)

*One dot is one block of 128³ voxels of papyrus. Its height is the share of the structure of 8 to 12 voxels (about 0.1 mm, the size of detail that carried the ink on PHerc. 139) that the two volumes do not have in common: 1 − correlation, on a logarithmic scale. The grey line is where the outer half-scan begins, read from the headers of the raw projections.*

<!-- table -->
| scroll | the outer half-scan begins at | the volumes differ inside | and outside | the outer part is out of place by |
|---|---|---|---|---|
| PHerc. 125 | 1,987 | 0.3 % (408 blocks) | 3.1 % (55) | 0.8 voxels |
| PHerc. 139 | 1,104 | 0.2 % (268 blocks) | 2.1 % (170) | 0.6 voxels |
| PHerc. 191 | 1,987 | 0.2 % (362 blocks) | 2.2 % (86) | 0.4 voxels |
| PHerc. 211 | 1,767 | 0.2 % (385 blocks) | 1.6 % (70) | 0.6 voxels |
| PHerc. 257 | 1,987 | 0.3 % (409 blocks) | 1.9 % (48) | 0.6 voxels |
| PHerc. 268 | 1,619 | 4.0 % (187 blocks) | 6.3 % (280) | 0.8 voxels |
| PHerc. 358 | 1,878 | 0.7 % (379 blocks) | 5.5 % (76) | 1.4 voxels |
| PHerc. 813 | 1,767 | 0.1 % (362 blocks) | 0.7 % (87) | 0.2 voxels |
| PHerc. 814 | 883 | 0.1 % (232 blocks) | 0.6 % (201) | 0.7 voxels |
| PHerc. 1203 | 1,215 | 0.2 % (278 blocks) | 1.0 % (154) | 0.5 voxels |
| PHerc. 1218 | 1,265 | 1.1 % (316 blocks) | 3.0 % (121) | 0.6 voxels |
| PHerc. 1447 | 1,643 | 1.2 % (351 blocks) | 2.3 % (96) | 0.5 voxels |
| PHerc. 1545 (our own rebuild) | 1,546 | 0.3 % (146 blocks) | 0.9 % (721) | 0.4 voxels |
<!-- /table -->

*Distances in voxels of the old volume from the middle of its slices. Median over the blocks. Out of place: how far the outer part lies from where the inner part says it should. The new volumes are `…-vctomo-pag1000-…`, the last one for each scroll.*

- **PHerc. 125, 139, 191, 211 and 257: read again from the grey line outwards.** Behind the line the difference is seven to thirteen times what it is before it. Inside, old and new volume are the same to a few parts in a thousand; what was read there need not be read again.
- **PHerc. 813, 814 and 1203** have the same step, but a smaller one.
- **PHerc. 358 parts from its new volume little by little**, from the axis outwards. The farther out, the more there is to gain from reading again. But the new volume is not the last word there: Chris Scheirer [found](https://github.com/ScrollPrize/villa/issues/3165) that in both volumes the outer half-scan is still turned by about 0.1°. Beyond some 1,680 voxels from the centre edges can show up twice. With the labels and the loading code of this repository they [measured](https://discord.com/channels/1079907749569237093/1586861236446953543) what such a turn does to reader-v3 on PHerc. 139 and 814: where it moves the papyrus as far as in the middle of that outer part, the reader finds about 60 % of the labelled ink instead of 70 %.
- **PHerc. 268, 1218 and 1447, the three scans at 8.64 µm, differ everywhere**, near the axis too. How much that costs the ink is another question: on PHerc. 1447 it is little (below).
- **PHerc. 1545 has no new volume yet.** We rebuilt parts of it, most of them in the ring, with the team's `vc_tomography`. The old volume is one of the better ones: 0.3 % inside, 0.9 % in the ring.
- **PHerc. 800 and 826 have no new volume either**; nothing is measured there.

What is behind it: the two half-scans did not stand in quite the same place, and the old volumes were put together as if they had. In the scans at 8.64 µm the scroll also climbed 0.3 % faster than the old reconstruction believed, so every piece of papyrus was put together from pictures at slightly different heights. Both are described by [HARMOS](https://github.com/AndreasHad04/vctomo-align), and `vc_tomography` measures and corrects them. New here is what it costs: where detail is lost, on which scrolls, and how much ink comes back.

**To read again:** move your segments to the new volume with HARMOS (its places are 0.1 voxels off in the median; we checked 80 places of our own patches on PHerc. 191 and found 0.06), and render them there.

## What it means for the ink

### 200 letters

[GreenTomato5](https://huggingface.co/datasets/GreenTomato5/herculaneum-strips) labelled the complete letters on the published sheets of PHerc. 139. We cut the sheet around each of them out of both volumes and read both with the same models at the same depth. The score of a letter is the AUC of ink against background inside its box, here as the mean of the letters:

| | 81 letters inside, old → new | 119 in the ring, old → new | gain in the ring (95 % interval) | better on |
|---|---|---|---|---|
| argus-v3 | 0.891 → 0.898 | **0.850 → 0.891** | +0.041 (+0.031 to +0.052) | 96 of 119 |
| reader-v3 | 0.893 → 0.900 | **0.851 → 0.895** | +0.044 (+0.034 to +0.055) | 101 of 119 |
| ink_9um s43 | 0.832 → 0.854 | **0.778 → 0.841** | +0.063 (+0.050 to +0.076) | 103 of 119 |

![Score of every letter by its distance from the axis, on the old and on the new volume](letters_by_radius.png)

*Every dot is a letter (argus-v3), the lines are means over 300 voxels.*

- **On the new volume a letter in the ring is read almost as well as one inside.** On the old volume it is not, and the farther out, the worse.
- What could favour one side favours the old volume here: the letters were labelled on its sheets, argus-v3 learned from labelled parts of this scroll in it, and the depth is the one that is best on it.
- **PHerc. 814**, where the two volumes differ less, gains less, and in the same place: of 96 letters the 63 in the ring gain +0.022 (+0.013 to +0.032) with argus-v3, +0.025 (+0.013 to +0.036) with reader-v3 and +0.043 (+0.028 to +0.059) with ink_9um s43, the 33 inside +0.009, +0.013 and +0.030.

The place of each letter in the new volume was found by a straight line through 16 blocks of 64³ voxels around it (0.03 voxels left over, median). Every letter: [letters.json](letters.json).

### 26 places picked before the new volume existed

26 places on published sheets of PHerc. 139, picked by a fixed recipe before the new volume existed. Three reconstructions of the same photographs: the old volume (`20250728140407`), the new one (`20261223220525`, made with `vc_tomography`) and our own rebuild, which uses the inner half-scan alone. The reference is the ink read from the separate 2.4 µm scan. Average precision:

| 17 places in the ring (1,400 voxels or more from the axis; it begins at 1,104) | old volume | our rebuild | new volume |
|---|---|---|---|
| reader-v3 | 0.36 | 0.43 | **0.46** |
| argus-v3 | 0.37 | 0.42 | **0.48** |
| ink_9um | 0.27 | 0.29 | **0.35** |

- **The new volume wins on 14, 15 and 17 of the 17 places in the ring.** The gain is +0.098, +0.111 and +0.083 (95 % intervals: +0.057 to +0.140, +0.066 to +0.158, +0.057 to +0.113).
- **Inside it (under 1,000 voxels, 9 places) little changes:** +0.028, +0.016 and +0.027, each within chance on its own.
- **The photographs hold the ink; the old volume lost part of it.** Our rebuild shares no code with the new volume, only the photographs, and it gains on the same places (the two gains go together place by place: r = 0.84 for reader-v3 and for argus-v3, 0.44 for ink_9um).
- **PHerc. 1447 gains little.** Two windings there have published ink labels ([YoussefMoNader](https://huggingface.co/datasets/YoussefMoNader/ink-8um-pherc1447-surfaces)): four squares, 1,170 to 1,920 voxels from the axis. Average precision goes from 0.69 to 0.70 with argus-v3, from 0.67 to 0.70 with nestorvfx D and from 0.65 to 0.70 with Reader V5 (all pixels together).

![Four held-out places: the reference, and reader-v3 on the three reconstructions](far_fields.png)

*Four of the 17 places (512 × 1024 voxels each, darker is more ink): the three where the new volume gains most, and the one where it loses most. All 9 µm sources were read in exactly the same way.*

**What to do with it.**

- Read ink on the new volume where there is one (ten of the 13 scrolls of the 2027 ink prize). It was at least as good with every model on both scrolls that we could test.
- Do not average old and new in the ring: the new volume alone is better (+0.098 against +0.074 for reader-v3, +0.111 against +0.067 for argus-v3).
- Before new volumes are made for PHerc. 800, 826 and 1545 it is worth merging a fix: on scans made of two half-scans `vc_tomography` drew bright bands across the slice wherever dense rays meet the seam. [Pull request 3157](https://github.com/ScrollPrize/villa/pull/3157) removes them; on PHerc. 1545 they show at five of the six heights we tried, and 12 to 21 % of the voxels change.
- Our own rebuild is no longer the best choice where a new volume exists. It is a short independent implementation (one file, PyTorch) to check other reconstructions against.

**What we do not know.**

- How much ink the ring gives back on the other scrolls. We had a finer scan to compare with only on PHerc. 139, and labels only on PHerc. 139, 814 and 1447. The first table says where the volumes differ, not how much ink is in the difference.
- Neither judge is a human transcription. The reference for the 26 places is the output of a model (on the 2.4 µm scan of the same sheet). The labels of the letters are an ink map of the open data, cut off at a level and touched up by hand; from which scan that map comes is not said.

**Prior art.** The official reconstruction tool is `vc_tomography` in [ScrollPrize/villa](https://github.com/ScrollPrize/villa) (folder `foundation/vc_tomography`). It reads the same projections from the bucket by byte ranges, calibrates far more than this program does, and can also render a tifxyz sheet straight from the projections. In its legacy mode it reproduces the old volume (r = 0.96 to 0.97 at every radius from 400 to 1,700 voxels of one slice), so the old volume is what the legacy pipeline gives, and the difference is between pipelines. That the new volume helps a little on PHerc. 1447 was reported by [keethesh/vctomo-ink](https://github.com/keethesh/vctomo-ink).

## The trial

Rule to be tested, found on seven earlier fields: *our rebuild helps where the sheet lies far from the rotation axis.* Rule, recipe and places were fixed on 23 December, before the new volume was published; it was added on 25 December with the same program, the same models and the same places. Why it is the distance that counts, the ring of the outer half-scan, we found only on 26 December, with the comparison above.

- **Fields.** 512 × 1024 voxels of the flattened sheet, 21 layers. Wraps and heights used while the rule was found were excluded (seven wraps; heights within 700 voxels of 4300 and 6700). A place qualifies if 97 % of it is papyrus, the inner series of projections sees all of it, and the reference shows 3 to 45 % ink. Far means a median radius of 1,400 voxels or more, near means under 1,000. The three heights with the most far places were taken (at least 1,200 voxels apart); at each, at most one place a wrap, at most six far and three near, in a seeded shuffle, and nothing closer than 300 voxels to a place already taken. The chosen places are in `trial/*/fields.json`. The scripts that fetched and read the fields lean on our own helper code and are not included; the recipe here is complete, and so are the tables.
- **Reference.** The published ink picture of the same segment made from the 2.4 µm scan (`…-2.399um-…-new_canon_autoresearch_recipe-…-ds8.jpg` in the segment's `ink-detection` folder), thresholded at half. It is moved by up to 40 voxels to fit best against reader-v3 **on the published volume**, so the alignment favours the published volume, not ours.
- **The new volume.** The sheets were traced on the old volume. For each place a linear shift was fitted to 40 blocks of 64³ voxels around the sheet (error left over: 0.04 voxels, median), and the layers were cut from the new volume at the shifted points.
- **Reading.** Every source is read twice, as it lies and turned by a quarter, and the two are averaged. Models: reader-v3 (tile 384), argus-v3 (tile 256) and the team's ink_9um model, seed 43 (tile 128). The score is average precision on every fifth voxel of the field; the intervals are bootstrap intervals over fields.

Gain in average precision over the old volume read the same way (95 % interval; places that gain):

| PHerc. 139 | old volume | new volume | rebuilt, phase 0.7 | rebuilt, phase 5 |
|---|---|---|---|---|
| **far, 17 places** (radius 1,404 to 1,637) | | | | |
| reader-v3 | 0.359 | **+0.098** (+0.057 … +0.140), 14 | +0.066 (+0.026 … +0.109), 13 | +0.057 (+0.015 … +0.100), 12 |
| argus-v3 | 0.368 | **+0.111** (+0.066 … +0.158), 15 | +0.055 (+0.009 … +0.102), 12 | +0.046 (+0.007 … +0.085), 12 |
| ink_9um s43 | 0.265 | **+0.083** (+0.057 … +0.113), 17 | +0.024 (−0.002 … +0.048), 13 | +0.045 (+0.018 … +0.072), 15 |
| **near, 9 places** (radius 658 to 996) | | | | |
| reader-v3 | 0.600 | +0.028 (−0.004 … +0.060), 8 | −0.005 (−0.030 … +0.023), 3 | −0.016 (−0.038 … +0.009), 1 |
| argus-v3 | 0.593 | +0.016 (−0.017 … +0.051), 6 | +0.000 (−0.023 … +0.028), 4 | −0.000 (−0.018 … +0.023), 3 |
| ink_9um s43 | 0.498 | +0.027 (−0.000 … +0.062), 6 | −0.011 (−0.042 … +0.027), 2 | −0.005 (−0.031 … +0.018), 4 |

Controls on the far fields: blurring the published layers, sharpening them, or reading them once instead of twice changes the score by 0.003 or less. So the gain is not a matter of sharpness or of reading twice.

PHerc. 0841, same recipe: two far fields (radius 1,409 and 1,426) and four near ones had a reference. Far, phase 0.7 / phase 5: reader-v3 +0.026 / +0.060, argus-v3 +0.043 / +0.048, ink_9um −0.077 / +0.113. Near: reader-v3 −0.001 / +0.019, argus-v3 +0.022 / +0.020, ink_9um +0.021 / +0.058. The direction agrees with the rule for two of three models, and the number of far fields is too small for a conclusion.

Every field and every number is in `trial/summary.txt`; `python trial/summary.py trial/PHerc0139 trial/PHerc0841` recomputes it from the tables.

### Explanations we tested and ruled out

Measured on the fields the rule was found on, not on the held-out ones.

- **Noise.** Each half of the projections alone keeps the gain.
- **The phase filter.** Strengths 0.7, 2.5, 5 and 15 all gain.
- **Sharpness.** Blurring or sharpening the published layers does nothing (above).
- **A shift in depth.** The rebuild wins at each of five depths.
- **A wrong axis.** The rebuild is sharpest within 0.3 pixel of the axis the program found.
- **A better fit to the reference.** Fitting the reference to each source on its own leaves the gain unchanged.
- **Slow background.** The gain is carried by detail of 6 to 20 voxels.

**What we had ruled out by mistake.** Until 26 December this list also named the seam between the two half-scans, because of two fields of PHerc. 841 that seemed to gain although they lie inside its ring (radius 1,409 and 1,426; the ring begins at 1,767). Two fields were too little to go by. On far fields of PHerc. 139 the published layers agree with ours only to 0.78 to 0.95 in the band of 8 to 24 voxels, while our two halves agree with each other to 0.99: ours use the inner half-scan alone, the old volume mixes in the outer one, out of place.

## Use

```bash
pip install -r requirements.txt
python sfp.py scan  PHerc0841            # what the scan is (seconds)
python sfp.py flats PHerc0841            # light, dark and fixed pattern of the detector (under a minute)
python sfp.py sheet PHerc0841 MESH 1904 2416 896 1920 out --phase 5
python test_sfp.py                       # made-up helical scans with known densities (a minute on a GPU)
python compare_volumes.py PHerc0139 out.json --blocks 480   # old against new volume (a few minutes, about 10 GB of reading)
python compare_volumes.py --table volumes/*.json
```

`MESH` is a tifxyz folder or its address, for example
`https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0841/segments/20260220213127-w00/mesh/20260220213127-on-20250821151531-9.366um.tifxyz`.
The four numbers are rows and columns in voxels of the flattened sheet. Several sheets at one height share the projections: give them in one call (`MESH R0 R1 C0 C1 OUT`, repeated).

The geometry of PHerc. 0139 and PHerc. 0841 comes with the program (`geometry/`). For another scroll of the July 2025 BM18 series, `python sfp.py align SCROLL` finds it against the published volume (10 to 20 minutes on one GPU).

Output:

- `out.npz`: `even` and `odd` (depth × rows × columns, attenuation per voxel, float), `mask`, and `grey_scale`, `grey_offset` that turn them into the grey steps of the published volume. Their mean is the full exposure.
- `out.zarr`: a plain Zarr v2 group with `mean`, `even`, `odd` (uint8, in those grey steps) and `mask`, which the ink programs can read as a surface volume.

The line above, in a clean folder on one RTX 4090 that was shared with another job: 20,634 projections, 40 GB read out of about 2.4 TB, under 10 minutes.

To compare ink on your own sheet:

```bash
python ink_demo.py out.npz MESH 1904 2416 896 1920 reader-v3.pth 384 path/to/villa/vesuvius/src/vesuvius picture.png
```

It reads the published volume, the rebuild, and one look at each with a public model ([reader-v3](https://huggingface.co/domenicor046/reader-v3) or argus-v3), and writes them side by side.

## How it works

- **Scan.** Turns, angles, heights, the offset of the axis and the place of every frame inside its file are read from the HDF5 headers. A frame is stored uncompressed at a known place, so the few detector rows that look at a piece of papyrus are fetched with HTTP range requests. (In these files frames 65 to 99 sit 6,272 bytes further than an even spacing would suggest; the program reads the real offsets and checks a sample of frames against h5py.)
- **Geometry.** Three unknown signs and five numbers. A coarse slice is matched against all turns, both mirror images and 25 heights of the published volume; then the axis, the turn, the height and the centre are refined together on small blocks at full sharpness, near to and far from the axis.
- **Reconstruction.** Parallel beam, half acquisition, helix. Lines near the axis are seen twice in a turn; the two views get weights that add up to one before the ramp filter, and the tails of the filter are kept beyond the edge of the detector, so the density is right at every radius (`test_sfp.py` checks this with the axis on either side and for helices of any overlap). Phase filter 1 / (1 + p k²). Linear interpolation at the exact points of the mesh and along its normals. No volume is built.
- **Two halves.** The even and the odd projections are reconstructed separately. Where they agree, what is seen is not noise.
- **Coverage.** Every point knows which share of a full turn has seen it; what is below 98 % is masked, not guessed.

## Limits

- Only the inner series ("HA") is used: on PHerc. 0139 everything within about 1,840 voxels of the axis, on PHerc. 0841 about 2,060. Points further out are masked.
- No correction of detector distortion, axis tilt or drift. `vc_tomography` has them.
- The two halves share the flat field, the geometry and the detector pattern, so errors of those are shared too. High agreement of the halves means "not noise". It does not mean "right".
- The geometry is found against the published volume, so the rebuild is tied to it in position.
- Tried on PHerc. 0139 and PHerc. 0841 only.

## Licence

Code: MIT. The scans belong to the Vesuvius Challenge and are CC BY-NC 4.0; nothing of them is included here except the small picture above. The ink models belong to their authors.
