FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 REVAL_DB=/data/ledger.db OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY requirements-runtime.txt .
RUN pip install --no-cache-dir -r requirements-runtime.txt \
    && groupadd --system reval && useradd --system --gid reval --home-dir /app reval \
    && mkdir -p /data && chown reval:reval /data
COPY reval_npk reval_npk
COPY web web
COPY data data
COPY fixtures fixtures
USER reval
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=3).close()"]
# One worker: per-process rate limits and session cleanup are not distributed.
CMD ["uvicorn", "reval_npk.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
