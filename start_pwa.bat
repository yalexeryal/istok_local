@echo off
chcp 65001 >nul
echo.
echo ========================================
echo   Запуск Исток (PWA версия)
echo ========================================
echo.

:: Проверяем, не занят ли порт 8000
netstat -ano | findstr :8000 >nul
if %errorlevel% equ 0 (
    echo [!] ВНИМАНИЕ: Порт 8000 уже занят!
    echo [!] Возможно, сервер уже запущен в другом окне.
    echo.
    echo Хотите закрыть старый процесс и запустить заново?
    echo Нажмите любую клавишу для продолжения, или закройте окно для отмены.
    pause >nul
    
    :: Находим и убиваем процесс на порту 8000
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
        echo Закрываю старый процесс PID: %%a
        taskkill /F /PID %%a >nul 2>&1
    )
    timeout /t 2 /nobreak >nul
)

echo Запускаю сервер...
echo Не закрывайте это окно, пока работаете с приложением!
echo.

:: Запускаем Django-сервер в фоне
start /B uv run python manage.py runserver 0.0.0.0:8000

:: Ждём 3 секунды, пока сервер запустится
echo Ожидание запуска сервера...
timeout /t 3 /nobreak >nul

:: Открываем браузер с PWA
echo Открываю приложение...
start http://localhost:8000

echo.
echo ========================================
echo   Сервер запущен на http://localhost:8000
echo   Чтобы остановить - закройте это окно
echo ========================================
echo.
pause