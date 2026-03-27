FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl wget build-essential docker.io && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY repro_check/ ./repro_check/

RUN pip install --no-cache-dir -e .

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

ENTRYPOINT ["repro-check"]
CMD ["audit", "--help"]
