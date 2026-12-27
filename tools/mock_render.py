#!/usr/bin/env python3
"""Mock preview renderer for the LiveArea theme.

This is NOT the launcher. It draws the systems and games free screens of
theme.toml with the same numbers and geometry (640x480 reference, grid cells,
folded bubble radius, glass bubbles) so the layout can be checked on a PC
without Rust/SDL2, and it writes preview.png and screenshots/1..3.png.

  python tools/mock_render.py [--fonts <default theme fonts folder>]
                              [--sizes 640x480,720x720,480x320] [--out <dir>]

With --out it writes every capture there (for checking); without it, only the
store files at the theme root are written.
"""
from __future__ import annotations

import argparse
import math
import os
import tempfile
import tomllib
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent

# ------------------------------------------------------------------ theme
with open(ROOT / "theme.toml", "rb") as fh:
    THEME = tomllib.load(fh)


def aspect_of(w: int, h: int) -> str:
    ratio = w / h
    return "square" if ratio < 1.2 else ("classic" if ratio <= 1.45 else "wide")


def resolve_vars(shape: str) -> dict:
    out = dict(THEME.get("vars", {}))
    out.update(THEME.get("aspect", {}).get(shape, {}).get("vars", {}))
    return out


def subst(value, vars_: dict):
    if isinstance(value, dict):
        return {k: subst(v, vars_) for k, v in value.items()}
    if isinstance(value, list):
        return [subst(v, vars_) for v in value]
    if isinstance(value, str):
        if value.startswith("$") and not value.startswith("${") and value[1:] in vars_:
            return vars_[value[1:]]
        for name, var in vars_.items():
            value = value.replace("${" + name + "}", str(var))
        return value
    return value


def color(c: str, alpha: float = 1.0) -> tuple[int, int, int, int]:
    c = c.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    a = int(c[6:8], 16) if len(c) == 8 else 255
    return (r, g, b, int(round(a * alpha)))


# ------------------------------------------------------------------ fonts
FONT_FILES: dict[str, Path] = {}


def font(face: str, px: int) -> ImageFont.FreeTypeFont:
    px = max(10, int(round(px)))
    key = "semibold" if face in ("semibold", "bold") else "regular"
    path = FONT_FILES.get(key)
    if path and path.exists():
        return ImageFont.truetype(str(path), px)
    for name in ("segoeuib.ttf" if key == "semibold" else "segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(str(Path("C:/Windows/Fonts") / name), px)
        except OSError:
            pass
    return ImageFont.load_default(px)


def text_size(draw: ImageDraw.ImageDraw, text: str, f) -> tuple[int, int, int, int]:
    return draw.textbbox((0, 0), text, font=f)


def wrap(text: str, f, width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    for word in words:
        trial = (cur + " " + word).strip()
        if dummy.textlength(trial, font=f) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------ canvas
class Mock:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.shape = aspect_of(w, h)
        self.vars = resolve_vars(self.shape)
        self.img = Image.new("RGBA", (w, h), color(THEME["background"]))
        wall = Image.open(ROOT / THEME["background_image"]).convert("RGBA")
        k = max(w / wall.width, h / wall.height)
        wall = wall.resize((int(wall.width * k + 0.5), int(wall.height * k + 0.5)), Image.LANCZOS)
        x = (wall.width - w) // 2
        y = (wall.height - h) // 2
        self.img.alpha_composite(wall.crop((x, y, x + w, y + h)))
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    def rect(self, r: dict) -> tuple[float, float, float, float]:
        r = subst(r, self.vars)
        return (r["x"] * self.w, r["y"] * self.h, r["w"] * self.w, r["h"] * self.h)

    def px(self, frac: float) -> float:
        """A size: fraction of the screen height."""
        return frac * self.h

    def el(self, screen: str, eid: str) -> dict:
        for e in THEME["view"]["lista"][screen]["el"]:
            if e.get("id") == eid:
                return subst(e, self.vars)
        raise KeyError(eid)

    def text(self, e: dict, value: str, rect=None, scale: float = 1.0):
        x, y, w, h = rect or self.rect(e["rect"])
        fpx = self.px(e.get("size", 0.035)) * scale
        face = e.get("font", "regular")
        f = font(face, fpx)
        # Shrink to fit one line.
        if self.draw.textlength(value, font=f) > w:
            least = fpx * 0.6
            while fpx > max(least, 10) and self.draw.textlength(value, font=f) > w:
                fpx -= 0.5
                f = font(face, fpx)
        bbox = text_size(self.draw, value, f)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        align = e.get("align", "center")
        tx = x + (w - tw) / 2 if align == "center" else (x if align == "left" else x + w - tw)
        ty = y + (h - th) / 2 - bbox[1]
        sh = e.get("shadow")
        if sh:
            sc = color(sh["color"])
            ox, oy = self.px(sh.get("x", 0.001)) , self.px(sh.get("y", 0.002))
            self.draw.text((tx + ox, ty + oy), value, font=f, fill=sc)
        self.draw.text((tx, ty), value, font=f, fill=color(e.get("color", THEME["text"])))

    def rounded(self, box, radius, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        radius = max(0.0, min(radius, (x1 - x0) / 2, (y1 - y0) / 2))
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=fill, outline=outline, width=width)
        self.img.alpha_composite(layer)
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    def rounded_picture(self, pic: Image.Image, box, radius, alpha=1.0, fit="cover"):
        x0, y0, x1, y1 = [int(round(v)) for v in box]
        bw, bh = max(1, x1 - x0), max(1, y1 - y0)
        pic = pic.convert("RGBA")
        cell = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        if fit == "cover":
            k = max(bw / pic.width, bh / pic.height)
            resized = pic.resize((max(bw, int(pic.width * k + 0.5)), max(bh, int(pic.height * k + 0.5))), Image.LANCZOS)
            left = (resized.width - bw) // 2
            top = (resized.height - bh) // 2
            cell.paste(resized.crop((left, top, left + bw, top + bh)), (0, 0))
        else:
            k = min(bw / pic.width, bh / pic.height)
            resized = pic.resize((max(1, int(pic.width * k + 0.5)), max(1, int(pic.height * k + 0.5))), Image.LANCZOS)
            cell.alpha_composite(resized, ((bw - resized.width) // 2, (bh - resized.height) // 2))
        mask = Image.new("L", (bw, bh), 0)
        md = ImageDraw.Draw(mask)
        r = min(radius, bw / 2, bh / 2)
        md.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=r, fill=255)
        if alpha < 1:
            mask = mask.point(lambda v: int(v * alpha))
        cell.putalpha(ImageChops.multiply(cell.getchannel("A"), mask))
        self.img.alpha_composite(cell, (x0, y0))

    def grid(self, e: dict, items: list[dict]):
        x, y, w, h = self.rect(e["rect"])
        cols, rows = int(e.get("columns", 3)), int(e.get("rows", 3))
        gap = self.px(e.get("spacing", 0.02))
        cw = (w - gap * (cols - 1)) / cols
        ch = (h - gap * (rows - 1)) / rows
        radius = self.px(e["item"]["radius"])
        sel = e.get("selected", {})
        sscale = sel.get("scale", 1.0)
        frame = sel.get("frame")
        for n, item in enumerate(items[: cols * rows]):
            r, c = divmod(n, cols)
            col, row = c, r
            cx = x + col * (cw + gap) + cw / 2
            cy = y + row * (ch + gap) + ch / 2
            on = item.get("selected", False)
            scale = sscale if on else 1.0
            alpha = 1.0 if on else e.get("opacity", 1.0)
            bw, bh = cw * scale, ch * scale
            box = (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)
            if e["item"].get("fill"):
                self.rounded(box, radius * scale, fill=color(e["item"]["fill"], alpha))
            if item.get("picture") is not None:
                self.rounded_picture(
                    item["picture"], box, radius * scale, alpha,
                    fit=e["item"].get("fit", "cover"),
                )
            else:
                fill = color(e["item"].get("text_fill", "#FFFFFF2E"), alpha)
                if not e["item"].get("fill"):
                    self.rounded(box, radius * scale, fill=fill)
                name = item["name"]
                fpx = self.px(e["item"].get("size", 0.03))
                f = font(e["item"].get("font", "semibold"), fpx)
                tmax = bw * e["item"].get("text_w", 0.9)
                while fpx > 10 and max((self.draw.textlength(w_, font=f) for w_ in name.split()), default=0) > tmax:
                    fpx -= 0.5
                    f = font(e["item"].get("font", "semibold"), fpx)
                lines = wrap(name, f, tmax)
                line_h = fpx * 1.15
                fits = max(1, int(bh / line_h))
                if len(lines) > fits:
                    lines = lines[: fits - 1] + [" ".join(lines[fits - 1 :])[: max(1, len(" ".join(lines[fits - 1 :])) - 1)] + "…"]
                block = line_h * len(lines)
                ty = cy - block / 2
                ink = color(e["item"].get("color", "#FFFFFF"), alpha)
                for line in lines:
                    tw = self.draw.textlength(line, font=f)
                    self.draw.text((cx - tw / 2, ty), line, font=f, fill=ink)
                    ty += line_h
            if on and frame:
                if "image" in frame:
                    # 9-slice ring: corner arc kept, edges stretched.
                    sl = frame.get("slice", 24)
                    corner = self.px(sl / 480.0 * frame.get("scale", 1.0))
                    stroke = max(1, int(round(self.px(3.0 / 480.0 * frame.get("scale", 1.0)))))
                    self.rounded(box, corner, outline=(255, 255, 255, 235), width=stroke)
                else:
                    k = self.px(frame.get("width", 0.005))
                    fr = self.px(frame.get("radius", 0.0))
                    self.rounded(
                        (box[0] - k, box[1] - k, box[2] + k, box[3] + k),
                        max(fr, radius * scale + k),
                        outline=color(frame.get("color", "#FFFFFF")),
                        width=max(1, int(round(k))),
                    )

    def status(self, e: dict, clock: str = "14:32", battery: int = 78):
        x, y, w, h = self.rect(e["rect"])
        fpx = self.px(0.032)
        f = font("semibold", fpx)
        ink = color(e.get("color", "#FFFFFF"))
        # battery at the right edge, then wifi, then clock left of them
        bx1 = x + w
        by0, by1 = y + h / 2 - fpx * 0.42, y + h / 2 + fpx * 0.42
        bw = fpx * 1.9
        self.rounded((bx1 - bw, by0, bx1 - fpx * 0.22, by1), fpx * 0.22, outline=ink, width=max(1, int(fpx * 0.12)))
        self.rounded((bx1 - fpx * 0.22, y + h / 2 - fpx * 0.16, bx1, y + h / 2 + fpx * 0.16), 1, fill=ink)
        inner = (bx1 - bw + fpx * 0.2, by0 + fpx * 0.2, bx1 - fpx * 0.24 - fpx * 0.05, by1 - fpx * 0.2)
        self.rounded(inner, fpx * 0.08, fill=ink)
        # wifi arcs
        wx = bx1 - bw - fpx * 1.1
        wy = y + h / 2 + fpx * 0.35
        for rad in (fpx * 0.9, fpx * 0.55, fpx * 0.2):
            self.draw.arc((wx - rad, wy - rad, wx + rad, wy + rad), 220, 320, fill=ink, width=max(1, int(fpx * 0.13)))
        # clock
        tw = self.draw.textlength(clock, font=f)
        bbox = text_size(self.draw, clock, f)
        self.draw.text((wx - fpx * 1.2 - tw, y + (h - (bbox[3] - bbox[1])) / 2 - bbox[1]), clock, font=f, fill=ink)

    def hints(self, e: dict, hints: list[tuple[str, str]]):
        x, y, w, h = self.rect(e["rect"])
        ink = color(e.get("color", "#FFFFFF"))
        fpx = self.px(0.03)
        f = font("semibold", fpx)
        bw = fpx * 1.5
        gap = fpx * 0.55
        # right aligned: measure, then draw
        wf = font("regular", fpx * 0.92)
        kf = font("semibold", fpx * 0.66)
        widths = []
        for key, word in hints:
            badge = max(bw, self.draw.textlength(key, font=kf) + fpx * 0.7)
            widths.append((badge, self.draw.textlength(word, font=wf)))
        total = sum(badge + gap + ww + gap * 2 for badge, ww in widths)
        cx = x + w - total
        cy = y + h / 2
        for (key, word), (badge, ww) in zip(hints, widths):
            self.rounded((cx, cy - bw / 2, cx + badge, cy + bw / 2), bw / 2, outline=ink, width=max(1, int(fpx * 0.11)))
            kb = text_size(self.draw, key, kf)
            self.draw.text((cx + (badge - (kb[2] - kb[0])) / 2 - kb[0], cy - (kb[3] - kb[1]) / 2 - kb[1]), key, font=kf, fill=ink)
            cx += badge + gap
            wb = text_size(self.draw, word, wf)
            self.draw.text((cx, cy - (wb[3] - wb[1]) / 2 - wb[1]), word, font=wf, fill=ink)
            cx += ww + gap * 2


# ------------------------------------------------------------------ demo data
DEMO_SYSTEMS = [
    ("logos/favorites.png", "Favoritos", "18 jogos"),
    ("logos/recent.png", "Recentes", "12 jogos"),
    ("systems/3ds.png", "Nintendo 3DS", "9 jogos"),
    ("systems/app-arquivos.png", "Arquivos", "64 itens"),
    ("systems/Archer Player.png", "Archer Player", "Música e vídeo"),
    ("systems/tools.png", "Tools", "12 ferramentas"),
    ("systems/snes.png", "Super Nintendo", "213 jogos"),
    ("systems/gba.png", "Game Boy Advance", "156 jogos"),
]

DEMO_GAMES = [
    "Super Mario World", "The Legend of Zelda", "Donkey Kong Country", "Chrono Trigger",
    "Super Metroid", "Final Fantasy VI", "Mega Man X", "Star Fox",
]

DEMO_GAMES_NO_COVER = [
    "Chrono Trigger", "Castlevania", "Mario Kart", "Contra III",
    "Secret of Mana", "EarthBound", "F-Zero", "Super Punch-Out",
]


def demo_cover(title: str, seed: int) -> Image.Image:
    """A generic cover-like thumbnail for the mock screenshots."""
    palettes = [
        ("#FF5E3A", "#FFB03A", "#7A1E12"), ("#2E86FF", "#37E1D6", "#0B2A6E"),
        ("#7A3CFF", "#F05AC0", "#260A5E"), ("#FFC83A", "#FF6A3D", "#5E2A08"),
        ("#22C55E", "#A3E635", "#0B3B1E"), ("#0EA5E9", "#6366F1", "#111C48"),
        ("#F43F5E", "#FB923C", "#4A0B1B"), ("#38BDF8", "#E879F9", "#1E1046"),
    ]
    a, b, dark = palettes[seed % len(palettes)]
    size = 256
    img = Image.new("RGBA", (size, size), color(a))
    d = ImageDraw.Draw(img)
    for yy in range(size):
        t = yy / size
        d.line((0, yy, size, yy), fill=tuple(int(color(a)[i] * (1 - t) + color(b)[i] * t) for i in range(3)) + (255,))
    d.ellipse((-40, 110, 150, 300), fill=(255, 255, 255, 28))
    d.ellipse((120, -60, 330, 150), fill=color(dark, 0.35))
    d.polygon([(0, 200), (256, 120), (256, 256), (0, 256)], fill=color(dark, 0.45))
    # title
    f = font("semibold", 34)
    lines = wrap(title, f, size * 0.8)
    ty = 26
    ink = (255, 255, 255, 255)
    for line in lines[:3]:
        tw = d.textlength(line, font=f)
        d.text((20 + 2, ty + 2), line, font=f, fill=(0, 0, 0, 150))
        d.text((20, ty), line, font=f, fill=ink)
        ty += 38
    return img


# ------------------------------------------------------------------ screens
def render_systems(m: Mock, selected: int = 0):
    els = {e["id"]: m.el("systems", e["id"]) for e in THEME["view"]["lista"]["systems"]["el"]}
    m.text(els["systems_title"], "LIVEAREA")
    m.status(els["systems_status"])
    items = []
    for n, (pic, name, count) in enumerate(DEMO_SYSTEMS):
        p = ROOT / pic
        items.append({"name": name, "picture": Image.open(p) if p.exists() else None, "selected": n == selected})
    m.grid(els["systems_grid"], items)
    cur = DEMO_SYSTEMS[selected]
    m.text(els["systems_name"], cur[1])
    m.text(els["systems_meta"], cur[2])
    m.hints(els["systems_hints"], [("A", "Abrir"), ("B", "Voltar"), ("Y", "Menu"), ("START", "Menu")])


def render_games(m: Mock, with_covers: bool, selected: int = 0):
    els = {e["id"]: m.el("games", e["id"]) for e in THEME["view"]["lista"]["games"]["el"]}
    m.text(els["games_title"], "Super Nintendo")
    m.text(els["games_count"], "213 jogos")
    m.status(els["games_status"])
    names = DEMO_GAMES if with_covers else DEMO_GAMES_NO_COVER
    items = []
    for n, name in enumerate(names):
        items.append({
            "name": name,
            "picture": demo_cover(name, n) if with_covers else None,
            "selected": n == selected,
        })
    m.grid(els["games_grid"], items)
    m.text(els["games_name"], names[selected])
    m.text(els["games_meta"], "RPG" if selected == 3 or selected == 0 else "Ação")
    m.hints(els["games_hints"], [("A", "Jogar"), ("B", "Voltar"), ("X", "Favorito"), ("Y", "Menu")])


def capture(w: int, h: int, screen: str, **kw) -> Image.Image:
    m = Mock(w, h)
    if screen == "systems":
        render_systems(m, **kw)
    else:
        render_games(m, **kw)
    return m.img.convert("RGB")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", type=Path, help="folder with Inter-Regular.ttf and Inter-SemiBold.ttf")
    ap.add_argument("--out", type=Path, help="write every capture here instead of the store files")
    ap.add_argument("--sizes", default="640x480")
    args = ap.parse_args()

    candidates = [args.fonts] if args.fonts else []
    candidates += [
        ROOT / "fonts",
        Path("/tmp/archr-ref/launcher/themes/default/fonts"),
        Path(tempfile.gettempdir()) / "archr-ref" / "launcher" / "themes" / "default" / "fonts",
    ]
    for folder in candidates:
        if folder and (folder / "Inter-Regular.ttf").exists():
            FONT_FILES["regular"] = folder / "Inter-Regular.ttf"
            FONT_FILES["semibold"] = folder / "Inter-SemiBold.ttf"
            break

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for size in args.sizes.split(","):
            w, h = map(int, size.split("x"))
            capture(w, h, "systems", selected=0).save(args.out / f"systems-{size}.png")
            capture(w, h, "games", with_covers=True, selected=0).save(args.out / f"games-{size}.png")
            capture(w, h, "games", with_covers=False, selected=0).save(args.out / f"games-nocover-{size}.png")
        print("captures in", args.out)
        return

    shots = ROOT / "screenshots"
    shots.mkdir(exist_ok=True)
    capture(640, 480, "systems", selected=0).save(ROOT / "preview.png", optimize=True)
    capture(640, 480, "systems", selected=2).save(shots / "1.png", optimize=True)
    capture(640, 480, "games", with_covers=True, selected=0).save(shots / "2.png", optimize=True)
    capture(640, 480, "games", with_covers=False, selected=0).save(shots / "3.png", optimize=True)
    print("wrote preview.png and screenshots/1..3.png")


if __name__ == "__main__":
    main()
