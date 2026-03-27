FROM python:{python_version}-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    git wget curl build-essential ca-certificates && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

RUN pip install --upgrade pip setuptools wheel

CMD ["python", "-c", "print('CPU sandbox ready')"]
