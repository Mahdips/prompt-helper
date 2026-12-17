# Contributing to Prompt Helper

Thank you for your interest in improving **Prompt Helper**.

## Development Setup

### Linux (Ubuntu / Debian)
```bash
sudo apt install python3-pyqt6 python3-requests python3-socks xvfb
git clone https://github.com/Mahdips/prompt-helper.git
cd prompt-helper
```

### Windows (PowerShell)
```powershell
git clone https://github.com/Mahdips/prompt-helper.git
cd prompt-helper
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

## Running Tests

Run the full unit and headless GUI test suite before opening a pull request:

```bash
QT_QPA_PLATFORM=xcb xvfb-run -a python3 -m unittest discover -s tests -v
```

On Windows (PowerShell):
```powershell
python -m unittest discover -s tests -v
```

## Pull Request Guidelines

1. Keep changes focused and avoid unrelated refactoring in the same PR.
2. Never commit API keys, local `config.json` files, `.env` files, or build artifacts (`build/`, `dist/`).
3. Add or update tests under `tests/test_prompt_helper.py` for any behavior or UI layout change.
4. Verify the test suite passes and update `README.md` and `README.fa.md` together if user-facing commands or options change.
