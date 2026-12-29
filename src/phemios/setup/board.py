"""Keep the memory that each agent uses while a person selects it."""

from dataclasses import dataclass, replace

from phemios.selection import Account

from .wizard import PURPOSES

OFF: str = ""


@dataclass
class Board:
    """One row for each agent. A group is the name of a memory, and OFF means no memory."""

    accounts: list[Account]
    groups: list[str]
    row: int = 0

    def options(self, row: int) -> list[str]:
        """Return the memories for an agent. Sharing comes after its own memory, so it is never the first step."""
        account: Account = self.accounts[row]
        return list(dict.fromkeys((OFF, account.name, *PURPOSES, account.group)))

    def move_row(self, step: int) -> None:
        """Go to another agent. The list has an end."""
        self.row = min(max(self.row + step, 0), len(self.accounts) - 1)

    def move_option(self, step: int) -> None:
        """Give the current agent the next or the previous memory."""
        options: list[str] = self.options(self.row)
        place: int = options.index(self.groups[self.row]) + step
        self.groups[self.row] = options[min(max(place, 0), len(options) - 1)]

    def selected(self) -> tuple[Account, ...]:
        """Return the agents that have a memory."""
        rows: zip[tuple[Account, str]] = zip(self.accounts, self.groups, strict=True)
        return tuple(replace(account, group=group) for account, group in rows if group != OFF)

    def memories(self) -> dict[str, list[Account]]:
        """Return the agents below each memory title. With old shared groups, empty memories are left out."""
        titles: dict[str, list[Account]] = {name.capitalize(): [] for name in (*PURPOSES, "own")}
        for account in self.selected():
            titles.setdefault(group_title(account.group, account=account), []).append(account)
        if len(titles) == len(PURPOSES) + 1:
            return titles
        return {title: accounts for title, accounts in titles.items() if accounts}

    def effect(self) -> str:
        """Return what the choice of the current agent means."""
        account: Account = self.accounts[self.row]
        group: str = self.groups[self.row]
        if group == OFF:
            return f"{account.title} gets no memory."
        if group == account.name:
            return f"{account.title} keeps its own notes. No other agent reads them."
        others: list[str] = [
            other.title for other in self.selected() if other.group == group and other.home != account.home
        ]
        if not others:
            return "No other agent uses this memory yet."
        return f"{account.title} shares notes with {' and '.join(others)}."


def group_title(group: str, account: Account) -> str:
    """Return a readable name for the memory of an agent."""
    if group == OFF:
        return "Off"
    if group == account.name:
        return "Own"
    return group.capitalize() if group in PURPOSES else group


def option_title(group: str, account: Account) -> str:
    """Return the short name of an option. The name of an old shared group can be long."""
    usual: bool = group in (OFF, account.name, *PURPOSES)
    return group_title(group, account=account) if usual else "As now"
