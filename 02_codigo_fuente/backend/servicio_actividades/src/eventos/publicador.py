"""Publica eventos de notificaciones en RabbitMQ (contrato: worker_notificaciones/README.md).

Es una copia del mismo archivo de servicio_gestion_animal: cada servicio es independiente y no comparten código.

Reglas:
- Se publica DESPUÉS del commit; nunca debe impedir ni demorar la operación del usuario.
- El envío se hace en segundo plano y cualquier fallo solo se registra en el log.
- Si RABBITMQ_URL no está definida (pruebas, ejecución local sin RabbitMQ), no se publica nada.
"""
import json
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import wraps

import pika
from pika.exceptions import AMQPError

from src import config

logger = logging.getLogger(__name__)

EXCHANGE = "notificaciones"
VERSION_EVENTO = 1
# Segundos máximos para conectar y publicar
_TIMEOUT = 3

_ejecutor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="eventos")


def publicar_evento(
    tipo: str,
    titulo: str,
    cuerpo: str,
    datos: dict,
    id_evento: uuid.UUID | None = None,
) -> None:
    """Publica un evento. Con `id_evento` fijo, republicar el mismo hecho no duplica la notificación."""
    if not config.RABBITMQ_URL:
        return
    mensaje = {
        "id_evento": str(id_evento or uuid.uuid4()),
        "tipo": tipo,
        "version": VERSION_EVENTO,
        "ocurrido_en": datetime.now(config.ZONA_HORARIA).isoformat(),
        "titulo": titulo,
        "cuerpo": cuerpo,
        "datos": datos,
    }
    _ejecutor.submit(_enviar, config.RABBITMQ_URL, tipo, mensaje)


def _enviar(url: str, tipo: str, mensaje: dict) -> None:
    try:
        parametros = pika.URLParameters(url)
        # socket_timeout limita cada operación de red; stack_timeout, el armado completo de la conexión
        parametros.socket_timeout = _TIMEOUT
        parametros.stack_timeout = _TIMEOUT
        with pika.BlockingConnection(parametros) as conexion:
            canal = conexion.channel()
            # Con confirmaciones y mandatory, si el mensaje no llega a ninguna cola se lanza una excepción
            canal.confirm_delivery()
            canal.exchange_declare(EXCHANGE, exchange_type="topic", durable=True)
            canal.basic_publish(
                EXCHANGE,
                tipo,
                json.dumps(mensaje).encode("utf-8"),
                pika.BasicProperties(content_type="application/json", delivery_mode=2),
                mandatory=True,
            )
    except (AMQPError, OSError):
        logger.exception("No se pudo publicar el evento %s (%s)", tipo, mensaje["id_evento"])


def sin_interrumpir(funcion):
    """Un error al preparar el evento se registra y se ignora: la operación del usuario ya se guardó."""

    @wraps(funcion)
    def envoltura(*args, **kwargs):
        try:
            funcion(*args, **kwargs)
        except Exception:  # noqa: BLE001 - nada de lo que pase aquí debe romper la respuesta HTTP
            logger.exception("No se pudo preparar el evento de %s", funcion.__name__)

    return envoltura
