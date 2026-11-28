@echo off
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
start "" pyw -3.12 -m snapfind tray %*
