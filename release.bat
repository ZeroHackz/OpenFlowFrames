@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

REM ---------------------------------------------------------------------------
REM OpenFlowFrames portable release helper.
REM
REM Produces a versioned, zipped artifact of the portable build and (optionally)
REM creates the matching git tag + GitHub release, mirroring how the sibling
REM BunkrDownloader repo ships its releases.
REM
REM Usage:
REM   release.bat            build + zip (no tag/upload)
REM   release.bat --tag      build + zip, then git tag + gh release create
REM ---------------------------------------------------------------------------

set DO_TAG=0
if /I "%~1"=="--tag" set DO_TAG=1

REM --- resolve version from core/version.py ---------------------------------
if not exist venv\Scripts\python.exe (
    echo Virtual environment not found. Run build-portable.bat first, or set it up:
    echo   python -m venv venv ^&^& venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

for /f %%v in ('venv\Scripts\python.exe -c "import core.version; print(core.version.__version__)"') do set VER=%%v
set VER=v%VER%
set ARTIFACT=OpenFlowFrames-portable-%VER%.zip

echo.
echo === OpenFlowFrames release %VER% ===
echo.

REM --- build portable exe ----------------------------------------------------
echo [1/3] Building portable executable...
call build-portable.bat < nul
if not exist dist\OpenFlowFramesPortable.exe (
    echo Build failed: dist\OpenFlowFramesPortable.exe missing.
    exit /b 1
)

REM --- package the dist folder into a zip ------------------------------------
echo.
echo [2/3] Packaging dist into %ARTIFACT%...
if exist "%ARTIFACT%" del "%ARTIFACT%"
powershell -NoProfile -Command "Compress-Archive -Path 'dist\*' -DestinationPath '%ARTIFACT%' -Force"
if not exist "%ARTIFACT%" (
    echo Failed to create %ARTIFACT%.
    exit /b 1
)

REM --- tag + release ---------------------------------------------------------
if "%DO_TAG%"=="1" (
    echo.
    echo [3/3] Tagging and creating GitHub release...
    git tag -a %VER% -m "%VER%"
    if errorlevel 1 (
        echo git tag failed (tag may already exist). Fix and run: gh release create %VER% "%ARTIFACT%"
        exit /b 1
    )
    gh release create %VER% "%ARTIFACT%" --title "%VER%" --notes "Portable build of OpenFlowFrames %VER%."
    if errorlevel 1 (
        echo gh release create failed. Pushing tag first: git push origin %VER%
        exit /b 1
    )
) else (
    echo.
    echo [3/3] Skipping tag/upload. To publish, run:
    echo   git tag -a %VER% -m "%VER%"
    echo   git push origin %VER%
    echo   gh release create %VER% "%ARTIFACT%" --title "%VER%"
)

echo.
echo Done. Artifact: %ARTIFACT%
echo.
pause
