"""Regenerate the MCP Guard logo: brand/icon.png, brand/icon@2x.png and panel/icons.js.

The logo is the Material Design Icons `shield` with `hub` scaled into it (Pictogrammers,
Apache-2.0; see the README's Credits). The PNGs show a white hub on the blue shield; the icon
set needs one single-colour path, so there the hub is cut out of the shield.

Run from the repository root (needs ImageMagick's `magick`):

    nix-shell -p 'python3.withPackages (p: [ p.fonttools p.skia-pathops ])' imagemagick \
      --run 'python tools/brand/make_logo.py'
"""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import tempfile

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
import pathops

ROOT = Path(__file__).resolve().parents[2]
COMPONENT = ROOT / "custom_components" / "mcpguard"
BLUE = "#03a9f4"  # Home Assistant's default primary colour, as the panel uses
SHIELD = "M12,1L3,5V11C3,16.55 6.84,21.74 12,23C17.16,21.74 21,16.55 21,11V5L12,1Z"
HUB = (
    "M8.4 18.2C8.8 18.7 9 19.3 9 20C9 21.7 7.7 23 6 23S3 21.7 3 20 4.3 17 6 17C6.4 17 6.8 17.1 7.2 17.3L8.6 15.5"
    "C7.7 14.5 7.3 13.1 7.5 11.8L5.5 11.1C5 11.9 4.1 12.5 3 12.5C1.3 12.5 0 11.2 0 9.5S1.3 6.5 3 6.5 6 7.8 6 9.5"
    "V9.7L8 10.4C8.6 9.2 9.8 8.3 11.2 8.1V5.9C10 5.6 9 4.4 9 3C9 1.3 10.3 0 12 0S15 1.3 15 3C15 4.4 14 5.6 12.8 5.9"
    "V8.1C14.2 8.3 15.4 9.2 16 10.4L18 9.7V9.5C18 7.8 19.3 6.5 21 6.5S24 7.8 24 9.5 22.7 12.5 21 12.5"
    "C19.9 12.5 19 11.9 18.5 11.1L16.5 11.8C16.7 13.1 16.3 14.5 15.4 15.5L16.8 17.3C17.2 17.1 17.6 17 18 17"
    "C19.7 17 21 18.3 21 20S19.7 23 18 23 15 21.7 15 20C15 19.3 15.2 18.7 15.6 18.2L14.2 16.4"
    "C12.8 17.2 11.2 17.2 9.8 16.4L8.4 18.2Z"
)
# The hub at 52 % size, centred on (12, 11.3): the middle of the shield's broad part.
SCALE, CX, CY = 0.52, 12.0, 11.3
HUB_TRANSFORM = f"translate({CX} {CY}) scale({SCALE}) translate(-12 -12)"


def cut_out_path() -> str:
    """Shield minus hub, as one path for the icon set (ha-icon draws a single fill)."""
    shield, hub = pathops.Path(), pathops.Path()
    parse_path(SHIELD, shield.getPen())
    parse_path(HUB, TransformPen(hub.getPen(), (SCALE, 0, 0, SCALE, CX - 12 * SCALE, CY - 12 * SCALE)))
    pen = SVGPathPen(None, ntos=lambda v: f"{round(v, 2):g}")
    pathops.op(shield, hub, pathops.PathOp.DIFFERENCE).draw(pen)
    return str(pen.getCommands())


def write_pngs() -> None:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="2 0 20 24">'
        f'<path fill="{BLUE}" d="{SHIELD}"/>'
        f'<path fill="#ffffff" transform="{HUB_TRANSFORM}" d="{HUB}"/></svg>'
    )
    with tempfile.TemporaryDirectory() as tmp:
        for size, name in ((256, "icon.png"), (512, "icon@2x.png")):
            src = Path(tmp) / f"{size}.svg"
            src.write_text(svg.format(size=size))
            subprocess.run(
                [
                    "magick",
                    "-background",
                    "none",
                    "-density",
                    "600",
                    str(src),
                    "-strip",
                    "-resize",
                    f"{size}x{size}",
                    "-gravity",
                    "center",
                    "-extent",
                    f"{size}x{size}",
                    f"PNG32:{COMPONENT / 'brand' / name}",
                ],
                check=True,
            )


def write_icon_set(path: str) -> None:
    js = COMPONENT / "panel" / "icons.js"
    text, count = re.subn(r'logo: "[^"]*"', f'logo: "{path}"', js.read_text())
    if count != 1:
        raise SystemExit(f"could not find the logo entry in {js}")
    js.write_text(text)


if __name__ == "__main__":
    write_pngs()
    write_icon_set(cut_out_path())
    print("wrote brand/icon.png, brand/icon@2x.png and panel/icons.js")
