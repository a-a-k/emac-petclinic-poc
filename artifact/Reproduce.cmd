@echo off
setlocal
cd /d "%~dp0" || exit /b 1
docker compose run --rm demo
set "result=%errorlevel%"
pause
exit /b %result%
