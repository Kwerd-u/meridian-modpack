@echo off
chcp 65001 > nul
pushd "%~dp0"
where py > nul 2>nul
if errorlevel 1 (
  python pack\qa.py %*
) else (
  py -3 pack\qa.py %*
)
set "EXITCODE=%ERRORLEVEL%"
popd
exit /b %EXITCODE%
