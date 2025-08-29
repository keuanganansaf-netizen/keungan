@echo off
REM pindah ke folder tempat file BAT disimpan
cd /d "%~dp0"

REM buka browser otomatis
start "" http://127.0.0.1:5000

REM jalankan program python
python app.py

pause
