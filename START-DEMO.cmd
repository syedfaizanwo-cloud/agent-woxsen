@echo off
setlocal
cd /d "%~dp0backend"
if exist ".venv\Scripts\python.exe" goto dependencies
py -3.12 -m venv .venv
if errorlevel 1 goto pythonerror
:dependencies
if exist ".venv\agentlock-demo-v1.ready" goto start
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo ready>".venv\agentlock-demo-v1.ready"
:start
".venv\Scripts\python.exe" demo_server.py
if errorlevel 1 goto failed
exit /b 0
:pythonerror
echo Install Python 3.12 for Windows with its py launcher, then open START-DEMO.cmd again.
:failed
pause
exit /b 1
