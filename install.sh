#!/bin/sh
# Install or update Phemios, then open its setup.
set -eu

fail() {
    printf '\n  ✗ %s\n\n' "$1" >&2
    exit 1
}

# Show the output of a command only when it fails.
quietly() {
    output="$("$@" 2>&1)" || {
        printf '\n%s\n' "$output" >&2
        return 1
    }
}

install_uv() {
    curl -LsSf https://astral.sh/uv/install.sh | sh
    command -v uv >/dev/null
}

main() {
    if [ "$(id -u)" -eq 0 ] && [ -n "${SUDO_USER:-}" ]; then
        fail "Run this command again without sudo. Phemios belongs in your own home folder."
    fi
    case "$(uname -s)" in
        Darwin | Linux) ;;
        *) fail "Phemios needs macOS or Linux. On Windows, use WSL." ;;
    esac
    # A new Mac has a placeholder for git, so only a real call shows that it works.
    git --version >/dev/null 2>&1 ||
        fail "Phemios needs git. On macOS, run: xcode-select --install. On Linux, use your package manager."
    printf '\n  ✓ Your system is supported\n'

    printf '    Installing Phemios. The first time can take a minute…\n'
    PATH="$PATH:${XDG_BIN_HOME:-$HOME/.local/bin}"
    command -v uv >/dev/null || quietly install_uv ||
        fail "Cannot install uv, which Phemios needs. See https://docs.astral.sh/uv/"
    quietly uv tool install --upgrade git+https://github.com/RoniLeor/phemios ||
        fail "Cannot install Phemios. The text above shows the reason."
    # This fails when the shell files are already correct but the terminal is not restarted.
    uv tool update-shell >/dev/null 2>&1 || true
    PATH="$(uv tool dir --bin):$PATH"
    export PATH
    printf '  ✓ Phemios is installed\n'

    if [ -t 1 ]; then
        printf '    Opening the setup…\n\n'
        # The script itself arrives through the standard input, so setup reads the terminal from the output.
        phemios setup <&1
    else
        printf '    Open a terminal and run: phemios setup\n\n'
    fi
}

main
