# Python Virtual Environment Debugging Guide

## Your Specific Issue: Python 3.11/3.13 + Old Dependencies

```
ERROR: AttributeError: __spec__
```

**Root Cause:** `py==1.8.2` (pinned in requirements.txt) is incompatible with Python 3.11+

**Why it happened:**
1. `requirements.txt` pins old versions: `pytest==6.2.5`, `py==1.8.2`
2. pytest 6.2.5 depends on `py>=1.8.2`
3. `py` library 1.8.2 uses deprecated `__spec__` handling that breaks on Python 3.11+

**Fix:**
```bash
# Option 1: Upgrade pytest and related packages (keeps same Python)
pip install --upgrade py pytest pytest-cov pytest-mock pytest-httpbin

# Option 2: Use older Python (3.9 or 3.10) with exact requirements.txt versions
python3.10 -m venv .venv
```

**Before (Broken):**
```
pytest 6.2.5 
  └── py>=1.8.2 (BROKEN on Python 3.11+)
```

**After (Fixed):**
```
pytest 9.0.2 
  ├── pluggy>=1.5
  ├── packaging>=22
  └── Pygments>=2.7.2
  # No more 'py' dependency!
```

---

## Why pytest picks up the wrong version?

### Root Causes:

1. **PATH Order**: Your shell's `$PATH` has global Python/pip before the venv
2. **Not Activated**: Running `pytest` without activating venv first
3. **Shebang Issues**: Installed scripts have hardcoded paths to wrong Python
4. **Multiple Python Versions**: `python` vs `python3` point to different installations
5. **Pip Installing to Wrong Location**: Using system pip instead of venv pip

---

## Diagnostic Commands

### 1. Check which Python/Pytest is being used

```bash
# Which python is active?
which python
which python3

# Which pytest is being used?
which pytest

# What's the Python path?
python -c "import sys; print('\n'.join(sys.path))"

# What version of pytest is installed?
pytest --version
python -m pytest --version
```

### 2. Check if venv is properly activated

```bash
# Should show path to your venv
echo $VIRTUAL_ENV

# Python should point inside .venv
which python
# Expected: /path/to/project/.venv/bin/python
```

### 3. List all pytest installations

```bash
# Find all pytest executables
find ~ -name "pytest" -type f 2>/dev/null | head -20

# Or using locate (faster if available)
locate -i pytest | grep bin

# Check pip locations
pip show pytest
python -m pip show pytest
```

---

## Visualize Dependency Graph

### Option 1: pipdeptree (Recommended)

```bash
# Install
pip install pipdeptree

# Show dependency tree
pipdeptree

# Show reverse dependencies (what depends on X)
pipdeptree --reverse --packages pytest

# Output as JSON for programmatic use
pipdeptree --json-tree

# Output as graph (requires graphviz)
pipdeptree --graph-output png > deps.png
```

### Option 2: pip-tools

```bash
pip install pip-tools

# Compile requirements with full dependency resolution
pip-compile requirements.txt --output-file requirements-lock.txt

# Show why a package is installed
pip-compile --verbose
```

### Option 3: poetry (if using poetry)

```bash
poetry show --tree
```

---

## Correct Way to Set Up Isolated Environment

```bash
# Step 1: Navigate to project
cd /path/to/project

# Step 2: Create venv with explicit Python version
python3.11 -m venv .venv
# Or: python3 -m venv .venv

# Step 3: Activate (CRITICAL!)
source .venv/bin/activate

# Step 4: Upgrade pip first
pip install --upgrade pip

# Step 5: Install dependencies
pip install -r requirements.txt

# Step 6: Install project in editable mode (if setup.py exists)
pip install -e .

# Step 7: Verify pytest is from venv
which pytest  # Should show .venv/bin/pytest
```

---

## Always Use `python -m pytest` Instead of `pytest`

**Why?** `python -m pytest` guarantees you use the pytest from the active Python interpreter, not whatever `pytest` is first in PATH.

```bash
# GOOD: Uses the current Python's pytest
python -m pytest tests/

# RISKY: Uses whatever pytest is first in PATH
pytest tests/
```

---

## Debug Script

Save and run this to diagnose issues:

```python
#!/usr/bin/env python3
"""Diagnose Python environment issues."""

import sys
import os
import subprocess

def run(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.STDOUT).strip()
    except:
        return "N/A"

print("=" * 60)
print("PYTHON ENVIRONMENT DIAGNOSTIC")
print("=" * 60)

print(f"\n1. Python Executable: {sys.executable}")
print(f"2. Python Version: {sys.version}")
print(f"3. VIRTUAL_ENV: {os.environ.get('VIRTUAL_ENV', 'NOT SET')}")
print(f"4. Which python: {run('which python')}")
print(f"5. Which python3: {run('which python3')}")
print(f"6. Which pytest: {run('which pytest')}")
print(f"7. Which pip: {run('which pip')}")

print(f"\n8. sys.path:")
for i, p in enumerate(sys.path):
    print(f"   [{i}] {p}")

print(f"\n9. pytest location via pip:")
print(run('pip show pytest | grep Location'))

print(f"\n10. All pytest in PATH:")
print(run('echo $PATH | tr ":" "\n" | xargs -I{} find {} -name "pytest" 2>/dev/null | head -5'))

# Check for conflicting installations
print(f"\n11. Pytest versions:")
print(f"    pytest --version: {run('pytest --version 2>&1')}")
print(f"    python -m pytest --version: {run('python -m pytest --version 2>&1')}")
```

---

## Common Fixes

### Fix 1: Ensure venv activation

```bash
# In your shell rc file (~/.zshrc or ~/.bashrc)
# Add alias to auto-activate when entering project

cd() {
    builtin cd "$@"
    if [[ -f ".venv/bin/activate" ]]; then
        source .venv/bin/activate
    fi
}
```

### Fix 2: Use explicit Python path

```bash
# Instead of: pytest
# Use: .venv/bin/pytest

# Or even more explicit:
.venv/bin/python -m pytest tests/
```

### Fix 3: Clean install

```bash
# Remove and recreate venv
rm -rf .venv
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

### Fix 4: Check for global site-packages leaking

```bash
# Create venv WITHOUT access to global packages
python3 -m venv .venv --clear --system-site-packages=False

# Verify isolation
python -c "import sys; print('site-packages' in str(sys.path))"
```

---

## VSCode/Cursor Settings

Ensure your IDE uses the correct interpreter:

```json
// .vscode/settings.json
{
    "python.defaultInterpreterPath": "${workspaceFolder}/.venv/bin/python",
    "python.terminal.activateEnvironment": true
}
```

---

## Quick Reference

| Issue | Command to Diagnose | Fix |
|-------|---------------------|-----|
| Wrong pytest | `which pytest` | `python -m pytest` |
| Not activated | `echo $VIRTUAL_ENV` | `source .venv/bin/activate` |
| Global packages leaking | `python -c "import sys; print(sys.path)"` | Recreate venv with `--clear` |
| Dependency conflicts | `pipdeptree` | `pip install --force-reinstall` |
| Wrong pip | `which pip` | `python -m pip install` |

