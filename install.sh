#!/bin/sh
# Install or update Phemios, then open its setup.
set -eu

use_colors() {
    bold='' dim='' gold='' green='' red='' blue='' orange='' plain='' light=''
    if [ -t 1 ] && [ -z "${NO_COLOR+set}" ] && [ "${TERM:-dumb}" != dumb ]; then
        esc="$(printf '\033')"
        bold="$esc[1m" dim="$esc[38;5;245m" gold="$esc[38;5;215m" green="$esc[38;5;78m"
        red="$esc[38;5;203m" blue="$esc[38;5;69m" orange="$esc[38;5;173m" plain="$esc[0m"
    fi
}

show_header() {
    printf '\n  %s·   ✦      ·         ·    ✦     ·%s\n' "$dim" "$plain"
    printf '    %s☾%s  %sP H %sE%s%s M I O S%s\n' "$gold" "$plain" "$bold" "$gold" "$plain" "$bold" "$plain"
    printf '  %s~ ~~~  ~~ ~  ~~~~ ~  ~~ ~~~ ~  ~~%s\n' "$blue" "$plain"
    printf '  Automatic memory for your coding agents\n\n'
}

done_line() {
    printf '  %s✓%s %s\n' "$green" "$plain" "$1"
}

fail() {
    printf '\n  %s✗%s %s\n\n' "$red" "$plain" "$1" >&2
    exit 1
}

# Move a light to the moon until the install ends. Each agent has its own color.
fly() {
    step=0
    while kill -0 $$ 2>/dev/null; do
        case $((step / 8 % 3)) in
            0) color="$orange" ;;
            1) color="$blue" ;;
            *) color="$green" ;;
        esac
        case $((step % 8)) in
            0) before='' after='· · · · · · ' ;;
            1) before='· ' after='· · · · · ' ;;
            2) before='· · ' after='· · · · ' ;;
            3) before='· · · ' after='· · · ' ;;
            4) before='· · · · ' after='· · ' ;;
            5) before='· · · · · ' after='· ' ;;
            *) before='· · · · · · ' after='' ;;
        esac
        printf '\r  %s%s%s✦ %s%s%s☾%s  %s' "$dim" "$before" "$color" "$dim" "$after" "$gold" "$plain" "$1"
        step=$((step + 1))
        sleep 0.1 2>/dev/null || sleep 1
    done
}

stop_light() {
    [ -n "$light" ] || return 0
    kill "$light" 2>/dev/null || true
    wait "$light" 2>/dev/null || true
    light=''
    printf '\r\033[K\033[?7h\033[?25h'
}

# Show the output of a command only when it fails. The command stays in front, so Ctrl-C reaches it.
quietly() {
    text="$1"
    shift
    if [ -n "$plain" ]; then
        # The text must not wrap in a narrow window, because the light returns to the line start.
        printf '\033[?25l\033[?7l'
        fly "$text" &
        light=$!
    else
        printf '    %s\n' "$text"
    fi
    result=0
    output="$("$@" 2>&1)" || result=1
    stop_light
    [ "$result" -eq 0 ] || printf '\n%s\n' "$output" >&2
    return "$result"
}

install_uv() {
    curl -LsSf https://astral.sh/uv/install.sh | sh
    command -v uv >/dev/null
}

main() {
    use_colors
    trap 'stop_light; exit 130' INT TERM HUP
    show_header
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
    done_line 'Your system is supported'

    PATH="$PATH:${XDG_BIN_HOME:-$HOME/.local/bin}"
    command -v uv >/dev/null || quietly 'Installing uv, which Phemios needs…' install_uv ||
        fail "Cannot install uv, which Phemios needs. See https://docs.astral.sh/uv/"
    quietly 'Installing Phemios. The first time can take a minute…' \
        uv tool install --upgrade git+https://github.com/RoniLeor/phemios ||
        fail "Cannot install Phemios. The text above shows the reason."
    # This fails when the shell files are already correct but the terminal is not restarted.
    uv tool update-shell >/dev/null 2>&1 || true
    PATH="$(uv tool dir --bin):$PATH"
    export PATH
    done_line 'Phemios is installed'

    if [ -t 1 ]; then
        printf '\n'
        trap - INT TERM HUP
        # The script itself arrives through the standard input, so setup reads the terminal from the output.
        exec phemios setup <&1
    fi
    printf '    Open a terminal and run: phemios setup\n\n'
}

main
