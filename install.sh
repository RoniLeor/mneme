#!/bin/sh
# Install or update Mneme, then open its setup.
set -eu

main() {
    if ! command -v uv >/dev/null; then
        curl -LsSf https://astral.sh/uv/install.sh | sh
        PATH="${XDG_BIN_HOME:-$HOME/.local/bin}:$PATH"
        command -v uv >/dev/null || { echo "Cannot install uv. See https://docs.astral.sh/uv/" >&2; exit 1; }
    fi

    uv tool install --upgrade git+https://github.com/RoniLeor/mneme
    # This fails when the shell files are already correct but the terminal is not restarted.
    uv tool update-shell 2>/dev/null || true
    PATH="$(uv tool dir --bin):$PATH"
    export PATH

    if [ -t 1 ]; then
        # The script itself arrives through the standard input, so setup reads the terminal from the output.
        mneme setup <&1
    else
        echo "Open a terminal and run: mneme setup"
    fi
}

main
