@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Start-FluentScene.bat once first. Then stop the server with Ctrl+C.
    pause
    exit /b 1
)
echo This will install voice packages and download the English Whisper model.
".venv\Scripts\python.exe" -m pip install -r requirements-voice.txt || goto problem
".venv\Scripts\python.exe" tools\enable_whisper.py || goto problem
echo Restart FluentScene to use local dictation.
pause
exit /b 0
:problem
echo Failed to set up Whisper. Check the messages above.
pause
exit /b 1
