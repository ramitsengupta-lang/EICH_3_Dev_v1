@echo off
setlocal
cd /d "d:\Market Scopping and Research\EICH 1 Development\EICH_1_Development"
if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
) else if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
)

echo Starting EICH 1 UI from: %CD%
start "EICH1 Frontend Server" cmd /c "python eich_frontend_server.py"
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:5050

endlocal
