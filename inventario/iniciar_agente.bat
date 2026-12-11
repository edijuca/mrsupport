@echo off
rem ============================================================
rem  URL, TOKEN, INTERVALO e PYTHON vem de config_agente.bat
rem ============================================================
call "%~dp0config_agente.bat"

if not defined PYTHON (
  echo [ERRO] Python nao encontrado. Ajuste PYTHON_CONFIG em config_agente.bat.
  exit /b 1
)

:loop
"%PYTHONW%" "%~dp0agente.py"
rem Reinicia automaticamente se o agente encerrar (ex.: após auto-update).
ping -n 11 127.0.0.1 >nul
goto loop
