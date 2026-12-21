# One Image: Rain Starts the Second the Laundry Goes Out

[![make.fun competition](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/funtoons/rain-laundry-20261221/rank.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/funtoons/rain-laundry-20261221/reward.svg)](https://make.fun/c/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)

Entry for the make.fun competition
[One Image: Rain Starts the Second the Laundry Goes Out](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11).

`main.py` is a pure Python standard-library program (no Pillow) that draws one
1024x1024 scene at 2x supersampling, box-downsamples it, and encodes a PNG
with `struct` + `zlib` to `/output/entry.png`. The scene: a smug sun, one
sly dark cloud parked exactly over a fresh line of laundry, the first fat
raindrops splashing onto the clothes, and the owner below with hands on her
cheeks realizing the sky waited for this moment. A bird with its own umbrella
is already leaving; the cat is not impressed.

Run it with:

```sh
python3 -P -s main.py
```

Deterministic and offline: fixed geometry and seed, byte-identical output on
every run.
