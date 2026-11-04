# Image learner code runs in. One short-lived container per run (docker run --rm).
# Build: docker build -t platform-sandbox:dev sandbox-image
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-deps -r /tmp/requirements.txt && rm /tmp/requirements.txt

COPY gateway.py /opt/gateway.py

RUN useradd --create-home --uid 10001 learner
USER learner
WORKDIR /workspace
