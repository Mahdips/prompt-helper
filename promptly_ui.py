#!/usr/bin/env python3
"""Cross-platform PyQt6 glass UI for Prompt Helper.

Runs natively on Linux (Wayland/X11) and Windows (10/11) with:
- Multilingual text input (any language, RTL/LTR, full Unicode)
- Prompt-only output by default, with individual Settings toggles for Persian & English
- Responsive compact/expanded glass layout with zero wasted whitespace
- System tray, global shortcut activation, and multi-provider Settings dialog
"""

from __future__ import annotations

import sys
import threading
from typing import Callable

from PyQt6.QtCore import (
    QObject,
    QEvent,
    QPoint,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextOption,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStyle,
    QStyleOptionButton,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from promptly_core import (
    APIError,
    APP_NAME,
    APP_VERSION,
    AppConfig,
    AutostartManager,
    Config,
    ConversionResult,
    DebugTracker,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    DEFAULT_COMPACT_HEIGHT,
    DEFAULT_WINDOW_WIDTH,
    PROVIDER_PRESETS,
    ProfileConfig,
    ShortcutManager,
    build_debug_info,
    fetch_available_models,
    format_accelerator_label,
    normalize_shortcut,
    request_conversion,
    shortcut_syntax_hint,
    test_api_connection,
)


# ---------------------------------------------------------------------------
# Cross-Platform Vector Icon & Glass Theme Tokens
# ---------------------------------------------------------------------------

def create_app_icon(accent_hex: str = "#8b5cf6") -> QIcon:
    """Render a crisp multi-resolution vector glass app icon (works on Linux & Windows)."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(sz, sz)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        margin = max(1.0, sz * 0.06)
        rect = pm.rect().adjusted(int(margin), int(margin), -int(margin), -int(margin))
        radius = sz * 0.24

        bg_path = QPainterPath()
        bg_path.addRoundedRect(float(rect.x()), float(rect.y()), float(rect.width()), float(rect.height()), radius, radius)

        grad = QLinearGradient(0, 0, sz, sz)
        grad.setColorAt(0.0, QColor(22, 28, 48, 245))
        grad.setColorAt(1.0, QColor(10, 14, 26, 250))
        p.fillPath(bg_path, grad)

        border_pen = QPen(QColor(255, 255, 255, 58), max(1.0, sz * 0.025))
        p.setPen(border_pen)
        p.drawPath(bg_path)

        # Accent glowing dot + clean prompt chevron
        accent = QColor(accent_hex)
        cyan = QColor("#22d3ee")
        dot_r = max(2.0, sz * 0.12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent)
        p.drawEllipse(QPointF(sz * 0.30, sz * 0.50), dot_r, dot_r)

        chevron_pen = QPen(cyan, max(1.6, sz * 0.085), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(chevron_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(sz * 0.48, sz * 0.32)
        path.lineTo(sz * 0.68, sz * 0.50)
        path.lineTo(sz * 0.48, sz * 0.68)
        p.drawPath(path)

        p.end()
        icon.addPixmap(pm)
    return icon


def multilingual_font(point_size: float = 10.0, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """Choose a crisp cross-platform font with full Persian/Arabic/Latin coverage."""
    families = (
        ["Segoe UI", "Tahoma", "Vazirmatn", "Noto Sans Arabic", "Arial"]
        if sys.platform == "win32"
        else ["Noto Sans Arabic", "Vazirmatn", "DejaVu Sans", "Sans Serif"]
    )
    font = QFont()
    font.setFamilies(families)
    font.setPointSizeF(point_size)
    font.setWeight(weight)
    return font


def build_glass_stylesheet(
    *,
    accent: str = "#8b5cf6",
    surface_opacity: float = 0.86,
    font_scale: float = 1.0,
) -> str:
    """Structured token-based liquid-glass QSS closely matching the Finglish aesthetic."""
    op = max(0.55, min(0.98, float(surface_opacity)))
    op_top = min(0.98, op * 0.96)
    op_bot = min(0.95, op * 0.88)
    op_card = min(0.95, op * 0.10)
    op_well = min(0.92, op * 0.42)
    base_pt = round(9.8 * max(0.85, min(1.35, float(font_scale))), 1)
    small_pt = round(8.4 * max(0.85, min(1.35, float(font_scale))), 1)
    persian_pt = round(10.8 * max(0.85, min(1.35, float(font_scale))), 1)
    hover_hex = QColor(accent).lighter(115).name() if QColor(accent).isValid() else "#9d6ffa"

    return f"""
    QWidget {{
        font-family: "Noto Sans Arabic", "Vazirmatn", "Segoe UI", "DejaVu Sans", sans-serif;
    }}
    QWidget#GlassShell {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:0, y2:1,
            stop:0 rgba(18, 24, 42, {int(op_top * 255)}),
            stop:1 rgba(10, 14, 25, {int(op_bot * 255)})
        );
        border: 1px solid rgba(255, 255, 255, 0.25);
        border-radius: 20px;
    }}
    QFrame#HeaderBar {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:0, y2:1,
            stop:0 rgba(255, 255, 255, 0.11),
            stop:1 rgba(255, 255, 255, 0.03)
        );
        border-bottom: 1px solid rgba(255, 255, 255, 0.14);
        border-top-left-radius: 19px;
        border-top-right-radius: 19px;
    }}
    QFrame#AccentStrip {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {accent},
            stop:0.5 #3b82f6,
            stop:1 #22d3ee
        );
        border: none;
        border-radius: 1px;
    }}
    QLabel#BrandDot {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #a78bfa,
            stop:1 #22d3ee
        );
        border: 1px solid rgba(255, 255, 255, 0.50);
        border-radius: 5px;
    }}
    QLabel#BrandTitle {{
        color: #e0f2fe;
        font-size: {base_pt + 1.6}pt;
        font-weight: 700;
        background: transparent;
    }}
    QPushButton#ProfileBtn {{
        color: #cbd5e1;
        font-size: {small_pt}pt;
        background-color: rgba(255, 255, 255, 0.09);
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-radius: 8px;
        padding: 0px 8px;
        font-weight: 500;
    }}
    QPushButton#ProfileBtn:hover {{
        background-color: rgba(255, 255, 255, 0.16);
        border-color: rgba(34, 211, 238, 0.50);
    }}
    QPushButton#ProfileBtn::menu-indicator {{
        image: none;
        width: 0px;
    }}
    QFrame#GlassCard {{
        background-color: rgba(255, 255, 255, {int(op_card * 255)});
        border: 1px solid rgba(255, 255, 255, 0.15);
        border-radius: 14px;
    }}
    QFrame#GlassCard:hover {{
        border-color: rgba(255, 255, 255, 0.23);
    }}
    QLabel#SectionLabel {{
        color: #93c5fd;
        font-size: {small_pt - 0.3}pt;
        font-weight: 700;
        letter-spacing: 0.7px;
        background: transparent;
    }}
    QPlainTextEdit#InputEdit, QPlainTextEdit#OutputEdit {{
        background-color: rgba(10, 14, 24, {int(op_well * 255)});
        color: #f1f5f9;
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 10px;
        padding: 6px 8px;
        font-size: {base_pt}pt;
        selection-background-color: rgba(139, 92, 246, 0.58);
        selection-color: #ffffff;
    }}
    QPlainTextEdit#InputEdit:focus {{
        border: 1px solid #22d3ee;
    }}
    QPlainTextEdit#PersianOutputEdit {{
        background-color: rgba(10, 14, 24, {int(op_well * 255)});
        color: #f1f5f9;
        border: 1px solid rgba(255, 255, 255, 0.11);
        border-radius: 10px;
        padding: 6px 8px;
        font-family: "Vazirmatn", "Vazir", "Noto Sans Arabic", "Tahoma", "Segoe UI", "DejaVu Sans", sans-serif;
        font-size: {persian_pt}pt;
        selection-background-color: rgba(139, 92, 246, 0.58);
        selection-color: #ffffff;
    }}
    QPushButton#PrimaryBtn {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #7c3aed,
            stop:0.5 #2563eb,
            stop:1 #06b6d4
        );
        color: #ffffff;
        border: 1px solid rgba(255, 255, 255, 0.28);
        border-radius: 8px;
        padding: 2px 14px;
        min-height: 20px;
        font-weight: 700;
        font-size: {base_pt - 0.3}pt;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #8b5cf6,
            stop:0.5 #3b82f6,
            stop:1 #22d3ee
        );
        border-color: rgba(255, 255, 255, 0.44);
    }}
    QPushButton#PrimaryBtn:pressed {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #6d28d9,
            stop:0.5 #1d4ed8,
            stop:1 #0891b2
        );
    }}
    QPushButton#PrimaryBtn:disabled {{
        background-color: rgba(124, 58, 237, 0.30);
        color: rgba(255, 255, 255, 0.55);
        border-color: rgba(255, 255, 255, 0.12);
    }}
    QPushButton#GhostBtn {{
        background-color: rgba(255, 255, 255, 0.08);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.15);
        border-radius: 7px;
        padding: 1px 9px;
        min-height: 18px;
        font-size: {small_pt + 0.2}pt;
        font-weight: 500;
    }}
    QPushButton#GhostBtn:hover {{
        background-color: rgba(255, 255, 255, 0.16);
        border-color: rgba(255, 255, 255, 0.28);
    }}
    QPushButton#GhostBtn:disabled {{
        background-color: rgba(255, 255, 255, 0.04);
        color: rgba(226, 232, 240, 0.40);
        border-color: rgba(255, 255, 255, 0.09);
    }}
    QPushButton#HeaderBtn, QPushButton#CloseBtn {{
        background-color: rgba(255, 255, 255, 0.08);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.15);
        border-radius: 7px;
        padding: 0px 8px;
        font-size: {small_pt}pt;
        font-weight: 600;
    }}
    QPushButton#HeaderBtn:hover {{
        background-color: rgba(255, 255, 255, 0.16);
        border-color: rgba(34, 211, 238, 0.45);
    }}
    QPushButton#HeaderBtn:checked {{
        background-color: {accent};
        border-color: {hover_hex};
        color: #ffffff;
    }}
    QPushButton#CloseBtn {{
        padding: 0px 5px;
    }}
    QPushButton#CloseBtn:hover {{
        background-color: rgba(239, 68, 68, 0.82);
        border-color: rgba(248, 113, 113, 0.92);
        color: #ffffff;
    }}
    QFrame#KeyBanner {{
        background-color: rgba(245, 158, 11, 0.13);
        border: 1px solid rgba(251, 191, 36, 0.34);
        border-radius: 9px;
    }}
    QLabel#BannerLabel {{
        color: #fde68a;
        font-size: {small_pt}pt;
        background: transparent;
    }}
    QFrame#FooterBar {{
        background: transparent;
        border-top: 1px solid rgba(255, 255, 255, 0.08);
    }}
    QLabel#StatusMuted {{ color: #a5b4cf; font-size: {small_pt}pt; background: transparent; }}
    QLabel#StatusOk {{ color: #6ee7b7; font-size: {small_pt}pt; background: transparent; }}
    QLabel#StatusWarn {{ color: #fcd34d; font-size: {small_pt}pt; background: transparent; }}
    QLabel#StatusError {{ color: #fca5a5; font-size: {small_pt}pt; background: transparent; }}
    QLabel#FooterHint {{ color: #94a3b8; font-size: {small_pt - 0.5}pt; background: transparent; }}
    QLabel#ResizeGrip {{ color: #64748b; font-size: 9pt; background: transparent; }}
    QScrollArea#OutputsScroll {{
        background: transparent;
        border: none;
    }}
    QScrollArea#OutputsScroll > QWidget > QWidget {{
        background: transparent;
    }}
    QDialog#SettingsDialog {{
        background-color: #121624;
        color: #f1f5f9;
    }}
    QDialog#SettingsDialog QLabel, QDialog#SettingsDialog QCheckBox, QDialog#SettingsDialog QGroupBox {{
        color: #e2e8f0;
    }}
    QDialog#SettingsDialog QGroupBox {{
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 10px;
        margin-top: 10px;
        padding: 10px 10px 8px 10px;
        font-weight: 600;
    }}
    QDialog#SettingsDialog QGroupBox::title {{
        subcontrol-origin: margin;
        left: 10px;
        padding: 0 5px;
        color: #93c5fd;
    }}
    QDialog#SettingsDialog QLineEdit, QDialog#SettingsDialog QSpinBox,
    QDialog#SettingsDialog QDoubleSpinBox, QDialog#SettingsDialog QComboBox,
    QDialog#SettingsDialog QListWidget, QDialog#SettingsDialog QKeySequenceEdit {{
        background-color: rgb(24, 31, 50);
        color: #f1f5f9;
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-radius: 6px;
        padding: 4px 6px;
    }}
    QDialog#SettingsDialog QTabWidget::pane {{
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 8px;
        padding: 8px;
    }}
    QDialog#SettingsDialog QTabBar::tab {{
        background: rgba(255, 255, 255, 0.06);
        color: #94a3b8;
        padding: 6px 12px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        margin-right: 3px;
    }}
    QDialog#SettingsDialog QTabBar::tab:selected {{
        background: rgba(139, 92, 246, 0.35);
        color: #ffffff;
        font-weight: 600;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: rgba(255, 255, 255, 0.24);
        border-radius: 3px;
        min-height: 22px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QMenu {{
        background-color: rgb(18, 24, 40);
        color: #f1f5f9;
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 8px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 5px 14px 5px 8px;
    }}
    QMenu::item:selected {{
        background-color: {accent};
        border-radius: 5px;
    }}

    /* --- Dialog buttons: every QPushButton inside the Settings dialog inherits the glass theme --- */
    QDialog#SettingsDialog QPushButton {{
        background-color: rgba(255, 255, 255, 0.08);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-radius: 9px;
        padding: 5px 16px;
        min-height: 20px;
        min-width: 72px;
        font-size: {base_pt}pt;
        font-weight: 600;
        icon: none;
    }}
    QDialog#SettingsDialog QPushButton:hover {{
        background-color: rgba(255, 255, 255, 0.15);
        border-color: rgba(34, 211, 238, 0.50);
    }}
    QDialog#SettingsDialog QPushButton:pressed {{
        background-color: rgba(255, 255, 255, 0.22);
    }}
    QDialog#SettingsDialog QPushButton:focus {{
        border: 1px solid {accent};
        outline: none;
    }}
    QDialog#SettingsDialog QPushButton:disabled {{
        background-color: rgba(255, 255, 255, 0.04);
        color: rgba(226, 232, 240, 0.40);
        border-color: rgba(255, 255, 255, 0.08);
    }}
    QDialog#SettingsDialog QPushButton#PrimaryBtn {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #7c3aed,
            stop:0.5 #2563eb,
            stop:1 #06b6d4
        );
        color: #ffffff;
        border: 1px solid rgba(255, 255, 255, 0.30);
        border-radius: 10px;
        min-height: 22px;
        min-width: 96px;
        font-size: {base_pt}pt;
        padding: 6px 20px;
    }}
    QDialog#SettingsDialog QPushButton#PrimaryBtn:hover {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #8b5cf6,
            stop:0.5 #3b82f6,
            stop:1 #22d3ee
        );
        border-color: rgba(255, 255, 255, 0.48);
    }}
    QDialog#SettingsDialog QPushButton#PrimaryBtn:pressed {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #6d28d9,
            stop:0.5 #1d4ed8,
            stop:1 #0891b2
        );
    }}
    QDialog#SettingsDialog QPushButton#PrimaryBtn:focus {{
        border: 1px solid rgba(255, 255, 255, 0.72);
    }}
    QDialog#SettingsDialog QPushButton#GhostBtn {{
        background-color: rgba(255, 255, 255, 0.06);
        color: #cbd5e1;
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-radius: 10px;
        min-height: 22px;
        min-width: 88px;
        padding: 6px 18px;
    }}
    QDialog#SettingsDialog QPushButton#GhostBtn:hover {{
        background-color: rgba(239, 68, 68, 0.16);
        border-color: rgba(248, 113, 113, 0.55);
        color: #fecaca;
    }}
    QDialog#SettingsDialog QPushButton#GhostBtn:pressed {{
        background-color: rgba(239, 68, 68, 0.24);
    }}
    QDialog#SettingsDialog QPushButton#GhostBtn:focus {{
        border: 1px solid rgba(248, 113, 113, 0.65);
    }}
    QDialog#SettingsDialog QPushButton#CompactBtn {{
        background-color: rgba(255, 255, 255, 0.08);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.15);
        border-radius: 8px;
        min-height: 20px;
        min-width: 0px;
        padding: 4px 10px;
    }}
    QDialog#SettingsDialog QPushButton#CompactBtn:hover {{
        background-color: rgba(255, 255, 255, 0.16);
        border-color: rgba(34, 211, 238, 0.50);
    }}
    QDialog#SettingsDialog QPushButton[flat="true"] {{
        background-color: transparent;
        border: 1px solid rgba(255, 255, 255, 0.12);
        min-width: 0px;
        padding: 4px 10px;
    }}
    QDialog#SettingsDialog QPushButton[flat="true"]:hover {{
        background-color: rgba(255, 255, 255, 0.14);
    }}
    QDialog#SettingsDialog QCheckBox {{
        spacing: 8px;
        color: #e2e8f0;
    }}
    QDialog#SettingsDialog QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 5px;
        border: 1px solid rgba(255, 255, 255, 0.28);
        background-color: rgba(10, 14, 24, 0.55);
    }}
    QDialog#SettingsDialog QCheckBox::indicator:hover {{
        border-color: rgba(34, 211, 238, 0.65);
        background-color: rgba(255, 255, 255, 0.10);
    }}
    QDialog#SettingsDialog QCheckBox::indicator:checked {{
        background-color: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 {accent},
            stop:1 #06b6d4
        );
        border-color: rgba(255, 255, 255, 0.45);
    }}
    QDialog#SettingsDialog QCheckBox::indicator:disabled {{
        background-color: rgba(255, 255, 255, 0.08);
        border-color: rgba(255, 255, 255, 0.16);
    }}
    """


# ---------------------------------------------------------------------------
# Background Conversion Worker
# ---------------------------------------------------------------------------

class ConvertWorker(QThread):
    """Runs multilingual prompt conversion off the UI thread."""

    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()
    progress = pyqtSignal(int)

    def __init__(
        self,
        profile: ProfileConfig,
        text: str,
        enabled_outputs: tuple[str, ...],
        debug_tracker: DebugTracker,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._profile = profile
        self._text = text
        self._enabled_outputs = enabled_outputs
        self._debug_tracker = debug_tracker
        self.cancel_event = threading.Event()

    def run(self) -> None:
        try:
            res = request_conversion(
                profile=self._profile,
                text=self._text,
                enabled_outputs=self._enabled_outputs,
                cancel_event=self.cancel_event,
                debug_tracker=self._debug_tracker,
                on_progress=lambda n: self.progress.emit(n),
            )
        except APIError as exc:
            if self.cancel_event.is_set() or exc.message == "Cancelled.":
                self.cancelled.emit()
            else:
                self.failed.emit(exc.message)
        except Exception as exc:
            self._debug_tracker.record("UnexpectedError", str(exc), self._profile.api_key)
            self.failed.emit(str(exc))
        else:
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.succeeded.emit(res)


class ProbeWorker(QThread):
    """Runs 'Fetch Models' or 'Test Connection' off the Qt main thread."""

    finished_result = pyqtSignal(str, bool, object)

    def __init__(
        self,
        mode: str,
        profile: ProfileConfig,
        debug_tracker: DebugTracker,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._mode = mode
        self._profile = ProfileConfig.from_dict(profile.__dict__)
        self._debug_tracker = debug_tracker

    def run(self) -> None:
        try:
            if self._mode == "models":
                models = fetch_available_models(self._profile, self._debug_tracker)
                self.finished_result.emit("models", True, models)
            else:
                ms, _fb = test_api_connection(self._profile, self._debug_tracker)
                self.finished_result.emit("test", True, ms)
        except APIError as exc:
            self.finished_result.emit(self._mode, False, exc.message)
        except Exception as exc:
            self.finished_result.emit(self._mode, False, str(exc))


# ---------------------------------------------------------------------------
# Multi-Provider & Output Settings Dialog
# ---------------------------------------------------------------------------

class GlassCheckBox(QCheckBox):
    """Dark-themed checkbox with a crisp painted checkmark (avoids Qt QSS missing-checkmark quirk)."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self.isChecked():
            return
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        rect = self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, opt, self)
        if rect.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self.isEnabled():
            pen_color = QColor("#ffffff")
            # Draw vivid accent rounded box when checked & enabled
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#7c3aed"))
            painter.drawRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), 4.5, 4.5)
        else:
            # Always-enabled locked checkbox: muted violet fill + soft white checkmark
            painter.setPen(QPen(QColor(255, 255, 255, 55), 1.0))
            painter.setBrush(QColor(139, 92, 246, 130))
            painter.drawRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), 4.5, 4.5)
            pen_color = QColor(224, 242, 254, 175)

        pen = QPen(pen_color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        x = rect.x()
        y = rect.y()
        w = rect.width()
        h = rect.height()
        path = QPainterPath()
        path.moveTo(x + w * 0.24, y + h * 0.52)
        path.lineTo(x + w * 0.43, y + h * 0.72)
        path.lineTo(x + w * 0.77, y + h * 0.30)
        painter.drawPath(path)
        painter.end()


class SettingsDialog(QDialog):
    """Settings dialog with Outputs, Providers, and General/Appearance tabs."""

    def __init__(
        self,
        config: Config,
        shortcut_mgr: ShortcutManager,
        autostart_mgr: AutostartManager,
        debug_tracker: DebugTracker,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.shortcut_mgr = shortcut_mgr
        self.autostart_mgr = autostart_mgr
        self.debug_tracker = debug_tracker
        self.shortcut_apply_warning = ""

        self._profiles: list[ProfileConfig] = [
            ProfileConfig.from_dict(p.__dict__) for p in config.data.profiles
        ]
        self._active_id: str = config.data.active_profile_id
        self._loading_form = False
        self._probe_worker: ProbeWorker | None = None

        self.setObjectName("SettingsDialog")
        self.setWindowTitle(f"{APP_NAME} — Settings")
        self.setMinimumSize(540, 480)
        self.resize(580, 540)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self.tabs.addTab(self._build_outputs_tab(), "Outputs")
        self.tabs.addTab(self._build_providers_tab(), "Providers")
        self.tabs.addTab(self._build_general_tab(), "General && Appearance")

        # Themed dialog buttons: Cancel is a quiet frosted ghost, Save is the accent-gradient primary
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setObjectName("GhostBtn")
        btn_cancel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_cancel.setAutoDefault(False)
        btn_cancel.setDefault(False)
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("Save")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_save.setDefault(True)
        btn_save.setAutoDefault(False)
        btn_save.clicked.connect(self._on_save)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(0, 4, 0, 0)
        button_row.setSpacing(10)
        button_row.addStretch(1)
        button_row.addWidget(btn_cancel)
        button_row.addWidget(btn_save)
        root.addLayout(button_row)
        self.btn_cancel = btn_cancel
        self.btn_save = btn_save

        self._load_profile_list()
        self._load_general_fields()

    # --- Tab 1: Outputs ---

    def _build_outputs_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(12)

        info = QLabel(
            "Choose which outputs are generated when you click Convert.\n"
            "Input works in any language automatically."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #94a3b8;")
        lay.addWidget(info)

        group = QGroupBox("Generated Outputs")
        glay = QVBoxLayout(group)
        glay.setSpacing(10)

        self.chk_prompt_always = GlassCheckBox("AI Prompt (always enabled — structured English prompt)")
        self.chk_prompt_always.setChecked(True)
        self.chk_prompt_always.setEnabled(False)
        glay.addWidget(self.chk_prompt_always)

        self.chk_persian = GlassCheckBox("Enable Persian (Farsi) output")
        self.chk_persian.setChecked(self.config.data.enable_persian_output)
        glay.addWidget(self.chk_persian)

        self.chk_english = GlassCheckBox("Enable English translation output")
        self.chk_english.setChecked(self.config.data.enable_english_output)
        glay.addWidget(self.chk_english)

        note = QLabel(
            "Default: only AI Prompt is generated for faster, lower-token responses.\n"
            "Enable Persian and/or English individually whenever you also want translations."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #94a3b8; font-size: 9pt;")
        glay.addWidget(note)

        lay.addWidget(group)
        lay.addStretch(1)
        return page

    # --- Tab 2: Providers ---

    def _build_providers_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("Quick Preset:"))
        self.preset_combo = QComboBox()
        for preset in PROVIDER_PRESETS:
            self.preset_combo.addItem(preset["name"], preset)
        preset_row.addWidget(self.preset_combo, 1)
        btn_apply_preset = QPushButton("Apply Preset")
        btn_apply_preset.setObjectName("CompactBtn")
        btn_apply_preset.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_apply_preset.clicked.connect(self._on_apply_preset)
        preset_row.addWidget(btn_apply_preset)
        lay.addLayout(preset_row)

        split = QHBoxLayout()
        left_col = QVBoxLayout()
        self.profile_list = QListWidget()
        self.profile_list.setMaximumWidth(175)
        self.profile_list.currentRowChanged.connect(self._on_profile_selected)
        left_col.addWidget(self.profile_list, 1)

        prof_btns = QHBoxLayout()
        b_add = QPushButton("+")
        b_add.setObjectName("CompactBtn")
        b_add.setToolTip("Add profile")
        b_add.setFixedWidth(30)
        b_add.clicked.connect(self._on_add_profile)
        b_dup = QPushButton("Copy")
        b_dup.setObjectName("CompactBtn")
        b_dup.clicked.connect(self._on_dup_profile)
        b_del = QPushButton("Del")
        b_del.setObjectName("CompactBtn")
        b_del.clicked.connect(self._on_del_profile)
        prof_btns.addWidget(b_add)
        prof_btns.addWidget(b_dup)
        prof_btns.addWidget(b_del)
        left_col.addLayout(prof_btns)
        split.addLayout(left_col)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.ed_name = QLineEdit()
        self.ed_name.textChanged.connect(self._sync_form_to_selected)
        form.addRow("Name:", self.ed_name)

        self.ed_url = QLineEdit()
        self.ed_url.setPlaceholderText("https://api.openai.com/v1")
        self.ed_url.textChanged.connect(self._sync_form_to_selected)
        form.addRow("Base URL:", self.ed_url)

        key_row = QHBoxLayout()
        self.ed_key = QLineEdit()
        self.ed_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.ed_key.textChanged.connect(self._sync_form_to_selected)
        self.btn_reveal_key = QPushButton("Show")
        self.btn_reveal_key.setObjectName("CompactBtn")
        self.btn_reveal_key.setCheckable(True)
        self.btn_reveal_key.setFixedWidth(58)
        self.btn_reveal_key.toggled.connect(self._toggle_key_visibility)
        key_row.addWidget(self.ed_key, 1)
        key_row.addWidget(self.btn_reveal_key)
        form.addRow("API Key:", key_row)

        model_row = QHBoxLayout()
        self.cmb_model = QComboBox()
        self.cmb_model.setEditable(True)
        self.cmb_model.currentTextChanged.connect(self._sync_form_to_selected)
        self.btn_fetch_models = QPushButton("Fetch")
        self.btn_fetch_models.setObjectName("CompactBtn")
        self.btn_fetch_models.setFixedWidth(62)
        self.btn_fetch_models.clicked.connect(self._on_fetch_models)
        model_row.addWidget(self.cmb_model, 1)
        model_row.addWidget(self.btn_fetch_models)
        form.addRow("Model:", model_row)

        self.spn_timeout = QSpinBox()
        self.spn_timeout.setRange(5, 600)
        self.spn_timeout.setSuffix(" s")
        self.spn_timeout.valueChanged.connect(self._sync_form_to_selected)
        form.addRow("Timeout:", self.spn_timeout)

        self.ed_proxy = QLineEdit()
        self.ed_proxy.setPlaceholderText("Optional: http://127.0.0.1:7890 or socks5h://...")
        self.ed_proxy.textChanged.connect(self._sync_form_to_selected)
        form.addRow("Proxy:", self.ed_proxy)

        self.chk_stream = GlassCheckBox("Use streaming (SSE)")
        self.chk_stream.toggled.connect(self._sync_form_to_selected)
        form.addRow("", self.chk_stream)

        self.chk_json = GlassCheckBox("Use JSON response mode when supported")
        self.chk_json.toggled.connect(self._sync_form_to_selected)
        form.addRow("", self.chk_json)

        self.chk_no_think = GlassCheckBox("Disable thinking / low reasoning effort")
        self.chk_no_think.toggled.connect(self._sync_form_to_selected)
        form.addRow("", self.chk_no_think)

        test_row = QHBoxLayout()
        self.btn_test = QPushButton("Test Connection")
        self.btn_test.setObjectName("CompactBtn")
        self.btn_test.clicked.connect(self._on_test_connection)
        self.lbl_test_result = QLabel("")
        self.lbl_test_result.setWordWrap(True)
        test_row.addWidget(self.btn_test)
        test_row.addWidget(self.lbl_test_result, 1)
        form.addRow("", test_row)

        split.addLayout(form, 1)
        lay.addLayout(split, 1)
        return page

    # --- Tab 3: General & Appearance ---

    def _build_general_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        grp_out = QGroupBox("Outputs & Behavior")
        f_out = QFormLayout(grp_out)
        self.chk_persian_gen = GlassCheckBox("Generate Persian output")
        self.chk_persian_gen.setChecked(self.config.data.enable_persian_output)
        self.chk_english_gen = GlassCheckBox("Generate English output")
        self.chk_english_gen.setChecked(self.config.data.enable_english_output)
        # Keep both tabs synchronized
        self.chk_persian.toggled.connect(self.chk_persian_gen.setChecked)
        self.chk_persian_gen.toggled.connect(self.chk_persian.setChecked)
        self.chk_english.toggled.connect(self.chk_english_gen.setChecked)
        self.chk_english_gen.toggled.connect(self.chk_english.setChecked)

        self.chk_on_top = GlassCheckBox("Always keep window on top")
        self.chk_on_top.setChecked(self.config.data.always_on_top)
        self.chk_autostart = GlassCheckBox("Launch automatically on login")
        self.chk_autostart.setChecked(self.config.data.autostart)
        f_out.addRow(self.chk_persian_gen)
        f_out.addRow(self.chk_english_gen)
        f_out.addRow(self.chk_on_top)
        f_out.addRow(self.chk_autostart)
        lay.addWidget(grp_out)

        sc_supported = ShortcutManager.is_supported()
        sc_platform = "Windows" if sys.platform == "win32" else "Linux GNOME"
        grp_sc = QGroupBox(f"Global Shortcut ({sc_platform})")
        sc_lay = QHBoxLayout(grp_sc)
        self.ed_shortcut = QLineEdit(normalize_shortcut(self.config.data.shortcut))
        self.ed_shortcut.setPlaceholderText(shortcut_syntax_hint())
        self.ed_shortcut.setToolTip(
            "System-wide hotkey that shows/hides this window.\n"
            "Examples: Ctrl+Alt+P, Ctrl+Shift+Space, Alt+F9"
            if sys.platform == "win32"
            else "GNOME custom keybinding accelerator, e.g. <Primary><Alt>p"
        )
        self.btn_apply_sc = QPushButton("Apply Now")
        self.btn_apply_sc.setObjectName("CompactBtn")
        self.btn_apply_sc.setEnabled(sc_supported)
        self.btn_apply_sc.clicked.connect(self._on_apply_shortcut)
        self.btn_record_sc = QPushButton("Record Keys")
        self.btn_record_sc.setObjectName("CompactBtn")
        self.btn_record_sc.setCheckable(True)
        self.btn_record_sc.setEnabled(sc_supported)
        self.btn_record_sc.setToolTip("Click, then press the key combination you want (e.g. Ctrl+X). Esc cancels.")
        self.btn_record_sc.toggled.connect(self._on_record_shortcut_toggled)
        self._recording_shortcut = False
        sc_lay.addWidget(self.ed_shortcut, 1)
        sc_lay.addWidget(self.btn_record_sc)
        sc_lay.addWidget(self.btn_apply_sc)
        lay.addWidget(grp_sc)
        if not sc_supported:
            not_sc = QLabel("Global shortcuts are only available on Windows and Linux (GNOME).")
            not_sc.setObjectName("Muted")
            lay.addWidget(not_sc)
        self.lbl_sc_feedback = QLabel("")
        self.lbl_sc_feedback.setObjectName("Muted")
        self.lbl_sc_feedback.setWordWrap(True)
        lay.addWidget(self.lbl_sc_feedback)

        grp_app = QGroupBox("Glass Appearance")
        f_app = QFormLayout(grp_app)
        self.cmb_accent = QComboBox()
        for label, hx in (
            ("Violet (#8b5cf6)", "#8b5cf6"),
            ("Blue (#3b82f6)", "#3b82f6"),
            ("Cyan (#06b6d4)", "#06b6d4"),
            ("Emerald (#10b981)", "#10b981"),
            ("Rose (#f43f5e)", "#f43f5e"),
        ):
            self.cmb_accent.addItem(label, hx)
        f_app.addRow("Accent:", self.cmb_accent)

        self.sld_opacity = QSlider(Qt.Orientation.Horizontal)
        self.sld_opacity.setRange(55, 98)
        self.sld_opacity.setValue(int(round(self.config.data.surface_opacity * 100)))
        f_app.addRow("Opacity:", self.sld_opacity)
        lay.addWidget(grp_app)

        diag_row = QHBoxLayout()
        btn_diag = QPushButton("Copy Sanitized Debug Info")
        btn_diag.setObjectName("CompactBtn")
        btn_diag.clicked.connect(self._on_copy_debug)
        diag_row.addWidget(btn_diag)
        diag_row.addStretch(1)
        lay.addLayout(diag_row)

        lay.addStretch(1)
        return page

    def _load_general_fields(self) -> None:
        self.ed_shortcut.setText(normalize_shortcut(self.config.data.shortcut))
        idx = self.cmb_accent.findData(self.config.data.accent_color)
        if idx >= 0:
            self.cmb_accent.setCurrentIndex(idx)

    def _load_profile_list(self) -> None:
        self.profile_list.blockSignals(True)
        self.profile_list.clear()
        select_row = 0
        for idx, prof in enumerate(self._profiles):
            self.profile_list.addItem(QListWidgetItem(prof.name))
            if prof.id == self._active_id:
                select_row = idx
        self.profile_list.blockSignals(False)
        if self._profiles:
            self.profile_list.setCurrentRow(select_row)
            self._populate_profile_form(self._profiles[select_row])

    def _populate_profile_form(self, prof: ProfileConfig) -> None:
        self._loading_form = True
        self.ed_name.setText(prof.name)
        self.ed_url.setText(prof.base_url)
        self.ed_key.setText(prof.api_key)
        self.cmb_model.clear()
        self.cmb_model.addItem(prof.model)
        self.cmb_model.setCurrentText(prof.model)
        self.spn_timeout.setValue(prof.timeout)
        self.ed_proxy.setText(prof.proxy)
        self.chk_stream.setChecked(prof.use_stream)
        self.chk_json.setChecked(prof.use_json_mode)
        self.chk_no_think.setChecked(prof.disable_thinking)
        self.lbl_test_result.setText("")
        self._loading_form = False

    def _sync_form_to_selected(self) -> None:
        if self._loading_form:
            return
        row = self.profile_list.currentRow()
        if row < 0 or row >= len(self._profiles):
            return
        prof = self._profiles[row]
        prof.name = self.ed_name.text().strip() or "Unnamed Profile"
        prof.base_url = self.ed_url.text().strip()
        prof.api_key = self.ed_key.text()
        prof.model = self.cmb_model.currentText().strip()
        prof.timeout = int(self.spn_timeout.value())
        prof.proxy = self.ed_proxy.text().strip()
        prof.use_stream = self.chk_stream.isChecked()
        prof.use_json_mode = self.chk_json.isChecked()
        prof.disable_thinking = self.chk_no_think.isChecked()
        item = self.profile_list.item(row)
        if item is not None:
            item.setText(prof.name)

    def _on_profile_selected(self, row: int) -> None:
        if 0 <= row < len(self._profiles):
            self._active_id = self._profiles[row].id
            self._populate_profile_form(self._profiles[row])

    def _toggle_key_visibility(self, shown: bool) -> None:
        self.ed_key.setEchoMode(
            QLineEdit.EchoMode.Normal if shown else QLineEdit.EchoMode.Password
        )
        self.btn_reveal_key.setText("Hide" if shown else "Show")

    def _on_apply_preset(self) -> None:
        preset = self.preset_combo.currentData()
        if not isinstance(preset, dict):
            return
        self.ed_name.setText(preset["name"])
        self.ed_url.setText(preset["base_url"])
        self.cmb_model.setCurrentText(preset["model"])

    def _on_add_profile(self) -> None:
        prof = ProfileConfig(name="New Profile")
        self._profiles.append(prof)
        self._active_id = prof.id
        self._load_profile_list()

    def _on_dup_profile(self) -> None:
        row = self.profile_list.currentRow()
        if 0 <= row < len(self._profiles):
            src = self._profiles[row]
            dup = ProfileConfig.from_dict(src.__dict__)
            dup.id = ProfileConfig().id
            dup.name = f"{src.name} (Copy)"
            self._profiles.append(dup)
            self._active_id = dup.id
            self._load_profile_list()

    def _on_del_profile(self) -> None:
        if len(self._profiles) <= 1:
            QMessageBox.information(self, APP_NAME, "At least one provider profile is required.")
            return
        row = self.profile_list.currentRow()
        if 0 <= row < len(self._profiles):
            del self._profiles[row]
            self._active_id = self._profiles[0].id
            self._load_profile_list()

    def _stop_probe_worker(self) -> None:
        if self._probe_worker is not None:
            self._probe_worker.finished_result.disconnect(self._on_probe_finished)
        self._probe_worker = None
        self.btn_fetch_models.setEnabled(True)
        self.btn_test.setEnabled(True)

    def _start_probe_worker(self, mode: str, profile: ProfileConfig) -> None:
        app = QApplication.instance()
        # A request can finish after Settings closes. Keep its thread alive until then.
        worker = ProbeWorker(mode, profile, self.debug_tracker, parent=app)
        worker.finished_result.connect(self._on_probe_finished)
        worker.finished.connect(worker.deleteLater)
        app.aboutToQuit.connect(worker.wait)
        self._probe_worker = worker
        self.btn_fetch_models.setEnabled(False)
        self.btn_test.setEnabled(False)
        worker.start()

    def _on_fetch_models(self) -> None:
        self._sync_form_to_selected()
        row = self.profile_list.currentRow()
        if not (0 <= row < len(self._profiles)):
            return
        prof = self._profiles[row]
        if not prof.base_url.strip():
            self.lbl_test_result.setText("Base URL is empty.")
            return
        self.lbl_test_result.setText("Fetching models...")
        self._start_probe_worker("models", prof)

    def _on_test_connection(self) -> None:
        self._sync_form_to_selected()
        row = self.profile_list.currentRow()
        if not (0 <= row < len(self._profiles)):
            return
        prof = self._profiles[row]
        if not prof.base_url.strip() or not prof.model.strip():
            self.lbl_test_result.setText("Base URL and Model are required.")
            return
        self.lbl_test_result.setText("Testing...")
        self._start_probe_worker("test", prof)

    def _on_probe_finished(self, mode: str, ok: bool, payload: object) -> None:
        if self.sender() is not self._probe_worker or self._probe_worker is None:
            return
        self._probe_worker = None
        self.btn_fetch_models.setEnabled(True)
        self.btn_test.setEnabled(True)
        if mode == "models":
            if ok and isinstance(payload, list):
                current = self.cmb_model.currentText()
                self.cmb_model.clear()
                self.cmb_model.addItems([str(m) for m in payload])
                if current:
                    self.cmb_model.setCurrentText(current)
                self.lbl_test_result.setText(f"Loaded {len(payload)} models.")
            else:
                self.lbl_test_result.setText(str(payload))
        else:
            if ok:
                self.lbl_test_result.setText(f"Connected ({payload} ms).")
            else:
                self.lbl_test_result.setText(str(payload))

    def done(self, result: int) -> None:
        self._stop_probe_worker()
        # Ensure the app-level event filter is never left dangling if the dialog closes mid-recording.
        if getattr(self, "_recording_shortcut", False):
            self.btn_record_sc.setChecked(False)
        super().done(result)

    def _on_record_shortcut_toggled(self, recording: bool) -> None:
        """Enter/leave key-recording mode for the global shortcut field."""
        self._recording_shortcut = recording
        app = QApplication.instance()
        if recording:
            self.btn_record_sc.setText("Press keys…")
            self.ed_shortcut.setReadOnly(True)
            self.lbl_sc_feedback.setText("Press the key combination you want (e.g. Ctrl+X). Esc cancels.")
            # Application-level filter: catches the chord no matter which widget has focus,
            # and consumes it so Ctrl+X does not act as "Cut" inside the field.
            if app is not None:
                app.installEventFilter(self)
        else:
            if app is not None:
                app.removeEventFilter(self)
            self.btn_record_sc.setText("Record Keys")
            self.ed_shortcut.setReadOnly(False)
            self.lbl_sc_feedback.setText("")

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt naming
        """While recording, turn the next real key press into shortcut text instead of editing the field."""
        if not getattr(self, "_recording_shortcut", False) or event.type() != QEvent.Type.KeyPress:
            return False
        # Only react to keys that reach this dialog (not to another application's window).
        widget = obj if isinstance(obj, QWidget) else None
        if widget is not None and not (widget is self or widget.window() is self):
            return False

        key = event.key()
        mods = event.modifiers()
        if key == Qt.Key.Key_Escape:
            self.btn_record_sc.setChecked(False)
            return True
        # Modifier-only presses are not a combination yet; keep waiting.
        if key in (
            Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta,
            Qt.Key.Key_AltGr, Qt.Key.Key_Super_L, Qt.Key.Key_Super_R,
        ):
            return True
        # A bare key is not a usable global hotkey on Windows (it would swallow normal typing);
        # require at least one modifier, except for F-keys which may stand alone.
        real_mods = mods & ~Qt.KeyboardModifier.KeypadModifier
        if not real_mods and not (Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24):
            self.lbl_sc_feedback.setText("Add a modifier such as Ctrl, Alt or Shift (e.g. Ctrl+X). Esc cancels.")
            return True
        native = QKeySequence(int(real_mods.value) | int(key)).toString(QKeySequence.SequenceFormat.PortableText)
        self.ed_shortcut.setText(native)
        self.btn_record_sc.setChecked(False)
        return True

    def _on_apply_shortcut(self) -> None:
        accel = self.ed_shortcut.text().strip()
        if accel:
            conflict = self.shortcut_mgr.find_conflict(accel)
            if conflict:
                self.shortcut_apply_warning = conflict
                QMessageBox.warning(self, APP_NAME, conflict)
                return
        ok, msg = self.shortcut_mgr.apply(accel)
        self.lbl_sc_feedback.setText(msg)
        if ok:
            normalized = normalize_shortcut(accel)
            self.ed_shortcut.setText(normalized)
            self.shortcut_apply_warning = ""
        else:
            self.shortcut_apply_warning = msg
            QMessageBox.warning(self, APP_NAME, msg)

    def _on_copy_debug(self) -> None:
        info = build_debug_info(self.config, self.debug_tracker, ui_backend="PyQt6")
        QGuiApplication.clipboard().setText(info)
        QMessageBox.information(self, APP_NAME, "Sanitized debug info copied to clipboard.")

    def _on_save(self) -> None:
        self._sync_form_to_selected()
        for prof in self._profiles:
            if not prof.base_url.strip():
                QMessageBox.warning(self, APP_NAME, f"Profile '{prof.name}' is missing a Base URL.")
                return
            if not prof.model.strip():
                QMessageBox.warning(self, APP_NAME, f"Profile '{prof.name}' is missing a Model name.")
                return

        warnings: list[str] = []
        new_sc = self.ed_shortcut.text().strip()
        if new_sc != self.config.data.shortcut and ShortcutManager.is_supported():
            conflict = self.shortcut_mgr.find_conflict(new_sc)
            if conflict:
                warnings.append(conflict)
                QMessageBox.warning(self, APP_NAME, conflict)
            else:
                ok, msg = self.shortcut_mgr.apply(new_sc)
                if ok:
                    normalized = normalize_shortcut(new_sc)
                    self.config.data.shortcut = normalized
                    self.config.data.shortcut_applied = normalized
                else:
                    warnings.append(msg)
        else:
            self.config.data.shortcut = new_sc

        self.config.data.profiles = self._profiles
        self.config.data.active_profile_id = self._active_id
        self.config.data.enable_persian_output = self.chk_persian.isChecked()
        self.config.data.enable_english_output = self.chk_english.isChecked()
        self.config.data.always_on_top = self.chk_on_top.isChecked()
        self.config.data.autostart = self.chk_autostart.isChecked()
        self.config.data.accent_color = str(self.cmb_accent.currentData() or "#8b5cf6")
        self.config.data.surface_opacity = round(self.sld_opacity.value() / 100.0, 2)

        ok_auto, msg_auto = self.autostart_mgr.set_enabled(self.config.data.autostart)
        if not ok_auto:
            warnings.append(msg_auto)

        try:
            self.config.save()
        except OSError as exc:
            warnings.append(f"Could not save config: {exc}")

        self.shortcut_apply_warning = " | ".join(warnings)
        self.accept()


# ---------------------------------------------------------------------------
# Output Card & Main Glass Window
# ---------------------------------------------------------------------------

class OutputCard(QFrame):
    """Single glass output card with title, Copy button, and scrollable text area."""

    copied = pyqtSignal(str)

    def __init__(
        self,
        key: str,
        title: str,
        *,
        rtl: bool = False,
        min_editor_height: int = 86,
        max_editor_height: int = 160,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.key = key
        self._rtl = rtl
        self.setObjectName("GlassCard")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(5)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 0)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("SectionLabel")
        hdr.addWidget(self.title_label)
        hdr.addStretch(1)

        self.btn_copy = QPushButton("Copy")
        self.btn_copy.setObjectName("GhostBtn")
        self.btn_copy.setFixedHeight(24)
        self.btn_copy.clicked.connect(self._on_copy)
        hdr.addWidget(self.btn_copy)
        lay.addLayout(hdr)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setObjectName("PersianOutputEdit" if rtl else "OutputEdit")
        self.text_edit.setReadOnly(True)
        self.text_edit.setFrameShape(QFrame.Shape.NoFrame)
        self.text_edit.setMinimumHeight(54)
        self.text_edit.setMaximumHeight(16777215)
        self.text_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.text_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.text_edit.setFont(multilingual_font(10.5 if rtl else 9.8))

        if rtl:
            doc_opt = QTextOption()
            doc_opt.setTextDirection(Qt.LayoutDirection.RightToLeft)
            doc_opt.setAlignment(Qt.AlignmentFlag.AlignRight)
            self.text_edit.document().setDefaultTextOption(doc_opt)
            self.text_edit.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        lay.addWidget(self.text_edit, 1)

    def set_text(self, text: str) -> None:
        self.text_edit.setPlainText(text or "")
        self.btn_copy.setEnabled(bool((text or "").strip()))
        if self._rtl:
            # Explicit RTL block format guarantees Persian hugs the right edge on all platforms.
            cursor = self.text_edit.textCursor()
            cursor.select(QTextCursor.SelectionType.Document)
            fmt = QTextBlockFormatHelper.rtl_format()
            cursor.mergeBlockFormat(fmt)
            cursor.clearSelection()
            self.text_edit.setTextCursor(cursor)
        # Always start reading from line 1 (never scrolled halfway down after setPlainText/mergeBlockFormat)
        self.text_edit.moveCursor(QTextCursor.MoveOperation.Start)
        self.text_edit.verticalScrollBar().setValue(0)

    def get_text(self) -> str:
        return self.text_edit.toPlainText()

    def clear_text(self) -> None:
        self.text_edit.clear()
        self.btn_copy.setEnabled(False)

    def _on_copy(self) -> None:
        # Match Finglish UX: copy selected substring if user selected text, otherwise copy full output.
        if self.text_edit.textCursor().hasSelection():
            content = self.text_edit.textCursor().selectedText().replace("\u2029", "\n").strip()
        else:
            content = self.get_text().strip()
        if not content:
            return
        QGuiApplication.clipboard().setText(content)
        self.btn_copy.setText("Copied!")
        self.btn_copy.setEnabled(False)
        self.copied.emit(self.key)
        QTimer.singleShot(1400, lambda: (self.btn_copy.setText("Copy"), self.btn_copy.setEnabled(bool(self.get_text().strip()))))


class QTextBlockFormatHelper:
    @staticmethod
    def rtl_format():
        from PyQt6.QtGui import QTextBlockFormat

        fmt = QTextBlockFormat()
        fmt.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        fmt.setAlignment(Qt.AlignmentFlag.AlignRight)
        return fmt


class PromptHelperWindow(QWidget):
    """Frameless translucent glass main window with responsive multilingual UI."""

    def __init__(
        self,
        config: Config,
        shortcut_mgr: ShortcutManager,
        autostart_mgr: AutostartManager,
        debug_tracker: DebugTracker,
        tray_icon: QSystemTrayIcon | None = None,
    ) -> None:
        super().__init__(None)
        self.config = config
        self.shortcut_mgr = shortcut_mgr
        self.autostart_mgr = autostart_mgr
        self.debug_tracker = debug_tracker
        self.tray_icon = tray_icon

        self._worker: ConvertWorker | None = None
        self._drag_offset: QPoint | None = None
        self._resize_start_pos: QPoint | None = None
        self._resize_start_size: QSize | None = None
        self._outputs_expanded = False
        self._last_expanded_count = 0
        self._active_profile_name = ""
        self.key_banner: QFrame | None = None
        self._quitting = False

        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_COMPACT_HEIGHT)
        self._apply_theme()
        # Outer transparent layout holding rounded GlassShell
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        self.shell = QWidget()
        self.shell.setObjectName("GlassShell")
        outer.addWidget(self.shell)

        shell_lay = QVBoxLayout(self.shell)
        shell_lay.setContentsMargins(0, 0, 0, 0)
        shell_lay.setSpacing(0)

        # 1. Draggable Header (zero obstructing center controls)
        self.header_widget = self._build_header()
        shell_lay.addWidget(self.header_widget)

        # 2. Body with optional API-key banner + Input Card + Responsive Output Area
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        body_lay = QVBoxLayout(body)
        self._body_lay = body_lay
        body_lay.setContentsMargins(12, 8, 12, 6)
        body_lay.setSpacing(7)

        self.key_banner = self._build_key_banner()
        body_lay.addWidget(self.key_banner)

        self.input_card = self._build_input_card()
        body_lay.addWidget(self.input_card)

        # Responsive outputs area inside QScrollArea (prevents overflow/clipping!)
        self.outputs_scroll = QScrollArea()
        self.outputs_scroll.setObjectName("OutputsScroll")
        self.outputs_scroll.setWidgetResizable(True)
        self.outputs_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.outputs_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.outputs_container = QWidget()
        self.outputs_container.setStyleSheet("background: transparent;")
        self.outputs_lay = QVBoxLayout(self.outputs_container)
        self.outputs_lay.setContentsMargins(0, 2, 2, 2)
        self.outputs_lay.setSpacing(7)

        # Order: AI PROMPT first (always primary default), then optional PERSIAN & ENGLISH
        self.card_prompt = OutputCard("prompt", "AI PROMPT", rtl=False)
        self.card_persian = OutputCard("persian", "PERSIAN", rtl=True)
        self.card_english = OutputCard("english", "ENGLISH", rtl=False)

        self.card_prompt.copied.connect(lambda _k: self._set_status("Copied AI Prompt.", "ok"))
        self.card_persian.copied.connect(lambda _k: self._set_status("Copied Persian text.", "ok"))
        self.card_english.copied.connect(lambda _k: self._set_status("Copied English text.", "ok"))

        # Weighted stretch with NO trailing blank spacer so cards always fill the available height cleanly.
        self.outputs_lay.addWidget(self.card_prompt, 3)
        self.outputs_lay.addWidget(self.card_persian, 2)
        self.outputs_lay.addWidget(self.card_english, 2)

        self.outputs_scroll.setWidget(self.outputs_container)
        self.outputs_scroll.setVisible(False)
        body_lay.addWidget(self.outputs_scroll, 1)

        shell_lay.addWidget(body, 1)

        # 3. Compact Footer + Bottom-Right Resize Grip
        shell_lay.addWidget(self._build_footer())
        # Shortcuts inside window
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.trigger_convert)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.trigger_convert)
        QShortcut(QKeySequence("Escape"), self, activated=self.hide_to_tray_or_close)

        self.sync_output_visibility(allow_resize=False)
        self._refresh_profile_badge()
        self._refresh_banner()
        self._apply_always_on_top(config.data.always_on_top, save=False)
        self._on_input_changed()
        self._fit_initial_compact_geometry()

    # --- UI Builders ---

    def _build_header(self) -> QFrame:
        hdr = QFrame()
        hdr.setObjectName("HeaderBar")
        hdr.setFixedHeight(40)
        lay = QHBoxLayout(hdr)
        lay.setContentsMargins(12, 4, 8, 4)
        lay.setSpacing(5)

        dot = QLabel()
        dot.setObjectName("BrandDot")
        dot.setFixedSize(10, 10)
        lay.addWidget(dot)

        self.title_label = QLabel("Prompt")
        self.title_label.setObjectName("BrandTitle")
        self.title_label.setToolTip(APP_NAME)
        lay.addWidget(self.title_label)

        self.profile_btn = QPushButton("")
        self.profile_btn.setObjectName("ProfileBtn")
        self.profile_btn.setFixedHeight(26)
        self.profile_btn.setToolTip("Switch active API profile")
        self.profile_btn.clicked.connect(self._show_profiles_menu)
        lay.addWidget(self.profile_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        # Open draggable area across the middle of the header
        lay.addStretch(1)

        self.btn_pin = QPushButton("○ Pin")
        self.btn_pin.setObjectName("HeaderBtn")
        self.btn_pin.setFixedHeight(26)
        self.btn_pin.setCheckable(True)
        self.btn_pin.setChecked(self.config.data.always_on_top)
        self.btn_pin.setToolTip("Toggle Always on Top")
        self.btn_pin.clicked.connect(self._on_pin_toggled)
        lay.addWidget(self.btn_pin, 0, Qt.AlignmentFlag.AlignVCenter)

        self.btn_outputs_quick = QPushButton("Outputs (1)")
        self.btn_outputs_quick.setObjectName("HeaderBtn")
        self.btn_outputs_quick.setFixedHeight(26)
        self.btn_outputs_quick.setToolTip("Quickly toggle Persian & English outputs")
        self.btn_outputs_quick.clicked.connect(self._show_outputs_menu)
        lay.addWidget(self.btn_outputs_quick, 0, Qt.AlignmentFlag.AlignVCenter)

        self.btn_settings = QPushButton("Settings")
        self.btn_settings.setObjectName("HeaderBtn")
        self.btn_settings.setFixedHeight(26)
        self.btn_settings.clicked.connect(self.open_settings)
        lay.addWidget(self.btn_settings, 0, Qt.AlignmentFlag.AlignVCenter)

        self.btn_close = QPushButton("✕")
        self.btn_close.setObjectName("CloseBtn")
        self.btn_close.setFixedSize(24, 26)
        self.btn_close.setToolTip("Hide / Close (Esc)")
        self.btn_close.clicked.connect(self.hide_to_tray_or_close)
        lay.addWidget(self.btn_close, 0, Qt.AlignmentFlag.AlignVCenter)

        # Wrapper adds header + Finglish signature violet-to-cyan hairline flush beneath it
        wrapper = QFrame()
        wrapper.setObjectName("HeaderWrapper")
        wrapper.setStyleSheet("QFrame#HeaderWrapper { background: transparent; border: none; }")
        wrapper.setFixedHeight(40)
        wlay = QVBoxLayout(wrapper)
        wlay.setContentsMargins(0, 0, 0, 0)
        wlay.setSpacing(0)
        wlay.addWidget(hdr)

        strip_row = QHBoxLayout()
        strip_row.setContentsMargins(14, 0, 14, 0)
        strip_row.setSpacing(0)
        self.accent_strip = QFrame()
        self.accent_strip.setObjectName("AccentStrip")
        self.accent_strip.setFixedHeight(2)
        strip_row.addWidget(self.accent_strip)
        wlay.addLayout(strip_row)
        return wrapper

    def _build_key_banner(self) -> QFrame:
        banner = QFrame()
        banner.setObjectName("KeyBanner")
        banner.setMaximumHeight(34)
        blay = QHBoxLayout(banner)
        blay.setContentsMargins(10, 3, 6, 3)
        blay.setSpacing(8)

        lbl = QLabel("No API key set for this remote profile.")
        lbl.setObjectName("BannerLabel")
        blay.addWidget(lbl, 1)

        btn = QPushButton("Set key")
        btn.setObjectName("GhostBtn")
        btn.setFixedHeight(22)
        btn.clicked.connect(self.open_settings)
        blay.addWidget(btn)
        banner.setVisible(False)
        return banner

    def _build_input_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("GlassCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(4)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 0)
        hdr.setSpacing(6)

        lbl = QLabel("INPUT  •  ANY LANGUAGE")
        lbl.setObjectName("SectionLabel")
        hdr.addWidget(lbl, 1)

        # Finglish places Clear right in the input card header bar
        self.btn_clear = QPushButton("Clear")
        self.btn_clear.setObjectName("GhostBtn")
        self.btn_clear.setFixedHeight(22)
        self.btn_clear.clicked.connect(self._on_clear)
        hdr.addWidget(self.btn_clear)
        lay.addLayout(hdr)

        self.input_edit = QPlainTextEdit()
        self.input_edit.setObjectName("InputEdit")
        self.input_edit.setFrameShape(QFrame.Shape.NoFrame)
        self.input_edit.setPlaceholderText("Type or paste any text in any language…")
        self.input_edit.setFont(multilingual_font(9.8))
        self.input_edit.setMinimumHeight(54)
        self.input_edit.setMaximumHeight(130)
        self.input_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.input_edit.textChanged.connect(self._on_input_changed)
        lay.addWidget(self.input_edit, 1)

        row = QHBoxLayout()
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(8)

        self.status_label = QLabel("Ready  •  Prompt-only")
        self.status_label.setObjectName("StatusMuted")
        self.status_label.setFixedHeight(22)
        self.status_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        row.addWidget(self.status_label, 1)

        self.btn_convert = QPushButton("Convert")
        self.btn_convert.setObjectName("PrimaryBtn")
        self.btn_convert.setFixedHeight(24)
        self.btn_convert.setEnabled(False)
        self.btn_convert.clicked.connect(self.trigger_convert)
        row.addWidget(self.btn_convert)

        lay.addLayout(row)
        return card

    def _build_footer(self) -> QWidget:
        footer = QFrame()
        footer.setObjectName("FooterBar")
        footer.setFixedHeight(22)
        lay = QHBoxLayout(footer)
        lay.setContentsMargins(14, 0, 8, 2)
        lay.setSpacing(6)

        self.footer_hint = QLabel("Drag header • Ctrl+Enter converts • Esc hides")
        self.footer_hint.setObjectName("FooterHint")
        self.footer_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.footer_hint.setFixedHeight(18)
        lay.addWidget(self.footer_hint, 1)

        grip = QLabel("◢")
        grip.setObjectName("ResizeGrip")
        grip.setCursor(QCursor(Qt.CursorShape.SizeFDiagCursor))
        grip.setFixedHeight(18)
        lay.addWidget(grip)
        self._resize_grip = grip
        self.footer_widget = footer
        return footer

    # --- Theme, Responsive Layout & State Sync ---

    def _apply_theme(self) -> None:
        qss = build_glass_stylesheet(
            accent=self.config.data.accent_color,
            surface_opacity=self.config.data.surface_opacity,
        )
        self.setStyleSheet(qss)

    def _refresh_profile_badge(self) -> None:
        self._active_profile_name = self.config.active_profile.name or "Default"
        self._update_responsive_layout()

    def _refresh_banner(self) -> None:
        from promptly_core import is_local_url

        prof = self.config.active_profile
        needs_key = bool(prof.base_url.strip()) and not prof.api_key.strip() and not is_local_url(prof.base_url)
        was_visible = self.key_banner.isVisible()
        self.key_banner.setVisible(needs_key)
        if was_visible != needs_key and not self._outputs_expanded:
            self.resize(self.width(), max(DEFAULT_COMPACT_HEIGHT, self._compact_height()))

    def _show_profiles_menu(self) -> None:
        menu = QMenu(self)
        active = self.config.active_profile
        for prof in self.config.data.profiles:
            label = f"{prof.name} ({prof.model})" if prof.model else prof.name
            act = menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(prof.id == active.id)
            act.triggered.connect(lambda _checked=False, pid=prof.id: self._switch_profile(pid))
        menu.addSeparator()
        act_manage = menu.addAction("Manage Profiles…")
        act_manage.triggered.connect(self.open_settings)
        menu.exec(self.profile_btn.mapToGlobal(QPoint(0, self.profile_btn.height())))

    def _switch_profile(self, profile_id: str) -> None:
        self.config.data.active_profile_id = profile_id
        self._safe_save_config()
        self._refresh_profile_badge()
        self._refresh_banner()
        prof = self.config.active_profile
        self._set_status(f"Profile: {prof.name}", "muted")

    def _fit_initial_compact_geometry(self) -> None:
        """Start sleek and compact like Finglish (never opens with an empty gap)."""
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        target_w = DEFAULT_WINDOW_WIDTH
        target_h = max(DEFAULT_COMPACT_HEIGHT, self._compact_height())
        if screen is not None:
            avail = screen.availableGeometry()
            target_w = min(target_w, max(MIN_WINDOW_WIDTH, avail.width() - 24))
            target_h = min(target_h, max(MIN_WINDOW_HEIGHT, avail.bottom() - self.y() - 12))
        self.resize(max(MIN_WINDOW_WIDTH, target_w), max(MIN_WINDOW_HEIGHT, target_h))
        self._update_responsive_layout()

    def _update_responsive_layout(self) -> None:
        """Adapt header badges, footer hint, input height, and output cards with zero dead space."""
        w = max(self.width(), MIN_WINDOW_WIDTH)
        h = max(self.height(), MIN_WINDOW_HEIGHT)
        compact_header = w < 410
        ultra_narrow = w < 365

        # 1. Header profile switcher: elide smoothly and hide only when ultra-narrow
        raw_name = getattr(self, "_active_profile_name", self.config.active_profile.name or "Default")
        if ultra_narrow:
            self.profile_btn.setVisible(False)
        else:
            self.profile_btn.setVisible(True)
            max_badge_px = 98 if compact_header else 148
            fm = QFontMetrics(self.profile_btn.font())
            elided = fm.elidedText(raw_name, Qt.TextElideMode.ElideRight, max_badge_px)
            self.profile_btn.setText(f"{elided} ▾")

        # 2. Header outputs button: concise on narrow widths, full label when roomy
        count = len(self.config.data.enabled_outputs)
        if ultra_narrow:
            self.btn_outputs_quick.setText(f"☰ {count}")
        elif compact_header:
            self.btn_outputs_quick.setText(f"Out ({count})")
        else:
            self.btn_outputs_quick.setText(f"Outputs ({count})")
        self.btn_outputs_quick.setToolTip(f"Active outputs ({count}): Prompt" + (
            " + Persian" if self.config.data.enable_persian_output else ""
        ) + (" + English" if self.config.data.enable_english_output else ""))

        # 3. Footer hint: elide cleanly so it never clips on narrow screens
        full_hint = "Drag header • Ctrl+Enter converts • Esc hides"
        avail_hint_px = max(120, w - 52)
        fm_hint = QFontMetrics(self.footer_hint.font())
        self.footer_hint.setText(fm_hint.elidedText(full_hint, Qt.TextElideMode.ElideRight, avail_hint_px))

        # 4. Body vertical distribution: ZERO wasted space in both collapsed & expanded states.
        #    All chrome heights are measured from the real widgets, never hardcoded.
        header_h = self.header_widget.sizeHint().height()
        footer_h = self.footer_widget.sizeHint().height()
        margins_h = 12 + 8 + 6  # outer shell margin + body top/bottom margins
        banner_h = self._banner_h()
        avail_body_h = max(130, h - header_h - footer_h - margins_h - banner_h)

        if not self._outputs_expanded:
            self._body_lay.setStretchFactor(self.input_card, 1)
            self.input_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            self.input_card.setMaximumHeight(16777215)
            doc_h = int(self.input_edit.document().size().height())
            # Grow smoothly with multi-line drafts while staying tightly bounded with zero gap
            desired_edit_h = max(66, min(doc_h + 22, 130))
            self.input_edit.setMinimumHeight(max(54, min(desired_edit_h, 130)))
            self.input_edit.setMaximumHeight(max(desired_edit_h, 130))
        else:
            self._body_lay.setStretchFactor(self.input_card, 0)
            self.input_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            count = len(self.config.data.enabled_outputs)
            # Give Input Card a crisp proportional share (34%-45%) and give ALL remaining height to Outputs
            in_ratio = 0.45 if count == 1 else (0.39 if count == 2 else 0.34)
            max_input_card_h = max(132, min(220, int(avail_body_h * in_ratio)))
            self.input_card.setMaximumHeight(max_input_card_h)
            edit_h = max(56, min(116, max_input_card_h - 58))
            self.input_edit.setMinimumHeight(min(56, edit_h))
            self.input_edit.setMaximumHeight(edit_h)

    def _banner_h(self) -> int:
        if self.key_banner is not None and self.key_banner.isVisible():
            return self.key_banner.sizeHint().height() + 7
        return 0

    def _compact_height(self) -> int:
        """Exact window height that hugs the collapsed content (banner included when shown)."""
        header_h = self.header_widget.height() or 40
        footer_h = self.footer_widget.height() or 22
        margins_h = 12 + 8 + 6  # outer shell margin + body top/bottom margins
        if self.input_edit.toPlainText().strip():
            doc_h = int(self.input_edit.document().size().height())
            edit_h = max(66, min(130, doc_h + 22))
        else:
            edit_h = 66
        card_h = 14 + 22 + 4 + edit_h + 4 + 24 + 4  # card margins + header row + input + status row
        return max(MIN_WINDOW_HEIGHT, header_h + footer_h + margins_h + self._banner_h() + card_h)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()

    def _safe_save_config(self) -> None:
        try:
            self.config.save()
        except OSError as exc:
            self._set_status(f"Could not save settings: {exc}", "warn")

    def sync_output_visibility(self, *, allow_resize: bool = True) -> None:
        """Show/hide Persian and English cards based on Settings toggles."""
        en = self.config.data.enabled_outputs
        show_persian = "persian" in en
        show_english = "english" in en

        self.card_persian.setVisible(show_persian)
        self.card_english.setVisible(show_english)

        if not show_persian:
            self.card_persian.clear_text()
        if not show_english:
            self.card_english.clear_text()

        if allow_resize and self._outputs_expanded:
            self._resize_for_active_outputs()
        self._update_responsive_layout()

    def _resize_for_active_outputs(self) -> None:
        count = len(self.config.data.enabled_outputs)
        target_h = 470 if count == 1 else (560 if count == 2 else 640)
        target_w = max(self.width(), DEFAULT_WINDOW_WIDTH if count == 1 else min(480, DEFAULT_WINDOW_WIDTH + 40))
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            max_h = max(MIN_WINDOW_HEIGHT, avail.bottom() - self.y() - 14)
            max_w = max(MIN_WINDOW_WIDTH, avail.right() - self.x() - 14)
            target_h = min(target_h, max_h)
            target_w = min(target_w, max_w)
        self.resize(max(MIN_WINDOW_WIDTH, target_w), max(MIN_WINDOW_HEIGHT, target_h))
        self._update_responsive_layout()

    # --- Frameless Drag & Resize (Wayland + X11 + Windows native move/resize) ---

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            local = event.position().toPoint()
            handle = self.windowHandle()
            if local.x() >= self.width() - 24 and local.y() >= self.height() - 24:
                if handle is not None and hasattr(handle, "startSystemResize"):
                    edges = Qt.Edge.RightEdge | Qt.Edge.BottomEdge
                    if handle.startSystemResize(edges):
                        event.accept()
                        return
                self._resize_start_pos = event.globalPosition().toPoint()
                self._resize_start_size = self.size()
                event.accept()
                return
            if local.y() <= 54:
                if handle is not None and hasattr(handle, "startSystemMove"):
                    if handle.startSystemMove():
                        event.accept()
                        return
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        if self._resize_start_pos is not None and self._resize_start_size is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            new_w = max(MIN_WINDOW_WIDTH, self._resize_start_size.width() + delta.x())
            new_h = max(MIN_WINDOW_HEIGHT, self._resize_start_size.height() + delta.y())
            self.resize(new_w, new_h)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        self._resize_start_pos = None
        self._resize_start_size = None
        super().mouseReleaseEvent(event)

    # --- Actions ---

    def _show_outputs_menu(self) -> None:
        menu = QMenu(self)
        act_prompt = menu.addAction("AI Prompt (Always On)")
        act_prompt.setEnabled(False)

        act_fa = menu.addAction("Persian Output")
        act_fa.setCheckable(True)
        act_fa.setChecked(self.config.data.enable_persian_output)
        act_fa.toggled.connect(self._toggle_persian_output)

        act_en = menu.addAction("English Output")
        act_en.setCheckable(True)
        act_en.setChecked(self.config.data.enable_english_output)
        act_en.toggled.connect(self._toggle_english_output)

        menu.exec(self.btn_outputs_quick.mapToGlobal(QPoint(0, self.btn_outputs_quick.height())))

    def _toggle_persian_output(self, checked: bool) -> None:
        self.config.data.enable_persian_output = bool(checked)
        self._safe_save_config()
        self.sync_output_visibility()
        self._update_idle_status()

    def _toggle_english_output(self, checked: bool) -> None:
        self.config.data.enable_english_output = bool(checked)
        self._safe_save_config()
        self.sync_output_visibility()
        self._update_idle_status()

    def _update_idle_status(self) -> None:
        en = self.config.data.enabled_outputs
        if len(en) == 1:
            self._set_status("Ready  •  Prompt-only mode", "muted")
        else:
            self._set_status(f"Ready  •  Outputs: {', '.join(k.title() for k in en)}", "muted")

    def _on_pin_toggled(self, checked: bool) -> None:
        self._apply_always_on_top(checked, save=True)

    def _apply_always_on_top(self, enabled: bool, *, save: bool = True) -> None:
        enabled = bool(enabled)
        self.btn_pin.setChecked(enabled)
        self.btn_pin.setText("● Pin" if enabled else "○ Pin")
        current = bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        if current != enabled:
            was_visible = self.isVisible()
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
            if was_visible:
                self.show()
        self.config.data.always_on_top = enabled
        if save:
            self._safe_save_config()

    def _on_input_changed(self) -> None:
        has_text = bool(self.input_edit.toPlainText().strip())
        if self._worker is None or not self._worker.isRunning():
            self.btn_convert.setEnabled(has_text)
        self.input_edit.ensureCursorVisible()
        if not self._outputs_expanded:
            target_h = max(DEFAULT_COMPACT_HEIGHT, self._compact_height())
            if abs(self.height() - target_h) > 4:
                self.resize(self.width(), target_h)
        self._update_responsive_layout()

    def _on_clear(self) -> None:
        self.input_edit.clear()
        self.card_prompt.clear_text()
        self.card_persian.clear_text()
        self.card_english.clear_text()
        self._outputs_expanded = False
        self._last_expanded_count = 0
        self.outputs_scroll.setVisible(False)
        self.input_card.setMaximumHeight(16777215)
        self.input_edit.setMinimumHeight(54)
        self.input_edit.setMaximumHeight(130)
        self.resize(self.width(), max(DEFAULT_COMPACT_HEIGHT, self._compact_height()))
        self._update_responsive_layout()
        self._update_idle_status()

    def _set_status(self, text: str, kind: str = "muted") -> None:
        # Keep status compact & single-line elided so long errors never stretch the window.
        metrics = self.status_label.fontMetrics()
        max_px = max(140, self.status_label.width() or 220)
        elided = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max_px)
        self.status_label.setText(elided)
        self.status_label.setToolTip(text if len(text) > 36 or elided != text else "")
        name_map = {
            "muted": "StatusMuted",
            "ok": "StatusOk",
            "warn": "StatusWarn",
            "error": "StatusError",
        }
        self.status_label.setObjectName(name_map.get(kind, "StatusMuted"))
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def trigger_convert(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel_event.set()
            self._set_status("Cancelling...", "muted")
            return

        text = self.input_edit.toPlainText().strip()
        if not text:
            self._set_status("Please enter some text first.", "error")
            return

        enabled = self.config.data.enabled_outputs
        self.btn_convert.setText("Cancel")
        self._set_status(f"Generating {', '.join(k.title() for k in enabled)}...", "muted")

        worker = ConvertWorker(
            profile=self.config.active_profile,
            text=text,
            enabled_outputs=enabled,
            debug_tracker=self.debug_tracker,
            parent=self,
        )
        worker.succeeded.connect(self._on_convert_success)
        worker.failed.connect(self._on_convert_error)
        worker.cancelled.connect(self._on_convert_cancelled)
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        worker.start()

    def _on_convert_success(self, res: ConversionResult) -> None:
        self.card_prompt.set_text(res.prompt)
        self.card_persian.set_text(res.persian if "persian" in res.requested_outputs else "")
        self.card_english.set_text(res.english if "english" in res.requested_outputs else "")

        active_count = len(self.config.data.enabled_outputs)
        needs_resize = (not self._outputs_expanded) or (self._last_expanded_count != active_count)
        self._outputs_expanded = True
        self._last_expanded_count = active_count
        self.outputs_scroll.setVisible(True)
        self.sync_output_visibility(allow_resize=False)
        if needs_resize:
            self._resize_for_active_outputs()
        else:
            self._update_responsive_layout()

        # Always scroll to top so the first output card is immediately visible.
        self.outputs_scroll.verticalScrollBar().setValue(0)

        if res.warning:
            self._set_status(res.warning, "warn")
        else:
            self._set_status("Done.", "ok")

    def _on_convert_error(self, msg: str) -> None:
        self._set_status(msg, "error")

    def _on_convert_cancelled(self) -> None:
        self._set_status("Cancelled.", "muted")

    def _on_worker_finished(self) -> None:
        self.btn_convert.setText("Convert")
        self.btn_convert.setEnabled(bool(self.input_edit.toPlainText().strip()))
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None

    def open_settings(self) -> None:
        dlg = SettingsDialog(
            config=self.config,
            shortcut_mgr=self.shortcut_mgr,
            autostart_mgr=self.autostart_mgr,
            debug_tracker=self.debug_tracker,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._apply_theme()
            self._apply_always_on_top(self.config.data.always_on_top, save=False)
            self._refresh_banner()
            self.sync_output_visibility()
            self._refresh_profile_badge()
            self._update_idle_status()
            if dlg.shortcut_apply_warning:
                self._set_status(dlg.shortcut_apply_warning, "warn")

    def hide_to_tray_or_close(self) -> None:
        if self.tray_icon is not None and self.tray_icon.isVisible() and not self._quitting:
            self.hide()
        else:
            self.close()

    def prepare_quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel_event.set()
            # Wait up to 5s (cancelable sleeps wake immediately); detach if still blocked on socket
            # so Qt never aborts with SIGABRT on QThread destruction.
            if not self._worker.wait(5000):
                self._worker.setParent(None)
                self._worker.terminate()
                self._worker.wait(500)
        self.config.data.window_width = self.width()
        self.config.data.window_height = self.height()
        self._safe_save_config()

    def closeEvent(self, event) -> None:
        self.prepare_quit()
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# Cross-Platform Single-Instance IPC Server (QLocalServer)
# ---------------------------------------------------------------------------

class SingleInstanceServer:
    """Ensures launching the app again focuses/toggles the existing window."""

    def __init__(self, server_name: str, on_message: Callable[[str], None]) -> None:
        from PyQt6.QtNetwork import QLocalServer

        self._server_name = server_name
        self._on_message = on_message
        self._server = QLocalServer()
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self._server.listen(server_name):
            # Only remove a stale socket file after listen() fails.
            QLocalServer.removeServer(server_name)
            self._server.listen(server_name)
        self._server.newConnection.connect(self._handle_connection)

    def _handle_connection(self) -> None:
        conn = self._server.nextPendingConnection()
        if conn is None:
            return
        if conn.waitForReadyRead(300):
            msg = bytes(conn.readAll()).decode("utf-8", errors="replace").strip()
            self._on_message(msg or "SHOW")
        conn.close()
        conn.deleteLater()

    def close(self) -> None:
        self._server.close()


