@echo off
rem Double-click to open the Bull Tinder planner.
rem Uses the HerdPlus exports in the folder below; change it if yours moves.
set DATA=%USERPROFILE%\OneDrive\Claude\bulltinder
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
  pause & exit /b 1
)

python -m pip --version >nul 2>nul
if errorlevel 1 (
  echo pip is missing, installing it now...
  python -m ensurepip --upgrade
  if errorlevel 1 (
    echo Could not install pip. Reinstall Python from python.org with pip ticked.
    pause & exit /b 1
  )
)

echo Installing Bull Tinder and its packages (first run takes a few minutes)...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -e .
if errorlevel 1 (
  echo Package install failed. Check the internet connection and the messages above.
  pause & exit /b 1
)

python -m bulltinder app "%DATA%"
pause
