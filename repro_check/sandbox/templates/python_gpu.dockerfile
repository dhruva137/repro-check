FROM nvidia/cuda:{cuda_version}-devel-ubuntu22.04

RUN apt-get update && apt-get install -y --no-install-recommends \
    python{python_version} python{python_version}-dev python3-pip \
    git wget curl build-essential ca-certificates && \
    ln -s /usr/bin/python{python_version} /usr/bin/python && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . /workspace/

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV CUDA_HOME=/usr/local/cuda
ENV PATH=$CUDA_HOME/bin:$PATH
ENV LD_LIBRARY_PATH=$CUDA_HOME/lib64:$LD_LIBRARY_PATH

RUN pip install --upgrade pip setuptools wheel

CMD ["python", "-c", "print('GPU sandbox ready')"]
