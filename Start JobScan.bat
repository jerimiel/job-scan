@echo off
REM Double-click to open JobScan in your browser. Close this window to stop it.
REM Tip: don't click inside this window - Windows pauses the program while text is selected (press Esc to resume).
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
    pause
    exit /b 1
)

REM Only run pip when a package is actually missing - no internet needed on normal starts.
python -c "import streamlit, requests, bs4, openpyxl, pandas, playwright" >nul 2>nul
if errorlevel 1 (
    echo Installing the packages JobScan needs - this needs internet and takes a few minutes the first time...
    python -m pip install --disable-pip-version-check --timeout 30 --retries 2 -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Could not install the packages. Check your internet connection and try again.
        pause
        exit /b 1
    )
)

echo Starting JobScan... your browser will open in a few seconds.
echo Keep this window open while you use the app. Close it to stop JobScan.
start "" /b cmd /c "timeout /t 6 >nul & start http://localhost:8501"
python -m streamlit run app.py --server.port 8501
echo.
echo JobScan stopped.
pause
