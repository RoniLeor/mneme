"""Short automatic memory for Claude Code, Codex, and Antigravity."""

import json
import logging
import os
import sys
from argparse import ArgumentParser, Namespace
from importlib import import_module
from pathlib import Path
from typing import Any

from phemios.antigravity import handle_antigravity
from phemios.hook import handle_event
from phemios.selection import Agent, Config, Source, load_config
from phemios.store import search_notes
from phemios.summary import ACTIVE
from phemios.sweep import sweep

CONFIG: Path = Path.home() / ".config/phemios/sources.toml"
DATA: Path = Path.home() / ".local/share/phemios"


def main() -> None:
    """Run one command. Ignore hooks before setup and from Phemios's own model calls."""
    args: Namespace = _parser().parse_args()
    if args.command == "hook" and (ACTIVE in os.environ or not CONFIG.exists()):
        return

    os.umask(0o077)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if args.command == "setup":
        # The menu library is slow to load, and hooks run at every session start.
        import_module("phemios.setup.command").run_setup(path=CONFIG, data=DATA)
        return
    if args.command == "uninstall":
        import_module("phemios.setup.removal").run_uninstall(path=CONFIG, data=DATA)
        return
    if not CONFIG.exists():
        raise SystemExit("Run `phemios setup` first.")

    config: Config = load_config(CONFIG)
    match args.command:
        case "hook":
            event: dict[str, Any] = json.load(sys.stdin)
            if args.agent is Agent.ANTIGRAVITY:
                print(handle_antigravity(event=event, config=config, data=DATA))
            else:
                print(handle_event(agent=args.agent, event=event, config=config, data=DATA))
        case "sweep":
            source: Source | None = next((item for item in config.sources if item.name == args.source), None)
            if source is None:
                raise SystemExit(f"Unknown source: {args.source}")
            sweep(source=source, since=config.since, root=DATA / source.name, ended=args.ended)
        case "search":
            # A permission rule covers only the first group, so a second one must not work.
            if len(args.group) > 1:
                raise SystemExit("Search one group at a time.")
            roots: list[Path] = [DATA / member.name for member in config.group(args.group[0])]
            if not roots:
                raise SystemExit("This memory was renamed or removed. Start a new session.")
            print("\n\n".join(search_notes(roots=roots, words=args.words)) or "No match.")


def _parser() -> ArgumentParser:
    """Define the commands."""
    parser: ArgumentParser = ArgumentParser(prog="phemios", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="find agents, then share or separate their memory")
    commands.add_parser("uninstall", help="remove the hooks and the program, and keep or delete the notes")
    search_command: ArgumentParser = commands.add_parser("search", help="find session summaries")
    search_command.add_argument("--group", required=True, action="append")
    search_command.add_argument("words", nargs="+")
    commands.add_parser("hook", help="handle an agent event").add_argument("agent", type=Agent)
    sweep_command: ArgumentParser = commands.add_parser("sweep", help="summarize finished sessions")
    sweep_command.add_argument("--source", required=True)
    sweep_command.add_argument("--ended", type=Path, help="a transcript that just ended")
    return parser


if __name__ == "__main__":
    main()
