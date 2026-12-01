FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim AS runtime
RUN groupadd -g 10001 assist && useradd -u 10001 -g assist -m assist
WORKDIR /app
COPY --from=builder /install /usr/local
COPY app ./app
COPY evals ./evals
COPY model-config.yaml ./model-config.yaml
# named volume mounts at /data/storage; pre-create it owned by the app user so writes don't fail
RUN mkdir -p /data/storage && chown -R assist:assist /app /data/storage
ENV STORAGE_ROOT=/data/storage
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status==200 else 1)"
USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
