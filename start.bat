@echo off
chcp 65001 >nul
title Medaka
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set PYTHONIOENCODING=utf-8
rem Double-click: opens the demo ledger, or the ledger named in MEDAKA_TEN_SO in .env.
rem start.bat round-1       opens the ledger named round-1
rem start.bat --n8n         also opens n8n; install n8n first, see the README

set "PY="
for %%P in ("py -3" "python" "python3") do if not defined PY (
  %%~P -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=%%~P"
)
if not defined PY (
  echo Python 3.10 or later was not found.
  echo Install it from https://www.python.org/downloads/ , tick "Add python.exe to PATH", then open this file again.
  goto end
)

set "VPY=.venv\Scripts\python.exe"
if exist "%VPY%" "%VPY%" -c "" >nul 2>&1 || rmdir /s /q .venv >nul 2>&1
if not exist "%VPY%" (
  echo First run: creating a separate environment for Medaka...
  %PY% -m venv .venv || goto failed
)
fc /b requirements.txt .venv\installed.txt >nul 2>&1
if errorlevel 1 (
  echo Installing libraries. This needs the internet and takes a few minutes...
  "%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed
  copy /y requirements.txt .venv\installed.txt >nul
)

if /i "%~1"=="--n8n" (
  "%VPY%" -W ignore n8n\run_with_n8n.py %2 %3
) else (
  "%VPY%" -W ignore server\app.py --mo %1
)
goto end

:failed
echo.
echo Installation is not finished. Read the error just above, check your connection, then open this file again.
:end
echo.
if not defined MEDAKA_KHONG_DUNG pause
