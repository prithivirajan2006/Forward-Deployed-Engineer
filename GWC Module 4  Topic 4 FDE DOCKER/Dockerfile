FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CALC_HOST=0.0.0.0 \
    CALC_PORT=8080 \
    CALC_DB_PATH=/app/data/calculator.db

WORKDIR /app

COPY backend ./backend
COPY frontend ./frontend
COPY server.py ./server.py

RUN mkdir -p /app/data && useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=2)" || exit 1

CMD ["python", "server.py"]
