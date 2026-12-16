#!/bin/bash

echo ""
echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║                                                               ║"
echo "║           🌳 ИСТОК - Генеалогическое приложение              ║"
echo "║                                                               ║"
echo "╚═══════════════════════════════════════════════════════════════╝"
echo ""
echo "Запуск приложения..."
echo ""

# Проверяем наличие Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Ошибка: Docker не установлен!"
    echo ""
    echo "Пожалуйста, установите Docker Desktop:"
    echo "https://www.docker.com/products/docker-desktop/"
    echo ""
    exit 1
fi

# Проверяем, запущен ли Docker
if ! docker ps &> /dev/null; then
    echo "❌ Ошибка: Docker не запущен!"
    echo ""
    echo "Пожалуйста, запустите Docker Desktop и попробуйте снова."
    echo ""
    exit 1
fi

echo "✅ Docker найден и запущен"
echo ""

# Останавливаем старые контейнеры (если есть)
echo "Останавливаем предыдущие запуски..."
docker-compose down > /dev/null 2>&1

# Запускаем приложение
echo "Запускаем Исток..."
docker-compose up -d --build

if [ $? -ne 0 ]; then
    echo ""
    echo "❌ Ошибка при запуске!"
    exit 1
fi

echo ""
echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║                                                               ║"
echo "║   ✅ Приложение успешно запущено!                            ║"
echo "║                                                               ║"
echo "║   🌐 Откройте браузер: http://localhost:8000                 ║"
echo "║                                                               ║"
echo "║   Чтобы остановить приложение, запустите: ./stop.sh          ║"
echo "║                                                               ║"
echo "╚═══════════════════════════════════════════════════════════════╝"
echo ""

# Ждём 3 секунды, чтобы приложение полностью запустилось
echo "Ожидаем запуска приложения..."
sleep 3

# Открываем браузер (попытка для разных ОС)
if [[ "$OSTYPE" == "darwin"* ]]; then
    open http://localhost:8000
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    xdg-open http://localhost:8000 2>/dev/null || echo "Откройте браузер вручную: http://localhost:8000"
fi

echo ""
echo "Нажмите Ctrl+C для остановки приложения..."