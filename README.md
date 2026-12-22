<p align="right"><a href="README.fa.md">فارسی (Persian)</a></p>

<p align="center">
  <img src="assets/prompt-helper.svg" alt="Prompt Helper logo" width="84" height="84" />
</p>

# Prompt Helper

A lightweight, dark-glass desktop utility for **Linux** and **Windows** that turns rough text in **any language** into a clear, structured **AI Prompt** — defaulting to prompt-only output with optional toggles for **Persian** and **English** outputs.

[![Release](https://img.shields.io/github/v/release/Mahdips/prompt-helper?style=flat-square)](https://github.com/Mahdips/prompt-helper/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/Mahdips/prompt-helper/ci.yml?branch=main&style=flat-square)](https://github.com/Mahdips/prompt-helper/actions/workflows/ci.yml)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg?style=flat-square)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)
![Platform](https://img.shields.io/badge/Platform-Linux%20%7C%20Windows-64748b?style=flat-square)

**[Download Latest Release](https://github.com/Mahdips/prompt-helper/releases/latest)** · **[Changelog](CHANGELOG.md)** · **[Contributing](CONTRIBUTING.md)** · **[Security](SECURITY.md)** · **[فارسی](README.fa.md)**

---

![Prompt Helper expanded view showing multilingual input and Prompt, Persian RTL, and English output cards](docs/assets/screenshot-expanded.png)

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/screenshot-compact.png" alt="Prompt Helper compact Prompt-only default view" width="360" />
      <br /><sub>Compact Prompt-only default view</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/screenshot-settings.png" alt="Prompt Helper Settings dialog with output toggles and themed buttons" width="360" />
      <br /><sub>Settings dialog with individual output toggles</sub>
    </td>
  </tr>
</table>

## Why Prompt Helper

Typing rough ideas in your native language or mixing languages often produces noisy AI prompts, and rewriting them by hand breaks focus. Prompt Helper stays out of your way as a small floating glass window: paste or type in **any language**, press `Ctrl+Enter`, and copy a clean structured prompt in one click.

- **Any language input**: Write in English, Persian/Farsi, Finglish, Arabic, Spanish, French, German, Russian, CJK, or mixed scripts without changing modes.
- **Prompt-only by default**: Generates only the structured **AI Prompt** on Convert for faster responses and lower token usage.
- **Independent extra outputs**: Toggle **Persian (Farsi)** (rendered right-to-left) and **English** individually from **Settings → Outputs** or the header **Outputs** menu.
- **Adaptive glass interface**: Starts compact with zero wasted whitespace, expands cleanly to fit active output cards, and snaps back on **Clear**.
- **Multi-provider profiles**: Switch from the header between OpenAI, Google Gemini, OpenRouter, Groq, Ollama, LM Studio, or any OpenAI-compatible endpoint (SSE streaming, optional proxy, retries with backoff, no hardcoded output token cap).
- **Keyboard-first desktop flow**: Global toggle shortcut (GNOME), Always-on-Top **Pin**, system tray, and single-instance activation.
- **Local-only credentials**: API keys stay in your local config file (`0600` on Linux), are never hardcoded, and are redacted from logs and debug exports.

## Quick Start

Run from source on Ubuntu/Debian:

```bash
sudo apt install python3-pyqt6 python3-requests python3-socks
git clone https://github.com/Mahdips/prompt-helper.git
cd prompt-helper
python3 prompt_helper.py
```

Expected outcome: a compact dark-glass floating window titled **Prompt Helper** opens on screen, ready for input.

## Installation

### Prerequisites
- **OS**: Linux (Wayland or X11) or Windows 10 / 11 (64-bit)
- **Python** *(only when running from source or building locally)*: Python 3.10+ with `PyQt6>=6.5.0`, `requests>=2.31.0`, and `PySocks>=1.7.1`

### Option 1: Pre-built Release Binaries (Recommended)

Download the latest files from the **[Releases page](https://github.com/Mahdips/prompt-helper/releases/latest)** (verify integrity with `SHA256SUMS.txt`):

- **Ubuntu / Debian (`.deb`)**:
  ```bash
  sudo dpkg -i prompt-helper_1.0.0_amd64.deb
  prompt-helper
  ```
- **Linux Portable Archive (`.tar.gz`)**:
  ```bash
  tar -xzf PromptHelper-linux-amd64.tar.gz
  ./PromptHelper/PromptHelper
  ```
- **Windows Installer (`.exe`)**: Run `PromptHelper-Setup-1.0.0-win64.exe` and follow the setup wizard.
- **Windows Portable (`.zip`)**: Extract `PromptHelper-windows-x64.zip` and run `PromptHelper\PromptHelper.exe`.

### Option 2: Run from Source

**Linux (Ubuntu / Debian):**
```bash
sudo apt install python3-pyqt6 python3-requests python3-socks
python3 prompt_helper.py
```

**Linux (Fedora / Arch / other distros):**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python prompt_helper.py
```

**Windows (PowerShell):**
```powershell
py -m pip install -r requirements.txt
py prompt_helper.py
```

> **Upgrading from Finglish Helper?** Running `python3 finglish.py` still launches Prompt Helper and automatically imports your existing profiles from `~/.config/finglish-helper/config.json` without modifying or deleting the legacy file.

### Option 3: Build Packages Locally

**Linux (`.tar.gz` + `.deb`):**
```bash
pip install -r requirements.txt pyinstaller
bash packaging/linux/build_linux.sh
```

**Windows (`.zip` + Inno Setup `.exe`):**
```powershell
py -m pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
```

## Usage

### Common Tasks

1. **Convert rough multilingual text into an AI prompt**: Type or paste text in any language into the input card and click **Convert** (or press `Ctrl+Enter`). Click **Copy** on the **AI PROMPT** card to copy either your selected text or the full output.
2. **Enable Persian or English outputs temporarily or permanently**: Click **Outputs (1)** in the header (or open **Settings → Outputs**) and toggle **Persian** and/or **English** on or off independently.
3. **Connect an API provider**: Click the profile dropdown (`OpenAI ▾`) in the header or open **Settings → Providers**, pick a quick preset (OpenAI, Gemini, OpenRouter, Groq, Ollama, LM Studio), enter your API key (not required for local endpoints like `http://127.0.0.1:...`), and click **Test Connection** or **Fetch** models.
4. **Run from terminal or bind to a window-manager shortcut**:
   ```bash
   prompt-helper --minimized    # Start hidden in the system tray
   prompt-helper --toggle       # Show or hide an already-running instance
   prompt-helper --version      # Print version and exit
   ```

### Keyboard Shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+Enter` | Convert input text |
| `Esc` | Hide to system tray or close |
| `Ctrl+Alt+P` *(configurable, Linux GNOME)* | Global shortcut to show/hide the window |

## Configuration

Prompt Helper does **not** read `.env` files or hardcoded secrets. All settings are stored locally in JSON:

- **Linux**: `~/.config/prompt-helper/config.json` (file mode `0600`; imports `~/.config/finglish-helper/config.json` on first launch if present)
- **Windows**: `%APPDATA%\Prompt Helper\config.json`

| Setting | Required | Default | Description |
| --- | --- | --- | --- |
| `active_profile_id` | Yes | `default` | ID of the currently selected provider profile |
| `profiles[].base_url` | Yes | `https://api.openai.com/v1` | OpenAI-compatible API base URL (local URLs skip API-key warnings) |
| `profiles[].api_key` | Remote only | `""` | Provider API key stored locally only |
| `profiles[].model` | Yes | `gpt-4o-mini` | Model identifier sent in chat completion requests |
| `profiles[].timeout` | No | `60` | Request timeout in seconds (`5`–`600`) |
| `profiles[].proxy` | No | `""` | Optional HTTP/HTTPS/SOCKS5 proxy URL |
| `profiles[].use_stream` | No | `false` | Stream responses via SSE with strict UTF-8 decoding |
| `profiles[].use_json_mode` | No | `true` | Request structured JSON output with automatic fallback |
| `profiles[].disable_thinking` | No | `false` | Request reduced reasoning effort on supported models |
| `enable_persian_output` | No | `false` | Generate optional Persian (RTL) output card |
| `enable_english_output` | No | `false` | Generate optional English translation output card |
| `always_on_top` | No | `false` | Keep floating window above other windows |
| `autostart` | No | `false` | Start minimized on OS login (Linux XDG autostart / Windows Registry `HKCU\...\Run`) |
| `shortcut` | No (Linux GNOME) | `<Primary><Alt>p` | GNOME custom media-key shortcut invoking `--toggle` |
| `accent_color` | No | `#8b5cf6` | UI accent color (`#8b5cf6`, `#3b82f6`, `#06b6d4`, `#10b981`, `#f43f5e`) |
| `surface_opacity` | No | `0.86` | Glass surface opacity (`0.55`–`0.98`) |
| `window_width` / `window_height` | No | `420` / `232` | Saved floating window dimensions (minimum `340` × `200`) |

## Troubleshooting / FAQ

- **"No API key set for this remote profile" banner appears**: Open **Settings → Providers** and add an API key for remote endpoints (OpenAI, OpenRouter, Groq, etc.). Local endpoints (`127.0.0.1`, `localhost`, `::1`, such as Ollama or LM Studio) work without an API key.
- **GNOME global shortcut does not trigger**: Wayland restricts applications from grabbing global keys directly. Prompt Helper registers a GNOME custom keybinding via `gsettings` that invokes `prompt-helper --toggle` without overwriting your other shortcuts. Check **Settings → General & Appearance → Global Shortcut** for conflict warnings.
- **Migrating from Finglish Helper**: Existing settings in `~/.config/finglish-helper/config.json` are imported automatically on first run; your legacy file is kept untouched as a backup.
- **Running tests locally**:
  ```bash
  QT_QPA_PLATFORM=xcb xvfb-run -a python3 -m unittest discover -s tests -v
  ```

## Security and Privacy

- **What is stored locally**: Provider settings (including API keys) and UI preferences are saved only in `~/.config/prompt-helper/config.json` (Linux, `0600` owner-read/write permissions) or `%APPDATA%\Prompt Helper\config.json` (Windows).
- **What leaves your machine**: Only the text you explicitly submit via **Convert**, **Fetch**, or **Test Connection** is sent directly to the `base_url` configured in your active profile (or through your configured `proxy` if set). No telemetry, analytics, or third-party servers are contacted.
- **Redaction**: Rotating application logs and **Settings → Copy Sanitized Debug Info** automatically strip API keys, Bearer tokens, URL credentials, and sensitive query parameters.

## Contributing & License

Contributions, bug reports, and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for local setup and test instructions, and [SECURITY.md](SECURITY.md) for private vulnerability reporting.

Prompt Helper uses the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE). It grants MIT-style permissions while excluding Anthropic, PBC and the parties defined in Section 2. Redistributed copies and derivative works must retain the exclusion.
