<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/mneme-dark.svg">
    <img src="docs/mneme-light.svg" alt="Mneme" width="440">
  </picture>
</p>

<h1 align="center">A short automatic memory for Claude Code and Codex.</h1>

Mneme is the Greek muse of memory. Its logo is a lyre, the instrument of the muses.

## Install

```bash
uv tool install git+https://github.com/RoniLeor/mneme && mneme setup
```

Select your agents, and choose which ones share memory. That is all for Claude.
For Codex, open `/hooks` once in each account and trust the two Mneme hooks. Codex requires this approval from you.

If the terminal cannot find `mneme`, run `uv tool update-shell`, open a new terminal, and run `mneme setup`.

This needs macOS or Linux, [uv](https://docs.astral.sh/uv/), and access to this private repository (`gh auth login && gh auth setup-git`).

## What happens in the background

- **A session ends:** the cheapest model of the same agent (Haiku or Luna) writes a short summary with a clear headline.
- **A session starts:** the agent gets the project notes, the newest headlines, and the lessons.
- **You mention earlier work:** the agent searches the notes itself.
- **You repeat a request in another session:** it becomes a short lesson on how to approach it next time.

You run no commands. Each account keeps its own notes and login, unless you choose to share them.

## Good to know

- Notes are plain text in `~/.local/share/mneme/`. You can edit or delete them.
- Very short sessions are skipped. A session that did not end correctly is summarized after 30 idle minutes, when the next session starts.
- Common password and key formats are removed before the model reads the text. The filter cannot find all of them.
- Lessons apply to all projects of an account. The model can sometimes learn a wrong one: delete its line in `lessons.txt`.
- To change the shared accounts, run `mneme setup` again. To update, run `uv tool upgrade mneme`.
- To remove Mneme, delete its hooks and its `mneme search` permission rule from the agent settings. Then run `uv tool uninstall mneme`.

## Develop

`selection/` finds the account, project, and model. `transcript/` reads sessions. `summary/` calls the model. `store/` keeps the notes.
`sweep.py` connects them, and `hook.py` starts them.

```bash
uv run ruff format --check && uv run ruff check && uv run ty check && uv run pyright && uv run pytest
```
