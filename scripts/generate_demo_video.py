"""Render a 960x540 animated GIF demo (docs/demo.gif) showing snapfind 0.2.0 usage."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "docs" / "demo.gif"

WIDTH = 1280
HEIGHT = 720
FPS = 30

BACKDROP = "#07080b"

THEMES = {
    "dark": {
        "canvas": "#090a0d",
        "rail": "#111318",
        "surface": "#181c24",
        "surface_hover": "#202632",
        "border": "#232936",
        "border_strong": "#353e50",
        "ink": "#f4f6fa",
        "ink_dim": "#939eb4",
        "accent": "#4da6ff",
        "accent_ink": "#7dd3fc",
        "accent_bg": (77, 166, 255, 42),
        "active_fill": "#172233",
        "active_border": "#2b4466",
        "cta_bg": "#2563eb",
        "cta_ink": "#ffffff",
        "live": "#34d399",
        "copied_bg": "#065f46",
        "copied_border": "#34d399",
        "copied_ink": "#d1fae5",
        "media_bg": "#06070a",
        "brand_bg": "#181c24",
        "brand_border": "#2f384a",
        "toggle_label": "Light",
    },
    "light": {
        "canvas": "#f4f6f9",
        "rail": "#ffffff",
        "surface": "#ffffff",
        "surface_hover": "#f0f3f8",
        "border": "#e2e7f0",
        "border_strong": "#c8d1e0",
        "ink": "#111622",
        "ink_dim": "#556075",
        "accent": "#2563eb",
        "accent_ink": "#1d4ed8",
        "accent_bg": (37, 99, 235, 30),
        "active_fill": "#e9f0fe",
        "active_border": "#93b4f5",
        "cta_bg": "#2563eb",
        "cta_ink": "#ffffff",
        "live": "#10b981",
        "copied_bg": "#ecfdf5",
        "copied_border": "#10b981",
        "copied_ink": "#047857",
        "media_bg": "#e9edf4",
        "brand_bg": "#ffffff",
        "brand_border": "#cbd5e1",
        "toggle_label": "Dark",
    },
}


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


FONT_BRAND = _load_font(["segoeuib.ttf", "arialbd.ttf"], 15)
FONT_HEAD = _load_font(["segoeuib.ttf", "arialbd.ttf"], 14)
FONT_SANS = _load_font(["segoeui.ttf", "arial.ttf"], 13)
FONT_SANS_SM = _load_font(["segoeui.ttf", "arial.ttf"], 12)
FONT_SANS_XS = _load_font(["segoeui.ttf", "arial.ttf"], 11)
FONT_CAPTION = _load_font(["segoeuib.ttf", "arialbd.ttf"], 13)
FONT_TERM = _load_font(["consola.ttf", "cour.ttf"], 15)
FONT_TERM_BOLD = _load_font(["consolab.ttf", "consola.ttf"], 15)
FONT_MONO = _load_font(["consola.ttf", "cour.ttf"], 12)
FONT_MONO_BOLD = _load_font(["consolab.ttf", "consola.ttf"], 12)
FONT_MONO_SM = _load_font(["consola.ttf", "cour.ttf"], 11)
FONT_MONO_XS = _load_font(["consola.ttf", "cour.ttf"], 10)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def _lerp_pos(p0: tuple[int, int], p1: tuple[int, int], t: float) -> tuple[int, int]:
    e = _ease(t)
    return (int(p0[0] + (p1[0] - p0[0]) * e), int(p0[1] + (p1[1] - p0[1]) * e))


def _rrect(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    radius: int,
    fill: str | tuple[int, ...],
    outline: str | None = None,
    width: int = 1,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _mini_terminal(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#0f1217")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 22), fill="#171c24")
    d.line((0, 22, w, 22), fill="#262e3a", width=1)
    for idx, col in enumerate(("#e26d5c", "#eab348", "#34d399")):
        cx = 12 + idx * 11
        d.ellipse((cx - 3, 8, cx + 3, 14), fill=col)
    d.text((50, 5), "pytest - bash", fill="#9aa4b2", font=FONT_MONO_XS)
    lines = [
        ("$ pytest tests/ -v", "#f4f6fa"),
        ("collected 42 items", "#9aa4b2"),
        ("tests/test_api_auth.py::ok    PASS", "#34d399"),
        ("tests/test_db.py::trigram     PASS", "#34d399"),
        ("tests/test_server.py::host    PASS", "#34d399"),
        ("42 passed in 1.84s", "#7dd3fc"),
    ]
    y = 30
    for txt, col in lines:
        d.text((12, y), txt, fill=col, font=FONT_MONO_SM)
        y += 19
    return im


def _mini_nginx(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#0d1118")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 22), fill="#181c24")
    d.rectangle((0, 0, 134, 22), fill="#0d1118")
    d.line((0, 0, 134, 0), fill="#4da6ff", width=2)
    d.text((10, 5), "nginx-upstream.conf", fill="#f4f6fa", font=FONT_MONO_XS)
    code = [
        ("14", "upstream api_backend {", "#7dd3fc"),
        ("15", "  server 10.0.4.12:8080;", "#f4f6fa"),
        ("16", "  keepalive 32;", "#9ecbff"),
        ("17", "location /api/ {", "#4da6ff"),
        ("18", "  proxy_pass http://api_backend;", "#f4f6fa"),
        ("19", "  proxy_read_timeout 30s;", "#34d399"),
    ]
    y = 28
    for ln, txt, col in code:
        d.text((10, y), ln, fill="#58657a", font=FONT_MONO_XS)
        d.text((30, y), txt, fill=col, font=FONT_MONO_SM)
        y += 19
    return im


def _mini_docker(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#0d1014")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 22), fill="#151a21")
    d.text((10, 5), "$ docker ps --format table", fill="#9aa4b2", font=FONT_MONO_XS)
    d.text((10, 30), "ID     IMAGE          PORTS       STAT", fill="#7dd3fc", font=FONT_MONO_XS)
    d.line((10, 44, w - 10, 44), fill="#262e3a", width=1)
    rows = [
        ("a91f4c api-gateway    8080->80    Up 3h", "#f4f6fa"),
        ("7b2e10 postgres:16    5432/tcp    Up 3h", "#b7c1cc"),
        ("90c4ea worker-ocr     internal    Up 2h", "#34d399"),
    ]
    y = 52
    for txt, col in rows:
        d.text((10, y), txt, fill=col, font=FONT_MONO_XS)
        y += 21
    d.rounded_rectangle((10, h - 30, 152, h - 10), radius=4, fill="#132922", outline="#285947")
    d.text((18, h - 26), "3 containers healthy", fill="#34d399", font=FONT_MONO_XS)
    return im


def _mini_metrics(w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h), "#101218")
    d = ImageDraw.Draw(im)
    d.text((12, 10), "API Latency & Throughput", fill="#f4f6fa", font=FONT_SANS_SM)
    d.text((12, 26), "GET /api/v2/health - last 60m", fill="#939eb4", font=FONT_MONO_XS)
    cards = [("p50", "14ms", "#34d399"), ("p95", "48ms", "#4da6ff"), ("2xx", "99.9%", "#7dd3fc")]
    cx = 12
    for label, val, col in cards:
        d.rounded_rectangle((cx, 44, cx + 88, 82), radius=4, fill="#181c24", outline="#2a3242")
        d.text((cx + 8, 48), label, fill="#939eb4", font=FONT_MONO_XS)
        d.text((cx + 8, 62), val, fill=col, font=FONT_MONO_BOLD)
        cx += 96
    heights = [22, 34, 28, 46, 38, 52, 32, 42, 58, 44, 36, 48]
    bx = 14
    base_y = h - 12
    for idx, bh in enumerate(heights):
        col = "#4da6ff" if idx in (5, 8, 11) else "#2c4668"
        d.rectangle((bx, base_y - bh, bx + 14, base_y), fill=col)
        bx += 22
    d.line((12, base_y, w - 12, base_y), fill="#2a3242", width=1)
    return im


THUMBS_CARD = {
    "term": _mini_terminal(324, 146),
    "nginx": _mini_nginx(324, 146),
    "docker": _mini_docker(324, 146),
    "metrics": _mini_metrics(324, 146),
}
THUMBS_INS = _mini_nginx(294, 148)


def _draw_highlighted(
    base: Image.Image,
    x: int,
    y: int,
    text: str,
    term: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    pal: dict,
    text_color: str | None = None,
    line_h: int = 16,
) -> None:
    d = ImageDraw.Draw(base)
    tc = text_color or pal["ink_dim"]
    if not term:
        d.text((x, y), text, fill=tc, font=font)
        return
    pattern = re.compile(re.escape(term), re.IGNORECASE)
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ov = ImageDraw.Draw(overlay)
    pos = 0
    cx = float(x)
    for m in pattern.finditer(text):
        pre = text[pos : m.start()]
        if pre:
            d.text((cx, y), pre, fill=tc, font=font)
            cx += d.textlength(pre, font=font)
        hit = m.group(0)
        hw = d.textlength(hit, font=font)
        ov.rounded_rectangle((int(cx) - 1, y - 1, int(cx + hw) + 1, y + line_h - 1), radius=2, fill=pal["accent_bg"])
        d.text((cx, y), hit, fill=pal["accent_ink"], font=font)
        cx += hw
        pos = m.end()
    tail = text[pos:]
    if tail:
        d.text((cx, y), tail, fill=tc, font=font)
    comp = Image.alpha_composite(base.convert("RGBA"), overlay)
    base.paste(comp.convert("RGB"))


def _draw_brand_mark(draw: ImageDraw.ImageDraw, x: int, y: int, pal: dict) -> None:
    _rrect(draw, (x, y, x + 20, y + 20), 5, pal["brand_bg"], pal["brand_border"], width=1)
    c = pal["accent"]
    draw.line((x + 4, y + 7, x + 4, y + 4, x + 7, y + 4), fill=c, width=2)
    draw.line((x + 13, y + 4, x + 16, y + 4, x + 16, y + 7), fill=c, width=2)
    draw.line((x + 4, y + 13, x + 4, y + 16, x + 7, y + 16), fill=c, width=2)
    draw.line((x + 13, y + 16, x + 16, y + 16, x + 16, y + 13), fill=c, width=2)
    draw.ellipse((x + 8, y + 8, x + 12, y + 12), fill=c)


def _draw_caption(draw: ImageDraw.ImageDraw, step_idx: int, total: int, text: str) -> None:
    badge = f"{step_idx} / {total}"
    bw = int(draw.textlength(badge, font=FONT_MONO_BOLD)) + 18
    tw = int(draw.textlength(text, font=FONT_CAPTION))
    pill_w = bw + 12 + tw + 22
    px0 = (WIDTH - pill_w) // 2
    py0 = 678
    _rrect(draw, (px0, py0, px0 + pill_w, 710), 15, "#111318", "#2b3344", width=1)
    _rrect(draw, (px0 + 6, py0 + 5, px0 + 6 + bw, py0 + 27), 10, "#172233", "#2b4466", width=1)
    draw.text((px0 + 15, py0 + 9), badge, fill="#7dd3fc", font=FONT_MONO_BOLD)
    draw.text((px0 + 18 + bw, py0 + 8), text, fill="#f4f6fa", font=FONT_CAPTION)


def _draw_cursor(im: Image.Image, x: int, y: int, click_t: float | None = None) -> None:
    if click_t is not None and 0.0 <= click_t <= 1.0:
        overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ov = ImageDraw.Draw(overlay)
        r = int(6 + 18 * click_t)
        alpha = int(190 * (1.0 - click_t))
        ov.ellipse((x - r, y - r, x + r, y + r), outline=(77, 166, 255, alpha), width=2)
        im.paste(Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB"))
    d = ImageDraw.Draw(im)
    poly = [
        (x, y),
        (x, y + 18),
        (x + 4, y + 14),
        (x + 8, y + 21),
        (x + 11, y + 19),
        (x + 7, y + 12),
        (x + 13, y + 12),
    ]
    d.polygon(poly, fill="#ffffff", outline="#090a0d")


def _new_window(step_num: int, caption: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    im = Image.new("RGB", (WIDTH, HEIGHT), BACKDROP)
    d = ImageDraw.Draw(im)
    _rrect(d, (24, 16, 1256, 668), 10, "#090a0d", "#2a3242", width=1)
    _draw_caption(d, step_num, 4, caption)
    return im, d


def _render_scene1_frame(idx: int) -> Image.Image:
    # 120 frames (0.0s..4.0s): Open C:\Users\demo\snapfind -> highlight snapfind.bat -> Win + R -> cmd
    cap = "Open the snapfind folder & press Win + R" if idx >= 43 else "Open the snapfind folder"
    im, d = _new_window(1, cap)
    d.rectangle((25, 17, 1255, 52), fill="#181c24")
    d.line((25, 52, 1255, 52), fill="#232936", width=1)
    _rrect(d, (40, 27, 58, 41), 3, "#eab348")
    d.text((66, 26), "snapfind - File Explorer", fill="#f4f6fa", font=FONT_SANS)
    for bx, ch in ((1174, "-"), (1204, "[]"), (1234, "x")):
        d.text((bx, 25), ch, fill="#939eb4", font=FONT_MONO)

    d.rectangle((25, 53, 1255, 92), fill="#111318")
    d.line((25, 92, 1255, 92), fill="#232936", width=1)
    for ax, ach in ((44, "<"), (72, ">"), (100, "^")):
        d.text((ax, 64), ach, fill="#939eb4", font=FONT_MONO_BOLD)

    _rrect(d, (130, 59, 980, 86), 6, "#181c24", "#353e50", width=1)
    d.text((144, 65), r"C:\Users\demo\snapfind", fill="#f4f6fa", font=FONT_MONO)

    _rrect(d, (994, 59, 1242, 86), 6, "#181c24", "#353e50", width=1)
    d.text((1008, 66), "Search snapfind", fill="#939eb4", font=FONT_SANS_SM)

    # Sidebar Quick Access
    d.rectangle((25, 93, 212, 667), fill="#111318")
    d.line((212, 93, 212, 667), fill="#232936", width=1)
    for nidx, (nlabel, active) in enumerate(
        [("Desktop", False), ("Downloads", False), ("Pictures", False), ("Screenshots", False), ("snapfind", True)]
    ):
        ny = 108 + nidx * 34
        if active:
            _rrect(d, (34, ny, 202, ny + 28), 6, "#172233", "#2b4466", width=1)
            d.text((48, ny + 6), nlabel, fill="#f4f6fa", font=FONT_SANS_SM)
        else:
            d.text((48, ny + 6), nlabel, fill="#939eb4", font=FONT_SANS_SM)

    # File list
    d.rectangle((213, 93, 1255, 667), fill="#0d1016")
    d.text((254, 106), "Name", fill="#939eb4", font=FONT_SANS_XS)
    d.text((640, 106), "Type", fill="#939eb4", font=FONT_SANS_XS)
    d.text((870, 106), "Details", fill="#939eb4", font=FONT_SANS_XS)
    d.line((228, 126, 1240, 126), fill="#232936", width=1)

    rows = [
        ("docs", "File folder", "Preview assets & docs", "#eab348"),
        ("scripts", "File folder", "Helper scripts", "#eab348"),
        ("snapfind", "File folder", "Python source package", "#eab348"),
        ("tests", "File folder", "29 unit tests", "#eab348"),
        ("CHANGELOG.md", "Markdown", "0.2.0 release notes", "#939eb4"),
        ("README.md", "Markdown", "Install & CLI commands", "#939eb4"),
        ("snapfind.bat", "Windows Batch File", "CLI & local web UI launcher", "#4da6ff"),
        ("snapfind-tray.bat", "Windows Batch File", "Background system tray launcher", "#34d399"),
    ]
    bat_hover = 22 <= idx <= 48
    for ridx, (name, ftype, desc, col) in enumerate(rows):
        ry = 136 + ridx * 38
        if ridx == 6 and bat_hover:
            _rrect(d, (228, ry - 4, 1236, ry + 28), 6, "#172233", "#2b4466", width=1)
        _rrect(d, (240, ry + 4, 254, ry + 18), 3, col)
        d.text((266, ry + 4), name, fill="#f4f6fa" if ridx >= 6 else "#d8deea", font=FONT_MONO if ridx >= 6 else FONT_SANS)
        d.text((640, ry + 4), ftype, fill="#939eb4", font=FONT_SANS_SM)
        d.text((870, ry + 4), desc, fill="#939eb4", font=FONT_SANS_SM)

    # Win + R keystroke badge & Windows Run dialog (idx >= 43)
    if idx >= 43:
        _rrect(d, (46, 404, 174, 434), 7, "#111318", "#353e50", width=1)
        _rrect(d, (54, 409, 94, 429), 4, "#172233", "#4da6ff", width=1)
        d.text((62, 412), "Win", fill="#7dd3fc", font=FONT_MONO_SM)
        d.text((102, 412), "+", fill="#939eb4", font=FONT_MONO_SM)
        _rrect(d, (116, 409, 142, 429), 4, "#172233", "#4da6ff", width=1)
        d.text((125, 412), "R", fill="#7dd3fc", font=FONT_MONO_SM)
        d.text((149, 413), "", fill="#939eb4", font=FONT_SANS_XS)

        # Windows Run Dialog (x=46..462, y=444..646)
        _rrect(d, (46, 444, 462, 646), 8, "#181c24", "#4da6ff" if idx < 52 else "#353e50", width=1)
        d.rectangle((47, 445, 461, 475), fill="#111318")
        d.line((47, 475, 461, 475), fill="#232936", width=1)
        _rrect(d, (60, 454, 72, 466), 2, "#4da6ff")
        d.text((82, 453), "Run", fill="#f4f6fa", font=FONT_SANS_SM)
        d.text((442, 452), "x", fill="#939eb4", font=FONT_MONO_SM)

        d.text((64, 488), "Type the name of a program, folder, or", fill="#d8deea", font=FONT_SANS_SM)
        d.text((64, 505), "document, and Windows will open it.", fill="#d8deea", font=FONT_SANS_SM)

        d.text((64, 540), "Open:", fill="#939eb4", font=FONT_SANS_SM)
        _rrect(d, (112, 533, 442, 563), 5, "#0d1016", "#4da6ff", width=1)
        typed_len = min(3, max(0, (idx - 54) // 7))
        cmd_str = "cmd"[:typed_len]
        d.text((124, 541), cmd_str, fill="#f4f6fa", font=FONT_TERM)
        if idx < 104 and (idx // 6) % 2 == 0:
            cx = 124 + int(d.textlength(cmd_str, font=FONT_TERM)) + 2
            d.line((cx, 539, cx, 556), fill="#4da6ff", width=2)

        d.line((47, 586, 461, 586), fill="#232936", width=1)
        ok_fill = "#3b82f6" if idx >= 94 else "#2563eb"
        _rrect(d, (176, 598, 250, 628), 6, ok_fill, "#60a5fa" if idx >= 94 else ok_fill, width=1)
        d.text((204, 606), "OK", fill="#ffffff", font=FONT_SANS_SM)
        _rrect(d, (258, 598, 338, 628), 6, "#111318", "#353e50", width=1)
        d.text((279, 606), "Cancel", fill="#d8deea", font=FONT_SANS_SM)
        _rrect(d, (346, 598, 442, 628), 6, "#111318", "#353e50", width=1)
        d.text((366, 606), "Browse...", fill="#d8deea", font=FONT_SANS_SM)

    # Cursor path: (880, 460) -> (340, 380) snapfind.bat -> (213, 613) Run OK button
    if idx <= 26:
        pos = _lerp_pos((880, 460), (340, 380), idx / 26.0)
        ripple = None
    elif idx <= 72:
        pos = (340, 380)
        ripple = None
    elif idx <= 94:
        pos = _lerp_pos((340, 380), (213, 613), (idx - 72) / 22.0)
        ripple = None
    else:
        pos = (213, 613)
        ripple = (idx - 94) / 14.0 if idx <= 108 else None
    _draw_cursor(im, pos[0], pos[1], ripple)
    return im


def _render_scene2_frame(idx: int) -> Image.Image:
    # 150 frames (4.0s..9.0s): cmd launched from Win+R at C:\Users\demo> -> cd snapfind -> index -> ui
    im, d = _new_window(2, "Index once and start the local web UI")
    d.rectangle((25, 17, 1255, 52), fill="#181c24")
    d.line((25, 52, 1255, 52), fill="#232936", width=1)
    _rrect(d, (38, 22, 300, 52), 6, "#0c0e13", "#232936", width=1)
    d.line((40, 23, 298, 23), fill="#4da6ff", width=2)
    d.text((54, 29), "Command Prompt - cmd", fill="#f4f6fa", font=FONT_SANS_SM)

    d.rectangle((25, 53, 1255, 667), fill="#0c0e13")
    base_prompt = r"C:\Users\demo>"
    bpw = int(d.textlength(base_prompt, font=FONT_TERM))
    repo_prompt = r"C:\Users\demo\snapfind>"
    rpw = int(d.textlength(repo_prompt, font=FONT_TERM))

    cmd0 = "cd snapfind"
    c0_n = min(len(cmd0), max(0, (idx - 4) * len(cmd0) // 18))
    y = 78
    d.text((48, y), base_prompt, fill="#939eb4", font=FONT_TERM)
    d.text((48 + bpw + 6, y), cmd0[:c0_n], fill="#f4f6fa", font=FONT_TERM_BOLD)
    if idx < 24 and (idx // 6) % 2 == 0:
        cx = 48 + bpw + 6 + int(d.textlength(cmd0[:c0_n], font=FONT_TERM_BOLD)) + 2
        d.rectangle((cx, y + 1, cx + 8, y + 17), fill="#4da6ff")

    if idx >= 26:
        y += 32
        cmd1 = "snapfind.bat index"
        c1_n = min(len(cmd1), max(0, (idx - 28) * len(cmd1) // 22))
        d.text((48, y), repo_prompt, fill="#939eb4", font=FONT_TERM)
        d.text((48 + rpw + 6, y), cmd1[:c1_n], fill="#f4f6fa", font=FONT_TERM_BOLD)
        if idx < 52 and (idx // 6) % 2 == 0:
            cx = 48 + rpw + 6 + int(d.textlength(cmd1[:c1_n], font=FONT_TERM_BOLD)) + 2
            d.rectangle((cx, y + 1, cx + 8, y + 17), fill="#4da6ff")

    if 52 <= idx < 78:
        t = (idx - 52) / 26.0
        n = min(128, max(1, int(1 + 127 * t)))
        sample = ["pytest-run.png", "docker-ports.png", "api-metrics.png", "nginx-upstream.png"][min(3, int(t * 4))]
        y += 30
        d.text((48, y), f"[{n:>3}/128] {sample}", fill="#7dd3fc", font=FONT_TERM)

    if idx >= 78:
        y += 30
        d.text((48, y), "indexed 128 files in 2.4s (+128 added, 0 updated, 0 failed)", fill="#34d399", font=FONT_TERM)

    if idx >= 84:
        y += 42
        cmd2 = "snapfind.bat ui"
        c2_n = min(len(cmd2), max(0, (idx - 86) * len(cmd2) // 20))
        d.text((48, y), repo_prompt, fill="#939eb4", font=FONT_TERM)
        d.text((48 + rpw + 6, y), cmd2[:c2_n], fill="#f4f6fa", font=FONT_TERM_BOLD)
        if idx < 110 and (idx // 6) % 2 == 0:
            cx = 48 + rpw + 6 + int(d.textlength(cmd2[:c2_n], font=FONT_TERM_BOLD)) + 2
            d.rectangle((cx, y + 1, cx + 8, y + 17), fill="#4da6ff")

    if idx >= 112:
        y += 30
        d.text((48, y), "snapfind ui listening on ", fill="#f4f6fa", font=FONT_TERM)
        w1 = int(d.textlength("snapfind ui listening on ", font=FONT_TERM))
        d.text((48 + w1, y), "http://127.0.0.1:8765", fill="#4da6ff", font=FONT_TERM_BOLD)
        w2 = int(d.textlength("http://127.0.0.1:8765", font=FONT_TERM_BOLD))
        d.text((48 + w1 + w2, y), " (Ctrl+C to stop)", fill="#939eb4", font=FONT_TERM)

    if idx >= 122:
        y += 36
        _rrect(d, (48, y - 4, 700, y + 26), 6, "#111318", "#232936", width=1)
        d.text((62, y + 3), "Tip: run snapfind-tray.bat to keep watching in the system tray.", fill="#939eb4", font=FONT_SANS)

    return im


def _render_web_ui(
    *,
    theme_name: str,
    step_num: int,
    caption: str,
    query: str,
    search_focused: bool,
    inspector_open: bool,
    selected_idx: int,
    copy_img_copied: bool,
    quick_copied: bool,
    cursor_pos: tuple[int, int] | None,
    click_t: float | None = None,
) -> Image.Image:
    pal = THEMES[theme_name]
    im, d = _new_window(step_num, caption)

    # Browser Top Chrome (y=17..52)
    d.rectangle((25, 17, 1255, 52), fill=pal["surface"])
    d.line((25, 52, 1255, 52), fill=pal["border"], width=1)
    _rrect(d, (36, 22, 162, 52), 6, pal["rail"], pal["border"], width=1)
    d.text((52, 29), "snapfind", fill=pal["ink"], font=FONT_SANS_SM)
    url_txt = f"http://127.0.0.1:8765/?q={query}" if query else "http://127.0.0.1:8765/"
    _rrect(d, (176, 22, 740, 47), 6, pal["canvas"], pal["border_strong"], width=1)
    d.text((192, 28), url_txt, fill=pal["ink_dim"], font=FONT_MONO_SM)

    # App Viewport starts at y=53..667
    d.rectangle((25, 53, 1255, 667), fill=pal["canvas"])

    # Left Sidebar (x=25..220, w=195)
    rail_x1 = 220
    d.rectangle((25, 53, rail_x1, 667), fill=pal["rail"])
    d.line((rail_x1, 53, rail_x1, 667), fill=pal["border"], width=1)
    d.line((25, 98, rail_x1, 98), fill=pal["border"], width=1)

    _draw_brand_mark(d, 37, 65, pal)
    d.text((64, 66), "snapfind", fill=pal["ink"], font=FONT_BRAND)
    _rrect(d, (158, 65, 208, 84), 5, pal["surface"], pal["border_strong"], width=1)
    d.text((164, 68), "v0.2.0", fill=pal["accent_ink"], font=FONT_MONO_XS)

    # Time Nav
    d.text((38, 110), "Time", fill=pal["ink_dim"], font=FONT_SANS_XS)
    ny = 130
    for label, act in [("All screenshots", True), ("Today", False), ("Past 7 days", False), ("Past 30 days", False)]:
        if act:
            _rrect(d, (34, ny, rail_x1 - 10, ny + 28), 6, pal["active_fill"], pal["active_border"], width=1)
            d.rounded_rectangle((34, ny + 5, 37, ny + 23), radius=2, fill=pal["accent"])
            d.text((46, ny + 6), label, fill=pal["ink"], font=FONT_SANS_SM)
        else:
            d.text((46, ny + 6), label, fill=pal["ink_dim"], font=FONT_SANS_SM)
        ny += 30

    # Folders Nav
    d.text((38, 258), "Folders", fill=pal["ink_dim"], font=FONT_SANS_XS)
    fy = 278
    for label, act in [("All folders", True), ("Work", False), ("Receipts", False)]:
        if act:
            _rrect(d, (34, fy, rail_x1 - 10, fy + 28), 6, pal["active_fill"], pal["active_border"], width=1)
            d.rounded_rectangle((34, fy + 5, 37, fy + 23), radius=2, fill=pal["accent"])
            d.text((46, fy + 6), label, fill=pal["ink"], font=FONT_SANS_SM)
        else:
            d.text((46, fy + 6), label, fill=pal["ink_dim"], font=FONT_SANS_SM)
        fy += 30

    # Sidebar Footer (y=556..667)
    d.line((25, 556, rail_x1, 556), fill=pal["border"], width=1)
    d.text((36, 564), "128 screenshots", fill=pal["ink"], font=FONT_SANS_XS)
    d.text((36, 580), "Updated just now", fill=pal["ink_dim"], font=FONT_SANS_XS)
    d.text((156, 580), "Watching", fill=pal["live"], font=FONT_SANS_XS)

    _rrect(d, (36, 600, 122, 626), 6, pal["surface"], pal["border_strong"], width=1)
    d.ellipse((46, 610, 52, 616), fill=pal["live"])
    d.text((59, 606), "Live", fill=pal["ink"], font=FONT_SANS_XS)
    _rrect(d, (128, 600, 210, 626), 6, pal["surface"], pal["border_strong"], width=1)
    d.text((149, 606), "Rescan", fill=pal["ink"], font=FONT_SANS_XS)

    _rrect(d, (36, 632, 170, 658), 6, pal["surface"], pal["border_strong"], width=1)
    d.text((88, 638), pal["toggle_label"], fill=pal["ink"], font=FONT_SANS_XS)
    _rrect(d, (176, 632, 210, 658), 6, pal["surface"], pal["border_strong"], width=1)
    d.text((190, 638), "?", fill=pal["ink"], font=FONT_MONO_SM)

    # Center Workspace
    ws_x1 = 924 if inspector_open else 1255
    d.line((rail_x1 + 1, 98, ws_x1, 98), fill=pal["border"], width=1)

    sb_x1 = ws_x1 - 190
    sb_outline = pal["accent"] if search_focused else pal["border_strong"]
    _rrect(d, (236, 60, sb_x1, 90), 7, pal["surface"], sb_outline, width=1)
    d.ellipse((248, 69, 258, 79), outline=pal["ink_dim"], width=2)
    d.line((257, 78, 261, 82), fill=pal["ink_dim"], width=2)
    if query:
        d.text((270, 67), query, fill=pal["ink"], font=FONT_SANS)
        hits_txt = "4 hits" if query == "api" else "128 hits"
        _rrect(d, (sb_x1 - 82, 65, sb_x1 - 34, 85), 5, pal["surface_hover"], pal["border"], width=1)
        d.text((sb_x1 - 75, 69), hits_txt, fill=pal["ink_dim"], font=FONT_MONO_XS)
    else:
        d.text((270, 67), "Search text inside your screenshots...", fill=pal["ink_dim"], font=FONT_SANS_SM)
    _rrect(d, (sb_x1 - 28, 65, sb_x1 - 8, 85), 5, pal["surface_hover"], pal["border_strong"], width=1)
    d.text((sb_x1 - 21, 69), "/", fill=pal["ink_dim"], font=FONT_MONO_XS)

    tog_x0 = ws_x1 - 178
    _rrect(d, (tog_x0, 60, ws_x1 - 16, 90), 7, pal["surface"], pal["border_strong"], width=1)
    _rrect(d, (tog_x0 + 3, 63, tog_x0 + 88, 87), 5, pal["surface_hover"], pal["border"], width=1)
    d.text((tog_x0 + 11, 69), "Comfortable", fill=pal["ink"], font=FONT_SANS_XS)
    d.text((tog_x0 + 98, 69), "Compact", fill=pal["ink_dim"], font=FONT_SANS_XS)

    # Section Heading
    heading = f'4 matches for "{query}"' if query == "api" else "All screenshots (128)"
    d.text((238, 108), heading, fill=pal["ink"], font=FONT_HEAD)

    cards = [
        ("term", "pytest-run.png", "Nov 27", "42 passed | test_api_auth.py::ok PASS"),
        ("nginx", "nginx-upstream.png", "Nov 27", "upstream api_backend { proxy_pass /api/; }"),
        ("docker", "docker-ports.png", "Nov 27", "a91f4c api-gateway 8080->80 Up 3h"),
        ("metrics", "api-metrics.png", "Nov 26", "GET /api/v2/health p50:14ms p95:48ms"),
    ]

    card_w = 328
    thumb_h = 146
    card_h = 218
    gap_x = 14
    gap_y = 14
    grid_x0 = 238 if inspector_open else (rail_x1 + ((ws_x1 - rail_x1 - (card_w * 2 + gap_x)) // 2))
    grid_y0 = 136

    for idx, (tkey, cname, cdate, csnip) in enumerate(cards):
        row = idx // 2
        col = idx % 2
        cx0 = grid_x0 + col * (card_w + gap_x)
        cy0 = grid_y0 + row * (card_h + gap_y)
        cx1 = cx0 + card_w
        cy1 = cy0 + card_h

        is_sel = idx == selected_idx
        outline = pal["accent"] if is_sel else pal["border"]
        _rrect(d, (cx0, cy0, cx1, cy1), 8, pal["surface"], outline, width=2 if is_sel else 1)
        im.paste(THUMBS_CARD[tkey], (cx0 + 2, cy0 + 2))
        d = ImageDraw.Draw(im)
        d.line((cx0 + 2, cy0 + thumb_h + 2, cx1 - 2, cy0 + thumb_h + 2), fill=pal["border"], width=1)

        if is_sel:
            _rrect(d, (cx1 - 110, cy0 + 8, cx1 - 66, cy0 + 29), 5, pal["surface"], pal["border_strong"], width=1)
            d.text((cx1 - 102, cy0 + 13), "Copy", fill=pal["ink"], font=FONT_SANS_XS)
            _rrect(d, (cx1 - 62, cy0 + 8, cx1 - 10, cy0 + 29), 5, pal["surface"], pal["border_strong"], width=1)
            d.text((cx1 - 55, cy0 + 13), "Expand", fill=pal["ink"], font=FONT_SANS_XS)

        d.text((cx0 + 12, cy0 + thumb_h + 12), cname, fill=pal["ink"], font=FONT_MONO_BOLD)
        dw = int(d.textlength(cdate, font=FONT_MONO_XS))
        d.text((cx1 - 12 - dw, cy0 + thumb_h + 13), cdate, fill=pal["ink_dim"], font=FONT_MONO_XS)
        _draw_highlighted(im, cx0 + 12, cy0 + thumb_h + 36, csnip, query, FONT_SANS_SM, pal)
        d = ImageDraw.Draw(im)

    # Bottom Pager inside center pane
    d.line((238, 606, ws_x1 - 18, 606), fill=pal["border"], width=1)
    d.text((238, 624), "Showing 1-4 of 4" if query == "api" else "Showing 1-60 of 128", fill=pal["ink_dim"], font=FONT_MONO_SM)
    _rrect(d, (ws_x1 - 196, 616, ws_x1 - 140, 644), 6, pal["surface"], pal["border_strong"], width=1)
    d.text((ws_x1 - 181, 623), "Prev", fill=pal["ink_dim"], font=FONT_SANS_SM)
    d.text((ws_x1 - 128, 624), "1 / 1", fill=pal["ink"], font=FONT_MONO_SM)
    _rrect(d, (ws_x1 - 78, 616, ws_x1 - 18, 644), 6, pal["surface"], pal["border_strong"], width=1)
    d.text((ws_x1 - 61, 623), "Next", fill=pal["ink_dim"], font=FONT_SANS_SM)

    # Right Docked Inspector (x=924..1255, w=331)
    if inspector_open:
        ix0 = 924
        d.rectangle((ix0, 53, 1255, 667), fill=pal["rail"])
        d.line((ix0, 53, ix0, 667), fill=pal["border"], width=1)
        d.line((ix0 + 1, 98, 1255, 98), fill=pal["border"], width=1)

        d.text((ix0 + 16, 60), "nginx-upstream.png", fill=pal["ink"], font=FONT_HEAD)
        d.text((ix0 + 16, 80), "1280x720  2026-11-27 13:55", fill=pal["ink_dim"], font=FONT_MONO_XS)
        _rrect(d, (1152, 62, 1210, 88), 6, pal["surface"], pal["border_strong"], width=1)
        d.text((1162, 69), "Expand", fill=pal["ink"], font=FONT_SANS_XS)
        _rrect(d, (1216, 62, 1242, 88), 6, pal["surface"], pal["border_strong"], width=1)
        d.text((1225, 69), "x", fill=pal["ink"], font=FONT_MONO_SM)

        _rrect(d, (ix0 + 16, 112, 1242, 264), 7, pal["media_bg"], pal["border"], width=1)
        im.paste(THUMBS_INS, (ix0 + 18, 114))
        d = ImageDraw.Draw(im)

        # 2x2 Action buttons
        if copy_img_copied:
            _rrect(d, (ix0 + 16, 276, ix0 + 160, 306), 6, pal["copied_bg"], pal["copied_border"], width=1)
            d.text((ix0 + 49, 284), "Image copied", fill=pal["copied_ink"], font=FONT_SANS_SM)
        else:
            _rrect(d, (ix0 + 16, 276, ix0 + 160, 306), 6, pal["cta_bg"], pal["cta_bg"], width=1)
            d.text((ix0 + 54, 284), "Copy image", fill=pal["cta_ink"], font=FONT_SANS_SM)

        _rrect(d, (ix0 + 168, 276, 1242, 306), 6, pal["surface"], pal["border_strong"], width=1)
        d.text((ix0 + 214, 284), "Copy text", fill=pal["ink"], font=FONT_SANS_SM)
        _rrect(d, (ix0 + 16, 314, ix0 + 160, 344), 6, pal["surface"], pal["border_strong"], width=1)
        d.text((ix0 + 72, 322), "Open", fill=pal["ink"], font=FONT_SANS_SM)
        _rrect(d, (ix0 + 168, 314, 1242, 344), 6, pal["surface"], pal["border_strong"], width=1)
        d.text((ix0 + 222, 322), "Folder", fill=pal["ink"], font=FONT_SANS_SM)

        # Quick copy pills
        d.text((ix0 + 16, 360), "Quick copy", fill=pal["ink_dim"], font=FONT_SANS_XS)
        if quick_copied:
            _rrect(d, (ix0 + 16, 380, ix0 + 220, 406), 6, pal["copied_bg"], pal["copied_border"], width=1)
            d.text((ix0 + 26, 387), "Code", fill=pal["copied_ink"], font=FONT_SANS_XS)
            d.text((ix0 + 62, 387), "Copied 10.0.4.12:8080", fill=pal["copied_ink"], font=FONT_MONO_SM)
        else:
            _rrect(d, (ix0 + 16, 380, ix0 + 196, 406), 6, pal["surface"], pal["border_strong"], width=1)
            d.text((ix0 + 26, 387), "Code", fill=pal["accent_ink"], font=FONT_SANS_XS)
            d.text((ix0 + 62, 387), "10.0.4.12:8080", fill=pal["ink"], font=FONT_MONO_SM)

        _rrect(d, (ix0 + 16, 412, ix0 + 224, 438), 6, pal["surface"], pal["border_strong"], width=1)
        d.text((ix0 + 26, 419), "Link", fill=pal["accent_ink"], font=FONT_SANS_XS)
        d.text((ix0 + 58, 419), "http://api_backend", fill=pal["ink"], font=FONT_MONO_SM)

        # Extracted text box
        d.text((ix0 + 16, 454), "Extracted text", fill=pal["ink_dim"], font=FONT_SANS_XS)
        _rrect(d, (ix0 + 16, 474, 1242, 656), 7, pal["surface"], pal["border"], width=1)
        extracted = [
            "upstream api_backend {",
            "  server 10.0.4.12:8080;",
            "  keepalive 32;",
            "}",
            "location /api/ {",
            "  proxy_pass http://api_backend;",
            "  proxy_read_timeout 30s;",
        ]
        ey = 486
        for line in extracted:
            _draw_highlighted(im, ix0 + 28, ey, line, query, FONT_MONO_SM, pal, text_color=pal["ink"], line_h=17)
            ey += 22

    if cursor_pos is not None:
        _draw_cursor(im, cursor_pos[0], cursor_pos[1], click_t)
    return im


def build_frames() -> list[Image.Image]:
    frames: list[Image.Image] = []

    # Scene 1: 120 frames (0.0s .. 4.0s)
    for i in range(120):
        frames.append(_render_scene1_frame(i))

    # Scene 2: 150 frames (4.0s .. 9.0s), last 12 crossfade into Dark web UI
    first_web = _render_web_ui(
        theme_name="dark",
        step_num=3,
        caption="Search text inside screenshots instantly",
        query="",
        search_focused=False,
        inspector_open=False,
        selected_idx=-1,
        copy_img_copied=False,
        quick_copied=False,
        cursor_pos=(960, 420),
    )
    for i in range(150):
        f = _render_scene2_frame(i)
        if i >= 138:
            f = Image.blend(f, first_web, (i - 137) / 12.0)
        frames.append(f)

    # Scene 3a: 72 frames (8.2s .. 10.6s) -> move to search box, click, type "api"
    for i in range(72):
        if i < 20:
            pos = _lerp_pos((960, 420), (430, 75), i / 20.0)
            click_t = None
            focused = False
            q = ""
        elif i < 32:
            pos = (430, 75)
            click_t = (i - 20) / 12.0
            focused = True
            q = ""
        else:
            pos = (430, 75)
            click_t = None
            focused = True
            n = min(3, max(1, (i - 32) // 8 + 1))
            q = "api"[:n]
        frames.append(
            _render_web_ui(
                theme_name="dark",
                step_num=3,
                caption="Search text inside screenshots instantly",
                query=q,
                search_focused=focused,
                inspector_open=False,
                selected_idx=-1,
                copy_img_copied=False,
                quick_copied=False,
                cursor_pos=pos,
                click_t=click_t,
            )
        )

    # Scene 3b: 72 frames (10.6s .. 13.0s) -> click nginx-upstream.png card, open inspector
    card_click_target = (880, 240)
    for i in range(72):
        if i < 24:
            pos = _lerp_pos((430, 75), card_click_target, i / 24.0)
            click_t = None
            open_ins = False
            sel = -1
        elif i < 36:
            pos = card_click_target
            click_t = (i - 24) / 12.0
            open_ins = i >= 28
            sel = 1 if i >= 28 else -1
        else:
            pos = card_click_target
            click_t = None
            open_ins = True
            sel = 1
        frames.append(
            _render_web_ui(
                theme_name="dark",
                step_num=3,
                caption="Inspect screenshot, copy image, or quick-copy extracted text",
                query="api",
                search_focused=False,
                inspector_open=open_ins,
                selected_idx=sel,
                copy_img_copied=False,
                quick_copied=False,
                cursor_pos=pos,
                click_t=click_t,
            )
        )

    # Scene 3c: 60 frames (13.0s .. 15.0s) -> click "Copy image" CTA
    copy_btn_pos = (1010, 292)
    for i in range(60):
        if i < 22:
            pos = _lerp_pos(card_click_target, copy_btn_pos, i / 22.0)
            click_t = None
            copied = False
        elif i < 34:
            pos = copy_btn_pos
            click_t = (i - 22) / 12.0
            copied = i >= 25
        else:
            pos = copy_btn_pos
            click_t = None
            copied = True
        frames.append(
            _render_web_ui(
                theme_name="dark",
                step_num=3,
                caption="Inspect screenshot, copy image, or quick-copy extracted text",
                query="api",
                search_focused=False,
                inspector_open=True,
                selected_idx=1,
                copy_img_copied=copied,
                quick_copied=False,
                cursor_pos=pos,
                click_t=click_t,
            )
        )

    # Scene 3d: 54 frames (15.0s .. 16.8s) -> click Quick copy pill ("Code 10.0.4.12:8080")
    pill_pos = (1030, 394)
    for i in range(54):
        if i < 20:
            pos = _lerp_pos(copy_btn_pos, pill_pos, i / 20.0)
            click_t = None
            qcopied = False
        elif i < 32:
            pos = pill_pos
            click_t = (i - 20) / 12.0
            qcopied = i >= 23
        else:
            pos = pill_pos
            click_t = None
            qcopied = True
        frames.append(
            _render_web_ui(
                theme_name="dark",
                step_num=3,
                caption="Inspect screenshot, copy image, or quick-copy extracted text",
                query="api",
                search_focused=False,
                inspector_open=True,
                selected_idx=1,
                copy_img_copied=False,
                quick_copied=qcopied,
                cursor_pos=pos,
                click_t=click_t,
            )
        )

    # Scene 4: 111 frames -> click Light button, crossfade to Light theme with white icon
    theme_btn_pos = (144, 646)
    dark_before = _render_web_ui(
        theme_name="dark",
        step_num=4,
        caption="Switch between Dark and Light themes",
        query="api",
        search_focused=False,
        inspector_open=True,
        selected_idx=1,
        copy_img_copied=False,
        quick_copied=False,
        cursor_pos=theme_btn_pos,
    )
    light_after = _render_web_ui(
        theme_name="light",
        step_num=4,
        caption="Switch between Dark and Light themes",
        query="api",
        search_focused=False,
        inspector_open=True,
        selected_idx=1,
        copy_img_copied=False,
        quick_copied=False,
        cursor_pos=theme_btn_pos,
    )
    for i in range(111):
        if i < 28:
            pos = _lerp_pos(pill_pos, theme_btn_pos, i / 28.0)
            frames.append(
                _render_web_ui(
                    theme_name="dark",
                    step_num=4,
                    caption="Switch between Dark and Light themes",
                    query="api",
                    search_focused=False,
                    inspector_open=True,
                    selected_idx=1,
                    copy_img_copied=False,
                    quick_copied=False,
                    cursor_pos=pos,
                )
            )
        elif i < 40:
            frames.append(Image.blend(dark_before, light_after, (i - 28) / 12.0))
        else:
            frames.append(light_after)

    return frames


def main() -> None:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg was not found on PATH")
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    frames = build_frames()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-vf",
        "fps=12,scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=256:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
        "-loop",
        "0",
        str(OUT_PATH),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for frame in frames:
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
    finally:
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg exited with {rc}: {stderr_out}")
    size_kb = OUT_PATH.stat().st_size / 1024.0
    print(f"Generated {OUT_PATH} ({len(frames)} frames, {len(frames)/FPS:.2f}s, {size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
