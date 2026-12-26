@echo off
cd /d "%~dp0"
title Contacto
if not exist main.py goto sincarpeta
if not exist requirements.txt goto sincarpeta
if not exist juego\app.py goto sincarpeta
if exist .venv\listo.txt goto jugar
echo Preparando el juego. Solo pasa la primera vez y necesita internet...
set "PY="
for %%V in (3.13 3.12 3.11 3.10) do if not defined PY (
  py -%%V -c "" >nul 2>nul && set "PY=py -%%V"
)
if not defined PY (
  python -c "import sys; sys.exit(not (3,10) <= sys.version_info[:2] <= (3,13))" >nul 2>nul && set "PY=python"
)
if not defined PY goto sinpython
if exist .venv rmdir /s /q .venv
%PY% -m venv .venv || goto error
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt || goto error
echo ok> .venv\listo.txt
:jugar
.venv\Scripts\python.exe main.py %*
if errorlevel 1 goto error
exit /b 0
:sinpython
echo.
echo Falta Python 3.13. Descargalo de https://www.python.org/downloads/windows/
echo Marca la casilla "Add python.exe to PATH" al instalarlo y vuelve a abrir este archivo.
pause
exit /b 1
:sincarpeta
echo.
echo Faltan los archivos del juego junto a este.
echo Cierra esta ventana, haz clic derecho en contacto.zip y elige "Extraer todo".
echo Despues abre jugar_windows.bat desde la carpeta extraida.
pause
exit /b 1
:error
echo.
echo Algo fallo. Saca una foto de esta ventana.
pause
exit /b 1
