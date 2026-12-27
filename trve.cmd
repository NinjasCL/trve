@echo off
REM Windows — doble clic para abrir la interfaz Black Metal (puerto 8666).
REM Para abrir el modo amigable/kawaii: trve.cmd --lobotomy (puerto 8777)
cd /d "%~dp0"

set "PY="
where python3 >nul 2>nul
if %errorlevel%==0 set "PY=python3"
if not defined PY (
  where py >nul 2>nul
  if %errorlevel%==0 set "PY=py -3"
)
if not defined PY (
  where python >nul 2>nul
  if %errorlevel%==0 set "PY=python"
)
if not defined PY (
  echo [X] No se encontro Python 3.10+. Instalalo desde https://www.python.org/downloads/
  pause
  exit /b 2
)

%PY% trve\gui.py %*
set "STATUS=%errorlevel%"
if not "%STATUS%"=="0" (
  echo.
  echo [X] La interfaz termino con error %STATUS%.
  pause
)
exit /b %STATUS%
