# Double-click installers

Español: descarga el archivo de tu sistema, haz doble clic y elige qué instalar en la ventana que se abre.

For people who do not use a terminal. They are small files that open one and run the same thing as the
[command in the README](../README.md#quick-install-one-command); the guided assistant and the result are the same.

| System | File | What to do |
|---|---|---|
| Windows 10/11 (64-bit) | [Velanovus-Setup.cmd](https://github.com/ignaciosua/velanovus/releases/latest/download/Velanovus-Setup.cmd) | Double-click it and choose in its window. Then: **Velanovus** in the Start menu |
| Ubuntu, Debian, Linux Mint (x86_64) | [velanovus-setup.deb](https://github.com/ignaciosua/velanovus/releases/latest/download/velanovus-setup.deb) | Double-click it and press *Install* (it asks for your password). Then open **Velanovus** in the applications menu and choose in the terminal that opens |
| Other Linux | | The [command](../README.md#quick-install-one-command) |
| macOS, phones, ARM | | Velanovus does not run there |

If you close the window or the connection fails, open the same thing again: it goes on from where it was. Opened
later, `Velanovus-Setup.cmd` lets you add or remove things, like `velanovus setup`.

## The warning on Windows

The file is not signed with a paid certificate, so the browser or Windows may say that it is not commonly
downloaded or that the publisher is unknown. If you downloaded it from the link above: *Keep* in the browser, and
*Run*, or *More info* and *Run anyway*, in Windows. It is a text file: open it with Notepad to read it first. To
check it, compare the result of `Get-FileHash Velanovus-Setup.cmd` in PowerShell with the one in the `SHA256SUMS` of the
[release](https://github.com/ignaciosua/velanovus/releases/latest).

On a computer managed by a school or company, or with Smart App Control on, Windows may not let it run.

## What each one does

`Velanovus-Setup.cmd` ([source](../instalador/Velanovus-Setup.cmd)):

1. Downloads [scripts/get.ps1](../scripts/get.ps1) from this repository over HTTPS and runs it for your user.
   It does not ask for administrator rights.
2. That script downloads the newest release, checks it against its `SHA256SUMS`, adds Velanovus to the Start menu and
   opens the assistant.
3. Says whether it finished, and waits for a key so that you can read it.

It takes the options of the command: `Velanovus-Setup.cmd --yes --preset recomendado`.

`velanovus-setup.deb` (built by [scripts/package](../scripts/package) from [instalador/](../instalador)) needs your
password because it is a system package. It only adds:

- The **Velanovus** icon. The first time, it opens a terminal that downloads [scripts/get.sh](../scripts/get.sh) and runs
  it for your user, without `sudo`. Once installed, Velanovus puts its own icon in its place.
- On Ubuntu 23.10 and newer, the AppArmor rule of the [desktop app](agent.md#desktop-app), so you do not have to add it by
  hand. It allows user namespaces to the Electron in `~/.local/share/velanovus/escritorio`, and only if you had not
  added the rule yourself.
- `git` and `bubblewrap`, recommended packages that the [folder agent](agent.md) uses.

Velanovus itself stays in your user folder and is updated from its page or with `velanovus update`, not by the system.

## The icon when something is missing

The **Velanovus** icon (`velanovus app`) opens Velanovus, and starts it if it was stopped. If the installation did not
finish, it opens a terminal and goes on with it.

## Uninstall

`velanovus uninstall` removes Velanovus and keeps your conversations and models. On Ubuntu, Debian and Mint also remove
the package: `sudo apt remove velanovus-setup`, which takes its AppArmor rule with it.

## For maintainers

- The names carry no version, so `releases/latest/download/NAME` always leads to the newest.
- Both files download the installer from the `main` branch: a fix in `get.sh` or `get.ps1` reaches everyone without
  a new release.
- `tests/scripts_test.sh` runs the Linux one against a local release and checks the icon. `Velanovus-Setup.cmd` has to
  be tried on Windows: with `XDG_DATA_HOME`, `XDG_CONFIG_HOME` and `XDG_STATE_HOME` set and `-NoModifyPath`, it does not
  touch an existing installation.
