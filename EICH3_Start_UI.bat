@echo off
setlocal

cd /d "D:\Market Scopping and Research\EICH 3 Development\EICH_3_Development"

echo ============================================
echo   CLEANING EXISTING SERVER ON PORT 8000
echo ============================================

:: Kill only processes using port 8000
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000') do (
    echo Killing process with PID %%a on port 8000
    taskkill /F /PID %%a >nul 2>&1
)

:: Small delay to ensure port is freed
timeout /t 2 /nobreak >nul

echo ============================================
echo   STARTING EICH3 UI (PORT 8000)
echo ============================================

set EICH_PORT=8000
set EICH_ENV=EICH3

:: Activate virtual environment if exists
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
    set PYTHON_EXE=.venv\Scripts\python.exe
) else if exist "venv\Scripts\activate.bat" (
    call "venv\Scripts\activate.bat"
    set PYTHON_EXE=venv\Scripts\python.exe
) else (
    set PYTHON_EXE=python
)

:: Start backend server
start "EICH3 Backend Server" cmd /k "%PYTHON_EXE% eich_frontend_server.py"

:: Wait for server to boot
timeout /t 3 /nobreak >nul

:: Open browser
start "" http://127.0.0.1:8000

echo ============================================
echo   EICH3 UI RUNNING AT http://127.0.0.1:8000
echo ============================================

endlocal
pause