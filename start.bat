@echo off
title WBTest - Start
set ROOT=E:\Auto_plamtform\WBTest
set PY=%ROOT%\WBTest_Django\.venv\Scripts\python.exe
set DJ=%ROOT%\WBTest_Django
set FE=%ROOT%\WBTest_Vue
set DATA=%ROOT%\data

echo ==========================================
echo   WBTest local deployment - starting
echo ==========================================
echo.

if not exist "%PY%" (
  echo [ERROR] Python venv not found: %PY%
  echo.
  pause
  exit /b 1
)
if not exist "%DATA%" mkdir "%DATA%"

echo [0/5] Stop any previously running instance ...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000,5173 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"
powershell -NoProfile -Command "Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*WBTest*' } | Stop-Process -Force -ErrorAction SilentlyContinue"
ping -n 3 127.0.0.1 >nul

echo [1/5] Check Redis ...
"C:\Redis\redis-cli.exe" ping >nul 2>&1
if errorlevel 1 (
  echo       Redis not running, trying to start service ...
  net start Redis >nul 2>&1
  ping -n 3 127.0.0.1 >nul
)
"C:\Redis\redis-cli.exe" ping
if errorlevel 1 (
  echo [ERROR] Redis is not reachable on 127.0.0.1:6379
  echo.
  pause
  exit /b 1
)

echo [2/5] Start backend API (uvicorn) on port 8000 ...
start "WBTest-Backend" /min cmd /c "cd /d %DJ% && set WHARTTEST_SKIP_DAPHNE=1 && %PY% -m uvicorn wharttest_django.asgi:application --host 0.0.0.0 --port 8000 > %DATA%\uvicorn.log 2>&1"

echo [3/5] Start Celery worker ...
start "WBTest-Worker" /min cmd /c "cd /d %DJ% && set WHARTTEST_SKIP_DAPHNE=1 && %PY% -m celery -A wharttest_django worker -l info --pool=solo -Q celery,task_center > %DATA%\celery_worker.log 2>&1"

echo [4/5] Start Celery beat ...
start "WBTest-Beat" /min cmd /c "cd /d %DJ% && set WHARTTEST_SKIP_DAPHNE=1 && %PY% -m celery -A wharttest_django beat -l info --schedule=%ROOT%/data/celerybeat-schedule > %DATA%\celery_beat.log 2>&1"

echo [5/5] Start frontend (vite preview) on port 5173 ...
start "WBTest-Frontend" /min cmd /c "cd /d %FE% && npx vite preview --port 5173 --host 0.0.0.0 > %DATA%\vite_preview.log 2>&1"

echo.
echo Waiting 25 seconds for services to come up ...
ping -n 27 127.0.0.1 >nul

echo.
echo ------------------ Status ------------------
curl -s -o nul -w "frontend  http://localhost:5173  => %%{http_code}\n" http://localhost:5173/
curl -s -o nul -w "backend   http://localhost:8000  => %%{http_code}\n" http://localhost:8000/admin/
findstr /c:"ready." "%DATA%\celery_worker.log" >nul 2>&1 && echo celery    worker ready => OK || echo celery    worker ready => NOT YET (check log)
echo.
echo Open in browser:  http://localhost:5173
echo Login:  admin / 123456
echo Logs  :  %DATA%\uvicorn.log , celery_worker.log , celery_beat.log , vite_preview.log
echo.
pause
