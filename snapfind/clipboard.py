from __future__ import annotations

import ctypes
import io
import time
from ctypes import wintypes
from pathlib import Path

from PIL import Image, ImageOps

CF_DIB = 8
GMEM_MOVEABLE = 0x0002

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)

_kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
_kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
_kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalLock.restype = ctypes.c_void_p
_kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalUnlock.restype = wintypes.BOOL
_kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalFree.restype = wintypes.HGLOBAL

_user32.OpenClipboard.argtypes = [wintypes.HWND]
_user32.OpenClipboard.restype = wintypes.BOOL
_user32.CloseClipboard.argtypes = []
_user32.CloseClipboard.restype = wintypes.BOOL
_user32.EmptyClipboard.argtypes = []
_user32.EmptyClipboard.restype = wintypes.BOOL
_user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
_user32.SetClipboardData.restype = wintypes.HANDLE
_user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
_user32.RegisterClipboardFormatW.restype = wintypes.UINT


def image_to_clipboard_payloads(path: str | Path) -> tuple[bytes, bytes]:
    src = Path(path)
    with Image.open(src) as im:
        oriented = ImageOps.exif_transpose(im)

        png_buf = io.BytesIO()
        png_img = oriented if oriented.mode in ("RGB", "RGBA") else oriented.convert("RGBA")
        png_img.save(png_buf, format="PNG")
        png_bytes = png_buf.getvalue()

        if oriented.mode == "RGBA":
            bg = Image.new("RGB", oriented.size, (255, 255, 255))
            bg.paste(oriented, mask=oriented.getchannel("A"))
            rgb_img = bg
        elif oriented.mode != "RGB":
            rgb_img = oriented.convert("RGB")
        else:
            rgb_img = oriented

        bmp_buf = io.BytesIO()
        rgb_img.save(bmp_buf, format="BMP")
        dib_bytes = bmp_buf.getvalue()[14:]
        return dib_bytes, png_bytes


def _alloc_global(data: bytes) -> int:
    h_mem = _kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not h_mem:
        raise ctypes.WinError(ctypes.get_last_error())
    ptr = _kernel32.GlobalLock(h_mem)
    if not ptr:
        err = ctypes.get_last_error()
        _kernel32.GlobalFree(h_mem)
        raise ctypes.WinError(err)
    try:
        ctypes.memmove(ptr, data, len(data))
    finally:
        _kernel32.GlobalUnlock(h_mem)
    return h_mem


def copy_image(path: str | Path) -> None:
    dib_bytes, png_bytes = image_to_clipboard_payloads(path)
    cf_png = _user32.RegisterClipboardFormatW("PNG")
    if not cf_png:
        raise ctypes.WinError(ctypes.get_last_error())

    opened = False
    for _ in range(10):
        if _user32.OpenClipboard(None):
            opened = True
            break
        time.sleep(0.02)
    if not opened:
        raise OSError("Could not open Windows clipboard")

    h_dib = None
    h_png = None
    try:
        if not _user32.EmptyClipboard():
            raise ctypes.WinError(ctypes.get_last_error())

        h_dib = _alloc_global(dib_bytes)
        if not _user32.SetClipboardData(CF_DIB, h_dib):
            raise ctypes.WinError(ctypes.get_last_error())
        h_dib = None

        h_png = _alloc_global(png_bytes)
        if not _user32.SetClipboardData(cf_png, h_png):
            raise ctypes.WinError(ctypes.get_last_error())
        h_png = None
    finally:
        if h_dib is not None:
            _kernel32.GlobalFree(h_dib)
        if h_png is not None:
            _kernel32.GlobalFree(h_png)
        _user32.CloseClipboard()
