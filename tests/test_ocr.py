import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from snapfind import ocr


class TestOcr(unittest.TestCase):
    def test_synthetic_image_ocr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "ocr-test.png"
            im = Image.new("RGB", (720, 180), "white")
            draw = ImageDraw.Draw(im)
            try:
                font = ImageFont.truetype("arial.ttf", 48)
            except OSError:
                font = ImageFont.load_default()
            draw.text((32, 56), "SNAPFIND TEST 6600", fill="black", font=font)
            im.save(img_path)

            try:
                text, width, height = ocr.recognize(img_path)
            except ocr.OcrUnavailable as exc:
                self.skipTest(str(exc))

            self.assertEqual((width, height), (720, 180))
            self.assertIn("6600", text)


if __name__ == "__main__":
    unittest.main()
