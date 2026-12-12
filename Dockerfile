FROM python:3.12-slim

WORKDIR /app

# Устанавливаем зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код проекта и миграции
COPY . .

# При старте контейнера сначала накатываем миграции, затем запускаем бота
CMD ["sh", "-c", "alembic upgrade head && python -m app.main"]
