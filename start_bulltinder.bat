@echo off
rem Double-click to open the Bull Tinder planner.
rem Uses the HerdPlus exports in the folder below; change it if yours moves.
set DATA=%USERPROFILE%\OneDrive\Claude\bulltinder
cd /d "%~dp0"
python -m pip install --quiet -e . || (echo Python is needed: install it from python.org & pause & exit /b 1)
python -m bulltinder app "%DATA%"
pause
