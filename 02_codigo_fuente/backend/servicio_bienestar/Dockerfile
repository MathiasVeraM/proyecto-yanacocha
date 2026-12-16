# syntax=docker/dockerfile:1
# Servicio de Bienestar - Yanacocha (puerto 8005). Contexto de construcción: esta carpeta.
# La misma imagen sirve para la API (CMD por defecto) y para el worker de recálculo (python -m src.worker).
#   Imagen final:  docker build -t yanacocha-bienestar .
#   Pruebas:       docker build --target test -t yanacocha-bienestar-test . && docker run --rm yanacocha-bienestar-test
# No lleva secretos: SECRET_KEY, DATABASE_URL y RABBITMQ_URL se inyectan al ejecutar el contenedor.

ARG PYTHON_IMAGE=python:3.12.12-slim-bookworm

# ---------- Etapa base: valores comunes ----------
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# Usuario sin privilegios y carpeta privada del latido del worker (en compose se monta como tmpfs)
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
EXPOSE 8005

# Sin curl en la imagen slim: se usa Python. urlopen lanza excepción si la respuesta no es 2xx.
# El worker reemplaza este healthcheck en docker-compose.yml (revisa su latido).
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8005/health', timeout=3)"]

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8005"]
