@echo off
rem setup_docker_sim.bat - Windows: double-click (or run from cmd / PowerShell).
rem   setup_docker_sim.bat          build the image, add the `unicorn-sim` command
rem   setup_docker_sim.bat -Smoke   same, then run the headless smoke test
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_docker_sim.ps1" %*
set RC=%ERRORLEVEL%
echo %cmdcmdline% | find /i "%~0" >nul && pause
exit /b %RC%
