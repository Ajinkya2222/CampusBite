@echo off
setlocal
cd /d "%~dp0"
echo.
echo  ========================================
echo    CampusBite - Local Demo Launcher
echo  ========================================
echo.
if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creating Python virtual environment...
  py -3 -m venv .venv
  if errorlevel 1 goto error
)
call ".venv\Scripts\activate.bat"
echo [2/3] Installing/checking Python dependencies...
python -m pip install --upgrade pip
if errorlevel 1 goto error
python -m pip install -r requirements.txt
if errorlevel 1 goto error
if not exist "instance\canteen.db" (
  echo [3/3] Initializing clean CampusBite demo data...
  python init_sample_data.py
  if errorlevel 1 goto error
) else (
  echo [3/3] Existing CampusBite demo database found; keeping its data.
)
echo.
echo CampusBite will open at http://127.0.0.1:5000
echo Stop the server with Ctrl+C in this window.
echo.
python app.py
goto end
:error
echo.
echo Setup failed. Read the error above; check Python 3 and internet access for package installation.
pause
:end
endlocal
