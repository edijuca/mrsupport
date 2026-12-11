@echo off
setlocal
call "%~dp0config_agente.bat"
set PASTA=%~dp0

if not defined PYTHON (
  echo [ERRO] Python nao encontrado. Ajuste PYTHON_CONFIG em config_agente.bat.
  pause
  exit /b 1
)

if not exist "%PASTA%limpeza_temp.py" (
  echo [ERRO] Copie tambem limpeza_temp.py para esta pasta.
  pause
  exit /b 1
)

if not exist "%PASTA%falhas_windows.py" (
  echo [ERRO] Copie tambem falhas_windows.py para esta pasta.
  pause
  exit /b 1
)

"%PYTHON%" "%PASTA%agente.py" --once
echo.
pause
