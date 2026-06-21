FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY server/pyproject.toml /app/server/pyproject.toml
COPY server/app /app/server/app
COPY shared /app/shared

RUN pip install --no-cache-dir -e /app/server

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "/app/server"]
