"""Asume src/eventos/publicador.py: publica en RabbitMQ en segundo plano y nunca rompe la operación."""

import json
import uuid

import pytest
from pika.exceptions import AMQPConnectionError, UnroutableError

from src import config
from src.eventos import publicador

URL_PRUEBA = "amqp://usuario:clave@rabbitmq:5672/"


class EjecutorFalso:
    def __init__(self):
        self.tareas = []

    def submit(self, funcion, *args):
        self.tareas.append((funcion, args))


class CanalFalso:
    def __init__(self, error_al_publicar=None):
        self.error_al_publicar = error_al_publicar
        self.confirmaciones = False
        self.exchanges = []
        self.publicados = []

    def confirm_delivery(self):
        self.confirmaciones = True

    def exchange_declare(self, nombre, exchange_type, durable):
        self.exchanges.append((nombre, exchange_type, durable))

    def basic_publish(self, exchange, routing_key, body, properties, mandatory):
        if self.error_al_publicar:
            raise self.error_al_publicar
        self.publicados.append((exchange, routing_key, body, properties, mandatory))


class ConexionFalsa:
    def __init__(self, canal):
        self._canal = canal

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def channel(self):
        return self._canal


@pytest.fixture
def ejecutor(monkeypatch):
    falso = EjecutorFalso()
    monkeypatch.setattr(publicador, "_ejecutor", falso)
    return falso


def test_sin_rabbitmq_url_no_publica_nada(monkeypatch, ejecutor):
    monkeypatch.setattr(config, "RABBITMQ_URL", None)
    publicador.publicar_evento("animal.ingresado", "Título", "Cuerpo", {"id_animal": 1})
    assert ejecutor.tareas == []


def test_arma_el_mensaje_segun_el_contrato(monkeypatch, ejecutor):
    monkeypatch.setattr(config, "RABBITMQ_URL", URL_PRUEBA)
    publicador.publicar_evento("animal.ingresado", "Título", "Cuerpo", {"id_animal": 1})

    (funcion, (url, tipo, mensaje)), = ejecutor.tareas
    assert funcion is publicador._enviar
    assert (url, tipo) == (URL_PRUEBA, "animal.ingresado")
    assert mensaje["version"] == 1
    assert mensaje["tipo"] == "animal.ingresado"
    assert mensaje["titulo"] == "Título"
    assert mensaje["cuerpo"] == "Cuerpo"
    assert mensaje["datos"] == {"id_animal": 1}
    assert mensaje["ocurrido_en"]
    uuid.UUID(mensaje["id_evento"])


def test_usa_el_id_de_evento_indicado(monkeypatch, ejecutor):
    monkeypatch.setattr(config, "RABBITMQ_URL", URL_PRUEBA)
    fijo = uuid.uuid4()
    publicador.publicar_evento("observacion.alerta", "T", "C", {}, id_evento=fijo)
    assert ejecutor.tareas[0][1][2]["id_evento"] == str(fijo)


def test_cada_evento_sin_id_recibe_uno_distinto(monkeypatch, ejecutor):
    monkeypatch.setattr(config, "RABBITMQ_URL", URL_PRUEBA)
    publicador.publicar_evento("animal.ingresado", "T", "C", {})
    publicador.publicar_evento("animal.ingresado", "T", "C", {})
    ids = {tarea[1][2]["id_evento"] for tarea in ejecutor.tareas}
    assert len(ids) == 2


def test_enviar_publica_persistente_con_confirmacion(monkeypatch):
    canal = CanalFalso()
    monkeypatch.setattr(publicador.pika, "BlockingConnection", lambda _parametros: ConexionFalsa(canal))
    mensaje = {"id_evento": str(uuid.uuid4()), "tipo": "animal.fallecido", "datos": {"id_animal": 7}}

    publicador._enviar(URL_PRUEBA, "animal.fallecido", mensaje)

    assert canal.confirmaciones is True
    assert canal.exchanges == [("notificaciones", "topic", True)]
    (exchange, routing_key, cuerpo, propiedades, mandatory), = canal.publicados
    assert (exchange, routing_key, mandatory) == ("notificaciones", "animal.fallecido", True)
    assert json.loads(cuerpo) == mensaje
    assert propiedades.delivery_mode == 2
    assert propiedades.content_type == "application/json"


@pytest.mark.parametrize(
    "error",
    [AMQPConnectionError("sin conexión"), UnroutableError([]), OSError("red caída")],
)
def test_un_fallo_al_conectar_o_publicar_solo_se_registra(monkeypatch, error):
    def conectar(_parametros):
        raise error

    monkeypatch.setattr(publicador.pika, "BlockingConnection", conectar)
    publicador._enviar(URL_PRUEBA, "animal.ingresado", {"id_evento": "x"})


def test_un_fallo_de_publicacion_no_lanza_excepcion(monkeypatch):
    canal = CanalFalso(error_al_publicar=UnroutableError([]))
    monkeypatch.setattr(publicador.pika, "BlockingConnection", lambda _parametros: ConexionFalsa(canal))
    publicador._enviar(URL_PRUEBA, "animal.ingresado", {"id_evento": "x"})


def test_sin_interrumpir_ignora_los_errores_al_preparar_el_evento():
    @publicador.sin_interrumpir
    def prepara_mal():
        raise AttributeError("falta un dato")

    prepara_mal()
