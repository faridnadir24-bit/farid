@echo off
setlocal
cd /d "%~dp0"
set "REMOTE=https://github.com/faridnadir24-bit/farid.git"
where git >nul 2>&1 || (echo Git belum terpasang. Install Git for Windows terlebih dahulu. & goto gagal)
if not exist "reval_npk\api.py" (echo Folder proyek tidak lengkap. & goto gagal)
if exist .git (echo Folder sudah memiliki riwayat Git. Skrip berhenti agar tidak menimpa riwayat. & goto gagal)
echo Tujuan: %REMOTE%
echo Repository PUBLIC. Seluruh file proyek yang tidak di-ignore akan dipublikasikan.
choice /C YN /M "Lanjutkan publikasi"
if errorlevel 2 goto gagal
set "CHECK=%TEMP%\reval-git-%RANDOM%-%RANDOM%.txt"
git ls-remote --heads --tags "%REMOTE%" > "%CHECK%"
if errorlevel 1 (del "%CHECK%" 2>nul & goto gagal)
for %%A in ("%CHECK%") do if %%~zA GTR 0 (del "%CHECK%" & echo Repository tidak kosong. Skrip berhenti. & goto gagal)
del "%CHECK%"
git var GIT_AUTHOR_IDENT >nul 2>&1 || (echo Atur git config user.name dan user.email dahulu. & goto gagal)
git init -b main || goto gagal
git add . || goto gagal
git status --short
choice /C YN /M "Periksa daftar di atas. Commit dan push"
if errorlevel 2 goto gagal
git commit -m "Initial release REVAL-NPK v0.5.0" || goto gagal
git remote add origin "%REMOTE%" || goto gagal
git push -u origin main || goto gagal
echo Berhasil. Buka https://github.com/faridnadir24-bit/farid
pause
exit /b 0
:gagal
echo Proses berhenti. Tidak ada force push. Jika Git sudah diinisialisasi, lanjutkan manual.
pause
exit /b 1
