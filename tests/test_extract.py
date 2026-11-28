import unittest

from snapfind.extract import extract_entities


class TestExtract(unittest.TestCase):
    def test_extracts_urls_emails_paths_and_codes_without_duplicates(self) -> None:
        text = (
            "Order INV-2026-0419 confirmed for ops@acme.test.\n"
            "Logs at https://status.acme.test/runs/INV-2026-0419?ok=1, then check\n"
            r"C:\Users\Dev\Desktop\snapfind\index.db and %LOCALAPPDATA%\snapfind\config.json." "\n"
            "Upstream 10.0.4.12:8080 (ignore bad ip 999.0.0.1) id 123e4567-e89b-12d3-a456-426614174000.\n"
            "Duplicate HTTPS://STATUS.ACME.TEST/runs/INV-2026-0419?ok=1 and INV-2026-0419."
        )
        got = extract_entities(text)
        values = [(item["kind"], item["value"]) for item in got]
        self.assertEqual(
            values,
            [
                ("url", "https://status.acme.test/runs/INV-2026-0419?ok=1"),
                ("email", "ops@acme.test"),
                ("path", r"C:\Users\Dev\Desktop\snapfind\index.db"),
                ("path", r"%LOCALAPPDATA%\snapfind\config.json"),
                ("code", "INV-2026-0419"),
                ("code", "123e4567-e89b-12d3-a456-426614174000"),
                ("code", "10.0.4.12:8080"),
            ],
        )

    def test_caps_results_and_handles_empty(self) -> None:
        self.assertEqual(extract_entities(""), [])
        many = " ".join(f"ORD-{1000 + i}" for i in range(20))
        self.assertEqual(len(extract_entities(many, max_items=5)), 5)

    def test_long_dot_and_plus_runs_do_not_backtrack_quadratically(self) -> None:
        import time

        payload = ("a." * 20000) + " end"
        t0 = time.perf_counter()
        self.assertEqual(extract_entities(payload), [])
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.5)


if __name__ == "__main__":
    unittest.main()
