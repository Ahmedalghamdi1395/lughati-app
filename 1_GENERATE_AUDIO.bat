@echo off
chcp 65001 > nul
cd /d "%~dp0"
py -m pip install -U edge-tts
py generate_audio.py
pause
