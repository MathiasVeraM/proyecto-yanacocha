import json
from uuid import uuid4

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
