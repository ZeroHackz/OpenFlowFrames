@echo off
cd /d "%~dp0"
echo Building OpenFlowFrames portable executable...

REM Create virtual environment if missing
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
    if %ERRORLEVEL% NEQ 0 (
        echo Failed to create virtual environment. Is Python installed and on PATH?
        pause
        exit /b 1
    )
)

REM Activate virtual environment
call venv\Scripts\activate.bat
if %ERRORLEVEL% NEQ 0 (
    echo Failed to activate virtual environment.
    pause
    exit /b 1
)

echo Installing dependencies...
pip install --quiet customtkinter pyinstaller
if %ERRORLEVEL% NEQ 0 (
    echo Failed to install dependencies.
    pause
    exit /b 1
)

echo Building executable...
REM --clean forces a full rebuild. Without it PyInstaller reuses its cache and
REM can leave a stale exe in dist while still reporting "Build complete".
pyinstaller --noconfirm --clean --workpath pybuild portable/OpenFlowFramesPortable.spec
if %ERRORLEVEL% NEQ 0 (
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Copying runtime packages (ffmpeg + rife-ncnn-vulkan) next to the exe...
xcopy /E /I /Y /Q "packages\av" "dist\packages\av" >nul
xcopy /E /I /Y /Q "packages\rife-ncnn" "dist\packages\rife-ncnn" >nul
REM Third-party notices must ship with the bundled ffmpeg / rife-ncnn binaries.
xcopy /E /I /Y /Q "packages\licenses" "dist\packages\licenses" >nul
copy /Y "LICENSE" "dist\LICENSE.txt" >nul
if %ERRORLEVEL% NEQ 0 (
    echo Failed to copy runtime packages.
    pause
    exit /b 1
)

echo.
echo Build successful!
echo Portable app: dist\OpenFlowFramesPortable.exe (keep the packages folder next to it)
echo.

call deactivate
pause
