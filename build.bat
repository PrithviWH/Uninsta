@echo off
setlocal
echo ============================================
echo   Building Uninsta and Uninsta_Setup
echo ============================================

set PYINSTALLER=.venv\Scripts\pyinstaller.exe
if not exist "%PYINSTALLER%" (
    set PYINSTALLER=pyinstaller
)

echo [1/2] Building Uninsta.exe...
"%PYINSTALLER%" --noconfirm Uninsta.spec
if errorlevel 1 (
    echo Failed to build Uninsta.exe
    exit /b 1
)

echo [2/2] Building Uninsta_Setup.exe...
"%PYINSTALLER%" --noconfirm Uninsta_Setup.spec
if errorlevel 1 (
    echo Failed to build Uninsta_Setup.exe
    exit /b 1
)

echo.
echo Build complete! Outputs in dist\:
dir /b dist\Uninsta*.exe
endlocal
