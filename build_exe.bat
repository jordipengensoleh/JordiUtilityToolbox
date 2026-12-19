@echo off
title Build JORDI_Toolbox.exe - Created By Jordi Si Kasep Soleh
echo ==================================================================
echo   BUILDING JORDI_Toolbox.exe (PyInstaller Standalone Bundle)
echo   Created By : Jordi Si Kasep Soleh
echo ==================================================================
echo.

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --console ^
  --name "JORDI_Toolbox" ^
  --icon "assets\jordi_panda.ico" ^
  --version-file "version_info.txt" ^
  --collect-all "imageio_ffmpeg" ^
  --collect-submodules "tools" ^
  --hidden-import "PIL" ^
  --hidden-import "psutil" ^
  --hidden-import "pypdf" ^
  --hidden-import "yt_dlp" ^
  toolbox.py

echo.
if exist "dist\JORDI_Toolbox.exe" (
    echo [+] SUCCESS! Standalone EXE created at: dist\JORDI_Toolbox.exe
) else (
    echo [!] Build failed. Check output above.
)
pause
