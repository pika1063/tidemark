# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt
RUN useradd --system --uid 10001 --no-create-home tidemark
COPY tidemark ./tidemark
COPY api ./api
COPY app ./app
COPY .streamlit ./.streamlit
COPY data/raw ./data/raw
# Build the analytics database inside the image (reproducible, read-only at runtime)
RUN python -m tidemark.pipeline && chown -R tidemark:tidemark /srv && chmod -R a-w /srv
USER 10001
EXPOSE 8000 8501
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/health',timeout=3)" || exit 1
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
