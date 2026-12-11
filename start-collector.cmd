@echo off
rem Launch once per session; the configured sign-in task already starts this collector.
start "" /b pythonw.exe "%~dp0collector.py" --config "%~dp0runtime\collector.json" --output "%~dp0runtime\monitor\status.json"
