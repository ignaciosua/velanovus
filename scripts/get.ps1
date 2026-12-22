# Usage: irm https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.ps1 | iex
#        & ([scriptblock]::Create((irm https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.ps1))) --yes --preset recomendado --accept futo
#
# Installs Velanovus on Windows 10/11 (x64) for your user, without administrator rights: downloads the
# newest release from GitHub and checks it against its SHA256SUMS, brings its own Python, adds the
# "velanovus" command and opens the guided assistant. The same as scripts/get.sh on Linux.
#
#   -Version vX.Y.Z   that release instead of the newest
#   -NoOnboard        install the program only; run "velanovus setup" later
#   -NoModifyPath     do not add the command to your PATH nor to the Start menu
#   -Update           (used by "velanovus update") install the newest and keep what you chose
#   anything else     goes to the assistant (see "velanovus setup --help")
[CmdletBinding(PositionalBinding = $false)]
param([string]$Version, [switch]$NoOnboard, [switch]$NoModifyPath, [switch]$Update, [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)

# Everything is inside a function, so a download cut halfway runs nothing. No "exit": with iex it would close your terminal.
function Install-Velanovus {
  $ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
  $es = (Get-UICulture).TwoLetterISOLanguageName -eq 'es'
  function T($a, $b) { if ($es) { $a } else { $b } }
  function Say($t) { Write-Host "==> $t" }
  # Native programs do not stop a script by themselves.
  function Run { $e, $a = $args; & $e @a; if ($LASTEXITCODE) { throw "$e $(T 'fallo' 'failed') ($LASTEXITCODE)" } }
  $curl = "$env:SystemRoot\System32\curl.exe"; $tar = "$env:SystemRoot\System32\tar.exe"
  if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { throw (T 'Velanovus necesita Windows de 64 bits (x64)' 'Velanovus needs 64-bit Windows (x64)') }
  if (-not (Test-Path $curl) -or -not (Test-Path $tar)) { throw (T 'Velanovus necesita Windows 10 (1809) o mas nuevo' 'Velanovus needs Windows 10 (1809) or newer') }

  $rel = if ($env:VELANOVUS_RELEASES) { $env:VELANOVUS_RELEASES } else { 'https://github.com/ignaciosua/velanovus/releases' }   # another one, for tests
  $base = if ($env:XDG_DATA_HOME) { $env:XDG_DATA_HOME } else { "$HOME\.local\share" }
  $data = Join-Path $base 'velanovus'; $app = "$data\app"; $py = "$data\python\python.exe"
  if (-not $Version) { $Version = $env:VELANOVUS_VERSION }
  if (-not $Version) { $Version = (Run $curl -fsSLI -o NUL -w '%{url_effective}' "$rel/latest").Split('/')[-1] }   # redirects to the newest tag; no API, no rate limit
  if ($Version -notmatch '^v\d+\.\d+\.\d+$') { throw "not a version: $Version" }
  $old = if (Test-Path "$app\current\VERSION") { (Get-Content "$app\current\VERSION").Trim() }
  New-Item -ItemType Directory -Force $app | Out-Null
  $tmp = "$app\.get." + [guid]::NewGuid().ToString('N')
  try {
    if ($old -eq $Version -and (Test-Path "$app\$Version\expertos\windows.py")) {
      if ($Update) { Say (T "Velanovus $Version ya es la mas nueva" "Velanovus $Version is already the newest"); return }
    } else {
      $n = "velanovus-$Version-windows-amd64"; $f = "$n.tar.gz"
      New-Item -ItemType Directory $tmp | Out-Null
      Say (T "Descargando Velanovus $Version" "Downloading Velanovus $Version")
      Run $curl -fL '--progress-bar' -o "$tmp\$f" "$rel/download/$Version/$f"
      Run $curl -fsSL -o "$tmp\SHA256SUMS" "$rel/download/$Version/SHA256SUMS"
      $sum = (Get-Content "$tmp\SHA256SUMS" | Where-Object { $_ -match "^[0-9a-f]{64}  $([regex]::Escape($f))$" }) -replace ' .*'
      if (-not $sum -or (Get-FileHash "$tmp\$f" -Algorithm SHA256).Hash -ne $sum) { throw (T 'la descarga no coincide con SHA256SUMS; no se instalo nada' 'the download does not match SHA256SUMS; nothing was installed') }
      Run $tar -xzf "$tmp\$f" -C $tmp
      if (Test-Path "$app\$Version") { Remove-Item -Recurse -Force "$app\$Version" }
      Move-Item "$tmp\$n" "$app\$Version"
    }
    # A private Python, only for Velanovus: python-build-standalone, pinned.
    if (-not (Test-Path $py)) {
      Say (T 'Descargando un Python propio para Velanovus (46 MiB, python-build-standalone)' 'Downloading a private Python for Velanovus (46 MiB, python-build-standalone)')
      New-Item -ItemType Directory -Force $tmp | Out-Null
      Run $curl -fL '--progress-bar' -o "$tmp\py.tgz" 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.13.18%2B20261215-x86_64-pc-windows-msvc-install_only.tar.gz'
      if ((Get-FileHash "$tmp\py.tgz" -Algorithm SHA256).Hash -ne '92289fa6f7d1a60d0f2d16518af4e18061a6a2f9408876ff8b74a7c7e87c212b') { throw (T 'el Python descargado no coincide con su SHA-256' 'the downloaded Python does not match its SHA-256') }
      Run $tar -xzf "$tmp\py.tgz" -C $tmp
      Move-Item "$tmp\python" "$data\python"
    }
  } finally { if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp } }

  # app\current: a junction, which needs no administrator rights. [IO.Directory]::Delete removes the junction, never what it points to.
  if (Test-Path "$app\current") { [IO.Directory]::Delete("$app\current") }
  New-Item -ItemType Junction -Path "$app\current" -Target "$app\$Version" | Out-Null
  Get-ChildItem $app -Directory -Filter 'v*' | Where-Object { $_.Name -notin $Version, $old } | Remove-Item -Recurse -Force   # this version and the one before stay
  New-Item -ItemType Directory -Force "$data\cmd" | Out-Null
  Set-Content -Encoding ascii "$data\cmd\velanovus.cmd" "@`"%~dp0..\python\python.exe`" -X utf8 `"%~dp0..\app\current\expertos\windows.py`" %*"
  Say (T "Instalado: $app\$Version" "Installed: $app\$Version")

  if (-not $NoModifyPath -and -not $Update) {   # an update leaves them as you had them
    $k = Get-Item 'HKCU:\Environment'; $p = [string]$k.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
    if (($p -split ';') -notcontains "$data\cmd") {
      Set-ItemProperty 'HKCU:\Environment' Path (($p.TrimEnd(';') + ";$data\cmd").TrimStart(';')) -Type ExpandString
      [Environment]::SetEnvironmentVariable('VELANOVUS_AVISO', $null, 'User')   # tells Windows that the variables changed
      Say (T 'Agregue el comando velanovus a tu PATH; vale en las terminales nuevas' 'Added the velanovus command to your PATH; new terminals will have it')
    }
    if (($env:Path -split ';') -notcontains "$data\cmd") { $env:Path += ";$data\cmd" }   # and in this one
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs') + '\Velanovus.lnk')
    $s.TargetPath = "$data\python\pythonw.exe"; $s.Arguments = "-X utf8 `"$app\current\expertos\windows.py`" open"; $s.IconLocation = "$app\current\icono.ico"; $s.WorkingDirectory = $HOME; $s.Save()
  }
  $w = "$app\current\expertos\windows.py"
  if ($Update) { & $py -X utf8 $w setup --yes @Rest }
  elseif ($NoOnboard) { Say (T 'Siguiente: velanovus setup' 'Next: velanovus setup'); return }
  else { & $py -X utf8 $w setup @Rest }
  if ($LASTEXITCODE) { throw (T 'la instalacion no termino (ver arriba); al repetir el comando sigue donde iba' 'the installation did not finish (see above); run the command again to continue') }
}
Install-Velanovus
