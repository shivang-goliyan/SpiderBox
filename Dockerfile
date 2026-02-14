FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    libcurl4-openssl-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash app

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY spiderbox/ ./spiderbox/

RUN pip install --no-cache-dir . \
    && playwright install --with-deps chromium

USER app
ENV HOME=/home/app

ENTRYPOINT ["spiderbox"]
CMD ["--help"]
