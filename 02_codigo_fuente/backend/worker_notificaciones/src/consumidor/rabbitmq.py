import logging
import time
from collections.abc import Iterable
from typing import Protocol

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.exceptions import AMQPError

from src.eventos.evento import Evento, EventoInvalido

logger = logging.getLogger(__name__)

EXCHANGE_EVENTOS = "notificaciones"
EXCHANGE_FALLIDOS = "notificaciones.fallidos"
COLA_PUSH = "notificaciones.push"
COLA_FALLIDOS = "notificaciones.push.fallidos"

# Cada cuántos segundos se revisa la señal de apagado y se renueva el latido si no llegan mensajes
_ESPERA_SIN_MENSAJES = 5


class Procesador(Protocol):
    def procesar(self, evento: Evento) -> None: ...


class MarcaDeVida(Protocol):
    def tocar(self) -> None: ...


class ConsumidorRabbitMQ:
    """Lee los eventos de RabbitMQ y se los pasa al procesador, uno por uno.

    Un mensaje que no cumple el contrato, o que falla al procesarse, va a la cola de fallidos
    para revisarlo a mano; nunca se reencola, para no quedar en un ciclo infinito.
    """

    def __init__(
        self,
        url: str,
        procesador: Procesador,
        latido: MarcaDeVida,
        claves: Iterable[str],
        prefetch: int = 10,
        segundos_reintento: int = 5,
    ):
        self._url = url
        self._procesador = procesador
        self._latido = latido
        self._claves = list(claves)
        self._prefetch = prefetch
        self._segundos_reintento = segundos_reintento
        self._detenido = False

    def detener(self) -> None:
        self._detenido = True

    def ejecutar(self) -> None:
        while not self._detenido:
            try:
                self._consumir()
            except (AMQPError, OSError):
                logger.exception("Se perdió la conexión con RabbitMQ; se reintenta en %s s", self._segundos_reintento)
                time.sleep(self._segundos_reintento)

    def _consumir(self) -> None:
        conexion = pika.BlockingConnection(pika.URLParameters(self._url))
        try:
            canal = conexion.channel()
            self._declarar(canal)
            canal.basic_qos(prefetch_count=self._prefetch)
            logger.info("Worker escuchando la cola %s", COLA_PUSH)
            for metodo, _propiedades, cuerpo in canal.consume(COLA_PUSH, inactivity_timeout=_ESPERA_SIN_MENSAJES):
                self._latido.tocar()
                if self._detenido:
                    break
                if metodo is not None:
                    self._atender(canal, metodo.delivery_tag, cuerpo)
        finally:
            if conexion.is_open:
                conexion.close()

    def _declarar(self, canal: BlockingChannel) -> None:
        canal.exchange_declare(EXCHANGE_EVENTOS, exchange_type="topic", durable=True)
        canal.exchange_declare(EXCHANGE_FALLIDOS, exchange_type="fanout", durable=True)
        canal.queue_declare(COLA_FALLIDOS, durable=True)
        canal.queue_bind(COLA_FALLIDOS, EXCHANGE_FALLIDOS)
        canal.queue_declare(COLA_PUSH, durable=True, arguments={"x-dead-letter-exchange": EXCHANGE_FALLIDOS})
        for clave in self._claves:
            canal.queue_bind(COLA_PUSH, EXCHANGE_EVENTOS, routing_key=clave)

    def _atender(self, canal: BlockingChannel, delivery_tag: int, cuerpo: bytes) -> None:
        try:
            self._procesador.procesar(Evento.desde_bytes(cuerpo))
        except EventoInvalido:
            logger.warning("Mensaje descartado por no cumplir el contrato", exc_info=True)
            canal.basic_nack(delivery_tag, requeue=False)
        except Exception:  # noqa: BLE001 - cualquier fallo inesperado debe ir a la cola de fallidos
            logger.exception("Error al procesar el evento; pasa a la cola de fallidos")
            canal.basic_nack(delivery_tag, requeue=False)
        else:
            canal.basic_ack(delivery_tag)
