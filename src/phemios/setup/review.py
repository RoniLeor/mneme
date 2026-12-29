"""Describe the selected memories, what the setup changes, and the next steps."""

from pathlib import Path

from phemios.selection import Account, Agent, Config

from .login import STATUS, Login, login_command
from .style import GOLD, GRAY, label, paint
from .wizard import PURPOSES, short_path


def review_text(config: Config, moved: list[Account], files: list[Path]) -> str:
    """Return the memory groups, the agent files that change, and the effects to know."""
    # A short window hides the end of this text, so the effects come before the files.
    lines: list[str] = [*memory_lines(config), ""]
    if any(account.agent is Agent.CLAUDE for account in config.accounts):
        lines += ["Claude can then search its own and shared memory without asking.", ""]
    if moved:
        lines += [f"The earlier notes move too: {', '.join(account.title for account in moved)}.", ""]
    if files:
        lines += ["Phemios updates these files and keeps a .phemios.bak copy:"]
        lines += [paint(f"  {short_path(file)}", GRAY) for file in files] + [""]
    return "".join(f"  {line}\n" for line in lines)


def memory_lines(config: Config) -> list[str]:
    """Return one line for each memory, with the agents that use it."""
    lines: list[str] = []
    for group in dict.fromkeys(account.group for account in config.accounts):
        members: list[Account] = config.group(group)
        shared: str = "Shared memory" if len(members) > 1 else "Own memory"
        title: str = f"{group.capitalize()} memory" if group in PURPOSES else shared
        names: str = paint("  +  ", GRAY).join(label(account) for account in members)
        lines.append(f"{paint('☾', GOLD)} {title:<17}{names}")
    return lines


def show_next_steps(config: Config, logins: dict[Path, Login]) -> None:
    """Print the steps that a person must do, and then how to start."""
    for account in config.accounts:
        match logins[account.home]:
            case Login.SIGNED_OUT:
                print(f"  {paint('!', GOLD)} Sign in to {account.title}:\n      {login_command(account)}\n")
            case Login.MISSING:
                name: str = STATUS[account.agent][0]
                print(
                    f"  {paint('!', GOLD)} Install the `{name}` command. It writes the {account.title} notes.\n"
                )
            case _:
                continue
    codex: list[str] = [account.title for account in config.accounts if account.agent is Agent.CODEX]
    if codex:
        print(f"  In {' and '.join(codex)}, type /hooks once and trust the two Phemios hooks.\n")
    agents: str = " or ".join(dict.fromkeys(account.agent.capitalize() for account in config.accounts))
    print(f"  Open {agents} and work as usual.\n  Your next session will remember this one.\n")
