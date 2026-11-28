from __future__ import annotations

import argparse
import ctypes
import os
import threading
import webbrowser
from ctypes import wintypes
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw

from . import config, server

WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_COMMAND = 0x0111
WM_APP = 0x8000
WM_TRAY = WM_APP + 1

WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B

NIM_ADD = 0x00000000
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
LR_DEFAULTSIZE = 0x0040

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_RIGHTBUTTON = 0x0002
TPM_NONOTIFY = 0x0080

ID_OPEN_UI = 1001
ID_RESCAN = 1002
ID_OPEN_DATA = 1003
ID_QUIT = 1004

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(
    LRESULT,
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uTimeoutOrVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", ctypes.c_ubyte * 16),
        ("hBalloonIcon", wintypes.HICON),
    ]


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
_kernel32.GetModuleHandleW.restype = wintypes.HMODULE

_user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
_user32.RegisterWindowMessageW.restype = wintypes.UINT
_user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
_user32.RegisterClassExW.restype = wintypes.ATOM
_user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
_user32.UnregisterClassW.restype = wintypes.BOOL
_user32.CreateWindowExW.argtypes = [
    wintypes.DWORD,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HWND,
    wintypes.HMENU,
    wintypes.HINSTANCE,
    wintypes.LPVOID,
]
_user32.CreateWindowExW.restype = wintypes.HWND
_user32.DestroyWindow.argtypes = [wintypes.HWND]
_user32.DestroyWindow.restype = wintypes.BOOL
_user32.DefWindowProcW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
_user32.DefWindowProcW.restype = LRESULT
_user32.GetMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
]
_user32.GetMessageW.restype = wintypes.BOOL
_user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.TranslateMessage.restype = wintypes.BOOL
_user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.DispatchMessageW.restype = LRESULT
_user32.PostQuitMessage.argtypes = [ctypes.c_int]
_user32.PostQuitMessage.restype = None
_user32.PostMessageW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
_user32.PostMessageW.restype = wintypes.BOOL
_user32.LoadImageW.argtypes = [
    wintypes.HINSTANCE,
    wintypes.LPCWSTR,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
_user32.LoadImageW.restype = wintypes.HANDLE
_user32.DestroyIcon.argtypes = [wintypes.HICON]
_user32.DestroyIcon.restype = wintypes.BOOL
_user32.CreatePopupMenu.argtypes = []
_user32.CreatePopupMenu.restype = wintypes.HMENU
_user32.AppendMenuW.argtypes = [
    wintypes.HMENU,
    wintypes.UINT,
    wintypes.UINT,
    wintypes.LPCWSTR,
]
_user32.AppendMenuW.restype = wintypes.BOOL
_user32.DestroyMenu.argtypes = [wintypes.HMENU]
_user32.DestroyMenu.restype = wintypes.BOOL
_user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL
_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_user32.SetForegroundWindow.restype = wintypes.BOOL
_user32.TrackPopupMenu.argtypes = [
    wintypes.HMENU,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HWND,
    ctypes.c_void_p,
]
_user32.TrackPopupMenu.restype = wintypes.BOOL

_shell32.Shell_NotifyIconW.argtypes = [
    wintypes.DWORD,
    ctypes.POINTER(NOTIFYICONDATAW),
]
_shell32.Shell_NotifyIconW.restype = wintypes.BOOL


def ensure_tray_icon(path: Path | None = None) -> Path:
    dest = path or (config.data_dir() / "tray.ico")
    if dest.is_file():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", (32, 32), (24, 28, 36, 255))
    d = ImageDraw.Draw(im)
    accent = (77, 166, 255, 255)
    d.rectangle((1, 1, 30, 30), outline=(47, 56, 74, 255), width=1)
    # Viewfinder corners
    d.line((5, 9, 5, 5, 9, 5), fill=accent, width=2)
    d.line((22, 5, 26, 5, 26, 9), fill=accent, width=2)
    d.line((5, 22, 5, 26, 9, 26), fill=accent, width=2)
    d.line((22, 26, 26, 26, 26, 22), fill=accent, width=2)
    d.ellipse((12, 12, 19, 19), fill=accent)
    im.save(dest, format="ICO", sizes=[(32, 32), (16, 16)])
    return dest


def is_snapfind_running(port: int, timeout: float = 0.6) -> bool:
    return server.is_running_on_port(port, timeout=timeout)


class TrayApp:
    def __init__(
        self,
        port: int = 8765,
        *,
        db_path: Path | None = None,
        watch: bool = True,
        start_index: bool = True,
    ) -> None:
        self.requested_port = port
        self.db_path = db_path
        self.watch = watch
        self.start_index = start_index

        self.httpd: server.SnapfindHTTPServer | None = None
        self.server_thread: threading.Thread | None = None
        self.actual_port: int = port
        self.url: str = f"http://127.0.0.1:{port}"

        self._hwnd: wintypes.HWND | None = None
        self._hicon: wintypes.HICON | None = None
        self._nid: NOTIFYICONDATAW | None = None
        self._wndproc_ref = WNDPROC(self._wndproc)
        self._taskbar_created = _user32.RegisterWindowMessageW("TaskbarCreated")
        self._class_name = f"SnapfindTrayWindow_{id(self)}"
        self._hinstance = _kernel32.GetModuleHandleW(None)
        self.ready_event = threading.Event()
        self._icon_added = False

    def _add_tray_icon(self) -> None:
        if not self._hwnd or not self._hicon:
            return
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self._hicon
        nid.szTip = f"snapfind ({self.url})"[:127]
        self._nid = nid
        self._icon_added = bool(_shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))

    def _remove_tray_icon(self) -> None:
        if self._nid is not None and self._icon_added:
            _shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
            self._icon_added = False

    def _show_context_menu(self, hwnd: int) -> None:
        menu = _user32.CreatePopupMenu()
        if not menu:
            return
        try:
            _user32.AppendMenuW(menu, MF_STRING, ID_OPEN_UI, "Open snapfind")
            _user32.AppendMenuW(menu, MF_STRING, ID_RESCAN, "Rescan now")
            _user32.AppendMenuW(menu, MF_STRING, ID_OPEN_DATA, "Open data folder")
            _user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            _user32.AppendMenuW(menu, MF_STRING, ID_QUIT, "Quit")

            pt = wintypes.POINT()
            _user32.GetCursorPos(ctypes.byref(pt))
            _user32.SetForegroundWindow(hwnd)
            _user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON, pt.x, pt.y, 0, hwnd, None)
            _user32.PostMessageW(hwnd, WM_NULL, 0, 0)
        finally:
            _user32.DestroyMenu(menu)

    def _handle_command(self, cmd_id: int) -> None:
        if cmd_id == ID_OPEN_UI:
            webbrowser.open(self.url)
        elif cmd_id == ID_RESCAN and self.httpd is not None:
            self.httpd.app_state.start_reindex(full=False)
        elif cmd_id == ID_OPEN_DATA:
            data_dir = config.data_dir()
            data_dir.mkdir(parents=True, exist_ok=True)
            os.startfile(str(data_dir))
        elif cmd_id == ID_QUIT:
            self.stop()

    def _wndproc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if self._taskbar_created and msg == self._taskbar_created:
            self._add_tray_icon()
            return 0
        if msg == WM_TRAY:
            if lparam in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                webbrowser.open(self.url)
            elif lparam in (WM_RBUTTONUP, WM_CONTEXTMENU):
                self._show_context_menu(hwnd)
            return 0
        if msg == WM_COMMAND:
            self._handle_command(wparam & 0xFFFF)
            return 0
        if msg == WM_CLOSE:
            _user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            self._remove_tray_icon()
            _user32.PostQuitMessage(0)
            return 0
        return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def stop(self) -> None:
        if self._hwnd:
            _user32.PostMessageW(self._hwnd, WM_CLOSE, 0, 0)

    def run(self, open_browser: bool = False) -> int:
        if is_snapfind_running(self.requested_port):
            if open_browser:
                webbrowser.open(f"http://127.0.0.1:{self.requested_port}")
            return 0

        self.httpd = server.create_server(
            port=self.requested_port,
            start_index=self.start_index,
            db_path=self.db_path,
            watch=self.watch,
        )
        self.actual_port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.actual_port}"
        self.server_thread = threading.Thread(
            target=self.httpd.serve_forever,
            daemon=True,
            name="snapfind-tray-http",
        )
        self.server_thread.start()

        icon_path = ensure_tray_icon()
        self._hicon = _user32.LoadImageW(
            None,
            str(icon_path),
            IMAGE_ICON,
            0,
            0,
            LR_LOADFROMFILE | LR_DEFAULTSIZE,
        )

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = self._hinstance
        wc.lpszClassName = self._class_name
        atom = _user32.RegisterClassExW(ctypes.byref(wc))
        if not atom:
            raise ctypes.WinError(ctypes.get_last_error())

        try:
            self._hwnd = _user32.CreateWindowExW(
                0,
                self._class_name,
                "snapfind",
                0,
                0,
                0,
                0,
                0,
                None,
                None,
                self._hinstance,
                None,
            )
            if not self._hwnd:
                raise ctypes.WinError(ctypes.get_last_error())

            self._add_tray_icon()
            self.ready_event.set()
            if open_browser:
                webbrowser.open(self.url)

            msg = wintypes.MSG()
            while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                _user32.TranslateMessage(ctypes.byref(msg))
                _user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            self.ready_event.set()
            self._remove_tray_icon()
            if self._hicon:
                _user32.DestroyIcon(self._hicon)
                self._hicon = None
            _user32.UnregisterClassW(self._class_name, self._hinstance)
            self._hwnd = None
            if self.httpd is not None:
                self.httpd.shutdown()
                self.httpd.server_close()
            if self.server_thread is not None and self.server_thread.is_alive():
                self.server_thread.join(timeout=2.0)

        return 0


def run_tray(port: int = 8765, open_browser: bool = False) -> int:
    app = TrayApp(port=port)
    return app.run(open_browser=open_browser)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="snapfind-tray")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args(argv)
    return run_tray(port=args.port, open_browser=args.open)


if __name__ == "__main__":
    raise SystemExit(main())
