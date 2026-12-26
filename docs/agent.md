# Folder agent and desktop app

*In Spanish the folder agent is called «agente en carpetas». Every part has its name in the
[glossary](glosario.md).*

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

The first time you use a folder, Velanovus asks one thing: how much it decides on its own there
([modes](#modes)). You can change it later, and it is remembered per folder. Allowed folders are listed
when the agent opens; *Remove* takes the permission away and leaves the files as they are.
You cannot allow `/` or your whole home folder.

## It works until it is done

A request is an *assignment* (encargo): it runs in Velanovus, not in the page.

- **Close the page if you want.** The work goes on, and you find it where it was when you come back.
  With `notify-send`, the system tells you when it finishes or needs you. In autonomous mode it also
  survives a restart: it continues from the last complete step.
- **It stops when it is stuck**, not after a number of steps: the same action with the same result,
  many errors in a row, or 3 hours of work. Before that it is told to try another way. *Stop* always works.
- **It checks before saying it is done.** If it changed files, in autonomous mode it is asked to run
  the project's tests or another check. Then a second reading, without the conversation, compares your
  request with what really changed. If something is missing it goes back to work, twice at most. You see
  *Checked*, or a warning that it could not be fully checked. The same model does this reading, so it
  helps but it is not a guarantee.
- **Questions come together at the end.** In autonomous mode, what needs your permission is set aside
  while it does the rest.
- **It can use the experts** you installed: read a PDF, transcribe, translate, make a picture… They get
  copies, and what they make is saved as new files, never over an existing one.
- **Scheduled**: "every Monday at 8, update report.md with the new sales" in the agent's page starts an
  assignment at that time. Only in folders in autonomous mode, since nobody will be there to answer.

## What it learns

After an assignment that was checked with a command that passed, the agent may keep a *lesson* for that
folder: which command tests the project, or what solved something that had failed several times. A lesson
is used only in its folder and only as a hint. *What it learned* (`/lecciones` in the terminal) lists them
and deletes them; undoing a whole assignment deletes what it taught, and *Delete all my data* deletes them
all. `"aprender": false` in [`agente.json`](#agentejson) turns it off. With `--no-history` nothing is kept.

## Conversations, `AGENTS.md` and long tasks

- Each conversation is saved in `~/.local/share/velanovus/agente/sesiones/` (the last 20 per
  folder) and its address carries `?sesion=…`: reloading the page brings it back, and *New
  conversation* lists the recent ones. In the terminal, `velanovus -c` continues the last one and
  `/nueva` starts another.
- If the folder has an `AGENTS.md` file, the agent reads it at the start (the first 6000 characters)
  and follows it: how to build, test, the style of the project.
- When a conversation gets close to the model's memory, Velanovus shortens old command outputs (saving full long outputs to a temporary log the agent can inspect) and then summarizes the earlier part, and says so. Large files can be read by line range (`leer` with `desde`/`hasta`), and `explorar` runs a read-only subagent in an isolated context for broad investigations. The last request and the steps after it stay whole.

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
- **Skill Caster** chooses among them. With up to 30 skills the agent sees them all; with more, it
  gets the 8 that best match your request and can search for others, among thousands or millions. It
  learns which ones serve you. How it works, what to install and measurements:
  [skill-caster.md](skill-caster.md).

## Modes

| Mode | Reads | Changes files | Runs commands |
|---|---|---|---|
| `planear` (plan) | yes | no | no |
| `preguntar` (ask) | yes | asks first, with the diff | asks first |
| `editar` (edit) | yes | yes | asks first |
| `auto` (autonomous, recommended) | yes | yes | yes, in the box |

In every mode it asks before touching what [cannot be undone](#undo), and before going to the internet.
The one exception: if you choose *Always allow downloads from known package repositories*, commands in that
folder can reach PyPI, npm, Yarn, crates.io and the Go proxy over HTTPS, and nothing else. There is no mode with full access to your
computer.

## Undo

Before every change, Velanovus saves a restore point in its own git repository
(`~/.local/state/velanovus/agente/puntos/`), never in your project's `.git`. *Undo* (or
`/deshacer` in the terminal) puts the folder back as it was before that step; *Redo* takes
it forward again. *Undo everything* (`/deshacer todo`) does it for the whole last request.

Small files ignored by `.gitignore`, such as `.env`, are saved too. Not saved: files over 50 MB, large
ignored folders (over 20 MB or 2,000 files), `.git` and repositories inside the folder. The agent asks
before changing those, and commands that run without asking see them as read-only. What can be generated
again, such as `node_modules` or `__pycache__`, is neither saved nor protected. Without
`git` the agent can only read (`sudo apt install git`).

## Commands

Commands run with bubblewrap (`sudo apt install bubblewrap`): no internet unless you approve
it, only the folder is writable, `/usr` and `/etc` are read-only, your home folder is not
visible (only toolchains such as `~/.cargo` or `~/go`, read-only), 120 seconds at most.
*Always allow this command here* remembers a simple command (no `;`, `|`, `&&` or
redirections) for that folder.

The agent opens the HTML pages it makes in a real browser, with the tool `pagina`: it sees the errors, the console and the
text, and can fill in fields and click to test them. It needs Linux with bubblewrap and Chrome, Edge, Brave or Chromium
installed (not the snap package). The browser has no internet, no access to your profile, and cannot change the folder.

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
      "nunca": ["git push"],
      "descargas": false,
      "aprender": true
    }
  ]
}
```

`descargas` allows downloads from the known package repositories, and `aprender` keeps lessons.
`nunca` (never) wins over every mode and rule; `siempre` (always) applies only to simple
commands.

## Terminal commands

Inside `velanovus agente`: `/modo MODE`, `/deshacer`, `/deshacer todo`, `/lecciones`, `/nueva` (new conversation),
`/salir` (or Ctrl+D). Ctrl+C stops the current turn.

## Desktop app

`velanovus app` downloads Electron v45.8.2 the first time (~119 MB, from its official release,
checked against a pinned SHA-256) into `~/.local/share/velanovus/escritorio`, starts
Velanovus if it is not running and opens its window. The window has no access to Node, only
navigates inside the local Velanovus (other links open in your browser) and allows the
microphone only for it.

On Ubuntu 23.10 and newer, Chromium's sandbox needs an AppArmor rule for this Electron. The
[.deb installer](installers.md) adds it. If you installed with the command instead,
`velanovus app` in a terminal prints the two `sudo` commands; until then it opens Velanovus
in the browser. `velanovus doctor` says whether the rule is needed.

## Safety

Only the Velanovus page on this computer can command the agent: other web pages, other
devices and the public proxy get 403 or 404. File contents are shown as text and the model is
told they are data, not instructions. The agent cannot leave the folder through `..` or
symbolic links, and cannot touch `.git` folders.
