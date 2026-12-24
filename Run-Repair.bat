@echo off
REM ===========================================================================
REM  Surface Type Cover repair - one-click launcher
REM  https://github.com/soheil202420/surface-type-cover-fix
REM
REM  Double-click this file. It asks for administrator rights and runs
REM  Fix-SurfaceTypeCover.ps1 with the full repair.
REM ===========================================================================
setlocal EnableExtensions
title Surface Type Cover repair
cd /d "%~dp0"

if not exist "Fix-SurfaceTypeCover.ps1" (
    echo.
    echo ERROR: Fix-SurfaceTypeCover.ps1 was not found next to this file.
    echo Download the whole folder from GitHub, not just this .bat
    echo.
    pause
    exit /b 1
)

echo ===============================================================
echo  Surface Type Cover repair
echo  https://github.com/soheil202420/surface-type-cover-fix
echo ===============================================================
echo.
echo  This repairs a Type Cover that is
echo    - not detected at all, or
echo    - only types when you hold each key down.
echo.
echo  A User Account Control prompt will appear - choose YES.
echo  Your keyboard and touchpad may stop responding for about
echo  one minute while the driver stack is rebuilt.
echo.
echo  Your BitLocker recovery key is NOT touched.
echo.
pause

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
  "Start-Process powershell.exe -Verb RunAs -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','%~dp0Fix-SurfaceTypeCover.ps1','-RebuildDriverStack'"

if errorlevel 1 (
    echo.
    echo Could not start the repair. If you refused the UAC prompt,
    echo run this file again and choose YES.
    echo.
    pause
    exit /b 1
)

echo.
echo Repair started in a separate window.
echo You can close this window.
timeout /t 8 /nobreak >nul
exit /b 0
