@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" run_backend.py > backend_start.out.log 2> backend_start.err.log
