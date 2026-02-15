FROM python:3.12-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    libcurl4-openssl-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash spider

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY spiderbox/ ./spiderbox/

RUN pip install --no-cache-dir .

ENV PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers
RUN playwright install --with-deps chromium \
    && chmod -R o+rx /opt/pw-browsers

USER spider
ENV HOME=/home/spider

ENTRYPOINT ["spiderbox"]
CMD ["--help"]
