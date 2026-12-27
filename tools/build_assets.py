#!/usr/bin/env python3
"""Build the LiveArea theme pictures.

  python tools/build_assets.py --default-systems <path to archr-launcher themes/default/systems>

Writes:
  images/wallpaper.jpg   PS Vita LiveArea style blue wave wallpaper (1280x960)
  systems/<id>.png       PS Vita style glass bubble per console (224x224)
  logos/favorites.png    bubble for the Favorites collection (theme logos/)
  logos/recent.png       bubble for the Recent collection (theme logos/)
  systems/app-arquivos.png       bubble for the Files app
  systems/Archer Player.png      bubble for Archer Player
  systems/tools.png              bubble for Tools
  systems/3ds.png                bubble for Nintendo 3DS (tools/3ds_console.png
                                 inside the ball: Evan-Amos photo, public domain)

The console pictures come from the default ArcherOS theme (Grafite) and are
wrapped in the glass ball. Only needed again if you want to change the look.
Use --extras-only to rebuild just the five extra bubbles (collections, apps,
3DS).
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------ helpers
def hex_rgb(color: str) -> tuple[float, float, float]:
    color = color.lstrip("#")
    return tuple(int(color[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def over(dst: np.ndarray, rgb, alpha: np.ndarray) -> np.ndarray:
    """Composite a flat color with an alpha mask over an RGB float array."""
    a = np.clip(alpha, 0.0, 1.0)[..., None]
    color = np.array(rgb, dtype=np.float32).reshape(1, 1, 3)
    return dst * (1.0 - a) + color * a


# ---------------------------------------------------------------- wallpaper
def build_wallpaper(width: int = 1280, height: int = 960) -> Image.Image:
    ss = 2  # supersample for smooth curves
    w, h = width * ss, height * ss
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / (w - 1)
    v = yy / (h - 1)

    # Base: bright LiveArea blue at the top to deep navy at the bottom.
    top, mid, bottom = hex_rgb("#2A7BEA"), hex_rgb("#1452C2"), hex_rgb("#08246B")
    t = v
    img = np.empty((h, w, 3), dtype=np.float32)
    for c in range(3):
        img[..., c] = np.where(
            t < 0.55,
            top[c] + (mid[c] - top[c]) * (t / 0.55),
            mid[c] + (bottom[c] - mid[c]) * ((t - 0.55) / 0.45),
        )

    # Soft cyan glow in the upper left.
    gd = np.sqrt((u - 0.2) ** 2 + ((v - 0.08) * 0.75) ** 2)
    img = over(img, (0.55, 0.85, 1.0), 0.38 * np.exp(-(gd / 0.42) ** 2))

    # Flowing translucent ribbons (the LiveArea waves).
    waves = [
        # base, tilt, amp1, len1, phase1, amp2, len2, phase2, thick, alpha
        (0.66, 0.10, 0.085, 1.15, 0.4, 0.035, 0.43, 2.1, 0.26, 0.14),
        (0.74, -0.06, 0.070, 0.92, 2.3, 0.028, 0.37, 0.6, 0.22, 0.12),
        (0.52, 0.16, 0.055, 1.55, 5.0, 0.022, 0.55, 3.4, 0.20, 0.09),
        (0.86, 0.08, 0.050, 1.30, 1.2, 0.020, 0.48, 4.9, 0.30, 0.12),
        (0.36, -0.10, 0.040, 1.05, 3.6, 0.015, 0.40, 1.7, 0.16, 0.07),
    ]
    for base, tilt, a1, l1, p1, a2, l2, p2, thick, alpha in waves:
        yc = (
            base
            + tilt * (u - 0.5)
            + a1 * np.sin(2 * math.pi * u / l1 + p1)
            + a2 * np.sin(2 * math.pi * u / l2 + p2)
        ) * h
        th = thick * h * (0.72 + 0.28 * np.sin(2 * math.pi * u / 0.83 + p1 * 1.7))
        d = yy - yc
        ribbon = (d >= 0) & (d <= th)
        # Brighter at the top edge, fading down.
        fade = 1.0 - d / np.maximum(th, 1.0)
        edge = np.clip(d / (h * 0.012), 0.0, 1.0)
        layer = np.where(ribbon, alpha * (0.35 + 0.65 * fade) * edge, 0.0)
        layer = np.asarray(
            Image.fromarray((layer * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(ss * 2.2)),
            dtype=np.float32,
        ) / 255.0
        img = over(img, (0.80, 0.93, 1.0), layer)

    # Thin bright crest lines along two waves.
    for base, tilt, a1, l1, p1, a2, l2, p2, *_ in waves[:2]:
        yc = (
            base
            + tilt * (u - 0.5)
            + a1 * np.sin(2 * math.pi * u / l1 + p1)
            + a2 * np.sin(2 * math.pi * u / l2 + p2)
        ) * h
        d = yy - yc
        line = np.exp(-(d / (ss * 1.6)) ** 2) * 0.35
        img = over(img, (1.0, 1.0, 1.0), line)

    # Halftone dots: small and faint at the top, a little larger at the bottom.
    step = 16 * ss
    dot = np.zeros((h, w), dtype=np.float32)
    rows = int(h / step) + 2
    cols = int(w / step) + 2
    yd, xd = np.mgrid[0:h, 0:w].astype(np.float32)
    for r in range(rows):
        cy = r * step
        offset = (step / 2) if r % 2 else 0.0
        for c in range(cols):
            cx = c * step + offset
            rad = (1.1 + 1.3 * (cy / h)) * ss
            x0, x1 = int(max(0, cx - rad - 2)), int(min(w, cx + rad + 3))
            y0, y1 = int(max(0, cy - rad - 2)), int(min(h, cy + rad + 3))
            if x0 >= x1 or y0 >= y1:
                continue
            dd = np.sqrt((xd[y0:y1, x0:x1] - cx) ** 2 + (yd[y0:y1, x0:x1] - cy) ** 2)
            dot[y0:y1, x0:x1] = np.maximum(dot[y0:y1, x0:x1], np.clip(rad - dd + 0.5, 0.0, 1.0))
    fade_dots = np.clip(1.0 - np.abs(v - 0.34) / 0.62, 0.0, 1.0)
    img = over(img, (0.92, 0.98, 1.0), dot * fade_dots * 0.16)

    # Darker band at the very bottom so the footer hints stay readable.
    img = over(img, (0.02, 0.08, 0.25), smoothstep(0.80, 1.0, v) * 0.35)

    # Vignette.
    vd = np.sqrt(((u - 0.5) * 1.05) ** 2 + ((v - 0.48) * 0.95) ** 2)
    img = over(img, (0.01, 0.05, 0.18), smoothstep(0.38, 0.80, vd) * 0.45)

    img = np.clip(img, 0.0, 1.0)
    out = Image.fromarray((img * 255.0 + 0.5).astype(np.uint8), "RGB")
    return out.resize((width, height), Image.LANCZOS)


# ------------------------------------------------------------- bubble icons
BUBBLE = 224


def bubble_icon(picture: Image.Image | None = None, letter: str | None = None) -> Image.Image:
    """A PS Vita style glass ball (224x224) with the picture or a letter inside.

    Everything (bubble, glass, shadow) stays inside the inscribed circle so the
    launcher's round item crop keeps the whole icon.
    """
    n = BUBBLE
    cx, cy, R = 112.0, 104.0, 94.0
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)

    # Drop shadow under the ball, inside the inscribed circle.
    sx, sy, srx, sry = 112.0, 180.0, 62.0, 14.0
    sd = np.sqrt(((xx - sx) / srx) ** 2 + ((yy - sy) / sry) ** 2)
    shadow = np.clip(1.0 - sd, 0.0, 1.0) ** 0.8 * 0.55
    shadow = np.asarray(
        Image.fromarray((shadow * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)),
        dtype=np.float32,
    ) / 255.0

    # Glass base: radial gradient lit from the upper left.
    lx, ly = cx - 0.30 * R, cy - 0.35 * R
    gd = np.sqrt((xx - lx) ** 2 + (yy - ly) ** 2) / (1.30 * R)
    gd = np.clip(gd, 0.0, 1.0)
    stops = [
        (0.00, (0.86, 0.96, 1.00)),
        (0.30, (0.48, 0.78, 1.00)),
        (0.68, (0.17, 0.50, 0.95)),
        (1.00, (0.06, 0.25, 0.68)),
    ]
    rgb = np.empty((n, n, 3), dtype=np.float32)
    for c in range(3):
        vals = [s[1][c] for s in stops]
        rgb[..., c] = np.interp(gd, [s[0] for s in stops], vals)

    # Deeper color toward the bottom right, like a thick glass rim.
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    side = ((xx - cx) * 0.55 + (yy - cy) * 0.83) / R  # -1 top-left .. 1 bottom-right
    inner = smoothstep(0.62 * R, R, d) * np.clip(0.35 + 0.65 * side, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.55 * inner[..., None]) + np.array((0.03, 0.12, 0.40), dtype=np.float32) * (
        0.55 * inner[..., None]
    )

    # The console picture (or a letter) inside the ball.
    content = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    if picture is not None:
        box_w, box_h = 140, 100
        pic = picture.convert("RGBA")
        pic.thumbnail((box_w, box_h), Image.LANCZOS)
        px = int(round(cx - pic.width / 2))
        py = int(round(cy - 5 - pic.height / 2))
        # Soft shadow under the picture.
        shade = pic.getchannel("A").filter(ImageFilter.GaussianBlur(3.0))
        shadow_plate = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        shadow_plate.paste(Image.new("RGBA", pic.size, (2, 14, 44, 150)), (px + 2, py + 5), shade)
        shadow_plate = shadow_plate.filter(ImageFilter.GaussianBlur(1.5))
        content = Image.alpha_composite(content, shadow_plate)
        content.alpha_composite(pic, (px, py))
    elif letter:
        draw = ImageDraw.Draw(content)
        font = None
        for name in ("Inter-Bold.ttf", "Inter-SemiBold.ttf", "segoeuib.ttf", "arialbd.ttf"):
            for folder in (
                ROOT / "fonts",
                Path("C:/Windows/Fonts"),
                Path("/usr/share/fonts/truetype/dejavu"),
            ):
                try:
                    font = ImageFont.truetype(str(folder / name), 112)
                    break
                except OSError:
                    font = None
            if font:
                break
        if font is None:
            font = ImageFont.load_default(112)
        bbox = draw.textbbox((0, 0), letter, font=font)
        tx = cx - (bbox[2] + bbox[0]) / 2
        ty = cy - 5 - (bbox[3] + bbox[1]) / 2
        draw.text((tx + 2, ty + 5), letter, font=font, fill=(2, 14, 44, 140))
        draw.text((tx, ty), letter, font=font, fill=(255, 255, 255, 255))
    content_arr = np.asarray(content, dtype=np.float32)
    crgb = content_arr[..., :3] / 255.0
    ca = content_arr[..., 3] / 255.0
    rgb = rgb * (1.0 - ca[..., None]) + crgb * ca[..., None]

    # Gloss: a broad curved highlight over the top and a small specular blob.
    ang = math.radians(-20)
    dx, dy = xx - 108.0, yy - 68.0
    u = (dx * math.cos(ang) + dy * math.sin(ang)) / 78.0
    v = (-dx * math.sin(ang) + dy * math.cos(ang)) / 30.0
    e = np.sqrt(u * u + v * v)
    top_only = smoothstep(cy - 6.0, cy - 26.0, yy)
    gloss = np.clip(1.0 - e, 0.0, 1.0) ** 1.5 * 0.60 * top_only
    rgb = over(rgb, (0.90, 0.97, 1.0), gloss)

    ang2 = math.radians(-30)
    dx2, dy2 = xx - 76.0, yy - 55.0
    u2 = (dx2 * math.cos(ang2) + dy2 * math.sin(ang2)) / 21.0
    v2 = (-dx2 * math.sin(ang2) + dy2 * math.cos(ang2)) / 9.0
    e2 = np.sqrt(u2 * u2 + v2 * v2)
    rgb = over(rgb, (1.0, 1.0, 1.0), np.clip(1.0 - e2, 0.0, 1.0) ** 1.4 * 0.85)

    # Bottom bounce light: a soft crescent along the lower inside edge.
    ang3 = np.arctan2(yy - cy, xx - cx)  # 0 right, +pi/2 bottom
    lower = np.clip((np.sin(ang3) - 0.35) / 0.55, 0.0, 1.0)
    crescent = np.exp(-((d - (R - 4.0)) / 3.2) ** 2) * lower * 0.38
    rgb = over(rgb, (0.66, 0.90, 1.0), crescent)

    # Top rim light and a thin dark outline for definition.
    rim = np.exp(-((d - (R - 1.4)) / 1.2) ** 2) * np.clip(0.35 - side, 0.0, 1.0) ** 1.3 * 0.75
    rgb = over(rgb, (1.0, 1.0, 1.0), rim)
    outline = np.exp(-((d - (R - 0.4)) / 0.9) ** 2) * np.clip(side, 0.0, 1.0) * 0.35
    rgb = over(rgb, (0.02, 0.10, 0.32), outline)

    # Final alpha: the ball (antialiased) and its shadow.
    ball = np.clip(R + 0.5 - d, 0.0, 1.0)
    alpha = np.maximum(ball, shadow * np.clip(1.0 - np.maximum(d - R, 0.0) / 8.0, 0.0, 1.0))
    # Shadow color under the ball.
    rgb = np.where(ball[..., None] > 0.0, rgb, np.array((0.01, 0.06, 0.20), dtype=np.float32))

    out = np.dstack([np.clip(rgb, 0.0, 1.0) * 255.0, alpha * 255.0]).round().astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def build_focus_ring(size: int = 64) -> Image.Image:
    """A white ring for the focused bubble (9-slice: slice 24, scale 1)."""
    ss = 4
    n = size * ss
    glow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    r = n / 2 - 2 * ss
    gd.ellipse((n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r), outline=(255, 255, 255, 150), width=7 * ss)
    glow = glow.filter(ImageFilter.GaussianBlur(2.2 * ss))
    ring = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse((n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r), outline=(255, 255, 255, 245), width=3 * ss)
    out = Image.alpha_composite(glow, ring)
    return out.resize((size, size), Image.LANCZOS)


# --------------------------------------------------- collection / app icons
GLYPH = 160  # the white glyph picture inside the ball; bubble_icon shrinks it


def glyph_picture(kind: str) -> Image.Image:
    """A white LiveArea style glyph (star, clock, play, folder) with a shadow."""
    ss = 4
    n = GLYPH * ss
    s = n / 100.0  # coordinates in a 100x100 box
    white = (255, 255, 255, 255)
    glyph = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(glyph)

    def pt(x: float, y: float) -> tuple[float, float]:
        return (x * s, y * s)

    if kind == "star":
        cx, cy = 50.0, 52.0
        pts = []
        for i in range(10):
            ang = math.radians(-90 + i * 36)
            rad = 44.0 if i % 2 == 0 else 18.5
            pts.append(pt(cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        d.polygon(pts, fill=white)
        # Round the inner corners a little: the inner radius gets a disc.
        for i in range(1, 10, 2):
            x, y = pts[i]
            rr = 2.2 * s
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=white)
    elif kind == "clock":
        w = int(7.5 * s)
        d.ellipse(pt(12, 12) + pt(88, 88), outline=white, width=w)
        d.line((pt(50, 24), pt(50, 52)), fill=white, width=w)
        d.line((pt(50, 52), pt(70, 62)), fill=white, width=w)
        for x, y in ((50, 24), (50, 52), (70, 62)):
            rr = (w - 1) / 2 * 0.92
            d.ellipse((x * s - rr, y * s - rr, x * s + rr, y * s + rr), fill=white)
    elif kind == "play":
        w = int(7.5 * s)
        d.ellipse(pt(12, 12) + pt(88, 88), outline=white, width=w)
        d.polygon([pt(41, 31), pt(71, 50), pt(41, 69)], fill=white)
    elif kind == "folder":
        d.rounded_rectangle(pt(9, 23) + pt(60, 84), radius=11 * s, fill=white)
        d.rounded_rectangle(pt(9, 16) + pt(44, 40), radius=7 * s, fill=white)
        d.rounded_rectangle(pt(9, 27) + pt(91, 84), radius=11 * s, fill=white)
        # Slot line under the tab so the folder reads as a folder.
        d.rounded_rectangle(pt(17, 37) + pt(83, 40), radius=1.5 * s, fill=(0, 0, 0, 0))
    elif kind == "wrench":
        # Diagonal wrench: handle at the lower left, open jaw at the upper right.
        d.line((pt(24, 78), pt(54, 48)), fill=white, width=int(15 * s))
        for x, y in ((24, 78), (54, 48)):
            rr = 7.5 * s
            d.ellipse((x * s - rr, y * s - rr, x * s + rr, y * s + rr), fill=white)
        # Head: a ring open at the upper right (cut a wedge and a hole).
        head = Image.new("L", (n, n), 0)
        hd = ImageDraw.Draw(head)
        hd.ellipse(pt(40, 10) + pt(88, 58), fill=255)
        hd.polygon([pt(62, 36), pt(80, 8), pt(96, 24)], fill=0)
        hd.ellipse(pt(52, 22) + pt(76, 46), fill=0)
        glyph.paste((0, 0, 0, 0), (0, 0), head)
    else:
        raise ValueError(kind)

    glyph = glyph.resize((GLYPH, GLYPH), Image.LANCZOS)
    # Soft dark shadow inside the glass ball, like the console pictures have.
    alpha = glyph.getchannel("A")
    shadow = Image.new("RGBA", (GLYPH, GLYPH), (2, 14, 44, 0))
    moved = Image.new("L", (GLYPH, GLYPH), 0)
    moved.paste(alpha, (2, 5))
    shadow.putalpha(moved.point(lambda v: int(v * 0.60)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(2.0))
    out = Image.new("RGBA", (GLYPH, GLYPH), (0, 0, 0, 0))
    out = Image.alpha_composite(out, shadow)
    out = Image.alpha_composite(out, glyph)
    return out


def build_extras(root: Path) -> None:
    """Bubbles for Favorites, Recent, Arquivos, Archer Player, Tools and 3DS."""
    # The 3DS picture is a real console photo (public domain, Evan-Amos).
    console_3ds = Image.open(root / "tools" / "3ds_console.png")
    icons = {
        "logos/favorites.png": bubble_icon(picture=glyph_picture("star")),
        "logos/recent.png": bubble_icon(picture=glyph_picture("clock")),
        "systems/app-arquivos.png": bubble_icon(picture=glyph_picture("folder")),
        "systems/Archer Player.png": bubble_icon(picture=glyph_picture("play")),
        "systems/tools.png": bubble_icon(picture=glyph_picture("wrench")),
        "systems/3ds.png": bubble_icon(picture=console_3ds),
    }
    for rel, icon in icons.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        icon.save(path, optimize=True)
        print(f"{rel}  {icon.size}  {path.stat().st_size // 1024} KiB")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--default-systems",
        type=Path,
        help="folder with the default theme's console pictures (systems/*.png)",
    )
    ap.add_argument("--wallpaper-only", action="store_true")
    ap.add_argument(
        "--extras-only",
        action="store_true",
        help="build only the five extra bubbles (collections, apps, 3DS)",
    )
    args = ap.parse_args()

    if args.extras_only:
        build_extras(ROOT)
        return

    images = ROOT / "images"
    images.mkdir(exist_ok=True)
    wall = build_wallpaper()
    wall.save(images / "wallpaper.jpg", quality=88, optimize=True, progressive=True)
    print(f"images/wallpaper.jpg  {wall.size}  {(images / 'wallpaper.jpg').stat().st_size // 1024} KiB")
    ring = build_focus_ring()
    ring.save(images / "focus_ring.png", optimize=True)
    print("images/focus_ring.png", ring.size)

    if args.wallpaper_only:
        return
    if not args.default_systems or not args.default_systems.is_dir():
        raise SystemExit("--default-systems <folder with the default theme's systems/*.png> is required")

    systems = ROOT / "systems"
    systems.mkdir(exist_ok=True)
    for pic in sorted(args.default_systems.glob("*.png")):
        icon = bubble_icon(picture=Image.open(pic))
        icon.save(systems / pic.name, optimize=True)
    total = sum(p.stat().st_size for p in systems.glob("*.png"))
    print(f"systems/  {len(list(systems.glob('*.png')))} bubbles, {total // 1024} KiB")
    build_extras(ROOT)


if __name__ == "__main__":
    main()
