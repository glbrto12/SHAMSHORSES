@echo off
cd /d "%~dp0"
echo SHAMS HORSES - Starting website and admin dashboard...
echo.
echo Website: http://127.0.0.1:8000
 echo Admin:  http://127.0.0.1:8000/admin
 echo.
 echo Leave this window open while using the website.
 echo.
python server.py
if errorlevel 1 (
 echo Python not found. Install Python 3.10 or newer, then run again.
 pause
)
