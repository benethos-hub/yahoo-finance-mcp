# /// script
# requires-python = ">=3.11"
# dependencies = ["resvg-py==0.5.0"]
# ///
"""Render the PNGs of brand/ from brand/icon.svg, and those of architecture/
from architecture/architecture.html.

    uv run assets/render_icon.py            all of them
    uv run assets/render_icon.py --icon     brand/icon.png, 512x512
    uv run assets/render_icon.py --social   brand/social-preview.png
    uv run assets/render_icon.py --diagram  architecture/architecture.png
                                            and architecture-dark.png

The brand assets follow the rules of the benethos-hub organisation (its
.github repository): brand/icon.svg is the source, and both PNGs next to it
are exported from it.

- brand/icon.png, 512x512, the fallback for clients that show no SVG.
- brand/social-preview.png, 1280x640, the image GitHub shows when the
  repository link is shared. It is uploaded by hand under Settings > General
  > Social preview, there is no API for it.
- architecture/architecture.png and architecture-dark.png, how a question
  travels from you through a chat app, or from an agent directly, to this
  server, on to Yahoo and back, for the README and CONCEPT §3. The page
  beside them is the source: edit
  it, open it in a browser to look at it (add #dark to the address for the
  dark colours), and render it again.

icon.svg and icon.png directly in this folder are the copies from before the
brand folder. The MCP Registry entries up to 0.8.5 point at them, so they
stay, and this script no longer writes them.

Run it after every change to the SVG, to the page or to the text below and
commit the results together. The organisation's brand check fails when a PNG
is older than the SVG, and tests/test_assets.py fails when a diagram was not
rendered from the page and the icon as they are.

uv reads the dependency above and runs the script in a throwaway environment,
so the renderer never enters the project's own dependencies. resvg is pinned
because another version may draw the same SVG a few pixels differently. The
preview's text is set in the system's sans-serif font, so it was rendered on
Windows (Segoe UI) and looks a little different elsewhere. The diagram is
drawn by a headless Chromium browser (Chrome, Edge or Chromium), which
resvg cannot stand in for, as the page is HTML and CSS.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from collections.abc import Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
BRAND = HERE / "brand"
ICON_SVG = BRAND / "icon.svg"
ICON_PNG = BRAND / "icon.png"
ICON_SIZE = 512
PREVIEW_PNG = BRAND / "social-preview.png"
PREVIEW_WIDTH, PREVIEW_HEIGHT = 1280, 640
DIAGRAM_SOURCE = HERE / "architecture" / "architecture.html"
# The size of the page in CSS pixels, drawn at twice that.
DIAGRAM_SIZE = (1430, 636)
DIAGRAM_SCALE = 2
# Each image and the fragment that picks its colours on the page.
DIAGRAMS = {
    HERE / "architecture" / "architecture.png": "",
    HERE / "architecture" / "architecture-dark.png": "#dark",
}

# The preview's words. Unofficial is spelled out and nothing borrows Yahoo's
# look: the icon and the colours are the project's own.
PREVIEW = """\
<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="640"
     viewBox="0 0 1280 640">
  <defs>
    <linearGradient id="sp-bg" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0%" stop-color="#26334A"/>
      <stop offset="100%" stop-color="#121A2A"/>
    </linearGradient>
    <linearGradient id="sp-line" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0%" stop-color="#2DD4BF"/>
      <stop offset="100%" stop-color="#4ADE80"/>
    </linearGradient>
  </defs>
  <rect width="1280" height="640" fill="url(#sp-bg)"/>
  <polyline points="0,628 260,612 520,624 780,596 1020,606 1280,566"
            fill="none" stroke="url(#sp-line)" stroke-width="3" opacity="0.18"/>
  {icon}
  <g font-family="Segoe UI, Inter, Helvetica, Arial, sans-serif">
    <text x="380" y="200" font-family="Consolas, Menlo, monospace" font-size="26"
          fill="#2DD4BF">benethos-yahoo-finance-mcp</text>
    <g font-size="56" font-weight="700" fill="#F8FAFC">
      <text x="380" y="272">Unofficial Yahoo Finance</text>
      <text x="380" y="338">MCP Server</text>
    </g>
    <g font-size="25" fill="#CBD5E1">
      <text x="380" y="398">Quotes, history, financials, analyst data, options</text>
      <text x="380" y="434"
            >and a stock screener for Claude and other MCP clients.</text>
    </g>
    {chips}
    <text x="380" y="584" font-size="18" fill="#64748B"
          >Read-only, via yfinance. Not affiliated with Yahoo.</text>
  </g>
</svg>
"""

CHIPS = ("PyPI", "Docker", "Claude Desktop extension", "MCP Registry")


def _chips(x: int, y: int) -> str:
    """Rounded labels in one row. Widths are estimated from the text length."""
    parts = []
    for label in CHIPS:
        width = round(len(label) * 9.3) + 40
        parts.append(
            f'<rect x="{x}" y="{y}" width="{width}" height="38" rx="19" '
            'fill="#2DD4BF" fill-opacity="0.12" '
            'stroke="#2DD4BF" stroke-opacity="0.45"/>'
            f'<text x="{x + width / 2}" y="{y + 26}" font-size="19" fill="#E2E8F0" '
            f'text-anchor="middle">{label}</text>'
        )
        x += width + 14
    return "".join(parts)


def _icon(x: int, y: int, size: int) -> str:
    """icon.svg as a nested svg, its ids prefixed so they cannot clash."""
    svg = ICON_SVG.read_text(encoding="utf-8")
    svg = re.sub(r'id="([^"]+)"', r'id="ic-\1"', svg)
    svg = re.sub(r"url\(#([^)]+)\)", r"url(#ic-\1)", svg)
    return re.sub(
        r"<svg [^>]*>",
        f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 256 256">',
        svg,
        count=1,
    )


def render(svg: str, width: int, height: int, target: Path) -> None:
    # Imported here, so the tests can load this file without the renderer.
    import resvg_py

    png = resvg_py.svg_to_bytes(svg_string=svg, width=width, height=height)
    target.write_bytes(png)
    print(f"{target.name}: {width}x{height}, {len(png)} bytes")


_BROWSERS = (
    "chromium",
    "chromium-browser",
    "google-chrome",
    "chrome",
    "msedge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def _browser() -> str:
    for name in _BROWSERS:
        found = shutil.which(name) or (name if Path(name).is_file() else None)
        if found:
            return found
    raise RuntimeError("no Chromium browser found: Chrome, Edge or Chromium")


def _capture(address: str, target: Path, size: tuple[int, int], scale: int) -> None:
    """Render the page at an address as a PNG with a headless browser, of
    ``scale`` pixels for each of its own. The browser writes into a folder of
    its own first: a browser that ends well and writes nothing raises, and
    the PNG there before stays untouched."""
    width, height = size
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        shot = Path(profile) / "screenshot.png"
        subprocess.run(
            [
                _browser(),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--force-device-scale-factor={scale}",
                f"--user-data-dir={profile}",
                f"--window-size={width},{height}",
                f"--screenshot={shot}",
                address,
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
        if not shot.is_file() or shot.stat().st_size == 0:
            raise RuntimeError(f"the browser wrote no screenshot for {target.name}")
        shutil.move(shot, target)


def stamped(png: bytes, sources: Mapping[str, str]) -> bytes:
    """``png`` with a text chunk after its header for each source it was
    rendered from, by name, naming the hash of its text, any such chunk
    before replaced. So a diagram says which page and which icon it shows,
    and a test can tell one that was not rendered again after a change."""
    signature, header_end = b"\x89PNG\r\n\x1a\n", 8 + 4 + 4 + 13 + 4
    if not png.startswith(signature) or png[12:16] != b"IHDR":
        raise ValueError("not a PNG file")
    chunks = b"".join(_stamp(name, text) for name, text in sources.items())
    rest, position = png[header_end:], 0
    kept: list[bytes] = []
    while position < len(rest):
        end = position + 12
        if end <= len(rest):
            (length,) = struct.unpack(">I", rest[position : position + 4])
            end += length
        if end > len(rest):
            raise ValueError("a chunk of the PNG is cut short")
        piece = rest[position:end]
        if not (piece[4:8] == b"tEXt" and piece[8:].startswith(b"Source\0")):
            kept.append(piece)
        position = end
        if piece[4:8] == b"IEND":
            break
    if position != len(rest) or not kept or kept[-1][4:8] != b"IEND":
        raise ValueError("the PNG does not end with its IEND chunk")
    return png[:header_end] + chunks + b"".join(kept)


def _stamp(name: str, text: str) -> bytes:
    """The text chunk that names the hash of the source ``name``."""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    data = b"Source\0" + f"{name} sha256:{digest}".encode("ascii")
    return (
        struct.pack(">I", len(data))
        + b"tEXt"
        + data
        + struct.pack(">I", zlib.crc32(b"tEXt" + data))
    )


def render_icon() -> None:
    render(ICON_SVG.read_text(encoding="utf-8"), ICON_SIZE, ICON_SIZE, ICON_PNG)


def render_social() -> None:
    preview = PREVIEW.format(icon=_icon(80, 200, 240), chips=_chips(380, 478))
    render(preview, PREVIEW_WIDTH, PREVIEW_HEIGHT, PREVIEW_PNG)


def render_diagram() -> None:
    """The architecture diagram, light and dark. The page stays where it is,
    as it takes the icon from the folder beside it, and both are its sources."""
    sources = {
        DIAGRAM_SOURCE.name: DIAGRAM_SOURCE.read_text(encoding="utf-8"),
        ICON_SVG.name: ICON_SVG.read_text(encoding="utf-8"),
    }
    width, height = DIAGRAM_SIZE
    for target, fragment in DIAGRAMS.items():
        _capture(
            DIAGRAM_SOURCE.as_uri() + fragment, target, DIAGRAM_SIZE, DIAGRAM_SCALE
        )
        png = stamped(target.read_bytes(), sources)
        target.write_bytes(png)
        print(
            f"{target.name}: {width * DIAGRAM_SCALE}x{height * DIAGRAM_SCALE}, "
            f"{len(png)} bytes"
        )


def main(arguments: list[str]) -> int:
    if arguments not in ([], ["--icon"], ["--social"], ["--diagram"]):
        print("usage: render_icon.py [--icon | --social | --diagram]", file=sys.stderr)
        return 2
    if arguments in ([], ["--icon"]):
        render_icon()
    if arguments in ([], ["--social"]):
        render_social()
    if arguments in ([], ["--diagram"]):
        render_diagram()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
