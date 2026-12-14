"""SVG -> PNG bang Chrome headless. python render.py <svg_dir> <png_dir> [ten...]"""
import re
import subprocess
import sys
from pathlib import Path

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def render(svg: Path, png: Path):
    s = svg.read_text(encoding="utf-8")
    w, h = map(float, re.search(r'width="([\d.]+)" height="([\d.]+)"', s).groups())
    html = svg.with_suffix(".html")
    html.write_text(
        "<!doctype html><html><head><meta charset='utf-8'><style>html,body{margin:0;padding:0;background:#fff}"
        "svg{display:block}</style></head><body>" + s + "</body></html>",
        encoding="utf-8",
    )
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
        f"--window-size={int(w)},{int(h)}", "--force-device-scale-factor=2",
        f"--screenshot={png.resolve()}", html.resolve().as_uri(),
    ], check=True, capture_output=True, timeout=60)


if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    names = sys.argv[3:]
    for svg in sorted(src.glob("*.svg")):
        if names and svg.stem not in names:
            continue
        render(svg, dst / f"{svg.stem}.png")
        print("ok", svg.stem)
