@echo off
rem Double-click to open the Bull Tinder planner.
rem Uses the HerdPlus exports in the folder below; change it if yours moves.
set DATA=%USERPROFILE%\OneDrive\Claude\bulltinder
rem Packages go in a private environment outside OneDrive, never into the system Python.
set VENV=%LOCALAPPDATA%\bulltinder\venv
cd /d "%~dp0"

if exist "%VENV%\Scripts\python.exe" goto install

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
  pause & exit /b 1
)
echo Setting up Bull Tinder's own Python environment (first run only)...
python -m venv "%VENV%"
if errorlevel 1 (
  echo Could not create the environment. Install Python from python.org, choosing
  echo "Install Now" with "Add python.exe to PATH" ticked, then try again.
  pause & exit /b 1
)

:install
"%VENV%\Scripts\python.exe" -m pip --version >nul 2>nul
if errorlevel 1 "%VENV%\Scripts\python.exe" -m ensurepip --upgrade
echo Checking Bull Tinder's packages (the first run downloads them and takes a few minutes)...
"%VENV%\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -e .
if errorlevel 1 (
  echo Package install failed. Check the internet connection and the messages above.
  pause & exit /b 1
)

"%VENV%\Scripts\python.exe" -m bulltinder app "%DATA%"
pause
