import contextlib
import io
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from snapfind import __version__, cli, config, server


class TestCli(unittest.TestCase):
    def test_ui_aliases_and_tray_parse(self) -> None:
        parser = cli.build_parser()
        for cmd in ("ui", "web", "serve", "start", "server"):
            args = parser.parse_args([cmd, "--port", "9001", "--no-browser"])
            self.assertIs(args.func, cli._cmd_ui)
            self.assertEqual(args.port, 9001)
            self.assertTrue(args.no_browser)

        tray_args = parser.parse_args(["tray", "--port", "9002", "--open"])
        self.assertIs(tray_args.func, cli._cmd_tray)
        self.assertEqual(tray_args.port, 9002)
        self.assertTrue(tray_args.open)

    def test_bare_query_routes_to_search(self) -> None:
        with mock.patch.object(cli, "_cmd_search", return_value=0) as mock_search:
            rc = cli.main(["rx", "6600"])
        self.assertEqual(rc, 0)
        mock_search.assert_called_once()
        parsed = mock_search.call_args[0][0]
        self.assertEqual(parsed.query, ["rx", "6600"])

    def test_version_flag(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn(__version__, buf.getvalue())

    def test_serve_reuses_already_running_instance(self) -> None:
        httpd = server.create_server(port=0, start_index=False, watch=False)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), mock.patch(
                "snapfind.server.webbrowser.open"
            ) as mock_open:
                server.serve(port=port, open_browser=True, watch=False)
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(timeout=2)

        self.assertIn("already running", buf.getvalue())
        mock_open.assert_called_once_with(f"http://127.0.0.1:{port}")

    def test_corrupted_config_raises_and_cli_exits_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("SNAPFIND_HOME")
            os.environ["SNAPFIND_HOME"] = tmp
            try:
                cfg_file = Path(tmp) / "config.json"
                cfg_file.write_text("{broken json", encoding="utf-8")
                with self.assertRaises(config.ConfigError):
                    config.load()
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rc = cli.main(["folders"])
                self.assertEqual(rc, 1)
                self.assertIn("Corrupted config file", err.getvalue())
            finally:
                if old is None:
                    os.environ.pop("SNAPFIND_HOME", None)
                else:
                    os.environ["SNAPFIND_HOME"] = old


if __name__ == "__main__":
    unittest.main()
