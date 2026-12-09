import json
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from pika.exceptions import AMQPConnectionError

from src.consumidor import rabbitmq
from src.consumidor.rabbitmq import ConsumidorRabbitMQ


class CanalFalso:
    def __init__(self):
        self.acks: list[int] = []
        self.nacks: list[tuple[int, bool]] = []

    def basic_ack(self, delivery_tag):
        self.acks.append(delivery_tag)

    def basic_nack(self, delivery_tag, requeue):
        self.nacks.append((delivery_tag, requeue))


class ProcesadorFalso:
    def __init__(self, error: Exception | None = None):
        self.error = error
        self.eventos = []

    def procesar(self, evento):
        if self.error:
            raise self.error
        self.eventos.append(evento)


class LatidoFalso:
    def tocar(self):
        pass


def crear_consumidor(procesador) -> ConsumidorRabbitMQ:
    return ConsumidorRabbitMQ("amqp://x", procesador, LatidoFalso(), claves=["animal.ingresado"])


CUERPO_VALIDO = json.dumps(
    {
        "id_evento": str(uuid4()),
        "tipo": "animal.ingresado",
        "version": 1,
        "titulo": "Ingreso",
        "cuerpo": "Ingresó un ejemplar",
        "datos": {},
    }
).encode()


def test_un_mensaje_procesado_se_confirma():
    procesador, canal = ProcesadorFalso(), CanalFalso()
    crear_consumidor(procesador)._atender(canal, 1, CUERPO_VALIDO)
    assert len(procesador.eventos) == 1
    assert canal.acks == [1]
    assert canal.nacks == []


def test_un_mensaje_que_incumple_el_contrato_va_a_fallidos_sin_reencolarse():
    procesador, canal = ProcesadorFalso(), CanalFalso()
    crear_consumidor(procesador)._atender(canal, 2, b"no es json")
    assert procesador.eventos == []
    assert canal.acks == []
    assert canal.nacks == [(2, False)]


def test_un_error_al_procesar_va_a_fallidos_sin_reencolarse():
    procesador, canal = ProcesadorFalso(error=RuntimeError("la base no responde")), CanalFalso()
    crear_consumidor(procesador)._atender(canal, 3, CUERPO_VALIDO)
    assert canal.acks == []
    assert canal.nacks == [(3, False)]


def test_detener_marca_el_consumidor_como_detenido():
    consumidor = crear_consumidor(ProcesadorFalso())
    consumidor.detener()
    # Con la señal activa, ejecutar() no intenta conectarse
    consumidor.ejecutar()


# ---------- Conexión y ciclo de consumo (con pika simulado) ----------

def conexion_falsa(mensajes):
    canal = MagicMock()
    canal.consume.return_value = iter(mensajes)
    conexion = MagicMock()
    conexion.channel.return_value = canal
    conexion.is_open = True
    return conexion, canal


@pytest.fixture
def sin_red(monkeypatch):
    monkeypatch.setattr(rabbitmq.pika, "URLParameters", lambda url: url)


def test_consumir_declara_la_topologia_y_atiende_los_mensajes(monkeypatch, sin_red):
    metodo = MagicMock(delivery_tag=7)
    conexion, canal = conexion_falsa([(None, None, None), (metodo, None, CUERPO_VALIDO)])
    monkeypatch.setattr(rabbitmq.pika, "BlockingConnection", lambda _p: conexion)
    procesador = ProcesadorFalso()

    crear_consumidor(procesador)._consumir()

    assert len(procesador.eventos) == 1
    canal.basic_ack.assert_called_once_with(7)
    canal.queue_bind.assert_any_call(rabbitmq.COLA_PUSH, rabbitmq.EXCHANGE_EVENTOS, routing_key="animal.ingresado")
    canal.basic_qos.assert_called_once_with(prefetch_count=10)
    conexion.close.assert_called_once()


def test_consumir_se_detiene_al_recibir_la_senal_de_apagado(monkeypatch, sin_red):
    metodo = MagicMock(delivery_tag=1)
    conexion, canal = conexion_falsa([(metodo, None, CUERPO_VALIDO)])
    monkeypatch.setattr(rabbitmq.pika, "BlockingConnection", lambda _p: conexion)
    consumidor = crear_consumidor(ProcesadorFalso())
    consumidor.detener()

    consumidor._consumir()

    canal.basic_ack.assert_not_called()


def test_ejecutar_reintenta_cuando_se_cae_rabbitmq(monkeypatch):
    consumidor = crear_consumidor(ProcesadorFalso())
    intentos = []

    def consumir():
        intentos.append(1)
        if len(intentos) == 1:
            raise AMQPConnectionError("sin conexión")
        consumidor.detener()

    esperas = []
    monkeypatch.setattr(consumidor, "_consumir", consumir)
    monkeypatch.setattr(rabbitmq.time, "sleep", esperas.append)

    consumidor.ejecutar()

    assert len(intentos) == 2
    assert esperas == [5]
