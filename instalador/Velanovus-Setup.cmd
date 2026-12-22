@echo off
rem Velanovus for Windows 10/11 (64-bit): double-click to install it, or to add and remove things later.
rem It does the same as the PowerShell command in the README: downloads scripts/get.ps1 from
rem https://github.com/ignaciosua/velanovus and runs it for your user, without administrator rights.
rem Options go after the name: Velanovus-Setup.cmd --yes --preset recomendado
title Velanovus
echo.
echo   Velanovus
echo   Preparando la instalacion... Aqui mismo eliges que quieres instalar.
echo   Getting ready... You choose what to install in this window.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072; try { & ([scriptblock]::Create((Invoke-RestMethod 'https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.ps1'))) %* } catch { Write-Host; Write-Host ('error: ' + $_) -ForegroundColor Red; exit 1 }"
set rc=%errorlevel%
echo.
if "%rc%"=="0" (
  echo   Listo. Desde ahora, abre Velanovus en el menu Inicio.
  echo   Done. From now on, open Velanovus from the Start menu.
) else (
  echo   No se termino. Haz doble clic en este archivo otra vez: sigue donde iba.
  echo   It did not finish. Double-click this file again: it continues where it was.
)
echo.
pause
exit /b %rc%
