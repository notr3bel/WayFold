FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Remediate Debian OpenSSL CVEs from trixie-security without changing OS/Python version
RUN apt-get update && \
    apt-get install -y --no-install-recommends --only-upgrade openssl libssl3t64 && \
    rm -rf /var/lib/apt/lists/*

RUN addgroup --system app && adduser --system --ingroup app app

COPY requirements.lock .
RUN pip install --upgrade pip && \
    pip install -r requirements.lock && \
    pip check && \
    python -m pip uninstall -y pip && \
    rm -rf /usr/local/lib/python3.13/ensurepip

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY scripts ./scripts

RUN chown -R app:app /app
USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
