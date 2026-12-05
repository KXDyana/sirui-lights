@echo off
rem ============================================================
rem  One-click build of SiruiLights.exe on this Windows PC
rem  Double-click me. Takes about 2-5 minutes the first time.
rem ============================================================
rem Go to the folder this .bat lives in
cd /d "%~dp0"
rem Path where a per-user Python 3.12 is installed
set PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe
rem If Python 3.12 is missing, install it for this user only (no admin needed)
if not exist "%PY%" (
  echo Installing Python 3.12 ...
  winget install --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
)
rem Stop with a message if Python still isn't there
if not exist "%PY%" (
  echo Python install failed. Install Python 3.12 from python.org, then run me again.
  pause
  exit /b 1
)
rem Install the bluetooth library and the exe packer
echo Installing bleak and pyinstaller ...
"%PY%" -m pip install --quiet --upgrade bleak pyinstaller
rem Build a single windowed exe (with the studio-light icon) that includes bleak and the Windows bluetooth backend
echo Building SiruiLights.exe ...
"%PY%" -m PyInstaller --noconfirm --onefile --windowed --name SiruiLights --distpath . --workpath build --specpath build --icon "%~dp0sirui.ico" --collect-all bleak --collect-all winrt sirui_gui.py > build_log.txt 2>&1
rem Report the result and start the program if the build worked
if exist SiruiLights.exe (
  echo Done: SiruiLights.exe is in this folder.
  start "" SiruiLights.exe
) else (
  echo Build failed - see build_log.txt
)
pause
