@echo off
rem LuzVE — sincroniza señal de red (IODA) y cortes de prensa (RSS) a Supabase.
rem Lo llama el Programador de tareas cada 30 minutos.
setlocal
set "LOG=C:\Users\emanu\luzve\scripts\sync.log"
set "PY=C:\Users\emanu\AppData\Local\hermes\tools\python-3.14.9+20261021-win32-x64\python.exe"
if not exist "%PY%" (
  for /d %%D in ("C:\Users\emanu\AppData\Local\hermes\tools\python-*") do set "PY=%%D\python.exe"
)
if not exist "%PY%" (
  echo [%DATE% %TIME%] no encuentro python >> "%LOG%"
  exit /b 1
)
"%PY%" "C:\Users\emanu\luzve\scripts\sync.py" >> "%LOG%" 2>&1
rem rota el log si pasa de ~1 MB
for %%F in ("%LOG%") do if %%~zF GTR 1000000 del "%LOG%"
exit /b 0
