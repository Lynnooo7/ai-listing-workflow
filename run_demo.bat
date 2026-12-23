@echo off
setlocal
chcp 65001 >nul
title AI Listing Workflow
cd /d "%~dp0"

echo ==========================================================
echo   AI Listing Workflow
echo   Product research - Multi-language copy - Images - Report
echo ==========================================================
echo.

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [ERROR] Python not found. Install Python 3.9+ and add it to PATH.
        pause
        exit /b 1
    )
    set "PY=python"
)

if not "%~1"=="" goto run_args

echo   [1] Pet supplies    (60 SKU, default)
echo   [2] Kitchen gadgets (42 SKU)
echo   [3] Both categories
echo.
choice /c 123 /n /m "Select category [1-3]: "
if errorlevel 3 goto both
if errorlevel 2 goto kitchen
goto pet

:pet
"%PY%" src\pipeline.py
if errorlevel 1 goto fail
goto done

:kitchen
"%PY%" src\pipeline.py --category kitchen
if errorlevel 1 goto fail
goto done

:both
"%PY%" src\pipeline.py
if errorlevel 1 goto fail
"%PY%" src\pipeline.py --category kitchen --no-open
if errorlevel 1 goto fail
goto done

:run_args
"%PY%" src\pipeline.py %*
if errorlevel 1 goto fail
goto done

:fail
echo.
echo [ERROR] Run failed. Copy the error above for debugging.
pause
exit /b 1

:done
echo.
echo Output folder: %~dp0output
pause
