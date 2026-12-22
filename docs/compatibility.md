# Compatibility and roadmap

**Available**: works after `setup`. **Optional**: off until you install or turn on what it needs;
[models.md](models.md) has the steps. Everything below is checked by automated tests; the last column
says what was also tried with the real models.

| Capability | Status | Notes and real checks |
|---|---|---|
| Linux x86_64, regular user, CPU | Available | Install, start, stop and uninstall tested in a fresh home folder |
| GPU | Available | Vulkan: the same downloads for NVIDIA, AMD and Intel, with the CPU as fallback. Tested on one NVIDIA RTX 4060 Ti; AMD and Intel not tested |
| Chat with a local GGUF model | Available | Bonsai 2 4B, 9B and 27B. The 2B chats, but rarely calls the experts (exact calculations, documents, photos): use it only with less than 5 GiB of RAM |
| English and Spanish interface | Available | Some experts answer better in Spanish |
| Conversations, notes, search, export, deletion | Available | |
| History in memory only | Optional | `--no-history` |
| Memory between conversations | Optional | Off until you turn it on |
| Exact experts: calculator, units, dates, formulas, QR codes, formats | Available | |
| Documents: read and create Word, PDF, Excel and PowerPoint | Available | PDF needs LibreOffice, Chrome or Chromium |
| Compress and unpack files | Available | Needs `ffmpeg` for audio and video. No 7z or rar |
| Games, simulations and web pages | Available | Use a 27B model for good results. Sprites, sounds and 3D models are optional downloads |
| Voice: dictation, transcription, reading aloud, subtitles, dubbing | Optional | Tried with synthetic voices and public samples; continuous voice mode not tried with a real microphone |
| Photos: read, describe, find, cut out, enlarge | Optional | A few real photos. Enlarges to Full HD, and from Full HD to 4K |
| Draw and edit pictures | Optional | Bonsai Image: 1024 px in 6.9 s on the RTX 4060 Ti. An edit at 1360×768 took 17 s; it made the scene night with a moon as asked, but did not change the color of the lighthouse |
| Stick figure videos | Optional | Backgrounds and objects tried with the real image engine |
| Songs, radio spots and music videos | Optional | Tried with the real engine: a 49 s song in 55 s on the RTX 4060 Ti, up to 5.4 GiB of GPU memory. Music videos only with a simulated image engine |
| Translation, summaries, data extraction, search in your documents | Optional | |
| Places, Wikipedia, offline | Optional | Tried with the complete downloads |
| Weather, exchange rates, news, web search, stocks | Optional | Off by default: they use the internet |
| Run Python code | Optional | Off by default; needs `bubblewrap` |
| Folder agent, in the browser, the desktop app and the terminal | Available | Needs `git` to change files and `bubblewrap` to run commands. Tried with the 4B model |
| Skill Caster | Available | Needs the experts. Tried with 400 real skills and the 4B model; one million only with simulated data. [Measurements](skill-caster.md#measurements) |
| Scheduled tasks | Available | Only while Velanovus is running. Tried with the 4B model: one task ran on time |
| API compatible with OpenAI | Available | On your computer only, with a key you create |
| Make 3D models from a photo or a name | Optional | NVIDIA GPU only. Tried with the real model: from a photo in the chat, 108 s on the RTX 4060 Ti with the 27B chat model loaded, up to 1.8 GiB more of GPU memory. From a name: 145 s. Five new models for a game: 8.5 minutes; regional objects can come out generic |
| Guided installation (`scripts/install`) | Available | Tried in a fresh home folder with spaces: 4B with vision, 27B (download interrupted and resumed), adding and removing photos, switching models, pictures and music with the real engines |
| One-command install (`get.sh`) and the `velanovus` command | Available | Tried from scratch with the v0.2.0 package in a home folder with spaces, `env -i` and `PATH` without `/sbin`: arrow-key menus, 4B chat, started and passed `smoke` in 2 min 52 s; `status`, `open`, `update`, `doctor`, `stop` and `uninstall` |
| Remove a model's refusals (abliteration) | Optional, advanced | NVIDIA GPU. Tried with the scripts on Qwen3.5 0.8B: Heretic (30 trials, 789 s) and OBLITERATUS (147 s); both results answer correctly as Velanovus's chat model. Not yet installed through `scripts/install`; Qwen3.5 4B not tried with `--max-kl` |
| PentAGI installer | Optional, advanced | Tried on 2026-12-21 through the setup assistant: Docker without root, the four containers up, web login, stopped and removed ([details](configuration.md#optional-tools-installed-outside-velanovus)). No security test was run with it |
| Windows 10/11 x86_64 | Available, with [differences](windows.md) | Tried on one Windows 10 PC with a 2010 processor and a GTX 1650 Super: install, 4B chat on the GPU, folder agent with undo, update from the interface and uninstall. The experts only by automated tests, without their models |
| macOS, ARM, containers | Pending | Not tried |
| Phone at home (`velanovus setup --lan`) | Optional | HTTPS and pairing checked with the real program on a home network for a few seconds; not tried from a real phone |
| Use from the internet | Not supported | |
| Telemetry, accounts, bundled models | Excluded | |
