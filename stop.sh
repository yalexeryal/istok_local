#!/bin/bash

echo ""
echo "Остановка приложения Исток..."
echo ""

docker-compose down

if [ $? -ne 0 ]; then
    echo "❌ Ошибка при остановке!"
    exit 1
fi

echo ""
echo "✅ Приложение остановлено"
echo ""