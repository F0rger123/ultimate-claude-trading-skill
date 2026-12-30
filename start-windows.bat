@echo off
rem Double-click to start the paper trading kit. Close the window to stop it.
cd /d "%~dp0"
title Paper trading kit
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% -c "import sys; sys.exit(sys.version_info < (3, 10))" 2>nul
if errorlevel 1 (
  echo The kit needs Python 3.10 or newer.
  echo Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH" while installing.
  echo Then double-click this file again.
  pause
  exit /b 1
)
%PY% -m tradedesk kit %*
pause
