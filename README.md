# Velanovus

**English** · [Español](README.es.md)

Velanovus is a private chat app that runs entirely on your own computer. You talk to a
local language model from your browser; nothing is sent to the internet, there are no
accounts and no telemetry. Its interface is available in English and Spanish.

It is a small Go program that serves the web interface on `127.0.0.1` and talks to
[llama.cpp](https://github.com/ggml-org/llama.cpp)'s `llama-server`, which runs a
GGUF model that you choose.

## What it does

Works after the install below:

- Chat with streaming answers, notes, search, export and deletion. English and Spanish.
- Attach PDF, Word, Excel, PowerPoint, text and code; create Word, PDF, Excel and PowerPoint files.
- Exact experts: calculator, units, dates, QR codes, file formats, compress and unpack.
- Games, simulations and web pages that run inside the chat. A 27B model is recommended for these.
- A folder agent that works in a folder of yours until the task is done, and checks it: files, commands, experts
  ([docs/agent.md](docs/agent.md)), with [Skill Caster](docs/skill-caster.md) to choose among your skills.
- Scheduled tasks: «every evening at 9 …», «every Monday at 8 …».
- A local API compatible with OpenAI ([docs/api.md](docs/api.md)).

Optional; each one appears when you install what it needs ([docs/models.md](docs/models.md)):

- Voice: dictation, transcription, reading aloud, subtitles and dubbing.
- Photos: read text, describe, find, cut out and enlarge. Draw and edit pictures.
- Stick figure videos. Songs and music videos, with music by [ACE Music](https://acemusic.ai).
- 3D models from a photo, with [Idol](https://huggingface.co/speridlabs/idol) (NVIDIA GPU).
- Translation, search in your documents, places and Wikipedia, all offline.
- Memory between chats, off until you turn it on.
- Weather, exchange rates, news and web search. Off by default: they use the internet.
- Guardian mode ([docs/guardian.md](docs/guardian.md)): off by default; local self-protection, user-level watchdog, custom broad-spectrum scanner (+ optional local ClamAV/YARA), reversible quarantine, and read-only ALL IN deep hunt.
- Advanced: remove a model's refusals (abliteration), and install PentAGI for authorized security tests.

Limits: 64-bit (x86_64) Linux and Windows 10/11, with or without a GPU. Some things are missing on Windows: [docs/windows.md](docs/windows.md). It listens only on `127.0.0.1`, unless you turn on
use from your phone at home (`velanovus setup --lan`). It is not made to be opened to the internet. [docs/compatibility.md](docs/compatibility.md) says what has been tested.

## Requirements

- Linux x86_64, a regular (non-root) user, `bash` and `curl`; or 64-bit Windows 10 (1809) or 11.
- Memory and disk: 5 GiB of RAM and 4 GiB of free disk for the chat alone; about 18 GiB of disk for the
  recommended set with the largest model.
- To build from source: Git. The setup assistant downloads Go if you do not have it, and removes it afterwards.
- Python 3.12–3.14 with `venv` (on Ubuntu 24.04 or newer: `sudo apt install python3-venv`). The one-command install brings its own if there is none.
- `ffmpeg` for audio and video. A GPU is optional.

## Install with a double click

- **Windows 10/11:** download [Velanovus-Setup.cmd](https://github.com/ignaciosua/velanovus/releases/latest/download/Velanovus-Setup.cmd) and open it.
- **Ubuntu, Debian, Linux Mint:** download [velanovus-setup.deb](https://github.com/ignaciosua/velanovus/releases/latest/download/velanovus-setup.deb), install it and open **Velanovus** in the applications menu.

A window opens and asks what you want to install. What each file does, and the warning Windows may show:
[docs/installers.md](docs/installers.md).

## Quick install: one command

| System | Open | Run |
|---|---|---|
| Linux x86_64 | a terminal | `curl -fsSL https://velanovus.com/install \| bash` |
| Linux without `curl` | a terminal | `wget -qO- https://velanovus.com/install \| bash` (it tells you the command to add `curl`) |
| Windows 10/11 | PowerShell | `irm https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.ps1 \| iex` |
| macOS | | not supported yet |

It downloads the newest release, checks it against its `SHA256SUMS`, installs it for your user in
`~/.local/share/velanovus/app` with a `velanovus` command in `~/.local/bin`, and opens the guided
assistant (section 2) with arrow-key menus; at the end it opens your browser. No `sudo`. If there is no
usable Python it downloads one only for Velanovus, and it adds `~/.local/bin` to `PATH` in `~/.bashrc`
(`--no-modify-path` to skip). Options for the setup assistant go after
`bash -s --`, for example `... | bash -s -- --yes --preset recomendado --accept futo`; with
`--no-onboard` it only installs the program. `velanovus.com/install` only redirects to [scripts/get.sh](scripts/get.sh) in this repository. If you
prefer to read it first: download it, read it, then run `bash get.sh`.

Afterwards: `velanovus status`, `velanovus stop`, `velanovus start`, `velanovus open`,
`velanovus setup` (add or remove things), `velanovus update` (newest release, keeps your settings
and models) and `velanovus help`. The manual way follows.

## 1. Get Velanovus

**Option A, release binary (recommended).** From the
[Releases page](https://github.com/ignaciosua/velanovus/releases) download
`velanovus-<version>-linux-amd64.tar.gz` and `SHA256SUMS`, then:

```bash
sha256sum -c --ignore-missing SHA256SUMS
tar -xzf velanovus-<version>-linux-amd64.tar.gz
cd velanovus-<version>-linux-amd64
```

**Option B, from source.**

```bash
git clone https://github.com/ignaciosua/velanovus.git
cd velanovus
```

## 2. Install it

From the Velanovus folder:

```bash
./scripts/install
```

It looks at your computer, recommends a chat model, asks what you want (voice, photos, pictures,
music, 3D…) with the size of each thing, shows the licenses you must accept, downloads everything
from its official source checking it, and starts Velanovus. If it is interrupted, run the same
command again and it continues. Run it later to add things, or with `--remove` to take them away.

- **Private by default**: everything runs on your computer and nothing leaves it. The first question is how
  you want to use it: *Private* or *Velanovus Web*. Velanovus Web is offered first only when this computer
  cannot run the smallest model (less than 3 GiB of memory or of disk), or when the local install does not
  start; you can also pick it. With it, your messages are processed on velanovus.com (files, the folder
  agent, notes and history stay here) and a banner says so in every page and in `velanovus status`.
  Without questions: `--web`; back to private: `velanovus setup --private`. [docs/privacy.md](docs/privacy.md)
- It never uses `sudo`, except for PentAGI if you choose it, and only after showing you the commands and
  asking. If a program is missing, it tells you the command to install it.
- If another program uses the usual port, it picks a free one and tells you the address.
- Without questions, for servers and AI agents: `./scripts/install --yes --preset recomendado --accept futo`.
- To use your own model: `./scripts/install --model /path/model.gguf`. To do each step by hand:
  [docs/models.md](docs/models.md).
- `start` runs Velanovus in the background and prints its address; closing the terminal
  does not stop it.
- `smoke` sends one Spanish and one English test message, checks the streamed answers,
  and deletes those test conversations. It must end with `smoke ok`.

Every script has `--help`.

## 3. Use it

Open **http://127.0.0.1:8090** (the address `start` printed). Then:

- The interface appears in your browser's language (or the one fixed with `--lang es|en`);
  switch with the `ES / EN` selector.
- Write a message and press Enter. *Stop* ends an answer at once.
- Conversations are listed on the left. They are kept across restarts and deleted after
  30 days without use. With `--no-history` nothing is kept.
- *Your data* lets you download everything or delete it.

**Folder agent and desktop app.** *Agent in folders* (in the menu, or in a terminal just
`cd ~/my-project && velanovus`, or `velanovus ~/my-project`) works inside one folder: it reads, creates and edits files and runs
commands, asking first, and every change can be undone. `velanovus app` (also in the
applications menu) opens Velanovus as a desktop app. See [docs/agent.md](docs/agent.md).

**Skill Caster.** Give the agent your own guides (`SKILL.md`). With more than 30, Skill Caster picks
the ones that match each request, among thousands or millions, and learns on your computer which
ones serve you. See [docs/skill-caster.md](docs/skill-caster.md).

No browser, or scripting it? The same actions are available as a local HTTP API with `curl`:
see [docs/api.md](docs/api.md).

## 4. Change settings or move your data

```bash
./scripts/stop
./scripts/setup --reconfigure --lang es      # any setup option, e.g. --listen, --model, --no-history, --internet
./scripts/doctor --configured && ./scripts/start && ./scripts/smoke
```

Settings live in `~/.config/velanovus/local.json` and conversations in
`~/.local/share/velanovus/data/`. When changing the model, check its SHA-256, license,
context size and memory needs. To move your data, stop Velanovus and copy the whole data
folder, **including `install.key`**, with `cp -a`. Details:
[docs/configuration.md](docs/configuration.md).

## 5. Update or roll back

When there is a new version, the app and the browser show a notice with *Update*, *What's new* and
*Later*, and `velanovus status` says so too; nothing is downloaded until you choose (turn the notice off
with `update_check`, see [docs/privacy.md](docs/privacy.md)).

If you installed with the one command: *Update* in the notice, or `velanovus update` (back up first as below; the previous
version stays in `~/.local/share/velanovus/app`). Otherwise:

```bash
./scripts/stop
~/.local/share/velanovus/bin/velanovus -version                  # note the current version (Option B: the git commit)
cp -a ~/.local/share/velanovus/data ~/velanovus-data-backup       # back up your data
cp -a ~/.config/velanovus/local.json ~/velanovus-local.json.bak  # and your settings
# get the new version (Option A: verify SHA256SUMS and extract; Option B: git pull), then:
./scripts/setup --binary ./bin/velanovus      # Option A; Option B: ./scripts/setup --build
./scripts/doctor --configured && ./scripts/start && ./scripts/smoke
```

`setup` without `--reconfigure` keeps your existing settings. Option B shows the git commit
as version, or `dev` if the folder has no git metadata.

If any step fails, stop, reinstall the previous binary with `./scripts/setup --binary`
(or `--build` on the previous commit), and restore the data folder and `local.json` from
the backups.

## 6. Uninstall

```bash
./scripts/uninstall
```

This stops Velanovus and removes the program and its logs. It **keeps** your conversations
and settings, and prints the exact commands to delete them and the model too. Also delete,
if you no longer need them: `~/llama.cpp` (llama-server and its archive) and any backups you
made in step 5.

## When something fails

Run `./scripts/doctor --configured` and `./scripts/status`, then see
[docs/troubleshooting.md](docs/troubleshooting.md). Logs are in `~/.local/state/velanovus/`
and never contain your messages.

## More

- [docs/installers.md](docs/installers.md): the double-click installers.
- [docs/configuration.md](docs/configuration.md): every setting.
- [docs/models.md](docs/models.md): model recipe, measurements, offline install.
- [docs/privacy.md](docs/privacy.md): what is stored, where, and how deletion works.
- [docs/api.md](docs/api.md): local HTTP API.
- [docs/agent.md](docs/agent.md): folder agent and desktop app.
- [docs/glosario.md](docs/glosario.md): glossary, the name of every part in Spanish and English.
- [docs/skill-caster.md](docs/skill-caster.md): Skill Caster, how the agent chooses among many skills and learns.
- [AGENTS.md](AGENTS.md): unattended install and full verification, for AI agents.
- [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md)

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
