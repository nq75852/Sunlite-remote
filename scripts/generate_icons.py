#!/usr/bin/env python3
"""Generate SunLite brand icon assets (SVG, PNGs, and multi-resolution ICO)."""

import math
from pathlib import Path
from PIL import Image, ImageDraw


ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="sunlite-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFA726"/>
      <stop offset="55%" stop-color="#FF6D2C"/>
      <stop offset="100%" stop-color="#E53935"/>
    </linearGradient>
    <linearGradient id="sunlite-glow" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.0"/>
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="56" ry="56" fill="url(#sunlite-bg)"/>
  <rect x="12" y="12" width="232" height="116" rx="56" ry="56" fill="url(#sunlite-glow)"/>
  <!-- Radiant sun rays (8 petals) -->
  <g stroke="#FFFFFF" stroke-width="14" stroke-linecap="round" opacity="0.95">
    <line x1="128" y1="42" x2="128" y2="62"/>
    <line x1="128" y1="194" x2="128" y2="214"/>
    <line x1="42" y1="128" x2="62" y2="128"/>
    <line x1="194" y1="128" x2="214" y2="128"/>
    <line x1="67" y1="67" x2="81" y2="81"/>
    <line x1="175" y1="175" x2="189" y2="189"/>
    <line x1="189" y1="67" x2="175" y2="81"/>
    <line x1="81" y1="175" x2="67" y2="189"/>
  </g>
  <!-- Central ring (sun core + connection link) -->
  <circle cx="128" cy="128" r="46" fill="none" stroke="#FFFFFF" stroke-width="16"/>
  <!-- Inner core dot -->
  <circle cx="128" cy="128" r="16" fill="#FFFFFF"/>
</svg>
"""

LOGO_HEADER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="sunlite-bg-h" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFA726"/>
      <stop offset="55%" stop-color="#FF6D2C"/>
      <stop offset="100%" stop-color="#E53935"/>
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="56" ry="56" fill="url(#sunlite-bg-h)"/>
  <g stroke="#FFFFFF" stroke-width="14" stroke-linecap="round">
    <line x1="128" y1="42" x2="128" y2="62"/>
    <line x1="128" y1="194" x2="128" y2="214"/>
    <line x1="42" y1="128" x2="62" y2="128"/>
    <line x1="194" y1="128" x2="214" y2="128"/>
    <line x1="67" y1="67" x2="81" y2="81"/>
    <line x1="175" y1="175" x2="189" y2="189"/>
    <line x1="189" y1="67" x2="175" y2="81"/>
    <line x1="81" y1="175" x2="67" y2="189"/>
  </g>
  <circle cx="128" cy="128" r="46" fill="none" stroke="#FFFFFF" stroke-width="16"/>
  <circle cx="128" cy="128" r="16" fill="#FFFFFF"/>
</svg>
"""


def lerp(a: float, b: float, t: float) -> int:
    return int(round(a + (b - a) * t))


def gradient_color(t: float) -> tuple[int, int, int]:
    # #FFA726 -> #FF6D2C -> #E53935
    if t <= 0.55:
        u = t / 0.55
        return (lerp(255, 255, u), lerp(167, 109, u), lerp(38, 44, u))
    u = (t - 0.55) / 0.45
    return (lerp(255, 229, u), lerp(109, 57, u), lerp(44, 53, u))


def render_icon(size: int) -> Image.Image:
    # 4x supersampling for crisp anti-aliased curves
    scale = 4
    S = size * scale
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Diagonal gradient background
    grad = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px = grad.load()
    denom = max(1, (S - 1) * 2)
    for y in range(S):
        for x in range(S):
            t = (x + y) / denom
            r, g, b = gradient_color(t)
            px[x, y] = (r, g, b, 255)

    # Rounded square mask
    pad = int(S * (12 / 256))
    radius = int(S * (56 / 256))
    mask = Image.new("L", (S, S), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([pad, pad, S - pad - 1, S - pad - 1], radius=radius, fill=255)
    img.paste(grad, (0, 0), mask)

    draw = ImageDraw.Draw(img)
    cx = S / 2.0
    cy = S / 2.0

    # 8 sun rays with rounded caps
    ray_w = max(2, int(round(S * (14 / 256))))
    r_inner = S * (66 / 256)
    r_outer = S * (86 / 256)
    cap_r = ray_w / 2.0

    for i in range(8):
        ang = math.radians(i * 45)
        x1 = cx + math.cos(ang) * r_inner
        y1 = cy + math.sin(ang) * r_inner
        x2 = cx + math.cos(ang) * r_outer
        y2 = cy + math.sin(ang) * r_outer
        draw.line([(x1, y1), (x2, y2)], fill=(255, 255, 255, 245), width=ray_w)
        draw.ellipse([x1 - cap_r, y1 - cap_r, x1 + cap_r, y1 + cap_r], fill=(255, 255, 255, 245))
        draw.ellipse([x2 - cap_r, y2 - cap_r, x2 + cap_r, y2 + cap_r], fill=(255, 255, 255, 245))

    # Central ring
    ring_r = S * (46 / 256)
    ring_w = max(2, int(round(S * (16 / 256))))
    draw.ellipse(
        [cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r],
        outline=(255, 255, 255, 255),
        width=ring_w,
    )

    # Inner solid dot
    dot_r = S * (16 / 256)
    draw.ellipse(
        [cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r],
        fill=(255, 255, 255, 255),
    )

    return img.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    (ASSETS_DIR / "icon.svg").write_text(ICON_SVG, encoding="utf-8")
    (ASSETS_DIR / "logo.svg").write_text(ICON_SVG, encoding="utf-8")
    (ASSETS_DIR / "logo-header.svg").write_text(LOGO_HEADER_SVG, encoding="utf-8")

    # Render PNG sizes needed by RustDesk
    png_256 = render_icon(256)
    png_256.save(ASSETS_DIR / "icon.png")
    png_256.save(ASSETS_DIR / "128x128@2x.png")
    render_icon(128).save(ASSETS_DIR / "128x128.png")
    render_icon(64).save(ASSETS_DIR / "64x64.png")
    render_icon(32).save(ASSETS_DIR / "32x32.png")

    # Multi-resolution Windows ICO
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    png_256.save(ASSETS_DIR / "icon.ico", format="ICO", sizes=ico_sizes)
    png_256.save(ASSETS_DIR / "tray-icon.ico", format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48)])

    print(f"Generated SunLite icons in: {ASSETS_DIR}")


if __name__ == "__main__":
    main()
