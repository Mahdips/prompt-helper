# Security Policy

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities (such as API key leaks, credential exposure in logs or debug output, command injection in shortcut/autostart handling, or unsafe file permissions).

Instead, report vulnerabilities privately using one of these channels:
- **GitHub Security Advisories**: Open a private advisory at `https://github.com/Mahdips/prompt-helper/security/advisories/new`
- **Maintainer**: Contact `@Mahdips` on GitHub

Please include reproduction steps, affected OS/version, and potential impact. You can expect an initial response within 72 hours.

## Credential Handling Design

- API keys are stored only on the local machine (`~/.config/prompt-helper/config.json` with `0600` permissions on POSIX, `%APPDATA%\Prompt Helper\config.json` on Windows).
- `DebugTracker`, rotating logs, and **Copy Sanitized Debug Info** redact all configured API keys, Bearer tokens, URL userinfo passwords, and sensitive query parameters.
