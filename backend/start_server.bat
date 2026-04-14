@echo off
cd /d "%~dp0"
echo Starting server on port 8023...
python -m uvicorn main:app --host localhost --port 8023
pause