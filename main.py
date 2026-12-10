"""ASTRAL AGE -- make.fun entrypoint.

Copies the sheet of stills from this video (keyframes.jpg, made from
video.mp4 with the exact ffmpeg commands in the README) to
/output/entry.png and prints that path. Standard library only.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(os.path.join(here, "keyframes.jpg"), out)
    print(out)


if __name__ == "__main__":
    main()
