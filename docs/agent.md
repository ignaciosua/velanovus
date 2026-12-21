# Folder agent and desktop app

The folder agent works inside one folder of your computer: it reads, creates and edits files,
and can run commands, with your approval. Each session is fixed to one folder; it sees and
changes only what is inside it.

## Open it

- **Desktop app**: Velanovus in the applications menu, or `velanovus app`. In the app's
  *Agent in folders* page, *Open folder…* uses the system folder picker.
- **Browser**: menu → *Agent in folders* (`http://127.0.0.1:8090/agente.html`). *Open
  folder…* shows a folder explorer.
- **Terminal**: `velanovus` inside the folder, like other coding agents, or `velanovus ~/my-project`
  (`velanovus agente` is the same). It starts Velanovus if it is stopped. It refuses `/` and your whole
  home folder: open it inside a project folder.

The first time you use a folder, Velanovus asks before allowing it. Allowed folders are listed
when the agent opens; *Remove* takes the permission away and leaves the files as they are.
You cannot allow `/` or your whole home folder.

## Conversations, `AGENTS.md` and long tasks

- Each conversation is saved in `~/.local/share/velanovus/agente/sesiones/` (the last 20 per
  folder) and its address carries `?sesion=…`: reloading the page brings it back, and *New
  conversation* lists the recent ones. In the terminal, `velanovus -c` continues the last one and
  `/nueva` starts another.
- If the folder has an `AGENTS.md` file, the agent reads it at the start (the first 6000 characters)
  and follows it: how to build, test, the style of the project.
- When a conversation gets close to the model's memory, Velanovus shortens old command outputs and
  then summarizes the earlier part, and says so. The last request and the steps after it stay whole.

## Memory and skills

- If memory is on (*Memory* in the chat, or `/memoria on` in the terminal), the agent knows what
  Velanovus remembers about you. When you tell it something lasting ("I prefer short tests"), it can
  offer to remember it: it always asks first, in every mode. The terminal keeps its own memory,
  separate from the browser's; `/memoria` shows it.
- Skills are folders with a `SKILL.md` file, the [Agent Skills](https://agentskills.io) format other
  agents use: a `name` and a `description` at the top, then the instructions. Put yours in
  `~/.config/velanovus/skills/NAME/SKILL.md` (every folder) or in the project's
  `.agents/skills/NAME/SKILL.md` (that folder only). The agent sees only the names and descriptions
  and loads a skill when the task needs it. A skill never changes the mode's permissions, and
  Velanovus never creates one by itself.
- With up to 30 skills the agent sees them all. With more, the Python experts pick the 8 that best
  match your request, and the agent can search for others. This works with thousands or millions of
  skills: in our test a search among one million took 0.8 to 1.5 seconds.
  - Searching by words always works. `./scripts/models get qwen3_emb` (1.1 GiB) adds searching by
    meaning, also when you ask in one language and the skill is written in another; `e5` does it
    too, less precisely. New skills are found by words at once, and by meaning after they are
    indexed in the background: about 10 per second with a GPU, 1 to 2 without one.
  - From 200 skills on, Velanovus tunes the search for *your* skills when the experts are idle. The
    local model writes example requests, and those are combined with the skills you really used. The
    result is kept only if it does better on examples it has not seen. It repeats when there are
    enough new skills or uses. Undoing what the agent did counts against the skill it had loaded.
  - It waits when less than 4 GB of memory is free. Without the experts, the agent sees the first
    30 skills by name.

## Modes

| Mode | Reads | Changes files | Runs commands |
|---|---|---|---|
| `planear` (plan) | yes | no | no |
| `preguntar` (ask, default) | yes | asks first, with the diff | asks first |
| `editar` (edit) | yes | yes | asks first |
| `auto` | yes | yes | yes, in the box |

Commands that want the internet always ask. There is no mode with full access to your
computer.

## Undo

Before every change, Velanovus saves a restore point in its own git repository
(`~/.local/state/velanovus/agente/puntos/`), never in your project's `.git`. *Undo* (or
`/deshacer` in the terminal) puts the folder back as it was before that step; *Redo* takes
it forward again. Files ignored by `.gitignore` and files over 50 MB are not saved. Without
`git` the agent can only read (`sudo apt install git`).

## Commands

Commands run with bubblewrap (`sudo apt install bubblewrap`): no internet unless you approve
it, only the folder is writable, `/usr` and `/etc` are read-only, your home folder is not
visible (only toolchains such as `~/.cargo` or `~/go`, read-only), 120 seconds at most.
*Always allow this command here* remembers a simple command (no `;`, `|`, `&&` or
redirections) for that folder.

## `agente.json`

Next to `local.json` (`~/.config/velanovus/agente.json`). The pages and `velanovus agente`
write it; you can also edit it while Velanovus runs:

```json
{
  "carpetas": [
    {
      "ruta": "/home/me/my-project",
      "modo": "preguntar",
      "siempre": ["go test ./..."],
      "nunca": ["git push"]
    }
  ]
}
```

`nunca` (never) wins over every mode and rule; `siempre` (always) applies only to simple
commands.

## Terminal commands

Inside `velanovus agente`: `/modo MODE`, `/deshacer`, `/nueva` (new conversation),
`/salir` (or Ctrl+D). Ctrl+C stops the current turn.

## Desktop app

`velanovus app` downloads Electron v45.8.2 the first time (~119 MB, from its official release,
checked against a pinned SHA-256) into `~/.local/share/velanovus/escritorio`, starts
Velanovus if it is not running and opens its window. The window has no access to Node, only
navigates inside the local Velanovus (other links open in your browser) and allows the
microphone only for it.

On Ubuntu 23.10 and newer, Chromium's sandbox needs an AppArmor rule for this Electron.
`velanovus app` in a terminal prints the two `sudo` commands; until then it opens Velanovus
in the browser. `velanovus doctor` says whether the rule is needed.

## Safety

Only the Velanovus page on this computer can command the agent: other web pages, other
devices and the public proxy get 403 or 404. File contents are shown as text and the model is
told they are data, not instructions. The agent cannot leave the folder through `..` or
symbolic links, and cannot touch `.git` folders.
