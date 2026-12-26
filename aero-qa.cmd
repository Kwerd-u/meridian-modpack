@echo off
py -3 "%~dp0pack\aero_install.py" %*
if errorlevel 1 exit /b 1
call "%~dp0qa.cmd" run %*
