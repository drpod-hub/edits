@echo off
rem Arraste videos para este arquivo, ou coloque-os na pasta "entrada" e de dois cliques.
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (python auto_short.py %*) else (py -3 auto_short.py %*)
pause
