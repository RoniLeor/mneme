"""Ask the setup questions in order, and let the person go back."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from questionary import Choice

from phemios.selection import Account

from .login import Login
from .prompt import Action, pick_one
from .style import COLORS, GOLD, GRAY, ICONS, paint
from .wizard import choose_agents, choose_group, group_title


def ask_accounts(
    accounts: list[Account],
    known: tuple[Account, ...],
    logins: dict[Path, Login],
    review: Callable[[tuple[Account, ...]], str],
) -> tuple[Account, ...]:
    """Return the selected agents with their groups. Step zero is the agent list, and the last is the review."""
    homes: set[Path] = {account.home for account in known}
    new: list[Account] = [account for account in accounts if known and account.home not in homes]
    chosen: list[Account] = [account for account in accounts if account not in new]
    groups: dict[Path, str] = {account.home: account.group for account in accounts}
    note: str = f"  New: {', '.join(account.title for account in new)}\n\n" if new else ""
    problem: str = ""
    step: int = 0

    while True:
        answered: tuple[Account, ...] = tuple(
            replace(account, group=groups[account.home]) for account in chosen[: max(step - 1, 0)]
        )
        if step == 0:
            chosen = choose_agents(accounts, checked=chosen, new=new, logins=logins, above=problem or note)
            problem = ""
            step = 1
        elif step <= len(chosen):
            account: Account = chosen[step - 1]
            above: str = _progress(step, total=len(chosen)) + _answers(answered, accounts=accounts)
            group: str | Action = choose_group(
                account, accounts=accounts, default=groups[account.home], above=above
            )
            if isinstance(group, Action):
                step -= 1
                continue
            groups[account.home] = group
            step += 1
        else:
            try:
                text: str = review(answered)
            except ValueError as error:
                problem = f"  {error}.\n  Change the selection, or press Ctrl-C to stop.\n\n"
                step = 0
                continue
            match _confirm(text):
                case Action.SAVE:
                    return answered
                case Action.BACK:
                    step -= 1
                case _:
                    raise KeyboardInterrupt


def _progress(step: int, total: int) -> str:
    """Return a line that shows how many questions are left."""
    dots: str = f"{paint(' '.join('●' * step), GOLD)} {paint(' '.join('○' * (total - step)), GRAY)}"
    return f"  {dots}  {paint(f'Agent {step} of {total}', GRAY)}\n\n"


def _answers(answered: tuple[Account, ...], accounts: list[Account]) -> str:
    """Return one line for each answer."""
    width: int = max((len(account.title) for account in answered), default=0)
    originals: dict[Path, Account] = {account.home: account for account in accounts}
    lines: list[str] = [
        f"  {paint(f'{ICONS[account.agent]:<2}', COLORS[account.agent])} {account.title:<{width}}  "
        f"{group_title(account.group, account=originals[account.home], accounts=accounts)}\n"
        for account in answered
    ]
    return "".join([*lines, "\n"]) if lines else ""


def _confirm(text: str) -> Action:
    """Show the review and ask for the final decision."""
    entries: dict[str, Action] = {"Save": Action.SAVE, "← Back": Action.BACK, "Cancel": Action.CANCEL}
    choices: list[Choice] = [Choice(title=title, value=action) for title, action in entries.items()]
    return pick_one("Save this setup?", choices=choices, default=Action.SAVE, above=text)
