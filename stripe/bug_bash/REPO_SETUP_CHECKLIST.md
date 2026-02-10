# Python Repository Setup Checklist

A systematic guide for setting up any Python repository, especially useful for bug bash exercises, interviews, and onboarding to new codebases.

---

## Phase 1: Initial Reconnaissance (2-3 mins)

### 1.1 Explore the Directory Structure

```bash
# Quick overview
ls -la

# See full tree (if available)
tree -L 2 -a --dirsfirst

# Or use find
find . -maxdepth 2 -type f -name "*.py" | head -20
```

**Look for:**
- [ ] `requirements.txt` or `requirements-dev.txt`
- [ ] `setup.py` or `pyproject.toml`
- [ ] `Pipfile` (Pipenv)
- [ ] `poetry.lock` (Poetry)
- [ ] `environment.yml` (Conda)
- [ ] `.python-version` (pyenv)
- [ ] `Makefile` (common commands)
- [ ] `README.md` or `README.rst`
- [ ] `conftest.py` (pytest fixtures)
- [ ] `.env` or `.env.example`

### 1.2 Check for Existing Virtual Environments

```bash
# Common venv locations
ls -la .venv venv env .env 2>/dev/null

# Check if any are stale/corrupted
cat .venv/pyvenv.cfg 2>/dev/null | grep version
```

**Decision:** Delete old venv and create fresh, or reuse?

---

## Phase 2: Understand Python Version Requirements

### 2.1 Check Required Python Version

```bash
# From pyproject.toml
grep -i "python" pyproject.toml 2>/dev/null

# From setup.py
grep -i "python_requires" setup.py 2>/dev/null

# From .python-version (pyenv)
cat .python-version 2>/dev/null

# From README
grep -i "python" README* 2>/dev/null | head -5
```

### 2.2 Check Available Python Versions on System

```bash
# All Python installations
ls /Library/Frameworks/Python.framework/Versions/ 2>/dev/null
ls /usr/local/bin/python* 2>/dev/null
which python3.9 python3.10 python3.11 python3.12 python3.13 2>/dev/null

# Homebrew pythons
brew list --versions python 2>/dev/null

# pyenv versions
pyenv versions 2>/dev/null
```

### 2.3 Version Compatibility Matrix

| Package Age | Recommended Python |
|-------------|-------------------|
| 2024+       | 3.11, 3.12, 3.13  |
| 2022-2023   | 3.10, 3.11        |
| 2020-2021   | 3.8, 3.9, 3.10    |
| 2018-2019   | 3.7, 3.8          |
| Older       | 3.6 or even 2.7   |

**Rule of thumb:** If requirements.txt has old pinned versions (like `pytest==6.2.5`), use Python 3.10 or older.

---

## Phase 3: Create Virtual Environment

### 3.1 Choose the Right Python

```bash
# Use explicit Python version path
/Library/Frameworks/Python.framework/Versions/3.11/bin/python3 -m venv .venv

# Or via pyenv
pyenv local 3.11.0
python -m venv .venv

# Or via brew
$(brew --prefix python@3.11)/bin/python3 -m venv .venv
```

### 3.2 Create and Activate

```bash
# Create
python3.11 -m venv .venv

# Activate (bash/zsh)
source .venv/bin/activate

# Activate (fish)
source .venv/bin/activate.fish

# Verify activation
echo $VIRTUAL_ENV
which python
python --version
```

### 3.3 Upgrade pip First (Important!)

```bash
pip install --upgrade pip setuptools wheel
```

---

## Phase 4: Install Dependencies

### 4.1 Read Requirements Files

```bash
# Check what's there
cat requirements.txt
cat requirements-dev.txt 2>/dev/null
cat requirements-test.txt 2>/dev/null

# Check for version pins
grep "==" requirements.txt | head -10
```

### 4.2 Installation Order

```bash
# 1. Core dependencies
pip install -r requirements.txt

# 2. Dev/test dependencies (if separate)
pip install -r requirements-dev.txt 2>/dev/null
pip install -r requirements-test.txt 2>/dev/null
pip install -r bugsquash-requirements.txt 2>/dev/null  # Stripe specific

# 3. Install package in editable mode (if setup.py exists)
pip install -e .

# 4. Install debugging tools
pip install pipdeptree ipython pdbpp
```

### 4.3 Handle Installation Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `No matching distribution` | Package doesn't support your Python | Use older Python |
| `Could not build wheels` | Missing C compiler/headers | `xcode-select --install` (macOS) |
| `AttributeError: __spec__` | Old `py` package + new Python | `pip install --upgrade py pytest` |
| `ModuleNotFoundError` | Missing dependency | Check if package was renamed |

---

## Phase 5: Verify Setup

### 5.1 Check Installation

```bash
# Verify key packages
python -c "import pytest; print(pytest.__version__)"
python -c "import requests; print(requests.__version__)"  # or whatever main package

# List installed packages
pip list

# Check for conflicts
pip check
```

### 5.2 Visualize Dependencies

```bash
# Full tree
pipdeptree

# Specific package
pipdeptree --packages pytest

# Reverse dependencies (who depends on X)
pipdeptree --reverse --packages urllib3

# Check for conflicts
pipdeptree --warn fail
```

### 5.3 Run Tests

```bash
# ALWAYS use python -m pytest (not just pytest)
python -m pytest --version
python -m pytest tests/ -v --tb=short

# Run a single test file first
python -m pytest tests/test_utils.py -v

# With coverage
python -m pytest tests/ --cov=. --cov-report=term-missing
```

---

## Phase 6: IDE Configuration

### 6.1 VSCode/Cursor Settings

Create `.vscode/settings.json`:

```json
{
    "python.defaultInterpreterPath": "${workspaceFolder}/.venv/bin/python",
    "python.terminal.activateEnvironment": true,
    "python.testing.pytestEnabled": true,
    "python.testing.pytestArgs": ["tests"],
    "python.linting.enabled": true,
    "python.linting.pylintEnabled": false,
    "python.linting.flake8Enabled": true
}
```

### 6.2 Verify IDE Uses Correct Python

1. Open Command Palette (Cmd+Shift+P)
2. Type "Python: Select Interpreter"
3. Choose `.venv/bin/python`

---

## Phase 7: Common Gotchas

### 7.1 Multiple venv Directories

```bash
# Clean up old venvs
rm -rf venv/ env/ .venv/

# Create fresh
python3.11 -m venv .venv
```

### 7.2 Global Packages Leaking In

```bash
# Verify isolation
python -c "import sys; print('\n'.join(sys.path))"

# Should NOT contain global site-packages
# Should contain: .venv/lib/python3.x/site-packages
```

### 7.3 Wrong pytest Being Used

```bash
# Check
which pytest
python -m pytest --version

# If different, always use:
python -m pytest tests/
```

### 7.4 Module Not Found After pip install -e .

```bash
# Check package is installed
pip show <package-name>

# Reinstall
pip install -e . --force-reinstall
```

---

## Quick Setup Script

Save as `setup_env.sh` and run with `bash setup_env.sh`:

```bash
#!/bin/bash
set -e

PROJECT_DIR=$(pwd)
PYTHON_VERSION=${1:-python3.11}

echo "=== Setting up Python environment ==="
echo "Project: $PROJECT_DIR"
echo "Python: $PYTHON_VERSION"

# Remove old venv
rm -rf .venv venv env 2>/dev/null || true

# Create new venv
$PYTHON_VERSION -m venv .venv
source .venv/bin/activate

# Upgrade pip
pip install --upgrade pip setuptools wheel

# Install dependencies
if [ -f requirements.txt ]; then
    pip install -r requirements.txt
fi

if [ -f requirements-dev.txt ]; then
    pip install -r requirements-dev.txt
fi

if [ -f bugsquash-requirements.txt ]; then
    pip install -r bugsquash-requirements.txt
fi

# Install package in editable mode
if [ -f setup.py ] || [ -f pyproject.toml ]; then
    pip install -e .
fi

# Install debugging tools
pip install pipdeptree ipython

# Verify
echo ""
echo "=== Verification ==="
echo "Python: $(python --version)"
echo "Pip: $(pip --version)"
echo "Pytest: $(python -m pytest --version 2>/dev/null || echo 'Not installed')"
echo ""
echo "Activate with: source .venv/bin/activate"
```

---

## Troubleshooting Flowchart

```
pytest not working?
       │
       ▼
   which pytest
       │
       ├── Shows global path ──────────▶ Use: python -m pytest
       │
       └── Shows .venv path
              │
              ▼
        pytest --version
              │
              ├── AttributeError ──────▶ pip install --upgrade pytest py
              │
              ├── ModuleNotFoundError ─▶ pip install pytest
              │
              └── Works! Run tests ────▶ python -m pytest tests/ -v
```

---

## Checklist Summary

- [ ] Explored directory structure
- [ ] Identified Python version requirements
- [ ] Removed old/stale venvs
- [ ] Created fresh venv with correct Python version
- [ ] Activated venv
- [ ] Upgraded pip/setuptools/wheel
- [ ] Installed requirements.txt
- [ ] Installed dev/test requirements
- [ ] Installed package in editable mode (`pip install -e .`)
- [ ] Verified with `pip check`
- [ ] Ran `pipdeptree` to check dependencies
- [ ] Ran tests with `python -m pytest`
- [ ] Configured IDE interpreter








