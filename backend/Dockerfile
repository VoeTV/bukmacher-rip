# Python 3.11 - dopasowane do scikit-learn 1.5 i scipy 1.13
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Zaleznosci systemowe: psycopg2 wymaga libpq, scikit-learn lubi mieć BLAS-owy stack.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Najpierw deps - lepszy cache
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Kod
COPY app ./app
COPY data ./data
COPY scripts ./scripts
COPY tests ./tests

# Bootstrap modelu w trakcie buildu - obraz przychodzi z gotowym artefaktem.
RUN python -m app.ml.train || echo "Trening pominięty (brak danych?)"

EXPOSE 8000

# Healthcheck przeciw /api/health
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

# Uruchamiamy uvicorna z 2 workerami - sensowny default dla MVP
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
