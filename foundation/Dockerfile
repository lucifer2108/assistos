FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN groupadd -g 10001 assist && useradd -u 10001 -g assist -m assist
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && mkdir -p /app/data && chown assist:assist /app/data
ENV ASSISTAI_HOST=0.0.0.0 ASSISTAI_PORT=8800 ASSISTAI_MEMORY_PATH=/app/data/memory.json
USER 10001:10001
EXPOSE 8800
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8800/health', timeout=2).close()"
CMD ["assistai", "serve"]
