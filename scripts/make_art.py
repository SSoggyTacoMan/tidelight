#!/usr/bin/env python3
"""Generate Tidelight's theme images from Docmine17's source artwork.

Needs Pillow and numpy (dev-only; the XPI build in build.py does not):

    python3 -m venv .venv && .venv/bin/pip install pillow numpy
    .venv/bin/python scripts/make_art.py

How it works (Sunset Ambience's setup)
-------------------------------------
Firefox 161 paints a theme's images on <body> when ``backgrounds_area`` is
"window", so the toolbar and the vertical-tabs sidebar share one surface.

* Each mode has one seamlessly tiling tile of softly blurred hexagons
  (``backdrop.jpg`` / ``dark-backdrop.jpg``), repeated over the window.
* The drifting strip (``drift.svg`` / ``dark-drift.svg``) is that same tile's
  top 56 rows, fading out at the bottom into the static tile, slid left by
  exactly one tile width in small whole-pixel steps, 12 a second. Because the strip is the tile
  itself, there is no seam, no colour jump between top and sidebar, and the
  loop point never shows. Only this short strip moves, and only 12 times a
  second: Firefox redraws an animated theme image on the CPU each time it
  changes, so the update rate is the whole cost (measured on an empty window,
  Firefox 162 on macOS 27.2: 24 updates/s = ~26% of a core idle, 12/s = ~8.5%,
  8/s = ~6-8%, 6/s = ~5.2%; static = ~0%). 12/s is the knee: each step is
  5.8 px against a ~20 px blur, so the motion still reads as smooth, while
  dropping to 8 or 6 saves almost nothing more and makes the steps visible.
* Light: Docmine17's orange and cyan, kept light, dark text on top.
  Dark: Sunset Ambience's teal, purple and pink, evenly mixed.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "images"
HEX_OUT = ROOT / "switcher" / "images"  # sharper art, only used by the add-on
HEX_BLUR = 0.06  # barely smoothed, to match the crisp animated hexagons
SLIGHT_BLUR = 0.45  # shapes show, edges stay soft
SLIGHT_SPEED_PX_PER_S = 48.0  # 4 px per step at STEPS_PER_S, no uneven jumps
HEX_STEPS_PER_CELL = 12  # one hexagon width per second, redrawn 12 times a second

SPEED_PX_PER_S = 70.0       # visible drift; ~5.8 px per update at STEPS_PER_S
STEPS_PER_S = 12            # image updates per second (see drift_svg). Was 24;
                            # 12 keeps the drift smooth for ~1/3 of the CPU.
STRIP_HEIGHT = 56           # moving strip: toolbar height plus a fade (was 130)
STRIP_SOLID = 34            # rows fully opaque before the fade starts


def bottom_fade(height: int, solid: int) -> np.ndarray:
    """Alpha per row: 1 down to `solid`, then a smoothstep fade to 0 at the bottom."""
    rows = np.arange(height, dtype=np.float64)
    t = np.clip((rows - solid) / max(height - 1 - solid, 1), 0.0, 1.0)
    return 1.0 - t * t * (3 - 2 * t)


def png_data_uri(rgba: np.ndarray) -> str:
    buf = io.BytesIO()
    Image.fromarray(np.clip(rgba + 0.5, 0, 255).astype(np.uint8), "RGBA").save(
        buf, "PNG", optimize=True
    )
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def drift_svg(rgba: np.ndarray, duration_s: float, steps_per_s: float) -> str:
    """One tile drawn twice (via <use>) and slid left by one tile width, forever.

    The slide jumps in whole-pixel steps, `steps_per_s` times a second
    (calcMode="discrete"), instead of moving at the screen's refresh rate.
    Firefox redraws an animated theme image on the CPU every time it changes,
    so fewer changes means less work; at this slow speed the steps hide in the
    blur."""
    height, width = rgba.shape[:2]
    n = int(round(duration_s * steps_per_s))
    values = ";".join(f"{-round(i * width / n)} 0" for i in range(n))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <image id="tile" width="{width}" height="{height}" preserveAspectRatio="none" href="{png_data_uri(rgba)}"/>
  </defs>
  <g>
    <use href="#tile" xlink:href="#tile"/>
    <use href="#tile" xlink:href="#tile" x="{width}"/>
    <animateTransform attributeName="transform" type="translate" calcMode="discrete" values="{values}" dur="{duration_s:.2f}s" repeatCount="indefinite"/>
  </g>
</svg>
"""


# Docmine17's light orange & cyan, ordered cool -> warm and kept light enough for
# dark text. The spread between neighbouring stops is deliberate: the drift is
# only visible where brightness changes, and flat pastels looked almost still
# next to the dark mode.
LIGHT_PALETTE = [
    (0.00, (85, 162, 190)),   # deep teal
    (0.30, (137, 201, 218)),  # cyan: the base colour
    (0.48, (176, 220, 230)),  # pale cyan
    (0.60, (250, 201, 163)),  # peach
    (0.80, (242, 165, 111)),  # soft orange
    (1.00, (230, 137, 86)),   # deeper orange
]


WARM_START = 0.52            # palette position where cool turns warm (mauve)
WARM_SHARE = 0.30            # share of hexagons that land peach/orange
JITTER = 0.03               # per-hexagon colour noise: high = scattered specks
BLUR_SCALE = 1.0            # blur as a fraction of the hexagon radius
NOISE_SCALES = ((100, 0.7), (40, 0.3))  # (wavelength px, weight) of the colour field


# Sunset Ambience's palette (teal -> purple -> pink -> coral), sampled from its
# pattern along the teal-to-pink axis. Only the colours are reused; the pixels
# are generated here, so no Sunset artwork is included.
DARK_PALETTE = [
    (0.00, (24, 86, 111)),    # teal
    (0.25, (57, 83, 114)),    # blue-teal
    (0.50, (101, 81, 114)),   # purple
    (0.75, (154, 84, 112)),   # mauve-pink
    (0.90, (195, 93, 107)),   # pink
    (1.00, (213, 119, 95)),   # coral
]


def palette_map(t: np.ndarray, palette=LIGHT_PALETTE) -> np.ndarray:
    out = np.zeros(t.shape + (3,))
    for (p0, c0), (p1, c1) in zip(palette, palette[1:]):
        k = np.clip((t - p0) / (p1 - p0), 0.0, 1.0)[..., None]
        inside = ((t >= p0) & (t <= p1))[..., None]
        out = np.where(inside, np.array(c0) * (1 - k) + np.array(c1) * k, out)
    return out


def periodic_noise(w: int, h: int, scale: float, rng: np.random.Generator) -> np.ndarray:
    """Seamlessly tiling low-frequency noise in 0..1: white noise low-passed in
    Fourier space, which wraps at the edges by construction."""
    spectrum = np.fft.fft2(rng.standard_normal((h, w)))
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    field = np.real(np.fft.ifft2(spectrum * np.exp(-((fx**2 + fy**2) * (scale**2) * 2))))
    return (field - field.min()) / (field.max() - field.min())


def hexagon_pattern(cols: int, rows: int, dx: float, seed: int, warm_share: float = WARM_SHARE,
                    palette=LIGHT_PALETTE, gain: float = 1.0,
                    noise_scales=NOISE_SCALES,
                    blur_scale: float = BLUR_SCALE,
                    cells: list | None = None) -> np.ndarray:
    """Sunset-style tile: small hexagons coloured from tiling noise through the
    light palette, softly blurred. Tiles seamlessly in both directions.

    Like Sunset Ambience, the same tile is used for the whole window and for the
    drifting strip on top, so the top and the sidebar are one texture.
    """
    radius = float(dx / np.sqrt(3))
    dy = 1.5 * radius
    w, h = int(round(cols * dx)), int(round(rows * dy))
    rng = np.random.default_rng(seed)
    # Colour waves smaller than the sidebar (~300 px): with 260 px waves a
    # sidebar could land in one solid orange patch (69% warm) or all aqua (1%).
    noise = sum(weight * periodic_noise(w, h, scale, rng) for scale, weight in noise_scales)
    # Rank-equalise so cool (teal/cyan) and warm (peach/orange/gold) cover about
    # the same area, like Sunset's coral/teal balance.
    noise = noise.ravel().argsort().argsort().reshape(noise.shape) / (noise.size - 1)
    # Piecewise-linear remap: the top `warm_share` of ranks land on the warm half
    # of the palette (>= WARM_START), the rest spread over the full cool half.
    cut = 1.0 - warm_share
    noise = np.where(noise < cut,
                     noise / cut * WARM_START,
                     WARM_START + (noise - cut) / warm_share * (1.0 - WARM_START))
    jitter = rng.normal(0, JITTER, (rows, cols))     # per-hexagon variation

    margin = int(4 * radius)                          # room for the blur to wrap
    canvas = Image.new("RGB", (w + 2 * margin, h + 2 * margin))
    draw = ImageDraw.Draw(canvas)
    corners = [(np.cos(np.pi / 6 + k * np.pi / 3), np.sin(np.pi / 6 + k * np.pi / 3)) for k in range(6)]
    for row in range(-4, rows + 5):
        for col in range(-4, cols + 5):
            cx = col * dx + (dx / 2 if row % 2 else 0)
            cy = row * dy
            r, c = row % rows, col % cols             # wrap: the tile repeats
            t = noise[int(cy) % h, int(cx) % w] + jitter[r, c]
            colour = tuple(int(v) for v in palette_map(np.array(np.clip(t, 0, 1)), palette))
            if cells is not None and 0 <= row < rows and 0 <= col < cols:
                cells[row][col] = colour
            draw.polygon([(margin + cx + radius * x, margin + cy + radius * y) for x, y in corners],
                         fill=colour)
    canvas = canvas.filter(ImageFilter.GaussianBlur(radius * blur_scale))
    tile = np.asarray(canvas, dtype=np.float64)[margin:margin + h, margin:margin + w]
    return tile * gain


def write_surface(tile: np.ndarray, backdrop: str, drift: str, out: Path = OUT,
                  speed: float = SPEED_PX_PER_S) -> None:
    """Save the static tile as the window backdrop, and its own top rows as the
    drifting strip that fades into it (Sunset's setup: top and sidebar are one
    texture)."""
    Image.fromarray(np.clip(tile + 0.5, 0, 255).astype(np.uint8)).save(
        out / backdrop, "JPEG", quality=90, optimize=True, progressive=True
    )
    strip = tile[:STRIP_HEIGHT]
    alpha = bottom_fade(STRIP_HEIGHT, solid=STRIP_SOLID)[:, None, None] * 255.0
    rgba = np.concatenate([strip, np.broadcast_to(alpha, (STRIP_HEIGHT, strip.shape[1], 1))], axis=2)
    (out / drift).write_text(drift_svg(rgba, strip.shape[1] / speed, STEPS_PER_S), encoding="utf-8")


def flow_svg(cells: list, dx: float, height: int, solid: int) -> str:
    """Hexagons that stay put while their colours travel through them.

    Sliding the strip, as the soft looks do, leaves doubled edges where a sharp
    grid fades into the still one below. Here only the colour moves: each row has
    one set of keyframes holding its cells' colours, and every hexagon starts
    one cell later than its neighbour. steps() keeps it to a few redraws a
    second."""
    cols = len(cells[0])
    width = round(cols * dx)
    radius = dx / np.sqrt(3)
    dy = 1.5 * radius
    corners = " ".join(
        f"{(radius + 0.5) * np.cos(np.pi / 6 + k * np.pi / 3):.2f},"
        f"{(radius + 0.5) * np.sin(np.pi / 6 + k * np.pi / 3):.2f}" for k in range(6))
    rows = int(height / dy) + 2
    css, shapes = [], []
    for row in range(rows):
        frames = "".join(
            f"{100 * i / cols:.4f}%{{fill:#{bytes(cells[row][i % cols]).hex()}}}"
            for i in range(cols + 1))
        css.append(f"@keyframes r{row}{{{frames}}}"
                   f".r{row}{{animation:r{row} {cols}s steps({HEX_STEPS_PER_CELL}) infinite}}")
        for col in range(-1, cols + 1):
            x = col * dx + (dx / 2 if row % 2 else 0)
            shapes.append(f'<polygon class="r{row}" points="{corners}" '
                          f'transform="translate({x:.2f} {row * dy:.2f})" '
                          f'style="animation-delay:-{col % cols}s"/>')
    alpha = bottom_fade(height, solid)
    stops = "".join(f'<stop offset="{y / (height - 1):.3f}" stop-color="#fff" stop-opacity="{alpha[y]:.3f}"/>'
                    for y in range(0, height, 5))
    stops += '<stop offset="1" stop-color="#fff" stop-opacity="0"/>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<style>{"".join(css)}</style>
<linearGradient id="g" x1="0" y1="0" x2="0" y2="1">{stops}</linearGradient>
<mask id="m"><rect width="{width}" height="{height}" fill="url(#g)"/></mask>
<g mask="url(#m)">{"".join(shapes)}</g>
</svg>
"""


# 57 x 34 hexagons of 34 px pitch: a 1938 x 1001 tile, close to Sunset's 1940.
# Both modes use the same grid, noise and blur, so they move the same way.
TILE = dict(cols=57, rows=34, dx=34.0, seed=29)
LIGHT = dict(TILE, warm_share=0.3, palette=LIGHT_PALETTE)
DARK = dict(TILE, warm_share=0.5, palette=DARK_PALETTE)  # Sunset's colours, evenly mixed


def build(recipe: dict, prefix: str) -> None:
    write_surface(hexagon_pattern(**recipe), f"{prefix}backdrop.jpg", f"{prefix}drift.svg")


def build_switcher(recipe: dict, prefix: str) -> None:
    """The two sharper looks that only the add-on offers."""
    slight = hexagon_pattern(**recipe, blur_scale=SLIGHT_BLUR)
    write_surface(slight, f"{prefix}backdrop-slight.jpg", f"{prefix}drift-slight.svg",
                  HEX_OUT, SLIGHT_SPEED_PX_PER_S)

    cells = [[None] * recipe["cols"] for _ in range(recipe["rows"])]
    clear = hexagon_pattern(**recipe, blur_scale=HEX_BLUR, cells=cells)
    Image.fromarray(np.clip(clear + 0.5, 0, 255).astype(np.uint8)).save(
        HEX_OUT / f"{prefix}backdrop-hex.jpg", "JPEG", quality=90, optimize=True, progressive=True)
    (HEX_OUT / f"{prefix}drift-hex.svg").write_text(
        flow_svg(cells, recipe["dx"], STRIP_HEIGHT, STRIP_SOLID), encoding="utf-8")


ICON_CROP = (400, 720, 660, 980)  # a patch of the soft backdrop with both blue and peach


def build_icons() -> None:
    """The soft artwork itself: light blobs drifting into dark ones.

    Reads the backdrops, so it has to run after they are written."""
    size = 1024  # drawn large, then scaled down for smooth edges
    light, dark = (Image.open(OUT / f"{prefix}backdrop.jpg").convert("RGB")
                   .crop(ICON_CROP).resize((size, size), Image.LANCZOS)
                   for prefix in ("", "dark-"))
    lower = Image.new("L", (size, size), 0)
    ImageDraw.Draw(lower).polygon([(size, 0), (size, size), (0, size)], fill=255)
    icon = Image.composite(dark, light, lower.filter(ImageFilter.GaussianBlur(60)))
    corners = Image.new("L", (size, size), 0)
    ImageDraw.Draw(corners).rounded_rectangle((0, 0, size - 1, size - 1), radius=210, fill=255)
    icon.putalpha(corners)
    for px in (16, 32, 48, 96, 128):
        icon.resize((px, px), Image.LANCZOS).save(OUT / f"icon{px}.png", optimize=True)


def main() -> None:
    HEX_OUT.mkdir(parents=True, exist_ok=True)
    for recipe, prefix in ((LIGHT, ""), (DARK, "dark-")):
        build(recipe, prefix)
        build_switcher(recipe, prefix)
    build_icons()
    for name in ("drift.svg", "backdrop.jpg", "dark-drift.svg", "dark-backdrop.jpg"):
        print(f"{name}: {(OUT / name).stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
