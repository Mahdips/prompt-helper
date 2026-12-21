#!/usr/bin/env python3
"""Main cross-platform entry point for Prompt Helper (Linux & Windows)."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtNetwork import QLocalSocket
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from promptly_core import (
    APP_ID,
    APP_NAME,
    APP_VERSION,
    AutostartManager,
    Config,
    DebugTracker,
    ShortcutManager,
    setup_logging,
    single_instance_server_name,
)
from promptly_ui import (
    PromptHelperWindow,
    SingleInstanceServer,
    create_app_icon,
)


def _notify_existing_instance(message: str = "TOGGLE") -> bool:
    """If another instance is already running, send `message` and return True."""
    sock = QLocalSocket()
    sock.connectToServer(single_instance_server_name())
    if sock.waitForConnected(200):
        sock.write(message.encode("utf-8"))
        sock.flush()
        sock.waitForBytesWritten(200)
        sock.disconnectFromServer()
        return True
    return False


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="prompt-helper",
        description=f"{APP_NAME} v{APP_VERSION} — Multilingual AI prompt optimizer & translator.",
    )
    parser.add_argument(
        "--minimized",
        "--tray",
        dest="minimized",
        action="store_true",
        help="Start hidden in the system tray.",
    )
    parser.add_argument(
        "--toggle",
        action="store_true",
        help="Toggle visibility of an already-running instance (used by global shortcuts).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{APP_NAME} {APP_VERSION}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    setup_logging()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setDesktopFileName(APP_ID)

    has_tray = QSystemTrayIcon.isSystemTrayAvailable()
    app.setQuitOnLastWindowClosed(not has_tray)

    if args.toggle and _notify_existing_instance("TOGGLE"):
        return 0
    if _notify_existing_instance("SHOW"):
        return 0

    # Allow Ctrl+C in terminal to terminate cleanly
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    config = Config()
    config.load()
    if config.needs_save:
        try:
            config.save()
        except OSError as exc:
            logging.getLogger("prompt_helper").warning("Migration save failed: %s", exc)

    shortcut_mgr = ShortcutManager()
    autostart_mgr = AutostartManager()
    debug_tracker = DebugTracker()

    icon = create_app_icon()
    app.setWindowIcon(icon)

    tray: QSystemTrayIcon | None = None
    if has_tray:
        tray = QSystemTrayIcon(icon, app)
        tray.setToolTip(f"{APP_NAME} — Multilingual AI Prompt Optimizer")
        menu = QMenu()
        act_toggle = QAction("Show / Hide", menu)
        act_settings = QAction("Settings...", menu)
        act_quit = QAction("Quit", menu)
        menu.addAction(act_toggle)
        menu.addAction(act_settings)
        menu.addSeparator()
        menu.addAction(act_quit)
        tray.setContextMenu(menu)
        tray.show()

    window = PromptHelperWindow(
        config=config,
        shortcut_mgr=shortcut_mgr,
        autostart_mgr=autostart_mgr,
        debug_tracker=debug_tracker,
        tray_icon=tray,
    )
    app.aboutToQuit.connect(window.prepare_quit)

    def _toggle_window() -> None:
        if window.isVisible() and not window.isMinimized():
            window.hide()
        else:
            window.showNormal()
            window.raise_()
            window.activateWindow()

    # The Win32 hotkey fires on a non-GUI thread; hop onto the Qt event loop before touching widgets.
    class _HotkeyBridge(QObject):
        activated = pyqtSignal()

    hotkey_bridge = _HotkeyBridge(parent=app)
    hotkey_bridge.activated.connect(_toggle_window)
    shortcut_mgr.set_activate_callback(hotkey_bridge.activated.emit)

    # Apply the saved global shortcut. On Windows the hotkey lives in this process, so it must be
    # (re)registered on every launch; on Linux the GNOME keybinding only needs syncing when it changed.
    if ShortcutManager.is_supported() and config.data.shortcut:
        needs_apply = config.data.shortcut != config.data.shortcut_applied
        if sys.platform == "win32" or needs_apply:
            conflict = shortcut_mgr.find_conflict(config.data.shortcut)
            if not conflict:
                ok, msg = shortcut_mgr.apply(config.data.shortcut)
                if ok:
                    config.set_shortcut(config.data.shortcut, applied=config.data.shortcut)
                else:
                    logging.getLogger("prompt_helper").warning("Global shortcut not applied: %s", msg)
    app.aboutToQuit.connect(shortcut_mgr.stop)
    if tray is not None:
        tray.activated.connect(
            lambda reason: _toggle_window()
            if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick)
            else None
        )
        act_toggle.triggered.connect(_toggle_window)
        act_settings.triggered.connect(window.open_settings)

        def _quit_app() -> None:
            window.prepare_quit()
            tray.hide()
            app.quit()

        act_quit.triggered.connect(_quit_app)

    ipc_server = SingleInstanceServer(
        single_instance_server_name(),
        lambda cmd: _toggle_window() if cmd == "TOGGLE" else (window.showNormal(), window.raise_(), window.activateWindow()),
    )
    app.aboutToQuit.connect(ipc_server.close)

    if not args.minimized:
        window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
