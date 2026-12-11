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

echo.
echo === Teste rapido (coleta + envio) ===
"%PYTHON%" "%PASTA%agente.py" --once
if errorlevel 1 (
  echo.
  echo [ERRO] Teste falhou. Ajuste config_agente.bat e tente novamente.
  pause
  exit /b 1
)

echo.
echo === Registrando tarefa agendada ===
rem Roda no contexto do usuario que fez login (nao SYSTEM): assim %LOCALAPPDATA%,
rem %TEMP% e a Lixeira correspondem ao usuario real, e a limpeza funciona.
schtasks /create /tn "InventarioPC" /tr "\"%PASTA%iniciar_agente.bat\"" /sc onlogon /rl HIGHEST /f
if errorlevel 1 (
  echo [ERRO] Nao foi possivel criar a tarefa. Execute este .bat como Administrador.
  pause
  exit /b 1
)

schtasks /run /tn "InventarioPC"
echo.
echo Pronto! Tarefa "InventarioPC" registrada e iniciada.
echo Para parar: schtasks /end /tn "InventarioPC"
pause
