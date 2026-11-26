# Image learner code runs in. One short-lived container per run (docker run --rm).
# Build: docker build -t platform-sandbox:dev sandbox-image
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-deps -r /tmp/requirements.txt && rm /tmp/requirements.txt

# Local embedding model (Module 5), downloaded at build time: runs reach only the gateway and
# checks have no network. fastembed finds it through FASTEMBED_CACHE_PATH.
ENV FASTEMBED_CACHE_PATH=/opt/models \
    HF_HUB_OFFLINE=1
RUN HF_HUB_OFFLINE=0 python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')" \
    && chmod -R a+rX /opt/models

COPY gateway.py /opt/gateway.py

RUN useradd --create-home --uid 10001 learner
USER learner
WORKDIR /workspace
