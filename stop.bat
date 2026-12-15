@echo off
title WBTest - Stop
set ROOT=E:\Auto_plamtform\WBTest
set DATA=%ROOT%\data

echo ==========================================
echo   WBTest local deployment - stopping
echo ==========================================
echo.
echo [1/2] Stop frontend (5173) and backend (8000) ...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000,5173 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"

echo [2/2] Stop Celery worker and beat ...
powershell -NoProfile -Command "Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*WBTest*' } | Stop-Process -Force -ErrorAction SilentlyContinue"

ping -n 4 127.0.0.1 >nul
echo.
echo ------------------ Status ------------------
powershell -NoProfile -Command "$p = Get-NetTCPConnection -LocalPort 8000,5173 -State Listen -ErrorAction SilentlyContinue; if ($p) { 'ports still listening: ' + (($p.LocalPort | Sort-Object -Unique) -join ',') } else { 'ports 8000/5173 released => OK' }"
echo.
echo Redis service is left running (required by other apps, auto-start on boot).
echo To stop it manually:  net stop Redis
echo.
pause
