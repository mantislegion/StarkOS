@echo off
rem ============================================================
rem  J.A.R.V.I.S.  -  launch dashboard in Firefox
rem
rem  Double-click this file (or right-click > Run as admin).
rem  It will:
rem    1. Start Ollama (AI models) if not already running.
rem    2. Ensure the qwen3.5:0.8b model is available.
rem    3. Start the Python backend on port 5000 if not running
rem       (a minimized window titled "JARVIS Backend" appears;
rem        close that window to stop the server).
rem    4. Open http://127.0.0.1:5000 in Firefox.
rem
rem  If Ollama or the backend are already running, they are reused.

set "SCRIPT_DIR=%~dp0"

rem ============================================================
rem  1. Ollama
rem ============================================================
echo [1/3] Checking Ollama...
netstart Ollama 2>nul || start "" /min "" "C:\Users\epugl\AppData\Local\Programs\Ollama\ollama.exe"
rem Wait for Ollama to be ready on port 11434 (bounded: up to ~30s)
set /a OLLAMA_TRIES=15
:wait_ollama
netstat -ano | findstr ":11434" | findstr "LISTENING" >nul 2>nul
if not errorlevel 1 goto ollama_ready
if %OLLAMA_TRIES% LSS 1 (
    echo      Warning: Ollama did not come online in time. Continuing anyway.
    goto ollama_ready
)
timeout /t 2 /nobreak >nul
set /a OLLAMA_TRIES-=1
goto wait_ollama

ollama_ready:
rem Ensure the qwen3.5:0.8b model is available
echo [2/3] Ensuring qwen3.5:0.8b model...
ollama pull qwen3.5:0.8b >nul 2>&1
if errorlevel 1 (
    rem Model may already be present; warn only
    echo      Note: could not verify model (not installed or Ollama offline).
) else (
    echo      Model ready.
)

rem ============================================================
rem  2. Python backend
rem ============================================================
echo [3/3] Checking J.A.R.V.I.S. backend...
netstat -ano | findstr ":5000" | findstr "LISTENING" >nul 2>nul
if not errorlevel 1 goto backend_ready
echo      Starting backend on port 5000...
start "JARVIS Backend" /min python "%SCRIPT_DIR%backend.py"
rem Wait for the backend to bind (bounded: up to ~20s)
set /a BACK_TRIES=10
:wait_backend
netstat -ano | findstr ":5000" | findstr "LISTENING" >nul 2>nul
if not errorlevel 1 goto backend_ready
if %BACK_TRIES% LSS 1 (
    echo      Warning: backend did not come online in time.
    goto backend_ready
)
timeout /t 2 /nobreak >nul
set /a BACK_TRIES-=1
goto wait_backend

backend_ready:

rem ============================================================
rem  3. Dashboard
rem ============================================================
echo Starting J.A.R.V.I.S. dashboard...
start "" firefox "http://127.0.0.1:5000"
