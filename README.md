# Caught Red-Handed: The Guilty Cat

[![make.fun · u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Fajargh/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d-001/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Fajargh/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d-001/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)

**"I WAS NEVER HERE."**

A plump orange tabby sits bolt upright beside a red coffee mug it has
*definitely* just knocked over. One paw is still raised mid-push, dripping
coffee; the other is pressed to its chest in a "who, me?" pose. Its ears are
flattened, sweat drops are flying, its huge eyes dart sideways at the spill,
and it is whistling innocently at the ceiling — while a trail of coffee paw
prints marches from the glossy puddle straight to its stained hind paw.

## How it works

`main.py` is a single, deterministic, offline Python 3.13 program using only
the standard library. It contains a tiny hand-written vector rasterizer —
scanline polygon/ellipse fills, thick strokes, arcs, bézier curves, gradients
and a chunky stroke font for the caption — renders the scene at twice the
final resolution, box-downsamples it for anti-aliasing, and encodes the PNG
directly with `zlib`/`struct`. No image assets, no network, no randomness:
every run produces byte-identical output.

## Run

```sh
python3 -P -s main.py        # writes /output/entry.png (1024x1024)
```

Set `ENTRY_OUT` to write somewhere else for local testing:

```sh
ENTRY_OUT=entry.png python3 -P -s main.py
```

---

Built for the [make.fun bounty](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d&ref=8cvj6bwy).
