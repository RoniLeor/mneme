<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/social.png">
    <img src="docs/hero.svg" alt="Phemios: a lyre in the full moon above a calm night sea" width="100%">
  </picture>
</p>

<h1 align="center">Automatic memory for Claude Code, Codex, and Antigravity</h1>

<p align="center">
  Your coding agent forgets every session. Phemios writes short notes in the background and gives them to the next one.
</p>

<p align="center">
  <img src="docs/memory.gif" alt="A new Claude session explains a decision from an earlier Codex session" width="720">
</p>

## Install

<p>
  <img src="docs/claude.svg" alt="" width="20"> Claude Code &nbsp;&nbsp;
  <img src="docs/codex.svg" alt="" width="20"> Codex &nbsp;&nbsp;
  <img src="docs/antigravity.svg" alt="" width="20"> Antigravity
</p>

Install with `curl`. Run this command in a terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/RoniLeor/phemios/main/install.sh | sh
```

This installs [uv](https://docs.astral.sh/uv/) if it is missing, installs Phemios, and opens the setup. To update later, run the same command again.
Select your agents, and choose **Work**, **Personal**, or its own memory for each one. That is all for Claude.
For Codex, open `/hooks` once in each account and trust the two Phemios hooks. Codex requires this approval from you.
For Antigravity, [install its `agy` command](https://antigravity.google/docs/install/) and sign in. It writes the notes, also for the desktop app.

<p align="center">
  <img src="docs/setup.gif" alt="Phemios setup: select the agents, choose work or personal memory for each one, and save" width="720">
</p>

You need macOS or Linux, and `git`.
If the terminal cannot find `phemios` later, open a new terminal.

## What happens in the background

- **A session ends:** the cheapest model of the same agent (Haiku, Luna, or Gemini Helium) writes a short summary with a clear headline.
- **A session starts:** the agent gets the project notes, the newest headlines, and the lessons.
- **You mention earlier work:** the agent searches the notes itself.
- **You repeat a request in another session:** it becomes a short lesson on how to approach it next time.
- **You ask about another account:** for example, "What did my personal Codex do here?" The agent then gets at most three short summaries, only about the project that you are in. If you do not name the account, it asks first.

You run no commands. Each account keeps its own notes and login. It reads the notes of another account only if you share them in the setup, or ask for them.

## Your notes and privacy

- Notes are plain text in `~/.local/share/phemios/`. You can edit or delete them.
- The conversation text goes only to the company of the agent that you used. If agents share memory, the notes also go to the companies of the other agents.
- If you ask about another account, its summaries go to the agent that you ask, and can become part of that agent's notes. Claude normally asks for permission first. For Codex, Antigravity, and automatic approval modes, only an instruction prevents a search that you did not ask for.
- Common password and key formats are removed before the model reads the text. The filter cannot find all of them.
- To remove Phemios, run `phemios uninstall`. It removes its hooks and permission, and asks if you want to keep the notes.

<details>
<summary><b>More details</b></summary>

- Very short sessions are skipped. A session that did not end correctly is summarized after 30 idle minutes, when the next session starts.
- Automated `agy` runs also receive the notes of their project.
- Antigravity does not report the end of a session, so its sessions always wait for these 30 minutes.
- Notes belong to the folder where the session started.
- Lessons apply to all projects of an account. The model can sometimes learn a wrong one: delete its line in `lessons.txt`.
- To change the shared accounts, run `phemios setup` again. If you separate them, facts that the notes already repeated stay.
- The Claude, Codex, and Antigravity names and icons belong to Anthropic, OpenAI, and Google. Phemios is an independent project.
- Antigravity saves every conversation. Phemios deletes the ones that it creates for the notes, and no others. If a run is stopped by force or the deletion fails, one can remain.

</details>

## Develop

Phemios is the singer in Homer's Odyssey. He tells the old stories with a lyre, so that nobody forgets them. In the picture, each light that reaches the lyre becomes a star: your sessions become notes. The three bars of the E are its strings.

`selection/` finds the account, project, and model. `transcript/` reads sessions. `summary/` calls the model. `store/` keeps the notes.
`utils/` connects Phemios to the settings and events of each agent. `sweep.py` connects the parts, and `hook.py` starts them.

```bash
uv run ruff format --check && uv run ruff check && uv run ty check && uv run pyright && uv run pytest
```

## License

[MIT](LICENSE)

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/dawn.png">
    <img src="docs/dawn.svg" alt="The sun rises above the same sea" width="100%">
  </picture>
</p>
