# syntax=docker/dockerfile:1
FROM ubuntu:24.04

LABEL org.opencontainers.image.title="ESTool Mobile Converter"
LABEL org.opencontainers.image.description="Сборка модов БЛ для Android"
LABEL org.opencontainers.image.source="https://github.com/somepoi/es_mod_workflow"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip3 install --no-cache-dir --break-system-packages Pillow==10.2.0

WORKDIR /app

COPY ESTool/ /app/ESTool/
COPY mobile.py autoinit.py /app/

VOLUME ["/app/source", "/output"]

ENTRYPOINT ["python3", "/app/mobile.py"]
