@echo off
REM Setup script for Windows
REM Requires Python 3.10 or higher

echo Checking for Python 3.10+...
REM Try py launcher first (recommended for Windows)
py -3.11 --version >nul 2>&1
if %errorlevel% equ 0 (
    echo Found Python 3.11 via py launcher
    set PYTHON_CMD=py -3.11
    goto :create_venv
)

py -3.10 --version >nul 2>&1
if %errorlevel% equ 0 (
    echo Found Python 3.10 via py launcher
    set PYTHON_CMD=py -3.10
    goto :create_venv
)

REM Try direct python command
python --version >nul 2>&1
if %errorlevel% equ 0 (
    python -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)" 2>nul
    if %errorlevel% equ 0 (
        echo Found Python 3.10+ via python command
        set PYTHON_CMD=python
        goto :create_venv
    )
)

echo ERROR: Python 3.10 or higher is required!
echo.
echo You have Python installed, but it's not in your PATH correctly.
echo.
echo Option 1: Use py launcher (recommended)
echo   py -3.11 -m venv venv
echo   py -3.11 -m pip install -e .
echo.
echo Option 2: Fix your PATH
echo   See PYTHON_UPGRADE_GUIDE.md for instructions
echo.
pause
exit /b 1

:create_venv
echo Creating virtual environment with %PYTHON_CMD%...
%PYTHON_CMD% -m venv venv

echo Activating virtual environment...
call venv\Scripts\activate.bat

echo Activating virtual environment...
call venv\Scripts\activate.bat

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing project dependencies...
pip install -e .

echo.
echo ========================================
echo Setup complete!
echo ========================================
echo.
echo To activate the virtual environment in the future, run:
echo   venv\Scripts\activate
echo.
echo To run the analysis:
echo   python run_ev_analysis.py
echo.

