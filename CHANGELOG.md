# Changelog

All notable changes to **Prompt Helper** are documented in this file.

## [1.0.0] — 2026-12-17

### Added
- **Multilingual Input Support**: Accepts raw text in any language (English, Persian/Farsi, Finglish, Arabic, Spanish, French, German, Russian, CJK, or mixed scripts) with no language restriction.
- **Prompt-Only Default Mode**: Clicking **Convert** (or pressing `Ctrl+Enter`) generates only the structured **AI Prompt** output by default for faster responses and lower token usage.
- **Individual Output Toggles**: Independent checkboxes in **Settings → Outputs** (and quick **Outputs** header menu) to enable or disable **Persian (Farsi)** (with explicit RTL layout) and **English** outputs.
- **Responsive Dark Glass UI (PyQt6)**: Compact-collapsible floating window matching the Finglish glass aesthetic on both Linux (Wayland/X11) and Windows (10/11), expanding dynamically for active outputs and collapsing cleanly on **Clear**.
- **Themed Settings Dialog**: Custom frosted-glass dialog buttons, painted dark checkboxes, multi-provider profile manager with live model fetching and connection testing, GNOME global shortcut configuration with conflict checks, and **Copy Sanitized Debug Info**.
- **Cross-Platform Packaging & CI**: Linux portable `.tar.gz` archive, Debian/Ubuntu `.deb` package, Windows `.zip` bundle and Inno Setup installer (`Setup-1.0.0-win64.exe`), SHA-256 release checksums, automated pytest/unittest CI workflow, and bilingual documentation (`README.md` + `README.fa.md`).

### Security
- Local-only credential storage with `0600` file permissions on POSIX (`~/.config/prompt-helper/config.json`).
- Non-destructive migration from legacy `~/.config/finglish-helper/config.json` without modifying or deleting the original file.
- Automatic secret redaction across rotating logs and clipboard debug reports.
