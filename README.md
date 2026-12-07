# Astral Age Sprint: One Minute of Star Magic

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/chuen4802-rgb/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/chuen4802-rgb/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A vertical video, 30 to 90 seconds long, as the pilot for an 80s New Age
space magic fantasy series. Nebula skies, chrome geometry, glowing sigils,
synth pads, and a hooded traveller who turns up in the first shot and is
remembered by the last.

Everything in the video is original: the characters, the visuals and the
sound were made by this entry's own program. No real people, no borrowed
clips, art, music, logos or characters from other properties.

## The video

`video.mp4` — 1080×1920 vertical, H.264 + AAC, about 58 seconds. Eight
shots tell one small journey in order:

1. **Opening** — the hooded traveller stands on a dune beneath a ringed
   planet: *Astral Age*.
2. **I · The Signal** — a glowing sigil burns above a floating chrome
   pyramid.
3. **II · The Crystals Sing** — the traveller walks a field of glowing
   crystal shards.
4. **III · The Gate Opens** — a giant chrome torus, a sigil, and the
   traveller walking through.
5. **IV · The Traveller** — close on the hooded traveller, sigil blazing
   behind, staff orb lit.
6. **V · The City of Chrome** — a ziggurat of chrome slabs under floating
   rings.
7. **VI · The Threshold** — a swirling portal vortex; the traveller stands
   at its edge.
8. **Closing** — the traveller from behind, facing the dawn nebula and the
   ringed planet again: *the journey remembers you*.

## How it was made

`generate_video.py` draws all eight shots from scratch with Pillow
(Python): nebula gradients and blurred colour clouds, star fields, chrome
rings and pyramids, glowing sigil circles, crystal shards, and the original
hooded traveller silhouette (cloak, hood, staff with a glowing orb). No
stock footage, no borrowed images, nothing downloaded.

It then gives each shot slow Ken Burns motion with ffmpeg `zoompan`,
crossfades the shots together, and mixes a synth-pad soundtrack
synthesised with ffmpeg oscillators (six detuned sine waves plus filtered
pink noise) — no recorded music.

Run it on your own machine (needs Python 3 with Pillow and ffmpeg):

```sh
python3 generate_video.py --out video.mp4
```

`keyframes.jpg` is the sheet of eight stills made from `video.mp4` with
the exact commands in the competition rules (equal spacing, 248×441 each,
tiled 4×2).

## The entry point

`main.py` (Python 3.13, standard library only) copies `keyframes.jpg` to
`/output/entry.png` (or `$MAKEFUN_OUTPUT_DIR/entry.png`) and prints that
path — the image the judge sees.

## License

MIT — see [LICENSE](LICENSE).
