FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PORT=8000
EXPOSE 8000

# gunicorn for a production-ish server; falls back fine on any platform
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "app:app"]
