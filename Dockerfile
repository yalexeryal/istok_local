# =============================================================================
# Исток - Локальное генеалогическое приложение
# =============================================================================
FROM python:3.12-slim

# Устанавливаем системные зависимости для xhtml2pdf и работы с кириллицей
RUN apt-get update && apt-get install -y \
    gcc \
    libffi-dev \
    fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

# Устанавливаем рабочую директорию
WORKDIR /app

# Копируем файлы зависимостей
COPY pyproject.toml ./

# Устанавливаем Python-зависимости
RUN pip install --no-cache-dir -e .

# Копируем исходный код
COPY . .

# Собираем статику
RUN python manage.py collectstatic --noinput

# Создаём директории для медиа и базы данных
RUN mkdir -p /app/media /app/data

# Устанавливаем переменные окружения
ENV PYTHONUNBUFFERED=1
ENV DJANGO_SETTINGS_MODULE=istok_local.settings
ENV PYTHONPATH=/app

# Открываем порт
EXPOSE 8000

# Команда запуска
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]