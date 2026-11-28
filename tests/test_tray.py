import os
import tempfile
import threading
import unittest
from pathlib import Path

from snapfind import server, tray


class TestTray(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._old_home = os.environ.get("SNAPFIND_HOME")
        os.environ["SNAPFIND_HOME"] = str(Path(self.tmp.name) / "home")

    def tearDown(self) -> None:
        if self._old_home is None:
            os.environ.pop("SNAPFIND_HOME", None)
        else:
            os.environ["SNAPFIND_HOME"] = self._old_home
        self.tmp.cleanup()

    def test_ensure_tray_icon_and_running_probe(self) -> None:
        ico = tray.ensure_tray_icon()
        self.assertTrue(ico.is_file())
        self.assertGreater(ico.stat().st_size, 100)

        httpd = server.create_server(port=0, start_index=False, watch=False)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            self.assertTrue(tray.is_snapfind_running(port))
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(timeout=2)
        self.assertFalse(tray.is_snapfind_running(port))

    def test_tray_app_lifecycle_starts_and_stops_cleanly(self) -> None:
        app = tray.TrayApp(port=0, watch=False, start_index=False)
        errors: list[BaseException] = []

        def _runner() -> None:
            try:
                app.run(open_browser=False)
            except BaseException as exc:
                errors.append(exc)

        t = threading.Thread(target=_runner, daemon=True)
        t.start()
        try:
            self.assertTrue(app.ready_event.wait(timeout=5.0), "TrayApp failed to start")
            self.assertGreater(app.actual_port, 0)
            self.assertTrue(tray.is_snapfind_running(app.actual_port))
        finally:
            app.stop()
            t.join(timeout=5.0)

        self.assertFalse(t.is_alive())
        self.assertEqual(errors, [])
        self.assertFalse(tray.is_snapfind_running(app.actual_port))


if __name__ == "__main__":
    unittest.main()
