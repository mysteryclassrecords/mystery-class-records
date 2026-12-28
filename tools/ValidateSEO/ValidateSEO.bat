@echo off
python "%~dp0ValidateSEO.py" %*
set "result=%errorlevel%"
pause
exit /b %result%
