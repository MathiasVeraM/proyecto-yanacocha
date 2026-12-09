import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()


def _obligatoria(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre}")
    return valor


DATABASE_URL = _obligatoria("DATABASE_URL")
RABBITMQ_URL = _obligatoria("RABBITMQ_URL")

# Cuenta de servicio de Firebase (archivo JSON). Si no se define, el worker guarda las
# notificaciones en la bandeja pero no envía push.
FIREBASE_CREDENTIALS_FILE = os.getenv("FIREBASE_CREDENTIALS_FILE") or None

# El servidor de la base está en UTC; las fechas de las notificaciones se guardan en hora del centro
ZONA_HORARIA = ZoneInfo("America/Guayaquil")

# Mensajes que RabbitMQ entrega al worker sin esperar confirmación
PREFETCH = int(os.getenv("WORKER_PREFETCH", "10"))
# Segundos de espera antes de reconectar cuando se cae RabbitMQ
SEGUNDOS_REINTENTO = int(os.getenv("WORKER_SEGUNDOS_REINTENTO", "5"))
# Archivo que el worker actualiza mientras vive; lo revisa el HEALTHCHECK del contenedor
RUTA_LATIDO = os.getenv("WORKER_RUTA_LATIDO", "/run/worker/latido")
