#!/usr/bin/env python3
"""Cross-platform PyQt6 glass UI for Prompt Helper.

Runs natively on Linux (Wayland/X11) and Windows (10/11) with:
- Multilingual text input (any language, RTL/LTR, full Unicode)
- Prompt-only output by default, with individual Settings toggles for Persian & English
- Responsive QSplitter + scrollable output cards (never pushes Persian off-screen)
- System tray, global shortcut activation, and multi-provider Settings dialog
"""

from __future__ import annotations

import sys
import threading
from typing import Callable

from PyQt6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QSize,
    Qt,
    QThread,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QFont,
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
    QDialogButtonBox,
    QDoubleSpinBox,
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
    QSplitter,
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
    PROVIDER_PRESETS,
    ProfileConfig,
    ShortcutManager,
    build_debug_info,
    fetch_available_models,
    format_accelerator_label,
    request_conversion,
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
    """Structured token-based glass QSS (no fake OS blur hacks)."""
    op = max(0.55, min(0.98, float(surface_opacity)))
    op_card = min(0.98, op * 0.14)
    op_well = min(0.95, op * 0.52)
    base_pt = round(10.0 * max(0.85, min(1.35, float(font_scale))), 1)
    small_pt = round(8.6 * max(0.85, min(1.35, float(font_scale))), 1)
    persian_pt = round(11.0 * max(0.85, min(1.35, float(font_scale))), 1)

    return f"""
    QWidget#GlassShell {{
        background-color: rgba(13, 18, 32, {int(op * 255)});
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-radius: 18px;
    }}
    QFrame#HeaderBar {{
        background-color: rgba(255, 255, 255, 0.05);
        border-bottom: 1px solid rgba(255, 255, 255, 0.12);
        border-top-left-radius: 17px;
        border-top-right-radius: 17px;
    }}
    QLabel#BrandDot {{
        background-color: {accent};
        border: 1px solid rgba(255, 255, 255, 0.45);
        border-radius: 5px;
    }}
    QLabel#BrandTitle {{
        color: #e0f2fe;
        font-size: {base_pt + 2.5}pt;
        font-weight: 700;
        background: transparent;
    }}
    QLabel#ProfileBadge {{
        color: #94a3b8;
        font-size: {small_pt}pt;
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 8px;
        padding: 2px 7px;
    }}
    QFrame#GlassCard {{
        background-color: rgba(255, 255, 255, {int(op_card * 255)});
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 13px;
    }}
    QLabel#SectionLabel {{
        color: #93c5fd;
        font-size: {small_pt}pt;
        font-weight: 700;
        letter-spacing: 0.8px;
        background: transparent;
    }}
    QPlainTextEdit#InputEdit, QPlainTextEdit#OutputEdit {{
        background-color: rgba(8, 12, 22, {int(op_well * 255)});
        color: #f1f5f9;
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 9px;
        padding: 6px 8px;
        font-size: {base_pt}pt;
        selection-background-color: {accent};
    }}
    QPlainTextEdit#InputEdit:focus, QPlainTextEdit#OutputEdit:focus {{
        border: 1px solid rgba(139, 92, 246, 0.65);
    }}
    QPlainTextEdit#PersianOutputEdit {{
        font-size: {persian_pt}pt;
    }}
    QPushButton#PrimaryBtn {{
        background-color: {accent};
        color: #ffffff;
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-radius: 9px;
        padding: 5px 14px;
        font-weight: 600;
        font-size: {base_pt}pt;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: #7c3aed;
    }}
    QPushButton#PrimaryBtn:disabled {{
        background-color: rgba(139, 92, 246, 0.40);
        color: rgba(255, 255, 255, 0.65);
    }}
    QPushButton#GhostBtn {{
        background-color: rgba(255, 255, 255, 0.07);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 8px;
        padding: 4px 10px;
        font-size: {small_pt + 0.5}pt;
    }}
    QPushButton#GhostBtn:hover {{
        background-color: rgba(255, 255, 255, 0.14);
        border-color: rgba(255, 255, 255, 0.24);
    }}
    QPushButton#HeaderBtn, QPushButton#CloseBtn {{
        background-color: rgba(255, 255, 255, 0.07);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 8px;
        padding: 3px 8px;
        font-size: {small_pt}pt;
        font-weight: 600;
    }}
    QPushButton#HeaderBtn:hover {{
        background-color: rgba(255, 255, 255, 0.16);
    }}
    QPushButton#HeaderBtn:checked {{
        background-color: {accent};
        border-color: rgba(255, 255, 255, 0.35);
        color: #ffffff;
    }}
    QPushButton#CloseBtn:hover {{
        background-color: rgba(239, 68, 68, 0.80);
        border-color: rgba(248, 113, 113, 0.90);
        color: #ffffff;
    }}
    QScrollArea#OutputsScroll {{
        background: transparent;
        border: none;
    }}
    QScrollArea#OutputsScroll > QWidget > QWidget {{
        background: transparent;
    }}
    QSplitter::handle {{
        background-color: rgba(255, 255, 255, 0.08);
        border-radius: 2px;
        margin: 2px 24px;
    }}
    QSplitter::handle:hover {{
        background-color: {accent};
    }}
    QLabel#StatusMuted {{ color: #94a3b8; font-size: {small_pt}pt; background: transparent; }}
    QLabel#StatusOk {{ color: #6ee7b7; font-size: {small_pt}pt; background: transparent; }}
    QLabel#StatusWarn {{ color: #fcd34d; font-size: {small_pt}pt; background: transparent; }}
    QLabel#StatusError {{ color: #fca5a5; font-size: {small_pt}pt; background: transparent; }}
    QLabel#FooterHint {{ color: #7c8da8; font-size: {small_pt - 0.4}pt; background: transparent; }}
    QLabel#ResizeGrip {{ color: #64748b; font-size: 9pt; background: transparent; }}
    QDialog#SettingsDialog {{
        background-color: rgb(15, 20, 35);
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
    QMenu::item:selected {{
        background-color: {accent};
        border-radius: 5px;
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
        parent: QWidget | None = None,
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

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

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

        self.chk_prompt_always = QCheckBox("AI Prompt (always enabled — structured English prompt)")
        self.chk_prompt_always.setChecked(True)
        self.chk_prompt_always.setEnabled(False)
        glay.addWidget(self.chk_prompt_always)

        self.chk_persian = QCheckBox("Enable Persian (Farsi) output")
        self.chk_persian.setChecked(self.config.data.enable_persian_output)
        glay.addWidget(self.chk_persian)

        self.chk_english = QCheckBox("Enable English translation output")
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
        b_add.setToolTip("Add profile")
        b_add.setFixedWidth(30)
        b_add.clicked.connect(self._on_add_profile)
        b_dup = QPushButton("Copy")
        b_dup.clicked.connect(self._on_dup_profile)
        b_del = QPushButton("Del")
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
        self.btn_reveal_key.setCheckable(True)
        self.btn_reveal_key.setFixedWidth(56)
        self.btn_reveal_key.toggled.connect(self._toggle_key_visibility)
        key_row.addWidget(self.ed_key, 1)
        key_row.addWidget(self.btn_reveal_key)
        form.addRow("API Key:", key_row)

        model_row = QHBoxLayout()
        self.cmb_model = QComboBox()
        self.cmb_model.setEditable(True)
        self.cmb_model.currentTextChanged.connect(self._sync_form_to_selected)
        self.btn_fetch_models = QPushButton("Fetch")
        self.btn_fetch_models.setFixedWidth(60)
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

        self.chk_stream = QCheckBox("Use streaming (SSE)")
        self.chk_stream.toggled.connect(self._sync_form_to_selected)
        form.addRow("", self.chk_stream)

        self.chk_json = QCheckBox("Use JSON response mode when supported")
        self.chk_json.toggled.connect(self._sync_form_to_selected)
        form.addRow("", self.chk_json)

        self.chk_no_think = QCheckBox("Disable thinking / low reasoning effort")
        self.chk_no_think.toggled.connect(self._sync_form_to_selected)
        form.addRow("", self.chk_no_think)

        test_row = QHBoxLayout()
        self.btn_test = QPushButton("Test Connection")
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
        self.chk_persian_gen = QCheckBox("Generate Persian output")
        self.chk_persian_gen.setChecked(self.config.data.enable_persian_output)
        self.chk_english_gen = QCheckBox("Generate English output")
        self.chk_english_gen.setChecked(self.config.data.enable_english_output)
        # Keep both tabs synchronized
        self.chk_persian.toggled.connect(self.chk_persian_gen.setChecked)
        self.chk_persian_gen.toggled.connect(self.chk_persian.setChecked)
        self.chk_english.toggled.connect(self.chk_english_gen.setChecked)
        self.chk_english_gen.toggled.connect(self.chk_english.setChecked)

        self.chk_on_top = QCheckBox("Always keep window on top")
        self.chk_on_top.setChecked(self.config.data.always_on_top)
        self.chk_autostart = QCheckBox("Launch automatically on login")
        self.chk_autostart.setChecked(self.config.data.autostart)
        f_out.addRow(self.chk_persian_gen)
        f_out.addRow(self.chk_english_gen)
        f_out.addRow(self.chk_on_top)
        f_out.addRow(self.chk_autostart)
        lay.addWidget(grp_out)

        grp_sc = QGroupBox("Global Shortcut (Linux GNOME)")
        sc_lay = QHBoxLayout(grp_sc)
        self.ed_shortcut = QLineEdit(self.config.data.shortcut)
        self.ed_shortcut.setPlaceholderText("<Primary><Alt>p")
        self.btn_apply_sc = QPushButton("Apply Now")
        self.btn_apply_sc.setEnabled(ShortcutManager.is_supported())
        self.btn_apply_sc.clicked.connect(self._on_apply_shortcut)
        sc_lay.addWidget(self.ed_shortcut, 1)
        sc_lay.addWidget(self.btn_apply_sc)
        lay.addWidget(grp_sc)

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
        btn_diag.clicked.connect(self._on_copy_debug)
        diag_row.addWidget(btn_diag)
        diag_row.addStretch(1)
        lay.addLayout(diag_row)

        lay.addStretch(1)
        return page

    def _load_general_fields(self) -> None:
        self.ed_shortcut.setText(self.config.data.shortcut)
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
        if self._probe_worker is not None and self._probe_worker.isRunning():
            self._probe_worker.finished_result.disconnect()
            self._probe_worker.wait(2000)
        self._probe_worker = None
        self.btn_fetch_models.setEnabled(True)
        self.btn_test.setEnabled(True)

    def done(self, result: int) -> None:
        self._stop_probe_worker()
        super().done(result)

    def _on_fetch_models(self) -> None:
        self._sync_form_to_selected()
        row = self.profile_list.currentRow()
        if not (0 <= row < len(self._profiles)):
            return
        prof = self._profiles[row]
        if not prof.base_url.strip():
            self.lbl_test_result.setText("Base URL is empty.")
            return
        self._stop_probe_worker()
        self.btn_fetch_models.setEnabled(False)
        self.lbl_test_result.setText("Fetching models...")
        worker = ProbeWorker("models", prof, self.debug_tracker, parent=self)
        worker.finished_result.connect(self._on_probe_finished)
        self._probe_worker = worker
        worker.start()

    def _on_test_connection(self) -> None:
        self._sync_form_to_selected()
        row = self.profile_list.currentRow()
        if not (0 <= row < len(self._profiles)):
            return
        prof = self._profiles[row]
        if not prof.base_url.strip() or not prof.model.strip():
            self.lbl_test_result.setText("Base URL and Model are required.")
            return
        self._stop_probe_worker()
        self.btn_test.setEnabled(False)
        self.lbl_test_result.setText("Testing...")
        worker = ProbeWorker("test", prof, self.debug_tracker, parent=self)
        worker.finished_result.connect(self._on_probe_finished)
        self._probe_worker = worker
        worker.start()

    def _on_probe_finished(self, mode: str, ok: bool, payload: object) -> None:
        self.btn_fetch_models.setEnabled(True)
        self.btn_test.setEnabled(True)
        if self._probe_worker is not None:
            self._probe_worker.deleteLater()
            self._probe_worker = None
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

    def _on_apply_shortcut(self) -> None:
        accel = self.ed_shortcut.text().strip()
        if accel:
            conflict = self.shortcut_mgr.find_conflict(accel)
            if conflict:
                self.shortcut_apply_warning = conflict
                QMessageBox.warning(self, APP_NAME, conflict)
                return
        ok, msg = self.shortcut_mgr.apply(accel)
        if ok:
            from promptly_core import to_gtk_accelerator

            normalized = to_gtk_accelerator(accel)
            self.ed_shortcut.setText(normalized)
            self.shortcut_apply_warning = ""
            QMessageBox.information(self, APP_NAME, msg)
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
                    from promptly_core import to_gtk_accelerator

                    normalized = to_gtk_accelerator(new_sc)
                    self.config.data.shortcut = normalized
                    self.config.data.shortcut_applied = normalized
                else:
                    warnings.append(msg)
                    self.config.data.shortcut = new_sc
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
        self.text_edit.setMinimumHeight(min_editor_height)
        self.text_edit.setMaximumHeight(max_editor_height)
        self.text_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.text_edit.setFont(multilingual_font(10.5 if rtl else 10.0))

        if rtl:
            doc_opt = QTextOption()
            doc_opt.setTextDirection(Qt.LayoutDirection.RightToLeft)
            doc_opt.setAlignment(Qt.AlignmentFlag.AlignRight)
            self.text_edit.document().setDefaultTextOption(doc_opt)
            self.text_edit.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        lay.addWidget(self.text_edit)

    def set_text(self, text: str) -> None:
        self.text_edit.setPlainText(text or "")
        if self._rtl:
            # Explicit RTL block format guarantees Persian hugs the right edge on all platforms.
            cursor = self.text_edit.textCursor()
            cursor.select(QTextCursor.SelectionType.Document)
            fmt = QTextBlockFormatHelper.rtl_format()
            cursor.mergeBlockFormat(fmt)
            cursor.clearSelection()
            self.text_edit.setTextCursor(cursor)

    def get_text(self) -> str:
        return self.text_edit.toPlainText()

    def clear_text(self) -> None:
        self.text_edit.clear()

    def _on_copy(self) -> None:
        content = self.get_text().strip()
        if not content:
            return
        QGuiApplication.clipboard().setText(content)
        self.btn_copy.setText("Copied")
        self.copied.emit(self.key)
        from PyQt6.QtCore import QTimer

        QTimer.singleShot(1400, lambda: self.btn_copy.setText("Copy"))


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
        self._quitting = False

        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.resize(config.data.window_width, config.data.window_height)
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
        shell_lay.addWidget(self._build_header())

        # 2. Body with Input Card + Responsive Splitter Output Area
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(12, 10, 12, 6)
        body_lay.setSpacing(8)

        body_lay.addWidget(self._build_input_card())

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
        self.card_prompt = OutputCard("prompt", "AI PROMPT", rtl=False, min_editor_height=92, max_editor_height=180)
        self.card_persian = OutputCard("persian", "PERSIAN", rtl=True, min_editor_height=82, max_editor_height=155)
        self.card_english = OutputCard("english", "ENGLISH", rtl=False, min_editor_height=82, max_editor_height=155)

        self.card_prompt.copied.connect(lambda _k: self._set_status("Copied AI Prompt.", "ok"))
        self.card_persian.copied.connect(lambda _k: self._set_status("Copied Persian text.", "ok"))
        self.card_english.copied.connect(lambda _k: self._set_status("Copied English text.", "ok"))

        self.outputs_lay.addWidget(self.card_prompt)
        self.outputs_lay.addWidget(self.card_persian)
        self.outputs_lay.addWidget(self.card_english)
        self.outputs_lay.addStretch(1)

        self.outputs_scroll.setWidget(self.outputs_container)
        self.outputs_scroll.setVisible(False)
        body_lay.addWidget(self.outputs_scroll, 1)

        shell_lay.addWidget(body, 1)

        # 3. Footer + Bottom-Right Resize Grip
        shell_lay.addWidget(self._build_footer())

        # Shortcuts inside window
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.trigger_convert)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.trigger_convert)
        QShortcut(QKeySequence("Escape"), self, activated=self.hide_to_tray_or_close)

        self.sync_output_visibility()
        self._refresh_profile_badge()
        self._apply_always_on_top(config.data.always_on_top, save=False)

    # --- UI Builders ---

    def _build_header(self) -> QFrame:
        hdr = QFrame()
        hdr.setObjectName("HeaderBar")
        hdr.setFixedHeight(44)
        lay = QHBoxLayout(hdr)
        lay.setContentsMargins(14, 6, 10, 6)
        lay.setSpacing(7)

        dot = QLabel()
        dot.setObjectName("BrandDot")
        dot.setFixedSize(10, 10)
        lay.addWidget(dot)

        title = QLabel(APP_NAME)
        title.setObjectName("BrandTitle")
        lay.addWidget(title)

        self.profile_badge = QLabel("")
        self.profile_badge.setObjectName("ProfileBadge")
        self.profile_badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.profile_badge)

        # Open draggable area across the middle of the header
        lay.addStretch(1)

        self.btn_pin = QPushButton("Pin")
        self.btn_pin.setObjectName("HeaderBtn")
        self.btn_pin.setCheckable(True)
        self.btn_pin.setChecked(self.config.data.always_on_top)
        self.btn_pin.setToolTip("Toggle Always on Top")
        self.btn_pin.clicked.connect(self._on_pin_toggled)
        lay.addWidget(self.btn_pin)

        self.btn_outputs_quick = QPushButton("Outputs")
        self.btn_outputs_quick.setObjectName("HeaderBtn")
        self.btn_outputs_quick.setToolTip("Quickly toggle Persian & English outputs")
        self.btn_outputs_quick.clicked.connect(self._show_outputs_menu)
        lay.addWidget(self.btn_outputs_quick)

        self.btn_settings = QPushButton("Settings")
        self.btn_settings.setObjectName("HeaderBtn")
        self.btn_settings.clicked.connect(self.open_settings)
        lay.addWidget(self.btn_settings)

        self.btn_close = QPushButton("✕")
        self.btn_close.setObjectName("CloseBtn")
        self.btn_close.setFixedSize(28, 26)
        self.btn_close.setToolTip("Hide / Close (Esc)")
        self.btn_close.clicked.connect(self.hide_to_tray_or_close)
        lay.addWidget(self.btn_close)

        return hdr

    def _build_input_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("GlassCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)

        lbl = QLabel("MULTILINGUAL INPUT  •  ANY LANGUAGE")
        lbl.setObjectName("SectionLabel")
        lay.addWidget(lbl)

        self.input_edit = QPlainTextEdit()
        self.input_edit.setObjectName("InputEdit")
        self.input_edit.setPlaceholderText(
            "Type or paste text in any language (English, Persian, Finglish, Arabic, Spanish, ...) — Ctrl+Enter"
        )
        self.input_edit.setFont(multilingual_font(10.0))
        self.input_edit.setFixedHeight(86)  # Bounded height: long text scrolls inside without pushing outputs!
        self.input_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.input_edit.textChanged.connect(self._on_input_changed)
        lay.addWidget(self.input_edit)

        row = QHBoxLayout()
        row.setSpacing(8)

        self.status_label = QLabel("Ready  •  Prompt-only mode")
        self.status_label.setObjectName("StatusMuted")
        self.status_label.setMaximumHeight(34)  # Never blows up window height!
        self.status_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        row.addWidget(self.status_label, 1)

        self.btn_clear = QPushButton("Clear")
        self.btn_clear.setObjectName("GhostBtn")
        self.btn_clear.clicked.connect(self._on_clear)
        row.addWidget(self.btn_clear)

        self.btn_convert = QPushButton("Convert")
        self.btn_convert.setObjectName("PrimaryBtn")
        self.btn_convert.clicked.connect(self.trigger_convert)
        row.addWidget(self.btn_convert)

        lay.addLayout(row)
        return card

    def _build_footer(self) -> QWidget:
        footer = QWidget()
        footer.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(footer)
        lay.setContentsMargins(14, 2, 10, 6)
        lay.setSpacing(6)

        hint = QLabel("Drag header to move  •  Ctrl+Enter converts  •  Esc hides")
        hint.setObjectName("FooterHint")
        lay.addWidget(hint, 1)

        grip = QLabel("◢")
        grip.setObjectName("ResizeGrip")
        grip.setCursor(QCursor(Qt.CursorShape.SizeFDiagCursor))
        lay.addWidget(grip)
        self._resize_grip = grip
        return footer

    # --- Theme & State Sync ---

    def _apply_theme(self) -> None:
        qss = build_glass_stylesheet(
            accent=self.config.data.accent_color,
            surface_opacity=self.config.data.surface_opacity,
        )
        self.setStyleSheet(qss)

    def _refresh_profile_badge(self) -> None:
        prof = self.config.active_profile
        label = f"{prof.name} · {prof.model}" if prof.model else prof.name
        if len(label) > 28:
            label = label[:25] + "..."
        self.profile_badge.setText(label)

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

        active_list = ["Prompt"]
        if show_persian:
            active_list.append("Persian")
        if show_english:
            active_list.append("English")
        self.btn_outputs_quick.setText(f"Outputs ({len(active_list)})")

        if allow_resize and self._outputs_expanded:
            self._resize_for_active_outputs()

    def _resize_for_active_outputs(self) -> None:
        count = len(self.config.data.enabled_outputs)
        target_h = 520 if count == 1 else (620 if count == 2 else 680)
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            max_h = max(MIN_WINDOW_HEIGHT, avail.bottom() - self.y() - 14)
            target_h = min(target_h, max_h)
        self.resize(max(self.width(), MIN_WINDOW_WIDTH), max(MIN_WINDOW_HEIGHT, target_h))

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
        # Keep cursor visible while typing long text inside the bounded input box.
        cursor = self.input_edit.textCursor()
        self.input_edit.ensureCursorVisible()
        if not self.input_edit.toPlainText().strip() and self._outputs_expanded:
            pass
        _ = cursor

    def _on_clear(self) -> None:
        self.input_edit.clear()
        self.card_prompt.clear_text()
        self.card_persian.clear_text()
        self.card_english.clear_text()
        self._outputs_expanded = False
        self.outputs_scroll.setVisible(False)
        self.resize(self.width(), 335)
        self._update_idle_status()

    def _set_status(self, text: str, kind: str = "muted") -> None:
        # Keep status compact & single-line elided so long errors never stretch the window.
        metrics = self.status_label.fontMetrics()
        max_px = max(140, self.status_label.width() or 250)
        elided = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max_px)
        self.status_label.setText(elided)
        self.status_label.setToolTip(text if len(text) > 40 or elided != text else "")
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

        first_reveal = not self._outputs_expanded
        self._outputs_expanded = True
        self.outputs_scroll.setVisible(True)
        self.sync_output_visibility(allow_resize=False)
        if first_reveal:
            self._resize_for_active_outputs()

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


