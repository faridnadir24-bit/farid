@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.13 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
echo Buka http://127.0.0.1:8000 di browser.
.venv\Scripts\python.exe -m uvicorn reval_npk.api:app --host 127.0.0.1 --port 8000
pause
exit /b
:fail
echo Instal Python 3.13 64-bit dan periksa koneksi internet.
pause
exit /b 1
