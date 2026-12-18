@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo Pink Font Studio - Windows Launcher
echo ==========================================
echo.

where py >nul 2>nul
if not errorlevel 1 (
    set "PYTHON=py"
    goto python_found
)

where python >nul 2>nul
if not errorlevel 1 (
    set "PYTHON=python"
    goto python_found
)

echo Python was not found.
echo Please install Python 3.10 or newer from https://www.python.org/downloads/
echo During setup, enable "Add Python to PATH".
echo Then close this window and run start_windows.bat again.
pause
exit /b 1

:python_found
echo Installing required packages...
%PYTHON% -m pip install --upgrade pip
if errorlevel 1 goto install_failed
%PYTHON% -m pip install -r requirements.txt
if errorlevel 1 goto install_failed

echo.
echo Starting Pink Font Studio...
start "" http://127.0.0.1:8765
%PYTHON% app.py
echo.
echo The server has stopped.
pause
exit /b 0

:install_failed
echo.
echo Package installation failed.
echo Check your internet connection and Python installation.
pause
exit /b 1
