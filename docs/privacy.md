# Privacy

Velanovus runs on your computer and talks only to your local `llama-server`, unless you turn on `internet`,
plus one question to GitHub about new versions (below).

### New versions

With `update_check` on (the default), Velanovus asks `https://github.com/ignaciosua/velanovus/releases/latest`
at most twice a day, only to learn the newest version number. GitHub sees your IP address, as when you
visit the page; nothing about you, your conversations or your settings is sent. The download happens only
when you choose *Update* (or run `velanovus update`). Turn it off with `"update_check": false` in
`local.json` or `VELANOVUS_UPDATE_CHECK=false`. The public web version never asks.

## What leaves your computer

Nothing, with the default settings. Velanovus and the model server listen only on `127.0.0.1`, the interface loads no
remote fonts, scripts or images, and there is no telemetry. The automated
browser test fails if the page makes any request outside `127.0.0.1`.

Velanovus, llama.cpp, models and catalogs are downloaded only by the commands you run
(`./scripts/setup`, `./scripts/models get …`).

### Velanovus Web (only if you choose it)

There are two ways to use Velanovus, and the installer asks which one:

| Name | Where the chat runs | What leaves your computer |
|---|---|---|
| **Private** (default) | On your computer | Nothing |
| **Velanovus Web** | On velanovus.com, through its public API (`/api/v1`) | The text of each conversation, and your IP address |

The installer offers Velanovus Web first only when this computer cannot run the smallest model, or when the
private install does not start; otherwise you have to pick it. It asks you to confirm after saying what
is sent. It then gets an API key from velanovus.com (stored in `~/.config/velanovus/web-key`, 0600) and
writes `web_api` and `web_key_file` in `local.json`. Attached files are refused instead of sent, the folder
agent does not run (your files would leave), and notes, history and settings stay on your computer. Each
page shows a banner that cannot be closed, and `velanovus status` and `velanovus doctor` say it too.
The key's limits are those of the public API: 6 messages a minute and 1000 a day, and the website goes first.
Back to private: `velanovus setup --private` (or choose *Private* in `velanovus setup`).

### From your phone at home (only if you turn it on)

`velanovus setup --lan` makes Velanovus also listen on your home network (port 8091), so your phone can
use it. It is off by default. Nothing goes through other companies' servers: the phone talks straight to
your computer, over HTTPS with a certificate this computer makes (the phone warns the first time; compare
the fingerprint shown in *Your data → Use from your phone*). Only devices paired with a one-time code
from the computer get in; each one gets its own key, listed there, and *×* takes it away. Paired
devices use the computer's conversations and memory but see what the public site shows: the folder
agent, scheduled tasks and diagnostics stay on the computer. If your firewall blocks the port, allow
it only for your home network (`sudo ufw allow from 192.168.0.0/16 to any port 8091`).

### If you turn on `internet`

It is off by default (`./scripts/setup --reconfigure --internet` / `--no-internet`). When it is on,
a question about one of these topics contacts the source directly from your computer, so the source
sees your IP address and what this table says. Your message, files and history are not sent.

| Topic | Source | What is sent |
|---|---|---|
| Weather in Mexico | Servicio Meteorológico Nacional (smn.conagua.gob.mx) | Nothing about you: the table of all towns is downloaded |
| Weather elsewhere, or "right now" | open-meteo.com | Coordinates of the place, rounded to about 10 km |
| Exchange rates | banxico.org.mx, ecb.europa.eu, floatrates.com | Nothing: today's tables are downloaded |
| News | The RSS feeds of 13 media outlets | Nothing: the whole feeds are downloaded; your topic is searched locally |
| Web search (only with `search_url`) | Your SearXNG server, the search engines it uses, and up to 6 result pages | The search words, and a visit to each page |
| Stocks (only with `finnhub_key_file`) | finnhub.io | The stock symbol and your key |

Downloads are kept in the `internet` folder of your data folder to avoid repeating them (30 minutes
to 3 hours; stock symbols, a week). Web searches are remembered in memory only. Experts refuse
addresses of your own computer or network, except the search server you configured.

## What is stored, and where

Everything is under `~/.local/share/velanovus/data/`, readable only by your user.

| Data | How long |
|---|---|
| Conversations, the files you attach and the files Velanovus creates | Until you delete them, or 30 days without using the conversation |
| Memory: facts about you, noted by the model after a conversation is idle for 5 minutes | **Off until you turn it on** in *Memory*. 30 days. The folder agent reads it too, and saves a fact only when you approve it |
| Notes: the title and text you save | Until you delete them |
| Folder agent: its last 20 conversations per folder, and the lessons it learned there ([agent.md](agent.md#what-it-learns)) | Until you delete them. *Delete all my data* on this computer erases both |
| Scheduled tasks: what to do and at what time | Until you delete them in *Scheduled*. Each run is a normal conversation |
| Links you create with *Share* | 30 days, or until you remove them. They open only where this app can be reached |
| `install.key`, which signs your session | Until you delete the folder |

Outside that folder:

- **[Skill Caster](skill-caster.md):** `~/.local/share/velanovus/habilidades/`, only if you have more than 30 agent
  skills. An index of your skills and, for 30 days, the requests with which the agent loaded one, to
  learn which skills serve you. *Delete all my data* on this computer erases those requests and what
  was learned from them; with `--no-history` they are never saved.
- **Restore points:** `~/.local/state/velanovus/agente/puntos/`. Copies of the folders where the agent worked, including small
  ignored files such as `.env`, readable only by you. *Undo* needs them, so *Delete all my data* leaves them: delete that folder yourself.
- **Settings:** `~/.config/velanovus/local.json`. Paths and options, no secrets.
- **Logs:** `~/.local/state/velanovus/`. Starts, stops, timings and error types, never the text of
  messages. An automated test sends a marked message and checks that it appears only in its
  conversation file, and nowhere after deleting it. `llama-server.log` is written by `llama-server`.
- **Browser:** the cookie `cliente`, and your choices of language, theme and the like.

## With the experts

The Python experts run on your computer, on a local port protected by a random key.

- **Files you attach** are read by the experts and the local model. They go nowhere else.
- **Voice:** dictated audio is deleted once it is transcribed. Audio files you attach are kept with
  the conversation.
- **Pictures, songs and videos** are made by local programs. Pictures carry a mark that says they
  were made by AI.
- **Faces** are located, never identified.

## Deleting

- **Delete** on a conversation removes it and its files.
- **Memory** lists every remembered fact; delete one or all of them.
- **Your data → Delete all my data** removes conversations, files, notes, memory and links of your
  browser session, and revokes its API key. **Download my data** gives you a copy first.
- **Memory-only mode** (`--no-history`) keeps all of the above in a folder in memory that is removed
  when Velanovus stops.
- `./scripts/uninstall` keeps your data and prints the commands to delete it.

Deleting removes the files; like any normal file deletion, it does not overwrite the
disk blocks. Copies you made yourself (exports, backups) are not affected and are yours
to delete. Use full-disk encryption if that matters for you.

## Sessions

Each browser profile gets its own session and only sees its own conversations. Anyone
with access to your user account on this computer can read the files above.
