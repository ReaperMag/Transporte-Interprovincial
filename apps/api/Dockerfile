# Imagen de la API (FastAPI) de Transporte Interprovincial.
FROM python:3.12-slim

ARG APP_VERSION=dev
LABEL org.opencontainers.image.title="Transporte Interprovincial API" \
      org.opencontainers.image.version="${APP_VERSION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

# La base de datos SQLite y los archivos subidos se guardan en volúmenes.
RUN mkdir -p /app/data /app/uploads

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
