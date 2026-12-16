@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install -r requirements-build.txt || goto fail
.venv\Scripts\python.exe generate_version_info.py || goto fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --version-file windows_version_info.txt --name KenwoodConverter KenwoodConverter.py || goto fail
dist\KenwoodConverter.exe --smoke-test || goto fail
echo Built dist\KenwoodConverter.exe
pause
exit /b 0
:fail
echo Build failed. Review the messages above.
pause
exit /b 1
