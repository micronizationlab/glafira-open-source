@echo off
setlocal
set "PSModulePath="
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0gradle-bootstrap.ps1" %*
set "RESULT=%ERRORLEVEL%"
endlocal & exit /b %RESULT%
