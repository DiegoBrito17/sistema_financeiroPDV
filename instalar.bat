@echo off
echo ========================================
echo   SISTEMA DE CAIXA v3.0 - INSTALADOR
echo ========================================
echo.
echo [1/4] Criando ambiente virtual...
python -m venv venv
echo [2/4] Ativando ambiente...
call venv\Scripts\activate.bat
echo [3/4] Instalando dependencias...
pip install Flask Flask-SQLAlchemy Werkzeug
echo [4/4] Criando pasta database...
if not exist "database" mkdir database
echo.
echo ========================================
echo   INSTALACAO CONCLUIDA!
echo ========================================
echo Execute: iniciar.bat
pause
