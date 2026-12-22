# Velanovus on Windows

Español: descarga [Velanovus-Setup.cmd](https://github.com/ignaciosua/velanovus/releases/latest/download/Velanovus-Setup.cmd) y haz doble clic, o abre PowerShell y pega el
comando de abajo. Trae los mismos menús que en Linux, en español.

Download [Velanovus-Setup.cmd](https://github.com/ignaciosua/velanovus/releases/latest/download/Velanovus-Setup.cmd) and double-click it ([what it does](installers.md)). Or open PowerShell (a normal one, not as administrator) and run:

```powershell
irm https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.ps1 | iex
```

It needs Windows 10 (1809) or 11, 64-bit. It installs for your user only, brings its own Python, and
adds the `velanovus` command and a Start menu entry. Options go like this:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.ps1))) --yes --preset recomendado --accept futo
```

Then, in a new terminal: `velanovus status`, `stop`, `start`, `open`, `setup`, `doctor`, `update`,
`uninstall`. They do the same as on Linux ([expertos/windows.py](../expertos/windows.py)).

## What is different from Linux

| Thing | On Windows |
|---|---|
| Chat, conversations, vision, Velanovus Web | The same |
| Folder agent | Reads, creates, edits, moves and deletes files, with undo. Needs Git: `winget install Git.Git`. **It does not run commands**: the isolation it uses on Linux (`bubblewrap`) does not exist here |
| Experts (voice, photos, documents, pictures, music…) | **Experimental**: they pass their automated tests, but have not been tried with their real models. Offered by the setup assistant. Need a processor with SSE4.2 (2009 or later); on an older one only the chat and the folder agent are installed |
| Audio and video | Need `ffmpeg`; the setup assistant offers to install it with `winget` |
| Running Python code, 3D models from a photo, abliteration, PentAGI | Linux only for now |
| Desktop app | `velanovus app` opens a window of Edge or Chrome without tabs |
| `history: false` | Not available: Windows has no folder in memory, so Velanovus refuses to start rather than write to disk |
| Notifications of scheduled tasks | Not shown; the result stays in the list of conversations |

## Where things are

Under your user folder: `.local\share\velanovus` (program, models, conversations),
`.config\velanovus` (settings), `.local\state\velanovus` (logs). Your Windows profile keeps other
users out. If you set `data_dir` to another disk, check who can read that folder.

## If something fails

- `velanovus doctor` says what is missing.
- `llama-server does not run (0xc0000135)`: install Microsoft's
  [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
- Slow answers: `velanovus doctor` says whether the chat model uses the GPU. If other programs fill
  its memory, part of the model runs on the processor. A smaller model helps: `velanovus setup`.
