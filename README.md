# Mneme

Mneme is the Greek muse of memory. This tool gives Claude Code and Codex a short memory of earlier sessions.

## Install

```bash
uv tool install git+https://github.com/RoniLeor/mneme && mneme setup
```

Then run `/hooks` once in each Codex account and trust the two Mneme hooks. Restart the open Claude and Codex sessions.
Mneme now works automatically. It summarizes only sessions that change after the first setup.

### On a new computer

You need macOS or Linux, and Claude Code, Codex, or both. Start each agent once, so that its folder exists.

1. Install `uv` and the GitHub command. `uv` also downloads the correct Python version.

   ```bash
   brew install uv gh
   ```

2. Sign in to GitHub, because this repository is private.

   ```bash
   gh auth login && gh auth setup-git
   ```

3. Run the install command above.
4. If the terminal does not find `mneme`, run this command. Then open a new terminal and run `mneme setup`.

   ```bash
   uv tool update-shell
   ```

### The setup steps

Use the arrow keys, Space, and Enter.

1. **Agents:** select the Claude and Codex folders that get a memory. The list shows which ones need a sign-in.
2. **Shared memory:** for each Codex folder, keep it separate or share memory with a Claude folder.
3. **Review:** check the groups and the files to change. Mneme writes nothing before you confirm.

Setup then makes these changes:

- It adds two hooks to each Claude `settings.json` and Codex `hooks.json`.
- It adds one permission rule to each Claude `settings.json`, so that Claude can search its own group without a question.
- It saves your choices in `~/.config/mneme/sources.toml`.

Before the first change, Mneme copies each settings file to `<file name>.mneme.bak`.

### Change or update

- To share or separate agents, run `mneme setup` again.
- To update Mneme, run `uv tool upgrade mneme`. Your notes and choices stay.

## What it does

- **Isolated:** each agent folder always has its own notes, login, and model calls. Mneme ignores unknown folders.
- **Shared only by choice:** agents of one group read each other's notes. The notes stay in separate folders.
- **Automatic:** the cheapest model of the same agent writes the notes. Claude uses Haiku. Codex uses the newest Luna.
- **Short:** a project memo has at most 2,400 characters. A session summary has at most 700.
- **Learns your habits:** a request that returns in a second session becomes a short lesson, such as "When asked to
  speed up a page: measure first, then show the times before and after". New sessions of the group get it in every project.
- **Easy to search:** each session summary starts with a headline that says what the work does.
- **Merged:** new facts replace old facts, and overlapping points of one agent become one.
  Worktrees of a repository share one memo.
- **Plain text:** there is no vector database, server, or upload to a third party.

## How it works

1. A session starts. The hook adds the project memos of the group and its five newest headlines to the context.
   It also starts background sweeps. The agent runs `mneme search` itself when you refer to earlier work.
   Setup lets each Claude search its own group without a question. Codex follows its own permission settings.
2. A session ends. The hook starts a sweep for that session.
3. The sweep reads only new user and assistant text. It removes known credential formats.
4. One model call returns the session summary, the merged project memo, and at most two kinds of requests that you made.
   The model compares the requests with the known ones. Mneme counts the different sessions for each request.

A new session gets the five most repeated lessons of its group. When you correct the approach in a later session, the lesson can change.

A sweep also finds sessions that were idle for 30 minutes, for example after a crash. It makes at most five model calls.
It skips short sessions, subagents, and sessions that a program started.

## Package

| Part | Responsibility |
|---|---|
| `selection/` | Select the source, project, and cheapest model |
| `transcript/` | Read Claude and Codex session files |
| `summary/` | Build the prompt, run the model, and check the reply |
| `store/` | Save and search notes, progress, and the lock |
| `setup/` | Find agents, check logins, show the menus, and play the animation |
| `sweep.py` | Connect these parts |
| `hook.py`, `install.py`, `cli.py` | Connect Mneme to the agents and the terminal |

## Use

```bash
mneme search --group claude worktree lock
```

A group has the name of its Claude folder, or of a separate Codex folder. To rename a group, change every line with its
name in `~/.config/mneme/sources.toml`. Then run `mneme setup` to update the permission rule.
Notes are in `~/.local/share/mneme/<folder name>/`. You can edit or delete them.
`lessons.txt` in the same folder has one lesson for each line. `sweep.log` shows failed model calls.

To remove Mneme, delete its two hooks from each settings file and its permission rule from each Claude `settings.json`.
Then run `uv tool uninstall mneme`. Your notes stay in `~/.local/share/mneme/` until you delete them.

## Limits

- Lessons go to all projects of the group. The model must leave out names and secrets, but no code checks this.
- The model decides which requests are the same. A wrong match can replace a lesson. You can correct `lessons.txt`.
- Each agent counts its own sessions. One request in Claude and one in Codex do not make a lesson together.
- Sessions that are too short for a summary do not count. A copied session can count twice.
- Mneme keeps the 15 repeated and 30 single requests of each agent that were used last.
- The permission rule only skips the question for the own group. It does not block a search of another group.
- If you leave out a Claude, its hooks and permission rule stay in its settings. If you add it again, its group name is
  the folder name.
- If you separate agents, future sharing stops. This does not remove facts that an agent already repeated from the other agent's notes.
- Two agents that share memory add up to two memos to a new session. A model does not merge the two memos with each other.
- The credential filter finds common formats only. Conversation text goes to the model on the same account.
- If you leave a folder out and add it again later, Mneme also summarizes its sessions from the time between.
- Mneme cuts each text block after 2,000 characters.
- A worktree outside its repository gets a separate memo if you delete it before the session is summarized.
- Five sessions of one agent that always fail can delay its other sessions. `sweep.log` shows them.
- If the path of the `mneme` command changes, remove the old hooks before you run `mneme setup` again.
- A Codex call has about 11,000 tokens of fixed input, because Codex always loads the global `AGENTS.md`.

## Develop

Install your local copy with `uv tool install --reinstall .`. Before you commit, run the checks:

```bash
uv run ruff format --check && uv run ruff check && uv run ty check && uv run pyright && uv run pytest
```
