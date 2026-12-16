@echo off
chcp 65001 >nul
echo.
echo ╔═══════════════════════════════════════════════════════════════╗
echo ║                                                               ║
echo ║           🌳 ИСТОК - Генеалогическое приложение              ║
echo ║                                                               ║
echo ╚═══════════════════════════════════════════════════════════════╝
echo.
echo Запуск приложения...
echo.

REM Проверяем наличие Docker
docker --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Ошибка: Docker не установлен!
    echo.
    echo Пожалуйста, установите Docker Desktop:
    echo https://www.docker.com/products/docker-desktop/
    echo.
    pause
    exit /b 1
)

REM Проверяем, запущен ли Docker
docker ps >nul 2>&1
if errorlevel 1 (
    echo ❌ Ошибка: Docker не запущен!
    echo.
    echo Пожалуйста, запустите Docker Desktop и попробуйте снова.
    echo.
    pause
    exit /b 1
)

echo ✅ Docker найден и запущен
echo.

REM Останавливаем старые контейнеры (если есть)
echo Останавливаем предыдущие запуски...
docker-compose down >nul 2>&1

REM Запускаем приложение
echo Запускаем Исток...
docker-compose up -d --build

if errorlevel 1 (
    echo.
    echo ❌ Ошибка при запуске!
    pause
    exit /b 1
)

echo.
echo ╔═══════════════════════════════════════════════════════════════╗
echo ║                                                               ║
echo ║   ✅ Приложение успешно запущено!                            ║
echo ║                                                               ║
echo ║   🌐 Откройте браузер: http://localhost:8000                 ║
echo ║                                                               ║
echo ║   Чтобы остановить приложение, запустите stop.bat            ║
echo ║                                                               ║
echo ╚═══════════════════════════════════════════════════════════════╝
echo.

REM Ждём 3 секунды, чтобы приложение полностью запустилось
echo Ожидаем запуска приложения...
timeout /t 3 /nobreak >nul

REM Открываем браузер
start http://localhost:8000

echo.
echo Нажмите любую клавишу для остановки приложения...
pause >nul

REM Останавливаем приложение
call stop.bat