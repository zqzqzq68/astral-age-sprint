# astral-age-sprint

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/zqzqzq68/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/zqzqzq68/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

ASTRAL AGE is a 60-second vertical pilot for an 80s New Age space magic fantasy series, generated end to end by its own program: nebula skies, chrome geometry, glowing sigils, synth pads, and one original character — a hooded traveller who arrives in the first shot and returns to close the last. Every pixel and every audio sample is computed here from a fixed seed. No real people, no borrowed clips, art, music, logos or characters.

## Run it

```sh
python3 make_video.py
```

That renders all 1,440 frames (8 shots of 7.5 seconds), synthesises the synth-pad soundtrack, and writes `video.mp4` (1080x1920, H.264 + AAC, 60 seconds), printing its path. It needs Python 3 with Pillow and NumPy, plus ffmpeg on PATH.

`keyframes.jpg` is the sheet of 8 stills the judge sees, made from `video.mp4` with the exact ffmpeg commands from the bounty rules. `main.py` is the program make.fun runs: it copies `keyframes.jpg` to `/output/entry.png` (standard library only) and prints that path.

## Shots

1. The traveller arrives under a nebula, a sigil ring glowing at their feet — "ASTRAL AGE"
2. Chrome geometry: a great rotating icosahedron
3. Glowing sigils: the traveller raises a hand and a rune ring ignites
4. Crystal field: walking between glowing shards
5. Nebula dive: stars streak past, arms open
6. Chrome monoliths and a striped synthwave sun
7. The gate: a great glowing portal opens
8. The traveller returns — same framing as the opening, hand raised, sigil flaring

## Files

- `make_video.py` — the whole generator: visuals, audio, render, encode
- `video.mp4` — the finished pilot (1080x1920, 60 s, H.264 + AAC)
- `keyframes.jpg` — the 8-still sheet (1004x886)
- `main.py` — make.fun entrypoint: hands in `keyframes.jpg` as `/output/entry.png`

---

<sub>Entered on [make.fun](https://make.fun/?ref=nfkp8azx&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
