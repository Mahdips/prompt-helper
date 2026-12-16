# Prompt Helper (formerly Finglish Helper)

A lightweight, glass-styled **cross-platform** desktop utility for **Linux** and **Windows** that turns raw text in **any language** into a clear, structured **AI Prompt** — with optional **Persian** and **English** outputs that you can toggle individually in Settings.

## Features

- **Multilingual Input**: Type or paste text in any language (English, Persian/Farsi, Finglish, Arabic, Spanish, French, German, Russian, CJK, or mixed text). No language restriction.
- **Prompt-Only Default**: Clicking **Convert** (or pressing `Ctrl+Enter`) generates only the **AI Prompt** output by default.
- **Individual Output Toggles**: Open **Settings → Outputs** (or the **Outputs** menu in the header) to enable or disable **Persian** and **English** outputs independently.
- **Responsive Glass UI (PyQt6)**:
  - Bounded scrollable input box so long messages never push outputs off-screen.
  - Scrollable output area with bounded cards and explicit RTL alignment for Persian.
  - Frameless draggable header, Always-on-Top **Pin** toggle, system tray icon, and single-instance toggle.
- **Multi-Provider Profiles**: OpenAI, Google Gemini, OpenRouter, Groq, Ollama, LM Studio, or any OpenAI-compatible API endpoint (streaming SSE with strict UTF-8 decoding, JSON mode with fallback, no artificial token cap, optional proxy, disable-thinking option, retries with backoff).
- **Privacy & Security**: API keys are stored locally only (`0600` permissions on Linux), never hardcoded, and redacted from rotating logs and **Copy Sanitized Debug Info**.

## Quick Start (Run from Source)

### Linux (Ubuntu / Debian / Fedora / Arch)
```bash
sudo apt install python3-pyqt6 python3-requests python3-socks   # Ubuntu/Debian
python3 prompt_helper.py
```

### Windows (10 / 11)
```powershell
py -m pip install -r requirements.txt
py prompt_helper.py
```

> Backwards-compatible launcher: `python3 finglish.py` still launches the app and automatically migrates existing settings from `~/.config/finglish-helper/config.json` without modifying or deleting the original file.

## Building Packages

### Linux (Portable Archive + `.deb` Package)
```bash
pip install pyinstaller
bash packaging/linux/build_linux.sh
```
Artifacts are written to `dist/`:
- `dist/PromptHelper-linux-x86_64.tar.gz` — portable standalone bundle (binary + icon + docs)
- `dist/prompt-helper_2.0.0_amd64.deb` — Debian/Ubuntu package installing `/opt/prompt-helper/`, `/usr/bin/prompt-helper`, and a desktop launcher entry

### Windows (Standalone `.exe` Folder + Installer)
Run on Windows (PowerShell):
```powershell
pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
```
Or trigger the **GitHub Actions** workflow (`.github/workflows/release.yml`): push a tag `v*.*.*` (or run it manually) to run tests and build both the Linux and Windows installers automatically attached to a GitHub Release.

## Configuration Paths

- **Linux**: `~/.config/prompt-helper/config.json` (auto-imports `~/.config/finglish-helper/config.json` on first launch)
- **Windows**: `%APPDATA%\Prompt Helper\config.json`

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+Enter` | Convert input text |
| `Esc` | Hide to tray / close |
| `Ctrl+Alt+P` *(configurable, Linux GNOME)* | Global shortcut to toggle the window |

## Running Tests
```bash
QT_QPA_PLATFORM=xcb xvfb-run -a python3 -m unittest discover -s tests -v
```

## License
MIT — see [LICENSE](LICENSE).
