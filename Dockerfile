# syntax=docker/dockerfile:1

FROM python:3.12-slim AS builder

ENV VIRTUAL_ENV=/opt/venv
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

WORKDIR /build
RUN python -m venv "${VIRTUAL_ENV}"

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir ".[api]"


FROM python:3.12-slim AS runtime

ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/home/adp

RUN groupadd --system --gid 10001 adp \
    && useradd --system --uid 10001 --gid adp --create-home --home-dir /home/adp adp \
    && mkdir -p /data /documents \
    && chown adp:adp /data /home/adp

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv

USER 10001:10001

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=3)"]

ENTRYPOINT ["adp"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8000", "--database", "/data/index.sqlite3", "--jobs-database", "/data/jobs.sqlite3", "--allowed-root", "/documents"]
