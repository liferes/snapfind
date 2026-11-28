import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from snapfind import clipboard


class TestClipboard(unittest.TestCase):
    def test_payloads_rgba_and_rgb(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "alpha.png"
            im = Image.new("RGBA", (32, 24), (242, 169, 59, 128))
            im.save(p)

            dib, png = clipboard.image_to_clipboard_payloads(p)
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(dib), 40)
            header_size = int.from_bytes(dib[:4], "little")
            self.assertEqual(header_size, 40)

    def test_copy_image_writes_dib_and_png_to_windows_clipboard(self) -> None:
        try:
            import win32clipboard
        except ImportError:
            self.skipTest("pywin32 not installed")

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "shot.png"
            Image.new("RGB", (40, 30), (20, 18, 16)).save(p)
            clipboard.copy_image(p)

            win32clipboard.OpenClipboard()
            try:
                self.assertTrue(win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_DIB))
                cf_png = win32clipboard.RegisterClipboardFormat("PNG")
                self.assertTrue(win32clipboard.IsClipboardFormatAvailable(cf_png))
                png_data = win32clipboard.GetClipboardData(cf_png)
                self.assertTrue(bytes(png_data).startswith(b"\x89PNG\r\n\x1a\n"))
            finally:
                win32clipboard.CloseClipboard()

    def test_copy_image_raises_when_clipboard_locked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "shot.png"
            Image.new("RGB", (16, 16), "black").save(p)
            with mock.patch.object(clipboard._user32, "OpenClipboard", return_value=0), mock.patch.object(
                clipboard.time, "sleep"
            ):
                with self.assertRaises(OSError):
                    clipboard.copy_image(p)


if __name__ == "__main__":
    unittest.main()
