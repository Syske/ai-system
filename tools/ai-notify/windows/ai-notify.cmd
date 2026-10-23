@echo off
rem AI Notify - Windows entry (P103 / T2).
rem Self-locating: %~dp0 is this script's directory, so the shim works from any
rem working directory and does not depend on WSL, Bash or a PowerShell Profile.
rem Contract: ai-notify <event> [project] [summary]; exit 0/1/2 - the notify.ps1
rem backend owns validation and exit codes; this shim only forwards.

where pwsh >nul 2>nul
if errorlevel 1 (
  echo ai-notify: pwsh not found on PATH 1>&2
  exit /b 1
)

pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0notify.ps1" %*
exit /b %ERRORLEVEL%
