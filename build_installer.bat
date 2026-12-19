@echo off
title Build JORDI_Toolbox_Setup.exe - Created By Jordi Si Kasep Soleh
echo ==================================================================
echo   [1/2] BUILDING PYINSTALLER DESKTOP GUI (dist\JORDI_Toolbox_GUI)
echo   Created By : Jordi Si Kasep Soleh
echo ==================================================================
echo.

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onedir ^
  --windowed ^
  --name "JORDI_Toolbox_GUI" ^
  --icon "assets\jordi_panda.ico" ^
  --version-file "version_info.txt" ^
  --add-data "assets\jordi_panda.ico;assets" ^
  --collect-all "imageio_ffmpeg" ^
  --collect-submodules "tools" ^
  --collect-submodules "gui" ^
  --hidden-import "PIL" ^
  --hidden-import "psutil" ^
  --hidden-import "pypdf" ^
  --hidden-import "yt_dlp" ^
  --exclude-module "PySide6.QtWebEngineCore" ^
  --exclude-module "PySide6.QtWebEngineWidgets" ^
  --exclude-module "PySide6.QtWebEngineQuick" ^
  --exclude-module "PySide6.Qt3DCore" ^
  --exclude-module "PySide6.Qt3DRender" ^
  --exclude-module "PySide6.QtMultimedia" ^
  gui_app.py

if errorlevel 1 (
    echo [!] PyInstaller GUI build failed.
    pause
    exit /b 1
)

echo.
echo ==================================================================
echo   [2/2] COMPILING INNO SETUP INSTALLER (dist\JORDI_Toolbox_Setup.exe)
echo ==================================================================
set "ISCC_EXE="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if "%ISCC_EXE%"=="" (
    echo [!] Inno Setup 6 ISCC.exe not found!
    pause
    exit /b 1
)
"%ISCC_EXE%" installer.iss

echo.
if exist "dist\JORDI_Toolbox_Setup.exe" (
    echo [+] SUCCESS! Windows Installer ready: dist\JORDI_Toolbox_Setup.exe
) else (
    echo [!] Inno Setup failed.
)
pause
