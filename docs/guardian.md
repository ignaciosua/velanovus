# Velanovus Guardian (Local Watchdog & Read-Only Deep Hunt)

Velanovus Guardian is an **optional, strictly local** security watchdog and broad-spectrum file scanner built into
Velanovus. It is **off by default** (`"guardian": "off"` in `local.json`), runs with your normal user rights (never
root), sends zero data off your computer, and **never deletes, moves, or modifies anything automatically**.

> **Scope & honesty:** Guardian is a private, user-level integrity and behavioral watchdog plus a local file scanner.
> It complements—and does not replace—OS security updates or a kernel-level EDR/antivirus.

---

## Profiles (Modes)

| Mode | What it watches | GPU usage |
| --- | --- | --- |
| `off` (default) | Disabled (0 background goroutines) | 0 |
| `velanovus` | Velanovus self-protection: `0600` permissions and integrity of `local.json`, `agente.json`, `.clave`, `aparatos.json`; spikes of blocked HTTP/CSRF/DNS-rebinding/LAN requests; uploaded chat attachments; hostile prompt injection in files read by the agent | 0 in background |
| `system` | Everything in `velanovus` + user-level baseline & deltas for autostart (`~/.config/autostart`, `systemd --user`, `crontab`, `.bashrc`/`.zshrc`/`.profile`, `~/.ssh/authorized_keys`, Windows `Startup`/`HKCU\...\Run`), user processes executing from `/tmp`, `/dev/shm` or `(deleted)` binaries, newly exposed non-loopback local ports (`0.0.0.0`/`::`), idle GPU miner anomalies, and new files in Downloads | 0 in background |

---

## Custom Broad-Spectrum Scanner + Known Malware Engines

The built-in Go scanner (`server/guardian_scanner.go`) is 100% read-only and checks files across multiple layers:

1. **Known-malware SHA-256 IOCs & EICAR:** built-in standard EICAR antivirus test signature plus your optional local
   SHA-256 feed at `$DATA_DIR/guardian/ioc_sha256.txt`.
2. **Filename & magic-byte spoofing:** Unicode BiDi/RLO overrides (`U+202E`), double extensions (`invoice.pdf.sh`),
   and executables (`ELF`, `PE/MZ`, `Mach-O`, `#!/`) disguised with passive extensions (`.pdf`, `.jpg`, `.txt`, etc.).
3. **Broad-spectrum static rules:** reverse shells (`/dev/tcp`, `nc -e`, Python socket+pty), download-and-execute
   stagers (`curl|sh`, PowerShell `-EncodedCommand`), credential/wallet infostealers, cryptominers (`stratum+tcp`,
   `xmrig`), `LD_PRELOAD`/crontab persistence, malicious `.desktop` launchers and `package.json` `postinstall` hooks,
   high-entropy/base64-eval obfuscated scripts, Office OOXML VBA auto-exec macros, and hostile prompt injection.
4. **Optional local ClamAV & YARA:** if `clamdscan`/`clamscan` or `yara` (with `.yar`/`.yara` rules in
   `$DATA_DIR/guardian/rules/`) are installed locally, Guardian runs them locally with zero cloud uploads. Check your
   local setup anytime with:

```bash
velanovus guardian engines
```

---

## ALL IN Mode (Read-Only Deep Hunt)

**ALL IN** performs an explicit, on-demand deep threat hunt across **strictly this computer**:

- **Explicit permission required:** asks for user confirmation (`confirmado: true` in the API, confirmation dialog in
  the UI, prompt or `--yes` in CLI).
- **100% Read-Only:** opens files read-only (`O_RDONLY`); never modifies, moves, quarantines, or deletes files, and
  never kills processes during the hunt.
- **Strictly Local:** inspects only this machine (Velanovus config, user persistence, user processes, local listening
  sockets, `/tmp`, `/dev/shm`, `~/Downloads`, `~/Desktop`, `~/.local/bin`, allowed agent folders, and optional local
  ClamAV/YARA). Never scans other devices or networks.
- **Live SSE progress & cancelable:** streams phases and findings in real time with a **Stop** button, correlates
  multi-signal findings, optionally adds an anti-prompt-injection local AI explanation (the AI sees findings strictly
  as untrusted data and can never silence alerts or run actions), and stores the report under
  `$DATA_DIR/guardian/hunts/` (`0600`).

---

## Safe, User-Confirmed Actions

When an alert is raised, **you** choose whether to act:

- **Reversible quarantine:** moves the individual file into `$DATA_DIR/guardian/cuarentena/` with mode `0000` and
  metadata so you can **Restore** it with 1 click if it was a false positive.
- **Fix permissions (`0600`):** restores private permissions on Velanovus config/key files.
- **Pause (`SIGSTOP`) / Stop (`SIGTERM`) process:** applies only to your own user processes (never PID ≤ 1 or
  Velanovus itself).
- **Disable autostart:** moves the suspicious autostart entry into reversible quarantine instead of deleting it.
- **Revoke API key / LAN device**, **Trust (allowlist)**, **Explain with AI**, or **Investigate in chat**.

---

## Enabling, Disabling & Usage

- **Guided installer:** `velanovus setup` (select *Guardian mode*) or `--with guardian` / `--with guardian_sistema` /
  `--remove guardian`.
- **Direct setup:** `./scripts/setup --reconfigure --guardian velanovus` (or `--guardian-system` / `--no-guardian`).
- **UI:** click **Guardián** in the sidebar (local only; hidden over LAN/public proxy).
- **Chat (local only):** say *"activa el guardián"*, *"activa el guardián del sistema"*, *"apaga el guardián"*, or
  *"modo all in"* (always prompts for confirmation before starting ALL IN).
- **CLI:**

```bash
velanovus guardian status
velanovus guardian on        # Velanovus self-protection
velanovus guardian system    # Velanovus + user-level system watchdog
velanovus guardian off
velanovus guardian scan      # quick read-only scan
velanovus guardian hunt      # ALL IN read-only deep hunt (asks confirmation)
velanovus guardian alerts
velanovus guardian engines
```
