@echo off
setlocal
if not exist "%~dp0backend\.venv\Scripts\python.exe" (
 echo Run START-DEMO.cmd once to install dependencies.
 exit /b 1
)
"%~dp0backend\.venv\Scripts\python.exe" "%~dp0backend\pilot_review.py" %*
