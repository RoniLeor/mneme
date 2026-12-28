"""Ask the setup questions in order, and let the person go back."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from questionary import Choice

from phemios.selection import Source

from .login import Login
from .prompt import Action, pick_one
from .style import COLORS, GOLD, GRAY, ICONS, paint
from .wizard import choose_agents, choose_group, group_title


def ask_sources(
    sources: list[Source],
    known: tuple[Source, ...],
    logins: dict[Path, Login],
    review: Callable[[tuple[Source, ...]], str],
) -> tuple[Source, ...]:
    """Return the selected agents with their groups. Step zero is the agent list, and the last is the review."""
    homes: set[Path] = {source.home for source in known}
    new: list[Source] = [source for source in sources if known and source.home not in homes]
    chosen: list[Source] = [source for source in sources if source not in new]
    groups: dict[Path, str] = {source.home: source.group for source in sources}
    note: str = f"  New: {', '.join(source.title for source in new)}\n\n" if new else ""
    problem: str = ""
    step: int = 0

    while True:
        answered: tuple[Source, ...] = tuple(
            replace(source, group=groups[source.home]) for source in chosen[: max(step - 1, 0)]
        )
        if step == 0:
            chosen = choose_agents(sources, checked=chosen, new=new, logins=logins, above=problem or note)
            problem = ""
            step = 1
        elif step <= len(chosen):
            source: Source = chosen[step - 1]
            above: str = _progress(step, total=len(chosen)) + _answers(answered, sources=sources)
            group: str | Action = choose_group(
                source, sources=sources, default=groups[source.home], above=above
            )
            if isinstance(group, Action):
                step -= 1
                continue
            groups[source.home] = group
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


def _answers(answered: tuple[Source, ...], sources: list[Source]) -> str:
    """Return one line for each answer."""
    width: int = max((len(source.title) for source in answered), default=0)
    originals: dict[Path, Source] = {source.home: source for source in sources}
    lines: list[str] = [
        f"  {paint(f'{ICONS[source.agent]:<2}', COLORS[source.agent])} {source.title:<{width}}  "
        f"{group_title(source.group, source=originals[source.home], sources=sources)}\n"
        for source in answered
    ]
    return "".join([*lines, "\n"]) if lines else ""


def _confirm(text: str) -> Action:
    """Show the review and ask for the final decision."""
    entries: dict[str, Action] = {"Save": Action.SAVE, "← Back": Action.BACK, "Cancel": Action.CANCEL}
    choices: list[Choice] = [Choice(title=title, value=action) for title, action in entries.items()]
    return pick_one("Save this setup?", choices=choices, default=Action.SAVE, above=text)
