import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("Falta la variable de entorno DATABASE_URL")

# La exige src/logica_negocio/auth.py (solo la API): el worker no valida tokens y no la recibe
SECRET_KEY = os.getenv("SECRET_KEY")

ALGORITHM = os.getenv("ALGORITHM", "HS256")
DB_SCHEMA = "bienestar"

# Deben coincidir con los id_rol de la tabla rol del servicio de accesos
ID_ROL_ADMIN = 1

ZONA_HORARIA = ZoneInfo("America/Guayaquil")

# ---- Worker de recálculo (solo lo usa src/worker.py) ----
# Sin RABBITMQ_URL el worker no arranca; la API funciona igual (calcula al consultar)
RABBITMQ_URL = os.getenv("RABBITMQ_URL") or None
# Mensajes que RabbitMQ entrega al worker sin esperar confirmación
PREFETCH = int(os.getenv("WORKER_PREFETCH", "10"))
# Segundos de espera antes de reconectar cuando se cae RabbitMQ
SEGUNDOS_REINTENTO = int(os.getenv("WORKER_SEGUNDOS_REINTENTO", "5"))
# Archivo que el worker actualiza mientras vive; lo revisa el healthcheck del contenedor
RUTA_LATIDO = os.getenv("WORKER_RUTA_LATIDO", "/run/worker/latido")
# Hora del centro (0-23) a partir de la cual se hace el recálculo diario de todos los animales
HORA_RECALCULO_DIARIO = int(os.getenv("HORA_RECALCULO_DIARIO", "2"))
if not 0 <= HORA_RECALCULO_DIARIO <= 23:
    raise RuntimeError("HORA_RECALCULO_DIARIO debe estar entre 0 y 23")
