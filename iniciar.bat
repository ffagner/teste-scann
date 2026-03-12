@echo off
echo.
echo  ================================
echo   OMR Scanner — Iniciando...
echo  ================================
echo.

:: Verifica se o Docker está instalado
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRO] Docker nao encontrado!
    echo.
    echo  Instale o Docker Desktop em:
    echo  https://www.docker.com/products/docker-desktop
    echo.
    pause
    exit /b 1
)

:: Sobe os containers
echo  Construindo e iniciando containers...
echo  (primeira vez pode demorar alguns minutos)
echo.
docker compose up --build -d

if %errorlevel% neq 0 (
    echo.
    echo [ERRO] Falha ao iniciar containers.
    echo  Verifique se o Docker Desktop esta aberto e tente novamente.
    pause
    exit /b 1
)

echo.
echo  ================================
echo   Aplicacao rodando!
echo  ================================
echo.
echo   Acesse no navegador:
echo   http://localhost:5000
echo.
echo   Para parar: execute parar.bat
echo  ================================
echo.
pause
