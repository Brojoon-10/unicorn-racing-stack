@echo off
rem unicorn-sim (Windows) - put on the user PATH by setup_docker_sim.bat.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\unicorn-sim.ps1" %*
