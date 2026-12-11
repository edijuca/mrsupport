@echo off
rem ============================================================
rem  Configuracao compartilhada do agente de inventario.
rem  Edite aqui URL, TOKEN, INTERVALO e o caminho do Python.
rem  Os tres .bat (instalar, testar, iniciar) chamam este arquivo.
rem ============================================================
chcp 65001 >nul

rem Ajuste URL e TOKEN para o seu ambiente. O token deve ser igual ao do servidor.
set "INVENTARIO_URL=http://192.168.88.254:8000"
set "INVENTARIO_TOKEN=token-teste"
set "INVENTARIO_INTERVALO=30"

rem Opcional: caminho fixo do python.exe nesta maquina. Vazio = autodetecao.
set "PYTHON_CONFIG="

rem --- Ordem: variavel PYTHON externa > PYTHON_CONFIG > py launcher > PATH > comuns ---
if defined PYTHON if not exist "%PYTHON%" set "PYTHON="
if not defined PYTHON if exist "%PYTHON_CONFIG%" set "PYTHON=%PYTHON_CONFIG%"
if not defined PYTHON (
  for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
    if not defined PYTHON if exist "%%~P" set "PYTHON=%%~P"
  )
)
if not defined PYTHON (
  for /f "delims=" %%P in ('where python 2^>nul') do (
    if not defined PYTHON call :candidato "%%~P"
  )
)
if not defined PYTHON (
  for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "C:\Python313\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
  ) do if not defined PYTHON if exist "%%~P" set "PYTHON=%%~P"
)

rem pythonw evita janela de console quando rodar como tarefa agendada.
if not defined PYTHON goto :sem_python
for %%D in ("%PYTHON%") do set "PYTHONW=%%~dpDpythonw.exe"
if exist "%PYTHONW%" exit /b 0
set "PYTHONW=%PYTHON%"
exit /b 0

:sem_python
set "PYTHONW="
exit /b 0

:candidato
set "CANDIDATO=%~1"
rem O atalho da Microsoft Store nao e um Python utilizavel.
if /i "%CANDIDATO%"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" exit /b 0
if exist "%CANDIDATO%" set "PYTHON=%CANDIDATO%"
exit /b 0
