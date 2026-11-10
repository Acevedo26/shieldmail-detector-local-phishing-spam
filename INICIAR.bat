@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo No se encontro el lanzador py. Instale Python 3.11 o superior y agreguelo al PATH.
  pause
  exit /b 1
)
py -3 main.py
if errorlevel 1 (
  echo La aplicacion termino con un error. Revise la instalacion de Python/Tkinter.
  pause
)
