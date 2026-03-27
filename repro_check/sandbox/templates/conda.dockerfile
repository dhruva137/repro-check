FROM continuumio/miniconda3:latest

RUN apt-get update && apt-get install -y --no-install-recommends \
    git wget curl build-essential ca-certificates && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

RUN conda clean -afy && \
    pip install --upgrade pip setuptools wheel

CMD ["python", "-c", "print('Conda sandbox ready')"]
