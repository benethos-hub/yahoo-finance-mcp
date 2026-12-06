"""The architecture diagram: a page, and two images rendered from it.

Nothing notices when the page is edited and the images are not rendered
again, or when the server gains a tool and the page still names the old
number. So `assets/render_icon.py` writes into each image the hash of the
page and of the icon it shows, and the tests here hold the images to their
sources and the page to the server.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import re
import struct
import subprocess
import zlib
from pathlib import Path

import pytest

from benethos_yahoo_finance_mcp.server import build_server

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "assets_render_icon", ROOT / "assets" / "render_icon.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load_script()
PAGE = RENDER.DIAGRAM_SOURCE.read_text(encoding="utf-8")


def _chunk(kind: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data))
    )


PNG = (
    b"\x89PNG\r\n\x1a\n"
    + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
    + _chunk(b"IDAT", zlib.compress(b"\0\0\0\0\0"))
    + _chunk(b"IEND", b"")
)


def _texts(png: bytes) -> list[bytes]:
    position, found = 8, []
    while position < len(png):
        (length,) = struct.unpack(">I", png[position : position + 4])
        if png[position + 4 : position + 8] == b"tEXt":
            found.append(png[position + 8 : position + 8 + length])
        position += 12 + length
    return found


def _stamp_of(source: Path) -> bytes:
    digest = hashlib.sha256(source.read_text(encoding="utf-8").encode("utf-8"))
    return b"Source\0" + f"{source.name} sha256:{digest.hexdigest()}".encode()


def test_each_diagram_was_rendered_from_the_page_and_the_icon_as_they_are():
    """Fails after an edit of the page or the icon until
    `uv run assets/render_icon.py --diagram` has run."""
    expected = [_stamp_of(RENDER.DIAGRAM_SOURCE), _stamp_of(RENDER.ICON_SVG)]
    for target in RENDER.DIAGRAMS:
        assert _texts(target.read_bytes()) == expected, target.name


def test_each_diagram_has_the_size_of_the_page_at_its_scale():
    width, height = RENDER.DIAGRAM_SIZE
    assert f"width: {width}px; height: {height}px" in PAGE
    for target in RENDER.DIAGRAMS:
        drawn = struct.unpack(">II", target.read_bytes()[16:24])
        assert drawn == (width * RENDER.DIAGRAM_SCALE, height * RENDER.DIAGRAM_SCALE)


def test_the_page_states_the_number_of_tools_and_prompts_the_server_has():
    server = build_server()
    stated = dict(re.findall(r'<span id="(tools|prompts)">(\d+)</span>', PAGE))
    assert stated == {
        "tools": str(len(asyncio.run(server.list_tools()))),
        "prompts": str(len(asyncio.run(server.list_prompts()))),
    }


def test_the_page_names_only_transports_the_server_has():
    from benethos_yahoo_finance_mcp.settings import TRANSPORTS

    row = re.search(r"How it is reached</div>\s*<ul[^>]*>(.*?)</ul>", PAGE, re.S)
    assert row is not None
    named = [
        name.lower().replace(" ", "-") for name in re.findall(r"<li>(.*?)</li>", row[1])
    ]
    assert sorted(named) == sorted(TRANSPORTS)


def test_the_page_draws_the_icon_of_the_brand_folder_and_no_other_file():
    assert set(re.findall(r'src="([^"]+)"', PAGE)) == {"../brand/icon.svg"}
    assert (RENDER.DIAGRAM_SOURCE.parent / "../brand/icon.svg").resolve() == (
        RENDER.ICON_SVG.resolve()
    )


def test_the_readme_shows_both_diagrams_from_their_folder():
    for target in RENDER.DIAGRAMS:
        assert f"/main/assets/architecture/{target.name}" in README
    assert 'media="(prefers-color-scheme: dark)"' in README


def test_a_stamp_names_the_hash_of_its_source_and_replaces_the_one_before():
    first = RENDER.stamped(PNG, {"page.html": "<p>a</p>", "icon.svg": "<svg/>"})
    second = RENDER.stamped(first, {"page.html": "<p>b</p>", "icon.svg": "<svg/>"})

    assert [text.split(b" ")[0] for text in _texts(second)] == [
        b"Source\0page.html",
        b"Source\0icon.svg",
    ]
    assert first != second
    assert second.endswith(PNG[33:])
    assert RENDER.stamped(second, {"page.html": "<p>b</p>", "icon.svg": "<svg/>"}) == (
        second
    )


@pytest.mark.parametrize(
    "png",
    [b"GIF89a", PNG[:35], PNG[:60], PNG + b"\0\1", PNG[:-12]],
    ids=["no-png", "length-cut", "chunk-cut", "after-iend", "no-iend"],
)
def test_a_file_that_is_no_whole_png_is_refused(png):
    with pytest.raises(ValueError, match="PNG"):
        RENDER.stamped(png, {"icon.svg": "<svg/>"})


def test_a_browser_that_writes_no_screenshot_leaves_the_image_as_it_was(
    monkeypatch, tmp_path
):
    target = tmp_path / "architecture.png"
    target.write_bytes(PNG)
    monkeypatch.setattr(RENDER, "DIAGRAMS", {target: ""})
    monkeypatch.setattr(RENDER, "_browser", lambda: "chromium")
    monkeypatch.setattr(
        RENDER.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, b"", b""),
    )

    with pytest.raises(RuntimeError, match="no screenshot for architecture.png"):
        RENDER.render_diagram()

    assert target.read_bytes() == PNG
