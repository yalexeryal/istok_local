@echo off
chcp 65001 >nul
echo.
echo Остановка приложения Исток...
echo.

docker-compose down

if errorlevel 1 (
    echo ❌ Ошибка при остановке!
    pause
    exit /b 1
)

echo.
echo ✅ Приложение остановлено
echo.
pause