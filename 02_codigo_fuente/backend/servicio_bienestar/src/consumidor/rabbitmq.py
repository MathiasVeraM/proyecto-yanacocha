"""Consumidor de RabbitMQ del worker de bienestar. Mismo patrón que worker_notificaciones."""
import logging
import time
from collections.abc import Callable, Iterable
from typing import Protocol

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.exceptions import AMQPError

from src.consumidor.eventos import EventoInvalido

logger = logging.getLogger(__name__)

# Mismo exchange en el que publican los servicios (contrato: worker_notificaciones/README.md)
EXCHANGE_EVENTOS = "notificaciones"
EXCHANGE_FALLIDOS = "bienestar.fallidos"
COLA_RECALCULO = "bienestar.recalculo"
COLA_FALLIDOS = "bienestar.recalculo.fallidos"

# Cada cuántos segundos se revisa la señal de apagado y la tarea periódica, y se renueva el latido
_ESPERA_SIN_MENSAJES = 5


class Procesador(Protocol):
    def procesar(self, cuerpo: bytes) -> None: ...


class MarcaDeVida(Protocol):
    def tocar(self) -> None: ...


class ConsumidorRabbitMQ:
    """Lee los eventos y se los pasa al procesador, uno por uno; entre mensajes corre la tarea periódica.

    Un mensaje que no cumple el contrato, o que falla al procesarse, va a la cola de fallidos
    para revisarlo a mano; nunca se reencola, para no quedar en un ciclo infinito.
    """

    def __init__(
        self,
        url: str,
        procesador: Procesador,
        latido: MarcaDeVida,
        claves: Iterable[str],
        tarea_periodica: Callable[[], None] = lambda: None,
        prefetch: int = 10,
        segundos_reintento: int = 5,
    ):
        self._url = url
        self._procesador = procesador
        self._latido = latido
        self._claves = list(claves)
        self._tarea_periodica = tarea_periodica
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
            logger.info("Worker escuchando la cola %s", COLA_RECALCULO)
            for metodo, _propiedades, cuerpo in canal.consume(COLA_RECALCULO, inactivity_timeout=_ESPERA_SIN_MENSAJES):
                self._latido.tocar()
                if self._detenido:
                    break
                if metodo is not None:
                    self._atender(canal, metodo.delivery_tag, cuerpo)
                self._tarea_periodica()
        finally:
            if conexion.is_open:
                conexion.close()

    def _declarar(self, canal: BlockingChannel) -> None:
        canal.exchange_declare(EXCHANGE_EVENTOS, exchange_type="topic", durable=True)
        canal.exchange_declare(EXCHANGE_FALLIDOS, exchange_type="fanout", durable=True)
        canal.queue_declare(COLA_FALLIDOS, durable=True)
        canal.queue_bind(COLA_FALLIDOS, EXCHANGE_FALLIDOS)
        canal.queue_declare(COLA_RECALCULO, durable=True, arguments={"x-dead-letter-exchange": EXCHANGE_FALLIDOS})
        for clave in self._claves:
            canal.queue_bind(COLA_RECALCULO, EXCHANGE_EVENTOS, routing_key=clave)

    def _atender(self, canal: BlockingChannel, delivery_tag: int, cuerpo: bytes) -> None:
        try:
            self._procesador.procesar(cuerpo)
        except EventoInvalido:
            logger.warning("Mensaje descartado por no cumplir el contrato", exc_info=True)
            canal.basic_nack(delivery_tag, requeue=False)
        except Exception:  # noqa: BLE001 - cualquier fallo inesperado debe ir a la cola de fallidos
            logger.exception("Error al recalcular el bienestar; el evento pasa a la cola de fallidos")
            canal.basic_nack(delivery_tag, requeue=False)
        else:
            canal.basic_ack(delivery_tag)
