@echo off
rem ============================================================
rem  J.A.R.V.I.S.  -  launch dashboard in Firefox
rem
rem  Double-click this file (or right-click > Run as admin).
rem  It will:
rem    1. Start the Python backend on port 5000 if not running
rem       (a minimized window titled "JARVIS Backend" appears;
rem        close that window to stop the server).
rem    2. Open http://127.0.0.1:5000 in Firefox.
rem
rem  If the backend is already running, this just reopens Firefox.
rem ============================================================

set "SCRIPT_DIR=%~dp0"

rem --- Start the backend only if nothing is listening on :5000 ---
netstat -ano | findstr ":5000" | findstr "LISTENING" >nul 2>nul
if errorlevel 1 (
    echo Starting J.A.R.V.I.S. backend on port 5000...
    start "JARVIS Backend" /min python "%SCRIPT_DIR%backend.py"
    rem Give the server a moment to bind before opening the browser.
    timeout /t 2 /nobreak >nul
) else (
    echo J.A.R.V.I.S. backend is already running on port 5000.
)

rem --- Open the dashboard in Firefox ---
start "" firefox "http://127.0.0.1:5000"
