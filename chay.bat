@echo off
chcp 65001 >nul
title Medaka
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set PYTHONIOENCODING=utf-8
rem Bấm đúp: mở sổ demo hoặc sổ ghi ở MEDAKA_TEN_SO trong .env.
rem chay.bat vong-1        mở sổ tên vong-1
rem chay.bat --n8n         mở thêm n8n, cần cài n8n trước, xem README

set "PY="
for %%P in ("py -3" "python" "python3") do if not defined PY (
  %%~P -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=%%~P"
)
if not defined PY (
  echo Không tìm thấy Python 3.10 trở lên.
  echo Cài từ https://www.python.org/downloads/ , nhớ đánh dấu "Add python.exe to PATH", rồi bấm lại tệp này.
  goto het
)

set "VPY=.venv\Scripts\python.exe"
if exist "%VPY%" "%VPY%" -c "" >nul 2>&1 || rmdir /s /q .venv >nul 2>&1
if not exist "%VPY%" (
  echo Lần đầu chạy: đang tạo môi trường riêng cho Medaka...
  %PY% -m venv .venv || goto hong
)
fc /b requirements.txt .venv\da-cai.txt >nul 2>&1
if errorlevel 1 (
  echo Đang cài thư viện, cần mạng, mất vài phút...
  "%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt || goto hong
  copy /y requirements.txt .venv\da-cai.txt >nul
)

if /i "%~1"=="--n8n" (
  "%VPY%" -W ignore n8n\mo.py %2 %3
) else (
  "%VPY%" -W ignore may-chu\may_chu.py --mo %1
)
goto het

:hong
echo.
echo Chưa cài xong. Xem dòng lỗi ngay phía trên, kiểm tra mạng rồi bấm lại.
:het
echo.
if not defined MEDAKA_KHONG_DUNG pause
