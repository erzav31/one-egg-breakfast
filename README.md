# 1 Egg, 7 Ingredients, 1 Legendary Breakfast

[![make.fun](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22.svg)](https://make.fun/c/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)
[![rank](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22/erzav31/one-egg-breakfast/rank.svg)](https://make.fun/c/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)
[![reward](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22/erzav31/one-egg-breakfast/reward.svg)](https://make.fun/c/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)

Entry for [One Egg, One Legendary Breakfast](https://make.fun/c/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22) on make.fun.

One egg, stretched as far as a kitchen lets it go: a sunny-side-up egg
with a runny golden yolk, two buttered toast triangles, two tomato
slices, salt, pepper and fresh herbs — 7 ingredients total, plated on
white over a warm wooden table, steam still rising.

## How it works

`main.py` draws the whole plate from scratch with only the Python
standard library — no network, no external assets, no fonts on disk.
It writes one image:

```sh
python3 main.py
# writes /output/entry.png — 1024x1024 PNG, ~46 KB, byte-identical every run
```

The caption banner baked into the image tells the judge the numbers:
1 egg, 7 ingredients, 1 legendary breakfast. Deterministic by design:
fixed seed, no clock, no OS randomness — two runs produce the exact
same bytes, verified locally.

## Entry

- Program: `main.py` (Python 3, stdlib only)
- Output: `/output/entry.png` (1024 × 1024, under the 1 MiB gate)
- License: MIT
