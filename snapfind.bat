@echo off
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
py -3.12 -m snapfind %*
