"""Generate the Alfred brand icon set (desktop PNGs, Windows ICO, and frontend PNG).

Renders Alfred's geometric monogram + envelope chevron on the approved teal
brand ramp (ADR-005: #0f8484 -> #074a4e) at 4x supersampling for crisp edges
across all Windows taskbar, Start Menu, installer, and in-app sizes.

Usage:
    py -3.12 tools/generate_icons.py
"""
from __future__ import annotations

import io
import struct
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "desktop" / "src-tauri" / "icons"
FRONTEND_PUBLIC = ROOT / "frontend" / "public"
ICONS.mkdir(parents=True, exist_ok=True)
FRONTEND_PUBLIC.mkdir(parents=True, exist_ok=True)

# Render at 2048x2048 (4x oversampled vs 512 SVG grid) then downsample cleanly.
SCALE = 4
SIZE = 512 * SCALE

# Approved Alfred teal ramp (ADR-005).
TOP_RGB = (15, 132, 132)     # #0f8484
BOTTOM_RGB = (7, 74, 78)     # #074a4e


def _s(x: float, y: float) -> tuple[float, float]:
    return (x * SCALE, y * SCALE)


def render_master_icon() -> Image.Image:
    """Render a 1024x1024 RGBA master icon with supersampled anti-aliasing."""
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Diagonal-feel vertical gradient across the tile.
    for y in range(SIZE):
        t = y / (SIZE - 1)
        rgb = tuple(int(TOP_RGB[i] + (BOTTOM_RGB[i] - TOP_RGB[i]) * t) for i in range(3))
        draw.line([(0, y), (SIZE, y)], fill=rgb + (255,))

    # Crisp rounded-square alpha mask (rx = 108 on 512 grid).
    mask = Image.new("L", (SIZE, SIZE), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=108 * SCALE, fill=255)
    canvas.putalpha(mask)

    # Subtle top-lit inner bevel stroke.
    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle(
        [4 * SCALE, 4 * SCALE, SIZE - 4 * SCALE - 1, SIZE - 4 * SCALE - 1],
        radius=104 * SCALE,
        outline=(255, 255, 255, 42),
        width=5 * SCALE,
    )

    # Geometric 'A' outer silhouette (matches desktop/src-tauri/icons/icon.svg).
    outer_a = [
        _s(142, 384),
        _s(236, 128),
        _s(276, 128),
        _s(370, 384),
        _s(316, 384),
        _s(294, 322),
        _s(218, 322),
        _s(196, 384),
    ]
    # Counter-triangle cutout inside the 'A'.
    inner_tri = [
        _s(234, 276),
        _s(278, 276),
        _s(256, 206),
    ]
    glyph_mask = Image.new("L", (SIZE, SIZE), 0)
    gd = ImageDraw.Draw(glyph_mask)
    gd.polygon(outer_a, fill=255)
    gd.polygon(inner_tri, fill=0)

    white_layer = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 255))
    overlay.paste(white_layer, (0, 0), glyph_mask)

    # Subtle envelope chevron fold integrated beneath the crossbar.
    chevron = [_s(218, 322), _s(256, 352), _s(294, 322)]
    od.line(chevron, fill=(255, 255, 255, 185), width=11 * SCALE, joint="curve")

    composed = Image.alpha_composite(canvas, overlay)
    return composed.resize((1024, 1024), Image.LANCZOS)


def write_ico(master: Image.Image, target: Path) -> None:
    """Write a deterministic multi-resolution Windows ICO (16..256 px)."""
    sizes = [16, 24, 32, 48, 64, 128, 256]
    pngs: list[tuple[int, bytes]] = []
    for dim in sizes:
        resized = master.resize((dim, dim), Image.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG", optimize=False)
        pngs.append((dim, buf.getvalue()))

    header = struct.pack("<HHH", 0, 1, len(pngs))
    data_offset = 6 + len(pngs) * 16
    entries = bytearray()
    payload = bytearray()
    for dim, png_data in pngs:
        ico_dim = dim if dim < 256 else 0
        entries.extend(
            struct.pack("<BBBBHHII", ico_dim, ico_dim, 0, 0, 1, 32, len(png_data), data_offset)
        )
        payload.extend(png_data)
        data_offset += len(png_data)

    target.write_bytes(header + bytes(entries) + bytes(payload))


def main() -> int:
    master = render_master_icon()

    master.save(ICONS / "icon.png")
    for filename, dim in (
        ("512x512.png", 512),
        ("128x128@2x.png", 256),
        ("128x128.png", 128),
        ("64x64.png", 64),
        ("48x48.png", 48),
        ("32x32.png", 32),
        ("16x16.png", 16),
    ):
        master.resize((dim, dim), Image.LANCZOS).save(ICONS / filename)

    write_ico(master, ICONS / "icon.ico")

    # Synchronize the in-app sidebar/header brand icon with the desktop asset.
    master.resize((256, 256), Image.LANCZOS).save(FRONTEND_PUBLIC / "alfred-icon.png")

    print("generated icons:", sorted(p.name for p in ICONS.iterdir()))
    print("updated frontend icon:", FRONTEND_PUBLIC / "alfred-icon.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
