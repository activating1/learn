#!/bin/bash

# To set up a new release of Python, such as 3.13.0
#   pyenv install 3.13.0
#   PYENV_VERSION=3.13.0 python -m venv venv313
#   venv313/bin/python3.13 -m pip install -r requirements.txt
#   ./pyvers.sh 3.13.0

# Python versions already installed on this laptop with pyenv
INSTALLED_PYVERS=(2.7.18 3.5.10 3.6.15 3.7.14 3.8.17 3.9.14 3.10.7 3.11.6 3.12.0 3.13.0)

PYVERS=()
CMD_PREFIX=""
FORCE=0
PYTEST_PARAMS=("tests/" "-k" "test_HTTP_307_ALLOW_REDIRECT_POST_WITH")

while [[ $# -gt 0 ]]; do
    case $1 in
        -a|--alltests)
            PYTEST_PARAMS=("tests/")
            shift
            ;;
        -d|--debug)
            CMD_PREFIX="echo"
            shift
            ;;
        -f|--force)
            FORCE=1
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [-a|--alltests] [-f|--force] [-d|--debug] [-h|--help] [PYVER...]"
            echo "  -a|--alltests: run all tests. Defaults to known broken HTTP_307 tests."
            echo "  -f|--force: force reinstallation of virtualenvs."
            echo "  -d|--debug: show what would be executed."
            echo "  PYVER: Python version(s) to test (default:" "${INSTALLED_PYVERS[@]}" ")"
            exit 0
            ;;
        *)
            PYVERS+=("$1")
            shift
            ;;
    esac
done

if [[ ${#PYVERS[@]} -eq 0 ]]; then
    PYVERS=("${INSTALLED_PYVERS[@]}")
fi

for v in "${PYVERS[@]}"; do
    MAJOR="$(echo "$v" | gsed -r 's/([0-9])\.([0-9]+)\.([0-9]+)/\1\2/')"
    VENV="./venv${MAJOR}"
    echo "Python $v -> $VENV"
    if [[ ! -d "$VENV" ]] || [[ $FORCE -ne 0 ]]; then
        "$CMD_PREFIX" rm -rf "$VENV"
        [[ $v = 2* ]] && VMOD=virtualenv || VMOD=venv
        "$CMD_PREFIX" env PYENV_VERSION="$v" python -m "$VMOD" "$VENV"
        "$CMD_PREFIX" "$VENV/bin/python" -m pip install -r requirements.txt
    fi

    if $CMD_PREFIX "$VENV/bin/py.test" "${PYTEST_PARAMS[@]}"; then
        if [[ -z "$CMD_PREFIX" ]]; then
            echo "$VENV tests passed (unexpected). Aborting!"
            exit 1
        else
            echo "[Imagine PyTest output]"
        fi
    else
        echo "$VENV tests failed (expected!)"
    fi
done
