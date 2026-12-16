#!/usr/bin/env python3
"""Cross-platform core logic for Prompt Helper (formerly Finglish Helper).

Contains configuration persistence, multilingual AI prompt optimization &
optional translation client, diagnostics, global shortcut integration, and
OS autostart helpers with zero GUI-toolkit dependencies.
"""

from __future__ import annotations

import ast
import email.utils
import json
import logging
import logging.handlers
import os
import platform
import re
import shlex
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import requests

# ---------------------------------------------------------------------------
# Constants & Provider Presets
# ---------------------------------------------------------------------------

APP_NAME = "Prompt Helper"
APP_SLUG = "prompt-helper"
LEGACY_APP_SLUG = "finglish-helper"
APP_ID = "io.github.mahdips.PromptHelper"
APP_VERSION = "2.0.0"

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_CONNECT_TIMEOUT = 10
DEFAULT_READ_TIMEOUT = 90

MIN_WINDOW_WIDTH = 440
MIN_WINDOW_HEIGHT = 320
DEFAULT_WINDOW_WIDTH = 510
DEFAULT_COMPACT_HEIGHT = 335
DEFAULT_EXPANDED_HEIGHT = 660

PROVIDER_PRESETS: list[dict[str, str]] = [
    {"name": "OpenAI", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    {"name": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-2.5-flash"},
    {"name": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini"},
    {"name": "Groq", "base_url": "https://api.groq.com/openai/v1", "model": "llama-3.3-70b-versatile"},
    {"name": "Ollama (Local)", "base_url": "http://localhost:11434/v1", "model": "llama3.2"},
    {"name": "LM Studio (Local)", "base_url": "http://localhost:1234/v1", "model": "local-model"},
    {"name": "Custom OpenAI-Compatible", "base_url": "http://127.0.0.1:8000/v1", "model": "default"},
]

GNOME_SHORTCUT_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/prompt-helper/"
LEGACY_GNOME_SHORTCUT_PATHS = (
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/finglish-helper/",
)

# Cross-platform config, log, and autostart paths
if sys.platform == "win32":
    _appdata_root = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    _localappdata_root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    CONFIG_DIR = _appdata_root / APP_NAME
    LEGACY_CONFIG_DIR = _appdata_root / "Finglish Helper"
    LOG_DIR = _localappdata_root / APP_NAME / "logs"
else:
    _xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    _xdg_state = Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state"))
    CONFIG_DIR = _xdg_cfg / APP_SLUG
    LEGACY_CONFIG_DIR = _xdg_cfg / LEGACY_APP_SLUG
    LOG_DIR = _xdg_state / APP_SLUG / "logs"

CONFIG_FILE = CONFIG_DIR / "config.json"
LOG_FILE = LOG_DIR / "app.log"

# Backwards-compatible aliases for existing scripts/imports
APP_TITLE = APP_NAME

logger = logging.getLogger("prompt_helper")


# ---------------------------------------------------------------------------
# Multilingual System Prompt & Structured Output Specification
# ---------------------------------------------------------------------------

MULTILINGUAL_SYSTEM_PROMPT = """You are an expert multilingual prompt engineer, translator, and writing assistant.
The user will provide raw text in ANY language (such as English, Persian/Farsi, Finglish/Romanized Persian, Arabic, Turkish, Spanish, French, German, Russian, Chinese, Japanese, Korean, or mixed languages).

First, automatically detect the input language(s) and understand the user's exact intent, correcting minor typos or awkward phrasing.
Then return a single valid JSON object containing ONLY the keys requested by the user message:
- "prompt": (always required) A clear, structured, high-quality, ready-to-use AI prompt written in English that faithfully captures every detail, constraint, nuance, and goal of the user's input so any LLM delivers an excellent answer.
- "persian": (include ONLY when requested) Natural, fluent, idiomatic Persian (Farsi) script rendering/translation of the user's message.
- "english": (include ONLY when requested) Natural, clear, idiomatic English translation of the user's message.

Strict rules:
1. Return ONLY valid raw JSON (no markdown code fences, no commentary, no extra keys).
2. Preserve the user's intent accurately without inventing unrelated facts.
3. Never include unrequested keys."""


@dataclass
class ConversionResult:
    """Structured multilingual conversion result."""

    prompt: str = ""
    persian: str = ""
    english: str = ""
    requested_outputs: tuple[str, ...] = ("prompt",)
    raw_fallback: bool = False
    warning: str = ""
    finish_reason: str = ""


def build_user_message(text: str, enabled_outputs: tuple[str, ...] | list[str]) -> str:
    """Build the user prompt requesting ONLY the enabled output fields."""
    ordered: list[str] = []
    for key in ("prompt", "persian", "english"):
        if key in enabled_outputs and key not in ordered:
            ordered.append(key)
    if "prompt" not in ordered:
        ordered.insert(0, "prompt")

    field_spec = [
        '"prompt": "An optimized, clear, structured English AI prompt capturing the user\'s full intent"'
    ]
    if "persian" in ordered:
        field_spec.append('"persian": "Natural, fluent Persian (Farsi) script version of the input"')
    if "english" in ordered:
        field_spec.append('"english": "Natural, clear English translation of the input"')

    keys_csv = ", ".join(f'"{k}"' for k in ordered)
    return (
        f"Return ONLY a valid JSON object with exactly these key(s): {keys_csv}.\n"
        f"Expected schema:\n{{\n  " + ",\n  ".join(field_spec) + "\n}\n\n"
        f"User input:\n{text.strip()}"
    )


def build_fallback_system_prompt(enabled_outputs: tuple[str, ...] | list[str]) -> str:
    """Plain-text delimiter prompt used if a provider rejects JSON mode."""
    keys = [k for k in ("prompt", "persian", "english") if k in enabled_outputs]
    if "prompt" not in keys:
        keys.insert(0, "prompt")
    sections = ", ".join(f"=== {k.upper()} ===" for k in keys)
    return (
        "You are an expert multilingual prompt engineer and translator. "
        "Accept input in ANY language. "
        f"Respond using ONLY these exact section headers in order: {sections}. "
        "Put the optimized English AI prompt under === PROMPT ===, "
        "natural Persian under === PERSIAN === (only if requested), and "
        "natural English under === ENGLISH === (only if requested). "
        "No extra commentary."
    )


def parse_conversion_response(
    raw_text: str,
    enabled_outputs: tuple[str, ...] | list[str],
    *,
    finish_reason: str = "",
) -> ConversionResult:
    """Parse JSON or delimiter-formatted model output into ConversionResult."""
    requested = tuple(k for k in ("prompt", "persian", "english") if k in enabled_outputs)
    if not requested:
        requested = ("prompt",)

    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise APIError("The model returned an empty response.")

    # 1. Try strict / embedded JSON object parsing
    parsed_dict = _extract_json_dict(cleaned)
    if parsed_dict is not None:
        def _get_ci(d: dict[str, Any], key: str) -> str:
            for k, v in d.items():
                if isinstance(k, str) and k.strip().lower() == key:
                    return str(v).strip() if v is not None else ""
            return ""

        prompt_val = _get_ci(parsed_dict, "prompt")
        persian_val = _get_ci(parsed_dict, "persian") if "persian" in requested else ""
        english_val = _get_ci(parsed_dict, "english") if "english" in requested else ""

        # Handle minor key synonyms if model used e.g. "ai_prompt" or "farsi"
        if not prompt_val:
            prompt_val = _get_ci(parsed_dict, "ai_prompt")
        if "persian" in requested and not persian_val:
            persian_val = _get_ci(parsed_dict, "farsi")
        if "english" in requested and not english_val:
            english_val = _get_ci(parsed_dict, "english_translation")

        missing: list[str] = []
        for key in requested:
            val = {"prompt": prompt_val, "persian": persian_val, "english": english_val}[key]
            if not val:
                missing.append(key)

        if prompt_val or persian_val or english_val:
            warning = ""
            if missing:
                warning = f"Model omitted requested field(s): {', '.join(missing)}."
            return ConversionResult(
                prompt=prompt_val,
                persian=persian_val,
                english=english_val,
                requested_outputs=requested,
                raw_fallback=False,
                warning=warning,
                finish_reason=finish_reason,
            )

    # 2. Try === SECTION === delimiter fallback
    delim_matches = re.split(r"(?im)^===\s*(PROMPT|PERSIAN|ENGLISH)\s*===\s*$", cleaned)
    if len(delim_matches) >= 3:
        sections: dict[str, str] = {}
        for idx in range(1, len(delim_matches) - 1, 2):
            sections[delim_matches[idx].lower()] = delim_matches[idx + 1].strip()
        prompt_val = sections.get("prompt", "")
        persian_val = sections.get("persian", "") if "persian" in requested else ""
        english_val = sections.get("english", "") if "english" in requested else ""
        if prompt_val or persian_val or english_val:
            missing = [k for k in requested if not sections.get(k)]
            return ConversionResult(
                prompt=prompt_val,
                persian=persian_val,
                english=english_val,
                requested_outputs=requested,
                raw_fallback=not prompt_val,
                warning=f"Model omitted section(s): {', '.join(missing)}." if missing else "",
                finish_reason=finish_reason,
            )

    # 3. Graceful raw text fallback (preserves output instead of failing)
    return ConversionResult(
        prompt=cleaned,
        persian="",
        english="",
        requested_outputs=requested,
        raw_fallback=True,
        warning="Model did not return valid JSON — showing raw text in AI Prompt box.",
        finish_reason=finish_reason,
    )


# ---------------------------------------------------------------------------
# Logging & Sanitization
# ---------------------------------------------------------------------------

def setup_logging(log_file: Path | None = None) -> Path:
    """Configure rotating file logging (0600 permissions on POSIX)."""
    target = Path(log_file) if log_file is not None else LOG_FILE
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if sys.platform != "win32":
            try:
                os.chmod(target.parent, 0o700)
            except OSError:
                pass
        handler = logging.handlers.RotatingFileHandler(
            target,
            maxBytes=512 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.setLevel(logging.INFO)
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.propagate = False
        if sys.platform != "win32":
            try:
                os.chmod(target, 0o600)
            except OSError:
                pass
    except OSError:
        logger.addHandler(logging.NullHandler())
    return target


def sanitize_text(text: str, secret: str = "") -> str:
    """Redact API keys and Bearer tokens from logs and debug output."""
    cleaned = str(text or "")
    if secret and secret.strip():
        cleaned = cleaned.replace(secret.strip(), "[REDACTED]")
    cleaned = re.sub(
        r"(?i)(Bearer\s+)[A-Za-z0-9._\-+/=]{4,}",
        r"\1[REDACTED]",
        cleaned,
    )
    cleaned = re.sub(
        r'(?i)("?(?:api[_-]?key|authorization|x-api-key)"?\s*[:=]\s*"?)([^",\s}\]]+)',
        r"\1[REDACTED]",
        cleaned,
    )
    return cleaned


class DebugTracker:
    """Keeps recent sanitized error diagnostics in memory for 'Copy debug info'."""

    def __init__(self, max_entries: int = 8) -> None:
        self._max_entries = max_entries
        self._entries: list[str] = []

    def record(self, kind: str, message: str, secret: str = "") -> str:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        safe = sanitize_text(message, secret)
        entry = f"[{ts}] {kind}: {safe}"
        self._entries.append(entry)
        if len(self._entries) > self._max_entries:
            self._entries = self._entries[-self._max_entries :]
        logger.error("%s: %s", kind, safe)
        return entry

    @property
    def last_error(self) -> str:
        return self._entries[-1] if self._entries else "None recorded in this session."

    @property
    def recent_errors(self) -> list[str]:
        return list(self._entries)


# ---------------------------------------------------------------------------
# Configuration & Provider Profile Persistence
# ---------------------------------------------------------------------------

def infer_profile_name(base_url: str) -> str:
    """Infer a friendly provider name from a base URL (used during migration)."""
    low = (base_url or "").lower()
    if "generativelanguage.googleapis.com" in low:
        return "Google Gemini"
    if "openrouter.ai" in low:
        return "OpenRouter"
    if "api.groq.com" in low:
        return "Groq"
    if "api.openai.com" in low:
        return "OpenAI"
    if ":11434" in low or "ollama" in low:
        return "Ollama"
    if ":1234" in low or "lmstudio" in low:
        return "LM Studio"
    return "Default Profile"


def _clamp_timeout(value: object, default: int = DEFAULT_READ_TIMEOUT) -> int:
    try:
        parsed = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return max(5, min(600, parsed))


def _write_atomic(path: Path, content: str) -> bool:
    """Atomically write `content` with 0600 permissions on POSIX."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + f".tmp.{os.getpid()}.{threading.get_ident()}")
    used_fallback_chmod = False
    try:
        if sys.platform != "win32":
            fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                os.chmod(tmp_path, 0o600)
            except OSError:
                pass
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(content)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, path)
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        else:
            tmp_path.write_text(content, encoding="utf-8")
            os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return used_fallback_chmod


@dataclass
class ProfileConfig:
    """Single OpenAI-compatible API provider profile."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = "OpenAI"
    base_url: str = DEFAULT_BASE_URL
    api_key: str = ""
    model: str = DEFAULT_MODEL
    timeout: int = DEFAULT_READ_TIMEOUT
    proxy: str = ""
    disable_thinking: bool = False
    use_stream: bool = False
    use_json_mode: bool = True

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ProfileConfig:
        return cls(
            id=str(raw.get("id") or uuid.uuid4().hex[:12]),
            name=str(raw.get("name") or "Default Profile").strip() or "Default Profile",
            base_url=str(raw.get("base_url") or DEFAULT_BASE_URL).strip(),
            api_key=str(raw.get("api_key") or ""),
            model=str(raw.get("model") or DEFAULT_MODEL).strip(),
            timeout=_clamp_timeout(raw.get("timeout", DEFAULT_READ_TIMEOUT)),
            proxy=str(raw.get("proxy") or "").strip(),
            disable_thinking=bool(raw.get("disable_thinking", False)),
            use_stream=bool(raw.get("use_stream", False)),
            use_json_mode=bool(raw.get("use_json_mode", True)),
        )


@dataclass
class AppConfig:
    """Persistent cross-platform application settings."""

    version: int = 2
    active_profile_id: str = ""
    profiles: list[ProfileConfig] = field(default_factory=lambda: [ProfileConfig()])
    # Output toggles: Prompt is ALWAYS generated; Persian & English are optional.
    enable_persian_output: bool = False
    enable_english_output: bool = False
    always_on_top: bool = False
    shortcut: str = "<Primary><Alt>p" if sys.platform != "win32" else "Ctrl+Alt+P"
    shortcut_applied: str = ""
    autostart: bool = False
    accent_color: str = "#8b5cf6"
    surface_opacity: float = 0.86
    window_width: int = DEFAULT_WINDOW_WIDTH
    window_height: int = DEFAULT_EXPANDED_HEIGHT

    @property
    def enabled_outputs(self) -> tuple[str, ...]:
        """Return active output keys in display order. Prompt is always enabled."""
        outputs = ["prompt"]
        if self.enable_persian_output:
            outputs.append("persian")
        if self.enable_english_output:
            outputs.append("english")
        return tuple(outputs)

    @property
    def active_profile(self) -> ProfileConfig:
        for prof in self.profiles:
            if prof.id == self.active_profile_id:
                return prof
        if self.profiles:
            self.active_profile_id = self.profiles[0].id
            return self.profiles[0]
        prof = ProfileConfig()
        self.profiles = [prof]
        self.active_profile_id = prof.id
        return prof

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> AppConfig:
        profiles_raw = raw.get("profiles")
        profiles: list[ProfileConfig] = []
        if isinstance(profiles_raw, list):
            for item in profiles_raw:
                if isinstance(item, dict):
                    profiles.append(ProfileConfig.from_dict(item))
        if not profiles:
            profiles = [ProfileConfig()]

        active_id = str(raw.get("active_profile_id") or "")
        if not any(p.id == active_id for p in profiles):
            active_id = profiles[0].id

        default_sc = "<Primary><Alt>p" if sys.platform != "win32" else "Ctrl+Alt+P"
        return cls(
            version=int(raw.get("version", 2) or 2),
            active_profile_id=active_id,
            profiles=profiles,
            enable_persian_output=bool(raw.get("enable_persian_output", False)),
            enable_english_output=bool(raw.get("enable_english_output", False)),
            always_on_top=bool(raw.get("always_on_top", False)),
            shortcut=str(raw.get("shortcut", default_sc) or "").strip(),
            shortcut_applied=str(raw.get("shortcut_applied", "") or "").strip(),
            autostart=bool(raw.get("autostart", False)),
            accent_color=str(raw.get("accent_color", "#8b5cf6") or "#8b5cf6"),
            surface_opacity=max(0.55, min(0.98, float(raw.get("surface_opacity", 0.86) or 0.86))),
            window_width=max(MIN_WINDOW_WIDTH, int(raw.get("window_width", DEFAULT_WINDOW_WIDTH) or DEFAULT_WINDOW_WIDTH)),
            window_height=max(MIN_WINDOW_HEIGHT, int(raw.get("window_height", DEFAULT_EXPANDED_HEIGHT) or DEFAULT_EXPANDED_HEIGHT)),
        )


class Config:
    """Loads, migrates (v1/v2 + legacy finglish-helper), and persists AppConfig."""

    def __init__(
        self,
        config_dir: Path | None = None,
        legacy_config_dir: Path | None = None,
    ) -> None:
        self.config_dir = Path(config_dir) if config_dir is not None else CONFIG_DIR
        if legacy_config_dir is not None:
            self.legacy_config_dir = Path(legacy_config_dir)
        elif config_dir is not None:
            self.legacy_config_dir = self.config_dir
        else:
            self.legacy_config_dir = LEGACY_CONFIG_DIR
        self.config_file = self.config_dir / "config.json"
        self.data = AppConfig()
        self.needs_save = False

    def _find_existing_config(self) -> Path | None:
        if self.config_file.exists():
            return self.config_file
        legacy_file = self.legacy_config_dir / "config.json"
        if legacy_file.exists():
            return legacy_file
        return None

    def load(self) -> AppConfig:
        target = self._find_existing_config()
        if target is None:
            self.data = AppConfig()
            self.needs_save = False
            return self.data

        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to read config %s (%s); using defaults.", target, exc)
            self.data = AppConfig()
            self.needs_save = False
            return self.data

        if not isinstance(raw, dict):
            self.data = AppConfig()
            self.needs_save = False
            return self.data

        # Migrate v1 flat config -> v2 multi-profile schema
        migrated = False
        if "profiles" not in raw and ("base_url" in raw or "model" in raw or "api_key" in raw):
            base_url = str(raw.get("base_url") or DEFAULT_BASE_URL).strip()
            prof = ProfileConfig(
                id=uuid.uuid4().hex[:12],
                name=infer_profile_name(base_url),
                base_url=base_url,
                api_key=str(raw.get("api_key") or ""),
                model=str(raw.get("model") or DEFAULT_MODEL).strip(),
                timeout=_clamp_timeout(raw.get("timeout", DEFAULT_READ_TIMEOUT)),
                proxy=str(raw.get("proxy") or "").strip(),
            )
            raw = {
                "version": 2,
                "active_profile_id": prof.id,
                "profiles": [asdict(prof)],
                "enable_persian_output": False,
                "enable_english_output": False,
                "always_on_top": bool(raw.get("always_on_top", False)),
                "shortcut": str(raw.get("shortcut") or ""),
            }
            migrated = True

        self.data = AppConfig.from_dict(raw)
        # If we imported from legacy finglish-helper directory, mark for save to new path.
        self.needs_save = migrated or (target != self.config_file)
        return self.data

    def save(self) -> bool:
        payload = json.dumps(asdict(self.data), indent=2, ensure_ascii=False) + "\n"
        _write_atomic(self.config_file, payload)
        self.needs_save = False
        return True

    def set_shortcut(self, accel: str, applied: str | None = None) -> None:
        self.data.shortcut = accel.strip()
        if applied is not None:
            self.data.shortcut_applied = applied.strip()
        self.save()

    @property
    def active_profile(self) -> ProfileConfig:
        return self.data.active_profile

    @property
    def profiles(self) -> list[ProfileConfig]:
        return self.data.profiles

    @property
    def always_on_top(self) -> bool:
        return self.data.always_on_top

    @property
    def shortcut(self) -> str:
        return self.data.shortcut

    @property
    def shortcut_applied(self) -> str:
        return self.data.shortcut_applied

    @property
    def enabled_outputs(self) -> tuple[str, ...]:
        return self.data.enabled_outputs

    def set_outputs(self, *, persian: bool, english: bool) -> None:
        self.data.enable_persian_output = bool(persian)
        self.data.enable_english_output = bool(english)
        self.save()

    def set_autostart(self, enabled: bool) -> None:
        self.data.autostart = bool(enabled)
        self.save()


# ---------------------------------------------------------------------------
# Diagnostics & Platform Helpers
# ---------------------------------------------------------------------------

def has_socks_support() -> bool:
    """Return True if requests can use socks4/5 proxies (PySocks installed)."""
    try:
        import socks  # noqa: F401

        return True
    except ImportError:
        return False


def is_local_url(base_url: str) -> bool:
    try:
        host = (urlparse(base_url).hostname or "").lower()
    except ValueError:
        return False
    return host in ("localhost", "127.0.0.1", "::1", "0.0.0.0")


def build_debug_info(
    config: Config,
    tracker: DebugTracker,
    log_file: Path | None = None,
    ui_backend: str = "",
) -> str:
    """Build a sanitized diagnostic report safe to copy into bug reports."""
    active = config.active_profile
    session_type = os.environ.get("XDG_SESSION_TYPE", "unknown")
    lines = [
        f"{APP_NAME} v{APP_VERSION}",
        f"OS: {platform.system()} {platform.release()} ({platform.machine()})",
        f"Python: {platform.python_version()} ({sys.executable})",
        f"UI: {ui_backend or 'PyQt6'} | XDG_SESSION_TYPE={session_type}",
        f"Outputs: {', '.join(config.data.enabled_outputs)}",
        f"Always-on-top: {config.data.always_on_top} | Autostart: {config.data.autostart}",
        f"Shortcut: {config.data.shortcut or '(disabled)'}",
        f"PySocks installed: {has_socks_support()}",
        (
            f"Active profile: {active.name} | base_url={active.base_url} | "
            f"model={active.model} | timeout={active.timeout}s | "
            f"proxy={'set' if active.proxy else 'none'} | "
            f"disable_thinking={active.disable_thinking} | "
            f"stream={active.use_stream} | json_mode={active.use_json_mode} | "
            f"api_key={'set' if active.api_key else 'empty'}"
        ),
        "--- Last Error ---",
        tracker.last_error,
    ]

    target_log = Path(log_file) if log_file is not None else LOG_FILE
    if target_log.exists():
        try:
            tail = target_log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:]
            if tail:
                lines.append("--- Recent Log Tail (sanitized) ---")
                secret = active.api_key
                for line in tail:
                    lines.append(sanitize_text(line, secret))
        except OSError:
            pass

    return sanitize_text("\n".join(lines), active.api_key)


# ---------------------------------------------------------------------------
# Global Shortcut Management (GNOME gsettings + cross-platform parsing)
# ---------------------------------------------------------------------------

_MOD_ORDER = {
    "<Primary>": 0,
    "<Control>": 0,
    "<Ctrl>": 0,
    "<Alt>": 1,
    "<Shift>": 2,
    "<Super>": 3,
    "<Meta>": 4,
}

_MOD_DISPLAY = {
    "<Primary>": "Ctrl",
    "<Control>": "Ctrl",
    "<Ctrl>": "Ctrl",
    "<Alt>": "Alt",
    "<Shift>": "Shift",
    "<Super>": "Super",
    "<Meta>": "Super",
}


def canonicalize_accelerator(accel: str) -> str:
    """Normalize accelerator strings ('<Primary><Alt>f', 'Ctrl+Alt+F') for comparison."""
    raw = (accel or "").strip()
    if not raw:
        return ""
    if "<" in raw and ">" in raw:
        tokens = re.findall(r"<[^>]+>|[^<>]+", raw)
    else:
        tokens = [t.strip() for t in re.split(r"[+\s]+", raw) if t.strip()]

    mods: set[str] = set()
    keys: list[str] = []
    for tok in tokens:
        low = tok.lower()
        if low in ("<control>", "<ctrl>", "<primary>", "ctrl", "control", "primary", "cmd", "command"):
            mods.add("<Control>")
        elif low in ("<alt>", "alt", "option"):
            mods.add("<Alt>")
        elif low in ("<shift>", "shift"):
            mods.add("<Shift>")
        elif low in ("<super>", "<meta>", "super", "meta", "win", "windows"):
            mods.add("<Super>")
        else:
            keys.append(tok)
    ordered_mods = sorted(mods, key=lambda m: _MOD_ORDER.get(m, 99))
    key_part = "".join(keys).lower()
    return "".join(ordered_mods) + key_part


def format_accelerator_label(accel: str) -> str:
    """Convert '<Primary><Alt>p' or 'Ctrl+Alt+P' into a readable label like 'Ctrl+Alt+P'."""
    raw = (accel or "").strip()
    if not raw:
        return "Disabled"
    if "<" in raw and ">" in raw:
        tokens = re.findall(r"<[^>]+>|[^<>]+", raw)
        parts = [_MOD_DISPLAY.get(t, t.strip("<>")) for t in tokens]
    else:
        parts = [t.strip() for t in re.split(r"[+\s]+", raw) if t.strip()]
        parts = [_MOD_DISPLAY.get(f"<{p}>", p) for p in parts]
    if parts:
        parts[-1] = parts[-1].upper() if len(parts[-1]) == 1 else parts[-1]
    return "+".join(parts)


def _parse_gsettings_list(raw_stdout: str) -> list[str]:
    """Parse output from `gsettings get ... custom-keybindings` safely."""
    text = raw_stdout.strip()
    if not text or text in ("@as []", "[]"):
        return []
    if text.startswith("@as"):
        text = text[3:].strip()
    try:
        parsed = ast.literal_eval(text)
        if isinstance(parsed, (list, tuple)):
            return [str(x) for x in parsed if str(x).strip()]
    except (ValueError, SyntaxError):
        pass
    return []


class ShortcutManager:
    """Applies and checks GNOME custom global shortcuts via gsettings (Linux)."""

    def __init__(
        self,
        custom_path: str = GNOME_SHORTCUT_PATH,
        launch_cmd_override: str | None = None,
    ) -> None:
        self.schema_media = "org.gnome.settings-daemon.plugins.media-keys"
        self.schema_custom = (
            "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
        )
        self.custom_path = custom_path
        self._launch_cmd_override = launch_cmd_override

    @staticmethod
    def is_supported() -> bool:
        return sys.platform.startswith("linux")

    def _run_gsettings(self, args: list[str]) -> tuple[bool, str]:
        try:
            proc = subprocess.run(
                ["gsettings", *args],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except FileNotFoundError:
            return False, "`gsettings` command not found (GNOME/GLib not installed)."
        except subprocess.TimeoutExpired:
            return False, "`gsettings` timed out while updating GNOME shortcuts."
        except OSError as exc:
            return False, f"Failed to run `gsettings`: {exc}"

        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "Unknown gsettings error").strip()
            return False, f"gsettings error: {err}"
        return True, proc.stdout.strip()

    def build_launch_command(self) -> str:
        """Build a shell-safe launch command for both frozen binaries and source runs."""
        if self._launch_cmd_override:
            return self._launch_cmd_override
        if getattr(sys, "frozen", False):
            return shlex.quote(os.path.abspath(sys.executable))

        entry = Path(__file__).resolve().parent / "prompt_helper.py"
        if not entry.exists():
            entry = Path(__file__).resolve().parent / "finglish.py"
        python_bin = sys.executable or "/usr/bin/python3"
        if os.path.exists("/usr/bin/python3") and "/usr/bin/python3" not in python_bin:
            python_bin = "/usr/bin/python3"
        return f"{shlex.quote(python_bin)} {shlex.quote(str(entry))}"

    def find_conflict(self, accel: str) -> str | None:
        """Check if another GNOME shortcut already uses `accel`."""
        if not self.is_supported():
            return None
        canon = canonicalize_accelerator(accel)
        if not canon:
            return None

        ok, out = self._run_gsettings(["get", self.schema_media, "custom-keybindings"])
        if ok:
            for path in _parse_gsettings_list(out):
                if path.rstrip("/") == self.custom_path.rstrip("/"):
                    continue
                ok_b, binding = self._run_gsettings(
                    ["get", f"{self.schema_custom}:{path}", "binding"]
                )
                if not ok_b:
                    continue
                b_clean = binding.strip().strip("'\"")
                if canonicalize_accelerator(b_clean) == canon:
                    ok_n, name = self._run_gsettings(
                        ["get", f"{self.schema_custom}:{path}", "name"]
                    )
                    label = name.strip().strip("'\"") if ok_n and name.strip() else path
                    return f"Conflict: already assigned to custom shortcut '{label}'."

        # Built-in GNOME schemas via gsettings list-recursively (no gi dependency needed).
        for schema_id in (
            self.schema_media,
            "org.gnome.desktop.wm.keybindings",
            "org.gnome.shell.keybindings",
        ):
            ok_s, out_s = self._run_gsettings(["list-recursively", schema_id])
            if not ok_s:
                continue
            for line in out_s.splitlines():
                parts = line.strip().split(None, 2)
                if len(parts) < 3:
                    continue
                _sch, key, val_raw = parts
                if key == "custom-keybindings":
                    continue
                for match in re.findall(r"'([^']+)'", val_raw):
                    if canonicalize_accelerator(match) == canon:
                        return f"Conflict: already used by GNOME '{schema_id} → {key}'."
        return None

    def apply(self, accel: str) -> tuple[bool, str]:
        """Merge our custom keybinding into GNOME without touching other shortcuts."""
        if not self.is_supported():
            return False, "GNOME global shortcuts are only supported on Linux."

        clean = accel.strip()
        ok, out = self._run_gsettings(["get", self.schema_media, "custom-keybindings"])
        if not ok:
            return False, out

        paths = _parse_gsettings_list(out)
        path_norm = self.custom_path.rstrip("/")

        if not clean:
            merged = [p for p in paths if p.rstrip("/") != path_norm]
            if len(merged) != len(paths):
                list_str = "[" + ", ".join(repr(p) for p in merged) + "]"
                ok_set, msg = self._run_gsettings(
                    ["set", self.schema_media, "custom-keybindings", list_str]
                )
                if not ok_set:
                    return False, msg
            return True, "Global shortcut cleared."

        merged = list(paths)
        if not any(p.rstrip("/") == path_norm for p in merged):
            merged.append(self.custom_path)

        list_str = "[" + ", ".join(repr(p) for p in merged) + "]"
        ok_list, msg_list = self._run_gsettings(
            ["set", self.schema_media, "custom-keybindings", list_str]
        )
        if not ok_list:
            return False, msg_list

        schema_with_path = f"{self.schema_custom}:{self.custom_path}"
        for key, value in (
            ("name", APP_NAME),
            ("command", self.build_launch_command()),
            ("binding", clean),
        ):
            ok_k, msg_k = self._run_gsettings(["set", schema_with_path, key, value])
            if not ok_k:
                return False, msg_k

        return True, f"Shortcut set to {format_accelerator_label(clean)}."


# ---------------------------------------------------------------------------
# OS Autostart (Linux XDG + Windows Startup Folder)
# ---------------------------------------------------------------------------

class AutostartManager:
    """Cross-platform launch-on-login helper (Linux XDG + Windows Startup)."""

    def __init__(self, launch_cmd_override: str | None = None) -> None:
        self._launch_cmd_override = launch_cmd_override

    def _launch_command(self) -> str:
        if self._launch_cmd_override:
            return self._launch_cmd_override
        if getattr(sys, "frozen", False):
            return shlex.quote(os.path.abspath(sys.executable))
        entry = Path(__file__).resolve().parent / "prompt_helper.py"
        if not entry.exists():
            entry = Path(__file__).resolve().parent / "finglish.py"
        python_bin = sys.executable or "/usr/bin/python3"
        if sys.platform != "win32" and os.path.exists("/usr/bin/python3") and "/usr/bin/python3" not in python_bin:
            python_bin = "/usr/bin/python3"
        return f"{shlex.quote(python_bin)} {shlex.quote(str(entry))}"

    @property
    def target_path(self) -> Path:
        if sys.platform == "win32":
            startup = Path(
                os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")
            ) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
            return startup / f"{APP_NAME}.cmd"
        xdg_autostart = Path(
            os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
        ) / "autostart"
        return xdg_autostart / f"{APP_SLUG}.desktop"

    def is_enabled(self) -> bool:
        return self.target_path.exists()

    def set_enabled(self, enabled: bool) -> tuple[bool, str]:
        target = self.target_path
        try:
            if enabled:
                target.parent.mkdir(parents=True, exist_ok=True)
                if sys.platform == "win32":
                    exe = os.path.abspath(sys.executable) if getattr(sys, "frozen", False) else sys.executable
                    script = "" if getattr(sys, "frozen", False) else f' "{Path(__file__).resolve().parent / "prompt_helper.py"}"'
                    content = f'@echo off\r\nstart "" "{exe}"{script} --minimized\r\n'
                else:
                    content = (
                        "[Desktop Entry]\n"
                        "Type=Application\n"
                        f"Name={APP_NAME}\n"
                        "Comment=Multilingual AI prompt optimizer and translator\n"
                        f"Exec={self._launch_command()} --minimized\n"
                        "Terminal=false\n"
                        "X-GNOME-Autostart-enabled=true\n"
                    )
                target.write_text(content, encoding="utf-8")
                return True, "Launch on login enabled."
            if target.exists():
                target.unlink()
            return True, "Launch on login disabled."
        except OSError as exc:
            return False, f"Could not update autostart entry: {exc}"


# ---------------------------------------------------------------------------
# Single-Instance IPC (Cross-Platform Local Socket)
# ---------------------------------------------------------------------------

def single_instance_server_name() -> str:
    return f"{APP_SLUG}-instance-v2"


# ---------------------------------------------------------------------------
# API Client, Model Fetching, Streaming, Retries & Parsing
# ---------------------------------------------------------------------------

class APIError(Exception):
    """Structured API error with retry metadata."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        retry_after: float | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable
        self.retry_after = retry_after
        self.status_code = status_code


def normalize_chat_endpoint(base_url: str) -> str:
    clean = (base_url or "").strip().rstrip("/")
    if not clean:
        raise APIError("Base URL is empty. Open Settings and enter an API endpoint.", retryable=False)
    if clean.endswith("/chat/completions"):
        return clean
    return f"{clean}/chat/completions"


def normalize_models_endpoint(base_url: str) -> str:
    clean = (base_url or "").strip().rstrip("/")
    if not clean:
        raise APIError("Base URL is empty.", retryable=False)
    if clean.endswith("/chat/completions"):
        clean = clean[: -len("/chat/completions")]
    return f"{clean}/models"


def _build_headers(api_key: str) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    clean_key = (api_key or "").strip()
    if clean_key:
        headers["Authorization"] = f"Bearer {clean_key}"
    return headers


def _build_proxies(proxy: str) -> dict[str, str] | None:
    clean = (proxy or "").strip()
    if not clean:
        return None
    return {"http": clean, "https": clean}


def _parse_retry_after(resp: requests.Response) -> float | None:
    raw = (resp.headers.get("Retry-After") or "").strip()
    if not raw:
        return None
    try:
        return max(0.5, min(30.0, float(raw)))
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = (dt - datetime.now(timezone.utc)).total_seconds()
        return max(0.5, min(30.0, delta))
    except Exception:
        return None


def _error_detail_from_response(resp: requests.Response) -> str:
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict):
                msg = err.get("message") or err.get("status")
                if msg:
                    return str(msg)
            elif isinstance(err, str) and err.strip():
                return err.strip()
            msg = payload.get("message") or payload.get("detail")
            if msg:
                return str(msg)
    except ValueError:
        pass
    snippet = " ".join((resp.text or "").strip().split())
    return snippet[:200] if snippet else ""


def _format_http_error(resp: requests.Response, base_url: str = "") -> APIError:
    status = resp.status_code
    detail = _error_detail_from_response(resp)
    suffix = f" — {detail}" if detail else ""

    if status == 401:
        return APIError(f"Invalid API key (HTTP 401). Check your API key in Settings.{suffix}", retryable=False, status_code=status)
    if status == 403:
        return APIError(f"Access forbidden (HTTP 403). Your key may lack permission or region access.{suffix}", retryable=False, status_code=status)
    if status == 404:
        return APIError(f"Wrong Base URL or model not found (HTTP 404). Verify them in Settings.{suffix}", retryable=False, status_code=status)
    if status in (400, 422):
        return APIError(f"Bad request (HTTP {status}). Check Model name and options in Settings.{suffix}", retryable=False, status_code=status)
    if status == 429:
        retry_after = _parse_retry_after(resp)
        wait_hint = f" Retry after ~{int(round(retry_after))}s." if retry_after else ""
        return APIError(f"Rate limit or quota exceeded (HTTP 429).{wait_hint}{suffix}", retryable=True, retry_after=retry_after, status_code=status)
    if 500 <= status < 600:
        return APIError(f"Provider server error (HTTP {status}). Try again shortly.{suffix}", retryable=True, status_code=status)
    return APIError(f"API request failed (HTTP {status}).{suffix}", retryable=False, status_code=status)


def _format_network_error(
    exc: requests.exceptions.RequestException,
    base_url: str,
    read_timeout: int,
) -> APIError:
    msg = str(exc)
    local = is_local_url(base_url)

    if isinstance(exc, requests.exceptions.InvalidURL):
        return APIError(f"Invalid Base URL: '{base_url}'. Check Settings.", retryable=False)
    if isinstance(exc, requests.exceptions.ProxyError):
        if "socks" in msg.lower() and ("missing dependencies" in msg.lower() or "pysocks" in msg.lower()):
            return APIError("SOCKS proxy requires PySocks (`pip install pysocks`).", retryable=False)
        return APIError(f"Proxy connection failed. Check your VPN/proxy setting in Settings. ({msg})", retryable=True)
    if isinstance(exc, requests.exceptions.SSLError):
        return APIError("TLS/SSL certificate error. Check the Base URL, system clock, or VPN/proxy.", retryable=False)
    if isinstance(exc, requests.exceptions.Timeout):
        return APIError(
            f"Request timed out after {read_timeout}s. Try a faster model, increase Timeout in Settings, or enable 'Disable thinking'.",
            retryable=True,
        )
    if isinstance(exc, requests.exceptions.ConnectionError):
        low = msg.lower()
        if any(tok in low for tok in ("name or service not known", "nodename nor servname", "temporary failure in name resolution", "nameresolutionerror", "getaddrinfo failed")):
            return APIError("DNS lookup failed. Check your internet connection, Base URL, or VPN/proxy.", retryable=True)
        if "connection refused" in low and local:
            return APIError(f"Connection refused on {base_url}. Is your local server running?", retryable=True)
        if "connection refused" in low:
            return APIError(f"Connection refused by {base_url}. Check the port/URL or your VPN/proxy.", retryable=True)
        return APIError(f"Network connection error. Check your internet, VPN/proxy, or Base URL. ({msg[:140]})", retryable=True)
    return APIError(f"Network error: {msg}", retryable=False)


def _strip_markdown_fences(text: str) -> str:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        first_newline = cleaned.find("\n")
        cleaned = cleaned[first_newline + 1 :] if first_newline != -1 else cleaned[3:]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
        cleaned = cleaned.strip()
    if "```" in cleaned:
        parts = cleaned.split("```")
        if len(parts) >= 3:
            candidate = parts[1]
            if candidate.lower().startswith("json"):
                candidate = candidate[4:]
            cleaned = candidate.strip()
    return cleaned


def _extract_json_dict(text: str) -> dict[str, Any] | None:
    cleaned = _strip_markdown_fences(text)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    pos = cleaned.find("{")
    while pos != -1:
        try:
            obj, _ = decoder.raw_decode(cleaned, pos)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
        pos = cleaned.find("{", pos + 1)
    return None


def _extract_content_from_json_response(data: dict[str, Any]) -> tuple[str, str]:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise APIError("The API returned an unexpected response with no choices.")
    first = choices[0] if isinstance(choices[0], dict) else {}
    message = first.get("message") if isinstance(first.get("message"), dict) else {}
    content = message.get("content")
    finish_reason = str(first.get("finish_reason") or "")

    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )

    if content is None or not str(content).strip():
        refusal = message.get("refusal")
        if refusal:
            raise APIError(f"The model declined the request: {refusal}")
        if finish_reason:
            raise APIError(
                f"The model returned empty content (finish_reason: {finish_reason}). "
                "If this is a thinking model, try enabling 'Disable thinking' in Settings."
            )
        raise APIError("The model returned an empty response.")

    return str(content), finish_reason


def _parse_sse_response(
    resp: requests.Response,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[int], None] | None = None,
) -> tuple[str, str]:
    """Consume an OpenAI-compatible SSE stream decoding raw bytes strictly as UTF-8."""
    chunks: list[str] = []
    finish_reason = ""
    for raw_bytes in resp.iter_lines(decode_unicode=False):
        if cancel_event and cancel_event.is_set():
            resp.close()
            raise APIError("Cancelled.", retryable=False)
        if not raw_bytes:
            continue
        line = raw_bytes.decode("utf-8", errors="replace").strip() if isinstance(raw_bytes, bytes) else str(raw_bytes).strip()
        if not line or line.startswith(":") or not line.startswith("data:"):
            continue
        data_str = line[5:].strip()
        if data_str == "[DONE]":
            break
        try:
            event = json.loads(data_str)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("error"):
            err = event["error"]
            msg = err.get("message") if isinstance(err, dict) else str(err)
            raise APIError(f"Stream error from provider: {msg}", retryable=False)
        choices = event.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            if choices[0].get("finish_reason"):
                finish_reason = str(choices[0]["finish_reason"])
            delta = choices[0].get("delta")
            if isinstance(delta, dict):
                piece = delta.get("content")
                if isinstance(piece, str):
                    chunks.append(piece)
                    if on_progress:
                        on_progress(sum(len(c) for c in chunks))
    return "".join(chunks), finish_reason


def _post_with_retries_and_fallbacks(
    *,
    profile: ProfileConfig,
    messages: list[dict[str, str]],
    temperature: float = 0.25,
    max_tokens: int | None = None,
    use_json_mode: bool = True,
    cancel_event: threading.Event | None = None,
    debug_tracker: DebugTracker | None = None,
    on_progress: Callable[[int], None] | None = None,
) -> tuple[str, list[str], str]:
    """POST chat completion with retries, UTF-8 decoding, and no artificial token cap."""
    endpoint = normalize_chat_endpoint(profile.base_url)
    headers = _build_headers(profile.api_key)
    proxies = _build_proxies(profile.proxy)
    timeout_tuple = (DEFAULT_CONNECT_TIMEOUT, _clamp_timeout(profile.timeout))

    base_payload: dict[str, Any] = {
        "model": (profile.model or "").strip(),
        "messages": messages,
        "temperature": temperature,
    }
    if not base_payload["model"]:
        raise APIError("Model name is empty. Open Settings and select or enter a model.")
    if max_tokens is not None and max_tokens > 0:
        base_payload["max_tokens"] = max_tokens

    use_stream = bool(profile.use_stream)
    json_mode = bool(use_json_mode and profile.use_json_mode)
    fallbacks: list[str] = []

    attempt = 0
    max_attempts = 3

    with requests.Session() as session:
        if proxies:
            session.proxies.update(proxies)

        while attempt < max_attempts:
            if cancel_event and cancel_event.is_set():
                raise APIError("Cancelled.", retryable=False)
            attempt += 1

            payload = dict(base_payload)
            if use_stream:
                payload["stream"] = True
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
            if profile.disable_thinking:
                payload["reasoning_effort"] = "low"

            try:
                resp = session.post(
                    endpoint,
                    headers=headers,
                    json=payload,
                    timeout=timeout_tuple,
                    stream=use_stream,
                )
            except requests.exceptions.RequestException as exc:
                err = _format_network_error(exc, profile.base_url, profile.timeout)
                if debug_tracker:
                    debug_tracker.record("NetworkError", f"{endpoint} ({payload['model']}): {err.message}", profile.api_key)
                if err.retryable and attempt < max_attempts:
                    time.sleep(min(4.0, 1.5 * attempt))
                    continue
                raise err from exc

            # Provider parameter fallback on HTTP 400/422
            if resp.status_code in (400, 422):
                switched = False
                if json_mode:
                    json_mode = False
                    fallbacks.append("disabled response_format json_object")
                    switched = True
                elif use_stream:
                    use_stream = False
                    fallbacks.append("disabled streaming")
                    switched = True
                if switched:
                    resp.close()
                    attempt -= 1
                    continue

            if resp.status_code >= 400:
                err = _format_http_error(resp, profile.base_url)
                resp.close()
                if debug_tracker:
                    debug_tracker.record("HTTPError", f"{endpoint} ({payload['model']}): {err.message}", profile.api_key)
                if err.retryable and attempt < max_attempts:
                    time.sleep(err.retry_after if err.retry_after else min(4.0, 1.5 * attempt))
                    continue
                raise err

            # Decode response strictly as UTF-8 (fixes ISO-8859-1 mojibake when charset is omitted)
            if use_stream and "text/event-stream" in (resp.headers.get("Content-Type") or "").lower():
                content, finish_reason = _parse_sse_response(
                    resp,
                    cancel_event=cancel_event,
                    on_progress=on_progress,
                )
                resp.close()
                if not content.strip():
                    raise APIError(
                        f"The model returned empty content (finish_reason: {finish_reason or 'empty'}). "
                        "If this is a thinking model, try enabling 'Disable thinking' in Settings."
                    )
                return content, fallbacks, finish_reason

            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "charset=" not in ctype:
                resp.encoding = "utf-8"
            try:
                data = resp.json()
            except ValueError as exc:
                snippet = " ".join((resp.text or "").strip().split())[:180]
                raise APIError(f"Provider returned non-JSON response: {snippet or exc}") from exc
            finally:
                resp.close()

            content, finish_reason = _extract_content_from_json_response(data)
            return content, fallbacks, finish_reason

        raise APIError("Request failed after retries.")


def request_conversion(
    *,
    profile: ProfileConfig,
    text: str,
    enabled_outputs: tuple[str, ...] | list[str] = ("prompt",),
    cancel_event: threading.Event | None = None,
    debug_tracker: DebugTracker | None = None,
    on_progress: Callable[[int], None] | None = None,
) -> ConversionResult:
    """Convert multilingual user text into the enabled outputs (Prompt always included)."""
    clean_text = (text or "").strip()
    if not clean_text:
        raise APIError("Input text is empty.")

    requested = tuple(k for k in ("prompt", "persian", "english") if k in enabled_outputs)
    if "prompt" not in requested:
        requested = ("prompt",) + requested

    messages = [
        {"role": "system", "content": MULTILINGUAL_SYSTEM_PROMPT},
        {"role": "user", "content": build_user_message(clean_text, requested)},
    ]

    raw_content, _fallbacks, finish_reason = _post_with_retries_and_fallbacks(
        profile=profile,
        messages=messages,
        temperature=0.25,
        max_tokens=None,
        use_json_mode=True,
        cancel_event=cancel_event,
        debug_tracker=debug_tracker,
        on_progress=on_progress,
    )

    result = parse_conversion_response(raw_content, requested, finish_reason=finish_reason)
    if result.raw_fallback:
        # Retry once with explicit plain-text delimiter prompt when JSON mode fails
        fallback_msgs = [
            {"role": "system", "content": build_fallback_system_prompt(requested)},
            {"role": "user", "content": build_user_message(clean_text, requested)},
        ]
        try:
            raw2, _fb2, fr2 = _post_with_retries_and_fallbacks(
                profile=profile,
                messages=fallback_msgs,
                temperature=0.2,
                max_tokens=None,
                use_json_mode=False,
                cancel_event=cancel_event,
                debug_tracker=debug_tracker,
                on_progress=on_progress,
            )
            parsed2 = parse_conversion_response(raw2, requested, finish_reason=fr2)
            if not parsed2.raw_fallback:
                return parsed2
        except APIError:
            pass
    return result


def fetch_available_models(
    profile: ProfileConfig,
    debug_tracker: DebugTracker | None = None,
) -> list[str]:
    """Query GET /models on the active OpenAI-compatible endpoint."""
    endpoint = normalize_models_endpoint(profile.base_url)
    headers = _build_headers(profile.api_key)
    proxies = _build_proxies(profile.proxy)
    try:
        with requests.Session() as session:
            if proxies:
                session.proxies.update(proxies)
            resp = session.get(endpoint, headers=headers, timeout=(DEFAULT_CONNECT_TIMEOUT, 15))
            if resp.status_code >= 400:
                raise _format_http_error(resp, profile.base_url)
            data = resp.json()
    except requests.exceptions.RequestException as exc:
        err = _format_network_error(exc, profile.base_url, 15)
        if debug_tracker:
            debug_tracker.record("ModelListError", err.message, profile.api_key)
        raise err from exc
    except ValueError as exc:
        raise APIError("Could not parse model list from provider.") from exc
    return _parse_models_payload(data)


def _parse_models_payload(data: object) -> list[str]:
    raw_items: list[object] = []
    if isinstance(data, dict):
        if isinstance(data.get("data"), list):
            raw_items = data["data"]
        elif isinstance(data.get("models"), list):
            raw_items = data["models"]
    elif isinstance(data, list):
        raw_items = data

    seen: set[str] = set()
    result: list[str] = []
    for item in raw_items:
        mid = ""
        if isinstance(item, str):
            mid = item.strip()
        elif isinstance(item, dict):
            for key in ("id", "name", "model"):
                val = item.get(key)
                if isinstance(val, str) and val.strip():
                    mid = val.strip()
                    break
        if mid.startswith("models/"):
            mid = mid[len("models/") :]
        if mid and mid not in seen:
            seen.add(mid)
            result.append(mid)
    result.sort(key=lambda s: s.lower())
    return result


def test_api_connection(
    profile: ProfileConfig,
    debug_tracker: DebugTracker | None = None,
) -> tuple[int, list[str]]:
    """Run a minimal live completion request and return (latency_ms, fallbacks)."""
    start = time.perf_counter()
    messages = [
        {"role": "system", "content": 'Reply ONLY with JSON: {"ok":true}'},
        {"role": "user", "content": "ping"},
    ]
    _content, fallbacks, _fr = _post_with_retries_and_fallbacks(
        profile=profile,
        messages=messages,
        max_tokens=None,
        temperature=0.0,
        debug_tracker=debug_tracker,
    )
    elapsed_ms = int(round((time.perf_counter() - start) * 1000))
    return elapsed_ms, fallbacks

