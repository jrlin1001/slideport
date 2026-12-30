@echo off
setlocal
pushd "%~dp0" || exit /b 1
title Slideport - Microscopy images to Mosaic
if exist "runtime\python.exe" (
    "runtime\python.exe" -X utf8 -B "app.py" %*
) else (
    python -X utf8 -B "app.py" %*
)
if errorlevel 1 pause
popd
