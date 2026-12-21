@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "PY=C:\Users\Hiros\AppData\Local\Programs\Python\Python312\python.exe"
set "APP_NAME=HK's Start Menu Adder"
set "SCRIPT_NAME=main.py"

if not exist "%PY%" (
    echo Python executable not found: "%PY%"
    goto failed
)

if not exist "%SCRIPT_NAME%" (
    echo Source script not found: "%~dp0%SCRIPT_NAME%"
    goto failed
)

"%PY%" -m pip install --upgrade "pyinstaller" "pywin32"
if errorlevel 1 goto failed

taskkill /IM "%APP_NAME%.exe" /F >nul 2>&1

"%PY%" -m PyInstaller --noconfirm --clean ^
    --name "%APP_NAME%" ^
    --onedir ^
    --windowed ^
    --hidden-import "win32com" ^
    --hidden-import "win32com.client" ^
    --collect-all "win32com" ^
    "%SCRIPT_NAME%"
if errorlevel 1 goto failed

if not exist "dist\%APP_NAME%.exe" (
    echo Build reported success, but "dist\%APP_NAME%.exe" is missing.
    goto failed
)

echo.
echo Done. Your app is in: "%~dp0dist\%APP_NAME%.exe"
echo Open it once to Remove and re-Install the context menu entry so the registry points to the new EXE.
pause
exit /b 0

:failed
echo.
echo Build failed. See the messages above.
pause
exit /b 1
