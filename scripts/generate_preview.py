"""Render docs/preview.png from fake sample data."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "docs" / "preview.png"

CANVAS = "#090a0d"
RAIL = "#111318"
SURFACE = "#181c24"
SURFACE_HOVER = "#202632"
BORDER = "#232936"
BORDER_STRONG = "#353e50"
INK = "#f4f6fa"
INK_DIM = "#939eb4"
ACCENT = "#4da6ff"
ACCENT_INK = "#7dd3fc"
ACCENT_BG = (77, 166, 255, 38)
ACTIVE_FILL = "#172233"
ACTIVE_BORDER = "#2b4466"
CTA_BG = "#2563eb"
LIVE = "#34d399"
MEDIA_BG = "#06070a"


def _load_font(names: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_fonts = Path(r"C:\Windows\Fonts")
    for name in names:
        cand = win_fonts / name
        if cand.is_file():
            try:
                return ImageFont.truetype(str(cand), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


FONT_SANS_BRAND = _load_font(["segoeuib.ttf", "arialbd.ttf"], 17)
FONT_SANS_HEAD = _load_font(["segoeuib.ttf", "arialbd.ttf"], 15)
FONT_SANS = _load_font(["segoeui.ttf", "arial.ttf"], 14)
FONT_SANS_SM = _load_font(["segoeui.ttf", "arial.ttf"], 13)
FONT_SANS_XS = _load_font(["segoeui.ttf", "arial.ttf"], 12)
FONT_SANS_SEARCH = _load_font(["segoeui.ttf", "arial.ttf"], 15)
FONT_MONO = _load_font(["consola.ttf", "cour.ttf"], 13)
FONT_MONO_BOLD = _load_font(["consolab.ttf", "consola.ttf"], 13)
FONT_MONO_SM = _load_font(["consola.ttf", "cour.ttf"], 12)
FONT_MONO_XS = _load_font(["consola.ttf", "cour.ttf"], 11)


def _draw_rounded_rect(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    radius: int,
    fill: str | tuple[int, ...],
    outline: str | None = None,
    width: int = 1,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _render_mini_terminal(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#0f1217")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 26), fill="#171c24")
    d.line((0, 26, w, 26), fill="#262e3a", width=1)
    for idx, color in enumerate(("#e26d5c", "#eab348", "#34d399")):
        cx = 16 + idx * 14
        d.ellipse((cx - 4, 9, cx + 4, 17), fill=color)
    d.text((66, 6), "pytest - bash", fill="#9aa4b2", font=FONT_MONO_XS)

    lines = [
        ("$ pytest tests/ -v", "#f4f6fa"),
        ("collected 42 items", "#9aa4b2"),
        ("tests/test_api_auth.py::test_token_ok  PASSED", "#34d399"),
        ("tests/test_api_auth.py::test_rate_limit PASSED", "#34d399"),
        ("tests/test_db.py::test_fts_trigram     PASSED", "#34d399"),
        ("tests/test_server.py::test_host_check  PASSED", "#34d399"),
        ("42 passed in 1.84s", "#7dd3fc"),
    ]
    y = 38
    for txt, col in lines:
        d.text((16, y), txt, fill=col, font=FONT_MONO_SM)
        y += 24
    return im


def _render_mini_nginx(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#0d1118")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 26), fill="#181c24")
    d.rectangle((0, 0, 148, 26), fill="#0d1118")
    d.line((0, 0, 148, 0), fill=ACCENT, width=2)
    d.text((14, 7), "nginx-upstream.conf", fill="#f4f6fa", font=FONT_MONO_XS)

    code = [
        ("14", "upstream api_backend {", "#7dd3fc"),
        ("15", "  server 10.0.4.12:8080 max_fails=3;", "#f4f6fa"),
        ("16", "  keepalive 32;", "#9ecbff"),
        ("17", "}", "#7dd3fc"),
        ("18", "location /api/ {", "#4da6ff"),
        ("19", "  proxy_pass http://api_backend;", "#f4f6fa"),
        ("20", "  proxy_read_timeout 30s;", "#34d399"),
        ("21", "}", "#4da6ff"),
    ]
    y = 36
    for ln, txt, col in code:
        d.text((12, y), ln, fill="#58657a", font=FONT_MONO_XS)
        d.text((36, y), txt, fill=col, font=FONT_MONO_SM)
        y += 22
    return im


def _render_mini_docker(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#0d1014")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 28), fill="#151a21")
    d.text((14, 8), "$ docker ps --format table", fill="#9aa4b2", font=FONT_MONO_XS)

    d.text((14, 40), "ID      IMAGE             PORTS             STATUS", fill=ACCENT_INK, font=FONT_MONO_XS)
    d.line((14, 58, w - 14, 58), fill="#262e3a", width=1)
    rows = [
        ("a91f4c  api-gateway:2.4   0.0.0.0:8080->80  Up 3h", "#f4f6fa"),
        ("7b2e10  postgres:16       5432/tcp          Up 3h", "#b7c1cc"),
        ("3d88c1  redis:7-alpine    6379/tcp          Up 3h", "#b7c1cc"),
        ("90c4ea  worker-ocr:1.2    internal          Up 2h", "#34d399"),
    ]
    y = 68
    for txt, col in rows:
        d.text((14, y), txt, fill=col, font=FONT_MONO_XS)
        y += 26
    d.rounded_rectangle((14, 178, 176, 202), radius=4, fill="#132922", outline="#285947")
    d.text((24, 183), "4 containers healthy", fill="#34d399", font=FONT_MONO_XS)
    return im


def _render_mini_metrics(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#101218")
    d = ImageDraw.Draw(im)
    d.text((16, 14), "API Latency & Throughput", fill="#f4f6fa", font=FONT_SANS_SM)
    d.text((16, 32), "GET /api/v2/health - last 60m", fill="#939eb4", font=FONT_MONO_XS)

    cards = [("p50", "14 ms", "#34d399"), ("p95", "48 ms", ACCENT), ("2xx", "99.94%", "#7dd3fc")]
    cx = 16
    for label, val, col in cards:
        d.rounded_rectangle((cx, 54, cx + 110, 102), radius=4, fill="#181c24", outline="#2a3242")
        d.text((cx + 10, 60), label, fill="#939eb4", font=FONT_MONO_XS)
        d.text((cx + 10, 77), val, fill=col, font=FONT_MONO_BOLD)
        cx += 118

    heights = [32, 46, 38, 64, 52, 74, 44, 58, 84, 62, 49, 68, 56, 40]
    bx = 16
    base_y = 204
    for idx, bh in enumerate(heights):
        col = ACCENT if idx in (5, 8, 12) else "#2c4668"
        d.rectangle((bx, base_y - bh, bx + 16, base_y), fill=col)
        bx += 25
    d.line((16, base_y, w - 16, base_y), fill="#2a3242", width=1)
    return im


def _draw_highlighted_line(
    base: Image.Image,
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    max_w: int,
    text: str,
    term: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_lines: int = 2,
    line_h: int = 19,
    text_color: str = INK_DIM,
) -> None:
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for word in words:
        cand = f"{cur} {word}".strip()
        if draw.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = word
            if len(lines) == max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)

    pattern = re.compile(re.escape(term), re.IGNORECASE)
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ov_draw = ImageDraw.Draw(overlay)

    for line_idx, line in enumerate(lines[:max_lines]):
        cy = y + line_idx * line_h
        pos = 0
        cx = float(x)
        for m in pattern.finditer(line):
            pre = line[pos : m.start()]
            if pre:
                draw.text((cx, cy), pre, fill=text_color, font=font)
                cx += draw.textlength(pre, font=font)
            hit = m.group(0)
            hit_w = draw.textlength(hit, font=font)
            ov_draw.rounded_rectangle(
                (int(cx) - 1, cy - 1, int(cx + hit_w) + 1, cy + line_h - 3),
                radius=2,
                fill=ACCENT_BG,
            )
            draw.text((cx, cy), hit, fill=ACCENT_INK, font=font)
            cx += hit_w
            pos = m.end()
        tail = line[pos:]
        if tail:
            draw.text((cx, cy), tail, fill=text_color, font=font)

    composited = Image.alpha_composite(base.convert("RGBA"), overlay)
    base.paste(composited.convert("RGB"))


def _draw_brand_mark(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    _draw_rounded_rect(draw, (x, y, x + 22, y + 22), 5, SURFACE, "#2f384a", width=1)
    c = ACCENT
    draw.line((x + 5, y + 8, x + 5, y + 5, x + 8, y + 5), fill=c, width=2)
    draw.line((x + 14, y + 5, x + 17, y + 5, x + 17, y + 8), fill=c, width=2)
    draw.line((x + 5, y + 14, x + 5, y + 17, x + 8, y + 17), fill=c, width=2)
    draw.line((x + 14, y + 17, x + 17, y + 17, x + 17, y + 14), fill=c, width=2)
    draw.ellipse((x + 9, y + 9, x + 13, y + 13), fill=c)


def build_preview() -> Image.Image:
    width, height = 1440, 900
    canvas = Image.new("RGB", (width, height), CANVAS)
    draw = ImageDraw.Draw(canvas)

    # Left Sidebar (228px)
    rail_w = 228
    draw.rectangle((0, 0, rail_w, height), fill=RAIL)
    draw.line((rail_w, 0, rail_w, height), fill=BORDER, width=1)

    # Sidebar Brand Header
    draw.line((0, 56, rail_w, 56), fill=BORDER, width=1)
    _draw_brand_mark(draw, 16, 17)
    draw.text((46, 18), "snapfind", fill=INK, font=FONT_SANS_BRAND)
    _draw_rounded_rect(draw, (162, 18, 212, 38), 5, SURFACE, BORDER_STRONG)
    draw.text((168, 22), "v0.2.0", fill=ACCENT_INK, font=FONT_MONO_XS)

    # Time Filters
    draw.text((18, 74), "Time", fill=INK_DIM, font=FONT_SANS_XS)
    time_items = [
        ("All screenshots", True),
        ("Today", False),
        ("Past 7 days", False),
        ("Past 30 days", False),
    ]
    ny = 98
    for label, active in time_items:
        if active:
            _draw_rounded_rect(draw, (12, ny, rail_w - 12, ny + 32), 7, ACTIVE_FILL, ACTIVE_BORDER)
            draw.rounded_rectangle((12, ny + 6, 15, ny + 26), radius=2, fill=ACCENT)
            draw.text((24, ny + 8), label, fill=INK, font=FONT_SANS_SM)
        else:
            draw.text((24, ny + 8), label, fill=INK_DIM, font=FONT_SANS_SM)
        ny += 36

    # Folder Filters
    draw.text((18, 260), "Folders", fill=INK_DIM, font=FONT_SANS_XS)
    folder_items = [
        ("All folders", True),
        ("Work", False),
        ("Receipts", False),
    ]
    fy = 284
    for label, active in folder_items:
        if active:
            _draw_rounded_rect(draw, (12, fy, rail_w - 12, fy + 32), 7, ACTIVE_FILL, ACTIVE_BORDER)
            draw.rounded_rectangle((12, fy + 6, 15, fy + 26), radius=2, fill=ACCENT)
            draw.text((24, fy + 8), label, fill=INK, font=FONT_SANS_SM)
        else:
            draw.text((24, fy + 8), label, fill=INK_DIM, font=FONT_SANS_SM)
        fy += 36

    # Sidebar Footer (2-row controls)
    draw.line((0, 756, rail_w, 756), fill=BORDER, width=1)
    draw.text((14, 770), "128 screenshots", fill=INK, font=FONT_SANS_XS)
    draw.text((14, 788), "Updated just now", fill=INK_DIM, font=FONT_SANS_XS)
    draw.text((156, 788), "Watching", fill=LIVE, font=FONT_SANS_XS)

    _draw_rounded_rect(draw, (14, 814, 111, 844), 7, SURFACE, BORDER_STRONG)
    draw.ellipse((27, 825, 35, 833), fill=LIVE)
    draw.text((43, 821), "Live", fill=INK, font=FONT_SANS_XS)
    _draw_rounded_rect(draw, (117, 814, 214, 844), 7, SURFACE, BORDER_STRONG)
    draw.text((144, 821), "Rescan", fill=INK, font=FONT_SANS_XS)

    _draw_rounded_rect(draw, (14, 852, 174, 882), 7, SURFACE, BORDER_STRONG)
    draw.text((79, 859), "Light", fill=INK, font=FONT_SANS_XS)
    _draw_rounded_rect(draw, (180, 852, 214, 882), 7, SURFACE, BORDER_STRONG)
    draw.text((194, 859), "?", fill=INK, font=FONT_MONO_SM)

    # Center Workspace Command Bar
    ins_x = 1070
    draw.line((229, 64, ins_x - 1, 64), fill=BORDER, width=1)

    _draw_rounded_rect(draw, (248, 13, 864, 51), 8, SURFACE, ACTIVE_BORDER, width=1)
    draw.ellipse((264, 24, 276, 36), outline=INK_DIM, width=2)
    draw.line((274, 34, 279, 39), fill=INK_DIM, width=2)
    query = "api"
    draw.text((290, 23), query, fill=INK, font=FONT_SANS_SEARCH)
    caret_x = 290 + int(draw.textlength(query, font=FONT_SANS_SEARCH)) + 2
    draw.line((caret_x, 22, caret_x, 42), fill=ACCENT, width=2)

    _draw_rounded_rect(draw, (754, 21, 804, 43), 5, "#212938", BORDER_STRONG)
    draw.text((762, 26), "4 hits", fill=INK_DIM, font=FONT_MONO_XS)
    _draw_rounded_rect(draw, (834, 21, 856, 43), 5, SURFACE_HOVER, BORDER_STRONG)
    draw.text((842, 26), "/", fill=INK_DIM, font=FONT_MONO_XS)

    _draw_rounded_rect(draw, (876, 13, 1050, 51), 8, SURFACE, BORDER_STRONG)
    _draw_rounded_rect(draw, (880, 17, 976, 47), 6, SURFACE_HOVER, BORDER_STRONG)
    draw.text((890, 24), "Comfortable", fill=INK, font=FONT_SANS_XS)
    draw.text((986, 24), "Compact", fill=INK_DIM, font=FONT_SANS_XS)

    # Results Header & 2x2 Gallery Cards
    draw.text((252, 82), '4 matches for "api"', fill=INK, font=FONT_SANS_HEAD)

    cards: list[tuple[str, str, str, bool, Callable[[int, int], Image.Image]]] = [
        (
            "pytest-run.png",
            "Nov 27",
            "42 passed in 1.84s | tests/test_api_auth.py::test_token_ok PASSED",
            False,
            _render_mini_terminal,
        ),
        (
            "nginx-upstream.png",
            "Nov 27",
            "upstream api_backend { server 10.0.4.12:8080; location /api/ proxy_pass; }",
            True,
            _render_mini_nginx,
        ),
        (
            "docker-ports.png",
            "Nov 27",
            "a91f4c api-gateway:2.4 0.0.0.0:8080->80/tcp 4 containers healthy",
            False,
            _render_mini_docker,
        ),
        (
            "api-metrics.png",
            "Nov 26",
            "GET /api/v2/health | p50: 14 ms, p95: 48 ms, 2xx: 99.94%",
            False,
            _render_mini_metrics,
        ),
    ]

    cols = 2
    card_w = 390
    thumb_h = 222
    body_h = 98
    card_h = thumb_h + body_h
    gap = 18
    start_x = 252
    start_y = 114

    for idx, (name, date_str, snippet, selected, renderer) in enumerate(cards):
        row = idx // cols
        col = idx % cols
        x0 = start_x + col * (card_w + gap)
        y0 = start_y + row * (card_h + gap)
        x1 = x0 + card_w
        y1 = y0 + card_h

        outline = ACCENT if selected else BORDER
        outline_w = 2 if selected else 1
        _draw_rounded_rect(draw, (x0, y0, x1, y1), 9, SURFACE, outline, width=outline_w)

        thumb = renderer(card_w - 4, thumb_h)
        canvas.paste(thumb, (x0 + 2, y0 + 2))
        draw.line((x0 + 2, y0 + thumb_h + 2, x1 - 2, y0 + thumb_h + 2), fill=BORDER, width=1)

        if selected:
            _draw_rounded_rect(draw, (x1 - 120, y0 + 10, x1 - 74, y0 + 34), 6, "#181c24", BORDER_STRONG)
            draw.text((x1 - 111, y0 + 16), "Copy", fill=INK, font=FONT_SANS_XS)
            _draw_rounded_rect(draw, (x1 - 68, y0 + 10, x1 - 12, y0 + 34), 6, "#181c24", BORDER_STRONG)
            draw.text((x1 - 60, y0 + 16), "Expand", fill=INK, font=FONT_SANS_XS)

        meta_y = y0 + thumb_h + 14
        draw.text((x0 + 14, meta_y), name, fill=INK, font=FONT_MONO_BOLD)
        date_w = draw.textlength(date_str, font=FONT_MONO_SM)
        draw.text((x1 - 14 - date_w, meta_y + 1), date_str, fill=INK_DIM, font=FONT_MONO_SM)

        snip_y = meta_y + 24
        _draw_highlighted_line(
            canvas,
            draw,
            x0 + 14,
            snip_y,
            card_w - 28,
            snippet,
            query,
            FONT_SANS_SM,
            max_lines=2,
            line_h=19,
        )
        draw = ImageDraw.Draw(canvas)

    # Bottom Pagination Bar
    draw.line((252, 804, 1050, 804), fill=BORDER, width=1)
    draw.text((252, 836), "Showing 1-4 of 4", fill=INK_DIM, font=FONT_MONO_SM)
    _draw_rounded_rect(draw, (570, 826, 628, 858), 7, SURFACE, BORDER_STRONG)
    draw.text((585, 835), "Prev", fill="#556075", font=FONT_SANS_SM)
    draw.text((642, 836), "Page 1 / 1", fill=INK, font=FONT_MONO_SM)
    _draw_rounded_rect(draw, (728, 826, 786, 858), 7, SURFACE, BORDER_STRONG)
    draw.text((743, 835), "Next", fill="#556075", font=FONT_SANS_SM)
    draw.text((908, 836), "Per page", fill=INK_DIM, font=FONT_SANS_XS)
    _draw_rounded_rect(draw, (974, 826, 1050, 858), 7, SURFACE, BORDER_STRONG)
    draw.text((992, 835), "60", fill=INK, font=FONT_MONO_SM)
    draw.polygon([(1028, 839), (1036, 839), (1032, 845)], fill=INK_DIM)

    # Right Docked Inspector (370px)
    draw.rectangle((ins_x, 0, width, height), fill=RAIL)
    draw.line((ins_x, 0, ins_x, height), fill=BORDER, width=1)
    draw.line((ins_x + 1, 64, width, 64), fill=BORDER, width=1)

    draw.text((ins_x + 18, 14), "nginx-upstream.png", fill=INK, font=FONT_SANS_HEAD)
    draw.text((ins_x + 18, 37), "1280x720   2026-11-27 13:55", fill=INK_DIM, font=FONT_MONO_XS)
    _draw_rounded_rect(draw, (1324, 16, 1390, 46), 7, SURFACE, BORDER_STRONG)
    draw.text((1336, 23), "Expand", fill=INK, font=FONT_SANS_XS)
    _draw_rounded_rect(draw, (1396, 16, 1424, 46), 7, SURFACE, BORDER_STRONG)
    draw.text((1406, 23), "x", fill=INK, font=FONT_MONO_SM)

    _draw_rounded_rect(draw, (ins_x + 18, 80, width - 18, 272), 8, MEDIA_BG, BORDER)
    ins_thumb = _render_mini_nginx(width - ins_x - 38, 190)
    canvas.paste(ins_thumb, (ins_x + 19, 81))

    # 2x2 Action Buttons
    btn_w = 163
    _draw_rounded_rect(draw, (ins_x + 18, 288, ins_x + 18 + btn_w, 322), 7, CTA_BG, CTA_BG)
    draw.text((ins_x + 63, 297), "Copy image", fill="#ffffff", font=FONT_SANS_SM)
    _draw_rounded_rect(draw, (ins_x + 189, 288, width - 18, 322), 7, SURFACE, BORDER_STRONG)
    draw.text((ins_x + 240, 297), "Copy text", fill=INK, font=FONT_SANS_SM)

    _draw_rounded_rect(draw, (ins_x + 18, 330, ins_x + 18 + btn_w, 364), 7, SURFACE, BORDER_STRONG)
    draw.text((ins_x + 81, 339), "Open", fill=INK, font=FONT_SANS_SM)
    _draw_rounded_rect(draw, (ins_x + 189, 330, width - 18, 364), 7, SURFACE, BORDER_STRONG)
    draw.text((ins_x + 248, 339), "Folder", fill=INK, font=FONT_SANS_SM)

    # Quick Copy Entities
    draw.text((ins_x + 18, 384), "Quick copy", fill=INK_DIM, font=FONT_SANS_XS)
    _draw_rounded_rect(draw, (ins_x + 18, 406, ins_x + 210, 434), 6, SURFACE, BORDER_STRONG)
    draw.text((ins_x + 28, 413), "Code", fill=ACCENT_INK, font=FONT_SANS_XS)
    draw.text((ins_x + 66, 413), "10.0.4.12:8080", fill=INK, font=FONT_MONO_SM)

    _draw_rounded_rect(draw, (ins_x + 18, 442, ins_x + 250, 470), 6, SURFACE, BORDER_STRONG)
    draw.text((ins_x + 28, 449), "Link", fill=ACCENT_INK, font=FONT_SANS_XS)
    draw.text((ins_x + 62, 449), "http://api_backend", fill=INK, font=FONT_MONO_SM)

    # Extracted Text Panel
    draw.text((ins_x + 18, 490), "Extracted text", fill=INK_DIM, font=FONT_SANS_XS)
    _draw_rounded_rect(draw, (ins_x + 18, 512, width - 18, 876), 8, SURFACE, BORDER)
    extracted_lines = [
        "upstream api_backend {",
        "  server 10.0.4.12:8080 max_fails=3;",
        "  keepalive 32;",
        "}",
        "location /api/ {",
        "  proxy_pass http://api_backend;",
        "  proxy_read_timeout 30s;",
        "}",
    ]
    ey = 528
    for line in extracted_lines:
        _draw_highlighted_line(
            canvas,
            draw,
            ins_x + 32,
            ey,
            306,
            line,
            query,
            FONT_MONO_SM,
            max_lines=1,
            line_h=22,
            text_color=INK,
        )
        draw = ImageDraw.Draw(canvas)
        ey += 24

    return canvas


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img = build_preview()
    img.save(OUT_PATH, format="PNG", optimize=True)
    print(f"Generated {OUT_PATH} ({img.width}x{img.height})")


if __name__ == "__main__":
    main()
