"""Render docs/preview.png from fake sample data."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "docs" / "preview.png"

BG = "#141210"
SURFACE = "#1b1815"
SURFACE_2 = "#221e1a"
BORDER = "#2e2923"
BORDER_STRONG = "#463e35"
TEXT = "#ece6dd"
MUTED = "#9e9589"
AMBER = "#f2a93b"
AMBER_BG = (242, 169, 59, 62)
FRAME_BG = "#0d0c0b"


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


FONT_SANS = _load_font(["segoeui.ttf", "arial.ttf"], 16)
FONT_SANS_SM = _load_font(["segoeui.ttf", "arial.ttf"], 13)
FONT_SANS_SEARCH = _load_font(["segoeui.ttf", "arial.ttf"], 17)
FONT_MONO = _load_font(["consola.ttf", "cour.ttf"], 13)
FONT_MONO_BOLD = _load_font(["consolab.ttf", "consola.ttf"], 17)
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
    for idx, color in enumerate(("#e26d5c", "#f2a93b", "#63b97b")):
        cx = 16 + idx * 14
        d.ellipse((cx - 4, 9, cx + 4, 17), fill=color)
    d.text((66, 6), "pytest - bash", fill="#9aa4b2", font=FONT_MONO_XS)

    lines = [
        ("$ pytest tests/ -v", "#ece6dd"),
        ("collected 42 items", "#9aa4b2"),
        ("tests/test_api_auth.py::test_token_ok  PASSED", "#73d18d"),
        ("tests/test_api_auth.py::test_rate_limit PASSED", "#73d18d"),
        ("tests/test_db.py::test_fts_trigram     PASSED", "#73d18d"),
        ("tests/test_server.py::test_host_check  PASSED", "#73d18d"),
        ("42 passed in 1.84s", "#f2a93b"),
    ]
    y = 38
    for txt, col in lines:
        d.text((16, y), txt, fill=col, font=FONT_MONO_SM)
        y += 24
    return im


def _render_mini_nginx(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#121316")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 26), fill="#1b1d22")
    d.rectangle((0, 0, 148, 26), fill="#121316")
    d.line((0, 0, 148, 0), fill=AMBER, width=2)
    d.text((14, 7), "nginx-upstream.conf", fill="#ece6dd", font=FONT_MONO_XS)

    code = [
        ("14", "upstream api_backend {", "#79b8ff"),
        ("15", "  server 10.0.4.12:8080 max_fails=3;", "#ece6dd"),
        ("16", "  keepalive 32;", "#9ecbff"),
        ("17", "}", "#79b8ff"),
        ("18", "location /api/ {", "#f2a93b"),
        ("19", "  proxy_pass http://api_backend;", "#ece6dd"),
        ("20", "  proxy_read_timeout 30s;", "#85e89d"),
        ("21", "}", "#f2a93b"),
    ]
    y = 36
    for ln, txt, col in code:
        d.text((12, y), ln, fill="#586069", font=FONT_MONO_XS)
        d.text((38, y), txt, fill=col, font=FONT_MONO_SM)
        y += 22
    return im


def _render_mini_docker(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#0d1014")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 28), fill="#151a21")
    d.text((14, 8), "$ docker ps --format table", fill="#9aa4b2", font=FONT_MONO_XS)

    d.text((14, 40), "ID      IMAGE             PORTS               STATUS", fill="#f2a93b", font=FONT_MONO_XS)
    d.line((14, 58, w - 14, 58), fill="#262e3a", width=1)
    rows = [
        ("a91f4c  api-gateway:2.4   0.0.0.0:8080->80    Up 3h", "#ece6dd"),
        ("7b2e10  postgres:16       5432/tcp            Up 3h", "#b7c1cc"),
        ("3d88c1  redis:7-alpine    6379/tcp            Up 3h", "#b7c1cc"),
        ("90c4ea  worker-ocr:1.2    internal            Up 2h", "#73d18d"),
    ]
    y = 68
    for txt, col in rows:
        d.text((14, y), txt, fill=col, font=FONT_MONO_XS)
        y += 26
    d.rounded_rectangle((14, 180, 176, 204), radius=3, fill="#19281f", outline="#2e593e")
    d.text((24, 185), "4 containers healthy", fill="#73d18d", font=FONT_MONO_XS)
    return im


def _render_mini_metrics(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#101214")
    d = ImageDraw.Draw(im)
    d.text((16, 14), "API Latency & Throughput", fill="#ece6dd", font=FONT_SANS_SM)
    d.text((16, 32), "GET /api/v2/health · last 60m", fill="#8d96a0", font=FONT_MONO_XS)

    cards = [("p50", "14 ms", "#73d18d"), ("p95", "48 ms", AMBER), ("2xx", "99.94%", "#79b8ff")]
    cx = 16
    for label, val, col in cards:
        d.rounded_rectangle((cx, 54, cx + 126, 102), radius=4, fill="#181c20", outline="#2a3038")
        d.text((cx + 10, 60), label, fill="#8d96a0", font=FONT_MONO_XS)
        d.text((cx + 10, 77), val, fill=col, font=FONT_MONO_BOLD)
        cx += 138

    heights = [32, 46, 38, 64, 52, 74, 44, 58, 84, 62, 49, 68, 56, 40, 72, 60]
    bx = 16
    base_y = 204
    for idx, bh in enumerate(heights):
        col = AMBER if idx in (5, 8, 14) else "#385a7c"
        d.rectangle((bx, base_y - bh, bx + 18, base_y), fill=col)
        bx += 26
    d.line((16, base_y, w - 16, base_y), fill="#2a3038", width=1)
    return im


def _render_mini_diff(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#111317")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 26), fill="#191c22")
    d.text((14, 7), "src/api/client.ts  +14  -3", fill="#ece6dd", font=FONT_MONO_XS)

    diff_lines = [
        ("  \"compilerOptions\": {", "#9aa4b2", None),
        ("- \"target\": \"ES2019\",", "#f48771", "#2b1619"),
        ("+ \"target\": \"ES2022\",", "#89d185", "#15261c"),
        ("+ \"strict\": true,", "#89d185", "#15261c"),
        ("+ \"noUncheckedIndexedAccess\": true,", "#89d185", "#15261c"),
        ("  \"moduleResolution\": \"bundler\"", "#9aa4b2", None),
        ("}", "#9aa4b2", None),
    ]
    y = 38
    for txt, col, bg in diff_lines:
        if bg:
            d.rectangle((0, y - 3, w, y + 18), fill=bg)
        d.text((14, y), txt, fill=col, font=FONT_MONO_SM)
        y += 23
    return im


def _render_mini_invoice(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#181614")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((22, 14, w - 22, h - 14), radius=6, fill="#f5f2ec", outline="#d8d1c5")
    d.text((40, 28), "ACME CLOUD CORP", fill="#1f1c18", font=FONT_MONO_BOLD)
    d.text((40, 52), "Invoice #INV-2026-0419", fill="#6b6359", font=FONT_MONO_XS)
    d.rounded_rectangle((w - 110, 28, w - 40, 50), radius=3, fill="#dff4e4", outline="#8ccf9c")
    d.text((w - 94, 33), "PAID", fill="#1e6b34", font=FONT_MONO_XS)
    d.line((40, 76, w - 40, 76), fill="#dfd8cc", width=1)
    d.text((40, 90), "API Usage Tier (Pro)", fill="#2b2621", font=FONT_SANS_SM)
    d.text((w - 110, 90), "$120.00", fill="#2b2621", font=FONT_MONO_SM)
    d.text((40, 116), "Managed Object Storage", fill="#2b2621", font=FONT_SANS_SM)
    d.text((w - 110, 116), "$28.00", fill="#2b2621", font=FONT_MONO_SM)
    d.line((40, 148, w - 40, 148), fill="#dfd8cc", width=1)
    d.text((40, 162), "Total Due", fill="#1f1c18", font=FONT_MONO_BOLD)
    d.text((w - 118, 162), "$148.00", fill="#1f1c18", font=FONT_MONO_BOLD)
    return im


def _draw_highlighted_snippet(
    base: Image.Image,
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    max_w: int,
    text: str,
    term: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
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
            if len(lines) == 2:
                break
    if cur and len(lines) < 2:
        lines.append(cur)

    pattern = re.compile(re.escape(term), re.IGNORECASE)
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ov_draw = ImageDraw.Draw(overlay)

    line_h = 19
    for line_idx, line in enumerate(lines[:2]):
        cy = y + line_idx * line_h
        pos = 0
        cx = float(x)
        for m in pattern.finditer(line):
            pre = line[pos : m.start()]
            if pre:
                draw.text((cx, cy), pre, fill=MUTED, font=font)
                cx += draw.textlength(pre, font=font)
            hit = m.group(0)
            hit_w = draw.textlength(hit, font=font)
            ov_draw.rounded_rectangle(
                (int(cx) - 2, cy - 1, int(cx + hit_w) + 2, cy + 16),
                radius=2,
                fill=AMBER_BG,
            )
            draw.text((cx, cy), hit, fill=AMBER, font=font)
            cx += hit_w
            pos = m.end()
        tail = line[pos:]
        if tail:
            draw.text((cx, cy), tail, fill=MUTED, font=font)

    composited = Image.alpha_composite(base.convert("RGBA"), overlay)
    base.paste(composited.convert("RGB"))


def build_preview() -> Image.Image:
    width, height = 1440, 900
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)

    draw.rectangle((0, 0, width, 118), fill=BG)
    draw.line((0, 118, width, 118), fill=BORDER, width=1)

    draw.text((28, 19), "snapfind", fill=TEXT, font=FONT_MONO_BOLD)
    draw.text(
        (124, 22),
        "128 screenshots indexed · updated just now · watching",
        fill=MUTED,
        font=FONT_MONO,
    )

    _draw_rounded_rect(draw, (1248, 14, 1326, 44), 4, SURFACE_2, BORDER_STRONG)
    draw.ellipse((1259, 24, 1269, 34), fill=(242, 169, 59))
    draw.text((1276, 22), "Live", fill=TEXT, font=FONT_MONO)

    _draw_rounded_rect(draw, (1336, 14, 1412, 44), 4, SURFACE_2, BORDER_STRONG)
    draw.text((1350, 22), "Rescan", fill=TEXT, font=FONT_MONO)

    _draw_rounded_rect(draw, (26, 56, 1414, 102), 6, "#2c2214")
    _draw_rounded_rect(draw, (28, 58, 1412, 100), 4, SURFACE, AMBER, width=1)
    query = "api"
    draw.text((44, 68), query, fill=TEXT, font=FONT_SANS_SEARCH)
    caret_x = 44 + int(draw.textlength(query, font=FONT_SANS_SEARCH)) + 2
    draw.line((caret_x, 67, caret_x, 90), fill=AMBER, width=2)

    _draw_rounded_rect(draw, (1374, 67, 1398, 91), 3, SURFACE, BORDER_STRONG)
    draw.text((1382, 72), "/", fill=MUTED, font=FONT_MONO_SM)

    cards: list[tuple[str, str, str, bool, Callable[[int, int], Image.Image]]] = [
        (
            "pytest-run.png",
            "2026-11-27 14:22",
            "42 passed in 1.84s | tests/test_api_auth.py::test_token_ok PASSED",
            False,
            _render_mini_terminal,
        ),
        (
            "nginx-upstream.png",
            "2026-11-27 13:55",
            "upstream api_backend { server 10.0.4.12:8080; proxy_read_timeout 30s; }",
            True,
            _render_mini_nginx,
        ),
        (
            "docker-ports.png",
            "2026-11-27 12:18",
            "a91f4c  api-gateway:2.4  0.0.0.0:8080->80/tcp  4 containers healthy",
            False,
            _render_mini_docker,
        ),
        (
            "api-metrics.png",
            "2026-11-27 11:04",
            "GET /api/v2/health | p50: 14 ms · p95: 48 ms · 2xx: 99.94%",
            False,
            _render_mini_metrics,
        ),
        (
            "tsconfig-diff.png",
            "2026-11-26 18:40",
            'src/api/client.ts: + "strict": true, + "noUncheckedIndexedAccess": true',
            False,
            _render_mini_diff,
        ),
        (
            "invoice-demo.png",
            "2026-11-26 09:15",
            "ACME CLOUD CORP · Invoice #INV-2026-0419 · API Usage Tier ($148.00 PAID)",
            False,
            _render_mini_invoice,
        ),
    ]

    cols = 3
    card_w = 450
    thumb_h = 228
    body_h = 92
    card_h = thumb_h + body_h
    gap = 17
    start_x = 28
    start_y = 138

    for idx, (name, date_str, snippet, selected, renderer) in enumerate(cards):
        row = idx // cols
        col = idx % cols
        x0 = start_x + col * (card_w + gap)
        y0 = start_y + row * (card_h + gap)
        x1 = x0 + card_w
        y1 = y0 + card_h

        outline = AMBER if selected else BORDER
        outline_w = 2 if selected else 1
        _draw_rounded_rect(draw, (x0, y0, x1, y1), 4, SURFACE, outline, width=outline_w)

        thumb = renderer(card_w - 2, thumb_h)
        canvas.paste(thumb, (x0 + 1, y0 + 1))
        draw.line((x0 + 1, y0 + thumb_h + 1, x1 - 1, y0 + thumb_h + 1), fill=BORDER, width=1)

        meta_y = y0 + thumb_h + 13
        draw.text((x0 + 14, meta_y), name, fill=TEXT, font=FONT_MONO_SM)
        date_w = draw.textlength(date_str, font=FONT_MONO_SM)
        draw.text((x1 - 14 - date_w, meta_y), date_str, fill=MUTED, font=FONT_MONO_SM)

        snip_y = meta_y + 24
        _draw_highlighted_snippet(canvas, draw, x0 + 14, snip_y, card_w - 28, snippet, query, FONT_SANS_SM)
        draw = ImageDraw.Draw(canvas)

    pager_y = 824
    draw.line((28, pager_y, width - 28, pager_y), fill=BORDER, width=1)
    draw.text((28, 845), "Showing 1-60 of 128", fill=MUTED, font=FONT_MONO)

    _draw_rounded_rect(draw, (592, 837, 650, 867), 4, SURFACE_2, BORDER_STRONG)
    draw.text((606, 845), "Prev", fill="#6b6359", font=FONT_MONO)
    draw.text((674, 845), "Page 1 / 3", fill=TEXT, font=FONT_MONO)
    _draw_rounded_rect(draw, (776, 837, 834, 867), 4, SURFACE_2, BORDER_STRONG)
    draw.text((790, 845), "Next", fill=TEXT, font=FONT_MONO)

    draw.text((1266, 845), "Per page", fill=MUTED, font=FONT_MONO)
    _draw_rounded_rect(draw, (1338, 837, 1412, 867), 4, SURFACE_2, BORDER_STRONG)
    draw.text((1352, 845), "60", fill=TEXT, font=FONT_MONO)
    draw.polygon([(1392, 849), (1400, 849), (1396, 855)], fill=MUTED)

    return canvas


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img = build_preview()
    img.save(OUT_PATH, format="PNG", optimize=True)
    print(f"Generated {OUT_PATH} ({img.width}x{img.height})")


if __name__ == "__main__":
    main()
