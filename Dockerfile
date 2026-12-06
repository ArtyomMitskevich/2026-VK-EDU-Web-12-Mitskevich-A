# Python уже включён в образ, отдельно устанавливать его через Ubuntu не нужно.
FROM python:3.12-slim

# Не создаём pyc-файлы; вывод сразу попадает в журнал контейнера.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Все следующие команды выполняются из /app внутри контейнера.
WORKDIR /app

# Зависимости копируем отдельно, чтобы использовать кеш при изменении кода.
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

# Копируем проект, кроме файлов, перечисленных в .dockerignore.
COPY . .

# Документируем порт Django внутри контейнера.
EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py collectstatic --noinput && exec gunicorn -c gunicorn.conf.py"]
