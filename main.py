"""Astral Age Sprint: One Minute of Star Magic — make.fun entry point.

The video itself (video.mp4) is made before submission by
generate_video.py, a program of this repository run on the author's own
machine. This entry point does the only job the make.fun sandbox allows:
it hands in the sheet of eight stills (keyframes.jpg) that the rules
require, by copying it to /output/entry.png and printing that path.

Standard library only: os and shutil.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "keyframes.jpg")
    if not os.path.isfile(source):
        raise SystemExit("keyframes.jpg not found next to main.py")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(source, out)
    print(out)


if __name__ == "__main__":
    main()
