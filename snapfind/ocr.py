from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

from PIL import Image


class OcrUnavailable(RuntimeError):
    """Raised when the Windows OCR runtime cannot be initialized."""


_ENGINE = None


def _load_winrt():
    try:
        from winrt.windows.graphics.imaging import (
            BitmapAlphaMode,
            BitmapDecoder,
            BitmapPixelFormat,
            SoftwareBitmap,
        )
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage import FileAccessMode, StorageFile
    except ImportError as exc:
        raise OcrUnavailable(
            "Windows OCR packages are not installed. Run: py -3.12 -m pip install --user -e ."
        ) from exc
    return {
        "BitmapAlphaMode": BitmapAlphaMode,
        "BitmapDecoder": BitmapDecoder,
        "BitmapPixelFormat": BitmapPixelFormat,
        "SoftwareBitmap": SoftwareBitmap,
        "OcrEngine": OcrEngine,
        "FileAccessMode": FileAccessMode,
        "StorageFile": StorageFile,
    }


def _get_engine(winrt_mods: dict):
    global _ENGINE
    if _ENGINE is None:
        engine = winrt_mods["OcrEngine"].try_create_from_user_profile_languages()
        if engine is None:
            raise OcrUnavailable(
                "No Windows OCR language pack available for the current user profile."
            )
        _ENGINE = engine
    return _ENGINE


def _image_size(path: Path) -> tuple[int, int]:
    with Image.open(path) as im:
        return im.size


def _make_temp_png(path: Path, max_dim: int) -> Path:
    with Image.open(path) as im:
        work = im.convert("RGBA") if im.mode not in ("RGB", "RGBA") else im.copy()
        if max(work.size) > max_dim:
            work.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        fd, tmp_name = tempfile.mkstemp(prefix="snapfind-", suffix=".png")
        os.close(fd)
        work.save(tmp_name, format="PNG")
        return Path(tmp_name)


async def _recognize_winrt_file(file_path: Path, winrt_mods: dict) -> tuple[str, int, int]:
    StorageFile = winrt_mods["StorageFile"]
    FileAccessMode = winrt_mods["FileAccessMode"]
    BitmapDecoder = winrt_mods["BitmapDecoder"]
    BitmapPixelFormat = winrt_mods["BitmapPixelFormat"]
    BitmapAlphaMode = winrt_mods["BitmapAlphaMode"]
    SoftwareBitmap = winrt_mods["SoftwareBitmap"]

    engine = _get_engine(winrt_mods)
    storage_file = await StorageFile.get_file_from_path_async(str(file_path.resolve()))
    stream = await storage_file.open_async(FileAccessMode.READ)
    bmp = None
    converted = None
    try:
        decoder = await BitmapDecoder.create_async(stream)
        bmp = await decoder.get_software_bitmap_async()
        width = int(bmp.pixel_width)
        height = int(bmp.pixel_height)
        target_bmp = bmp
        if (
            bmp.bitmap_pixel_format != BitmapPixelFormat.BGRA8
            or bmp.bitmap_alpha_mode != BitmapAlphaMode.PREMULTIPLIED
        ):
            converted = SoftwareBitmap.convert(
                bmp,
                BitmapPixelFormat.BGRA8,
                BitmapAlphaMode.PREMULTIPLIED,
            )
            target_bmp = converted
        result = await engine.recognize_async(target_bmp)
        lines = [line.text for line in result.lines]
        return "\n".join(lines), width, height
    finally:
        if converted is not None:
            try:
                converted.close()
            except Exception:
                pass
        if bmp is not None:
            try:
                bmp.close()
            except Exception:
                pass
        try:
            stream.close()
        except Exception:
            pass


def recognize(path: str | Path) -> tuple[str, int, int]:
    """Run Windows offline OCR on an image file and return (text, width, height)."""
    winrt_mods = _load_winrt()
    engine = _get_engine(winrt_mods)
    max_dim = int(winrt_mods["OcrEngine"].max_image_dimension)

    src = Path(path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Image not found: {src}")

    orig_w, orig_h = _image_size(src)
    needs_transcode = src.suffix.lower() == ".webp" or max(orig_w, orig_h) > max_dim

    if needs_transcode:
        tmp = _make_temp_png(src, max_dim)
        try:
            text, _, _ = asyncio.run(_recognize_winrt_file(tmp, winrt_mods))
            return text, orig_w, orig_h
        finally:
            tmp.unlink(missing_ok=True)

    try:
        text, width, height = asyncio.run(_recognize_winrt_file(src, winrt_mods))
        return text, width or orig_w, height or orig_h
    except OcrUnavailable:
        raise
    except Exception:
        tmp = _make_temp_png(src, max_dim)
        try:
            text, _, _ = asyncio.run(_recognize_winrt_file(tmp, winrt_mods))
            return text, orig_w, orig_h
        finally:
            tmp.unlink(missing_ok=True)
