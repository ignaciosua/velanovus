# Troubleshooting

Start with:

```bash
./scripts/doctor --configured   # checks the machine, config, llama-server, model, data folder
./scripts/status                # running / degraded / stopped, and why
```

Logs are in `~/.local/state/velanovus/` (`api.log` and `llama-server.log`). They never
contain message text. Exit codes of every script: `0` ok, `1` failure, `2` invalid usage
or configuration.

| Symptom | What to check and how to recover |
|---|---|
| `port … is in use by another program` | Something else uses `8090` or `8098`. Do not stop it; pick free ports: `./scripts/setup --reconfigure --listen 127.0.0.1:8190 --model-url http://127.0.0.1:8198` |
| `llama-server crashed with SIGILL` | The llama.cpp build needs CPU instructions yours lacks. Check `grep -m1 -o -w avx2 /proc/cpuinfo`; use another build or compile llama.cpp on this machine |
| `missing shared libraries (.so)` | Extract the whole llama.cpp archive and point `--llama-server` to the binary inside it, next to its `lib*.so` files |
| `start` waits and then says the model is not ready | First load of a large model from a slow disk can take minutes: raise `startup_timeout_sec`. Check `llama-server.log` for out-of-memory or file errors |
| `status` says `degraded`, model `loading` | The model is still loading; wait and run `status` again |
| `status` says `degraded`, model `unreachable` | llama-server stopped. With a managed server Velanovus stops too: run `./scripts/start` and read `llama-server.log`. With an external server, start it and check `model_url` |
| The answer area shows an error | The message names the cause (loading, too long for the context, API key mismatch…). For "too long", shorten it, start a new chat, or raise `context` if the model and memory allow |
| Answers are empty | Some reasoning models spend all tokens "thinking"; Velanovus hides that part. Use an instruct model or raise `context` |
| Everything worked, then the process vanished | Probably out of memory: check `dmesg | tail` for "Killed process". Lower `context`, keep `parallel` at 1, or use a smaller model |
| Works in `curl`, fails with a proxy set | Velanovus and the scripts ignore proxies for `127.0.0.1`. If a browser extension or system proxy intercepts loopback, exclude `127.0.0.1` |
| Conversations are gone | Check you use the same browser profile (the session is a cookie), that `history` is `true`, that `data_dir` points to the same folder, and that `install.key` was copied with it |
| The page looks old after an update | Compare `~/.local/share/velanovus/bin/velanovus -version` with the version in `./scripts/status`; restart, then reload the page |
| A checksum does not match | Do not install it. Download again from the official page and compare again |
| Disk full or permission denied | `doctor` shows free space and `data_dir` permissions (must be `0700`). Free space or move `data_dir` (see `docs/configuration.md`); your existing files are not modified |
| The desktop app opens in the browser instead, or says it needs an AppArmor rule | Ubuntu 23.10 and newer restrict Chromium's sandbox. Run `velanovus app` in a terminal: it prints the two `sudo` commands that allow its Electron, once. The [.deb installer](installers.md) adds the same rule |
| "esa carpeta no está permitida" in the folder agent | Open the folder from the agent page (*Open folder…*) or with `velanovus agente FOLDER`; `/` and the whole home folder are never allowed |
| "bubblewrap could not create the sandbox" (running code, or agent commands) | Ubuntu 24.04 and newer block it with AppArmor. Allow it once: `printf 'abi <abi/4.0>,\ninclude <tunables/global>\nprofile bwrap /usr/bin/bwrap flags=(unconfined) {\n  userns,\n}\n' \| sudo tee /etc/apparmor.d/bwrap && sudo systemctl reload apparmor` |
| `config … unknown field` or another config error | The message names the key. Fix `~/.config/velanovus/local.json` or rerun `./scripts/setup --reconfigure` |

Still stuck? Open an issue with the output of `./scripts/doctor --configured` and
`./scripts/status`. Do not include your conversations, `install.key` or cookies.
