@echo off
cd /d "%~dp0"
set PY=py
where py >nul 2>nul || set PY=python
%PY% --version >nul 2>nul || (echo Instale o Python em python.org, marcando "Add Python to PATH". & pause & exit /b)
echo Coletando noticias, aguarde...
%PY% coletar.py || (echo Falhou. Tire um print desta janela. & pause & exit /b)
echo.
echo Deixe esta janela aberta enquanto usa o app.
start "" http://localhost:8000
%PY% -m http.server 8000 --bind 127.0.0.1 --directory site
pause
