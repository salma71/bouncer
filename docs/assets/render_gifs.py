#!/usr/bin/env python3
"""Render hero.gif and terminal.gif from the animated SVGs, for viewers that don't play SVG animation.

Needs Google Chrome (or Chromium), Node, Pillow, and puppeteer-core installed somewhere:
    npm i --prefix /tmp/pp puppeteer-core
    PUPPETEER_DIR=/tmp/pp/node_modules python3 docs/assets/render_gifs.py
The SVGs stay the source of truth. Regenerate them first with build_assets.py.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

OUT = Path(__file__).resolve().parent
CHROME = next((c for c in (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    shutil.which("google-chrome") or "", shutil.which("chromium") or "") if c and Path(c).exists()), None)

def render(name: str, loop: float, fps: float) -> None:
    from PIL import Image
    svg = (OUT / f"{name}.svg").read_text()
    w, h = (int(x) for x in re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
    n = int(loop * fps)
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        env = dict(os.environ, NODE_PATH=os.environ["PUPPETEER_DIR"])
        subprocess.run(["node", str(OUT / "render_frames.mjs"), str(OUT / f"{name}.svg"), str(tmp), str(loop), str(fps), CHROME],
                       check=True, env=env)
        jobs = [(None, None, None, None, tmp / f"f{i:04d}.png", tmp) for i in range(n)]
        frames = [Image.open(j[4]).convert("RGB") for j in jobs]
        pal = frames[len(frames) // 2].quantize(colors=96, method=Image.Quantize.MEDIANCUT)
        q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
        q[0].save(OUT / f"{name}.gif", save_all=True, append_images=q[1:], duration=int(1000 / fps),
                  loop=0, optimize=True, disposal=1)
    print(f"wrote {name}.gif  {w}x{h}  {n} frames  {(OUT / f'{name}.gif').stat().st_size // 1024} KB")


if __name__ == "__main__":
    if not CHROME:
        sys.exit("Chrome or Chromium not found")
    render("hero", 20, 8)
    loop = float(re.search(r"animation:k0 ([\d.]+)s", (OUT / "terminal.svg").read_text()).group(1))
    render("terminal", loop, 4)
    loop = float(re.search(r"animation:k0 ([\d.]+)s", (OUT / "terminal_real.svg").read_text()).group(1))
    render("terminal_real", loop, 4)
    render("desktop", 24, 4)
