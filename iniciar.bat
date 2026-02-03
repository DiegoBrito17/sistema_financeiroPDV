@echo off
echo ========================================
echo   SISTEMA DE CAIXA v3.0
echo ========================================
echo.
call venv\Scripts\activate.bat
echo Iniciando servidor...
echo.
echo Acesse: http://localhost:5000
echo Usuario: admin  |  Senha: 123
echo.
python app.py
pause
