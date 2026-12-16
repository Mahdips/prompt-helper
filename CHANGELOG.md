# Changelog

## [2.0.0] — 2026-12-16

### Added
- **Multilingual Input Support**: Accepts text in any language (English, Persian, Finglish, Arabic, Spanish, French, German, Russian, CJK, or mixed input) with automatic language detection.
- **Prompt-Only Default Mode**: Clicking **Convert** now generates only the structured **AI Prompt** by default for faster responses and lower token usage.
- **Configurable Output Settings**: Added individual toggles in **Settings → Outputs** (and quick **Outputs** header menu) to enable/disable **Persian** and **English** outputs independently.
- **Cross-Platform Desktop Architecture (PyQt6)**: Unified native glass UI running on both Linux (Wayland/X11) and Windows (10/11) with system tray, single-instance IPC, OS autostart, translucent rounded glass styling, bounded responsive input height, scrollable outputs area, and RTL Persian rendering.
- **Automated Cross-Platform Packaging & CI**: Linux portable `.tar.gz`, Linux `.deb` package, PyInstaller spec, Windows `.exe` build script, and GitHub Actions release workflow for Linux & Windows.

### Fixed
- Fixed layout overflow where long inputs or long output texts could push the Persian output card out of reach.
- Fixed unbounded status label growth on long error messages (now single-line elided with full-text tooltip).
- Fixed UTF-8 SSE mojibake when providers omit `charset=utf-8`.
- Removed hardcoded output `max_tokens` cap for reasoning/thinking models.
- Preserved `0600` config permissions and non-destructive migration from `~/.config/finglish-helper/config.json`.
