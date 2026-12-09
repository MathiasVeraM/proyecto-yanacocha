# syntax=docker/dockerfile:1
# Worker de notificaciones - Yanacocha. NO expone ningún puerto: solo se conecta a RabbitMQ, PostgreSQL y FCM.
# Contexto de construcción: esta carpeta.
#   Imagen final:  docker build -t yanacocha-worker-notificaciones .
#   Pruebas:       docker build --target test -t yanacocha-worker-notificaciones-test . && docker run --rm yanacocha-worker-notificaciones-test
# No lleva secretos: DATABASE_URL y RABBITMQ_URL se inyectan al ejecutar; la credencial de Firebase se monta como archivo.

ARG PYTHON_IMAGE=python:3.12.12-slim-bookworm

# ---------- Etapa base: valores comunes ----------
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# Usuario sin privilegios y carpeta privada del latido (en compose se monta como tmpfs porque el sistema de archivos es de solo lectura)
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app \
 && mkdir -p /run/worker && chown app:app /run/worker && chmod 700 /run/worker
WORKDIR /app

# ---------- Etapa builder: compila las dependencias de ejecución en wheels ----------
FROM base AS builder
COPY requirements.txt .
RUN pip wheel --require-hashes --only-binary=:all: --wheel-dir /wheels -r requirements.txt

# ---------- Etapa test: solo para correr pytest dentro de un contenedor (no es la imagen final) ----------
FROM base AS test
COPY requirements.txt requirements-dev.txt ./
RUN pip install --require-hashes --only-binary=:all: -r requirements-dev.txt
COPY pytest.ini ./
COPY src ./src
COPY tests ./tests
USER app
CMD ["pytest", "-p", "no:cacheprovider"]

# ---------- Etapa runtime: imagen final (debe ser la última del archivo) ----------
FROM base AS runtime
COPY requirements.txt .
# Las wheels se montan desde builder: se instalan sin red y no quedan en ninguna capa
RUN --mount=type=bind,from=builder,source=/wheels,target=/wheels \
    pip install --require-hashes --only-binary=:all: --no-index --find-links=/wheels -r requirements.txt
# Solo el código de la aplicación; pertenece a root, así que el usuario de ejecución no puede modificarlo
COPY src ./src
USER app

# Sin puerto HTTP: el worker actualiza /run/worker/latido mientras vive. Se considera sano si el archivo tiene menos de 60 s.
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import os, sys, time; sys.exit(0 if time.time() - os.path.getmtime('/run/worker/latido') < 60 else 1)"]

CMD ["python", "-m", "src.main"]
