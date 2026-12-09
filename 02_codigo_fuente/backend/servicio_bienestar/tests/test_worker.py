"""Worker de recálculo: contrato de eventos, consumidor de RabbitMQ, recálculo diario y arranque."""
import json
from datetime import datetime
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from pika.exceptions import AMQPConnectionError
from sqlalchemy import select

from src import worker
from src.consumidor import rabbitmq
from src.consumidor.eventos import EventoInvalido, ProcesadorRecalculo, animales_afectados, leer_evento
from src.consumidor.latido import Latido
from src.consumidor.rabbitmq import ConsumidorRabbitMQ
from src.consumidor.recalculo_diario import RecalculoDiario
from src.modelos import CalculoModel
from tests.conftest import ID_ANIMAL, crear_actividad, crear_animal


def evento(tipo="diagnostico.guardado", datos=None, version=1) -> bytes:
    return json.dumps(
        {
            "id_evento": str(uuid4()),
            "tipo": tipo,
            "version": version,
            "titulo": "t",
            "cuerpo": "c",
            "datos": {"id_animal": ID_ANIMAL} if datos is None else datos,
        }
    ).encode()


# ---------- Contrato de eventos ----------

@pytest.mark.parametrize(
    "cuerpo",
    [
        b"no es json",
        b"[1, 2]",
        evento(version=2),
        evento(tipo="donacion.ingresada"),
        json.dumps({"tipo": "diagnostico.guardado", "version": 1, "datos": []}).encode(),
    ],
)
def test_mensajes_que_incumplen_el_contrato(cuerpo):
    with pytest.raises(EventoInvalido):
        leer_evento(cuerpo)


def test_animales_afectados(db):
    crear_animal(db, 102)
    limpieza = crear_actividad(db, "limpieza")
    db.commit()

    assert animales_afectados(db, {"id_animal": 7}) == [7]
    assert animales_afectados(db, {"id_actividad": limpieza}) == [ID_ANIMAL, 102]
    with pytest.raises(EventoInvalido):
        animales_afectados(db, {"id_animal": True})
    with pytest.raises(EventoInvalido):
        animales_afectados(db, {})


def test_el_procesador_guarda_un_calculo_por_animal_afectado(session_factory, db):
    crear_animal(db, 102)
    limpieza = crear_actividad(db, "limpieza")
    db.commit()

    ProcesadorRecalculo(session_factory).procesar(evento("actividad.completada", {"id_actividad": limpieza}))

    with session_factory() as sesion:
        calculos = sesion.execute(select(CalculoModel.id_animal, CalculoModel.origen)).all()
    assert sorted(calculos) == [(ID_ANIMAL, "evento:actividad.completada"), (102, "evento:actividad.completada")]


# ---------- Consumidor (con pika simulado) ----------

class ProcesadorFalso:
    def __init__(self, error=None):
        self.error = error
        self.cuerpos = []

    def procesar(self, cuerpo):
        if self.error:
            raise self.error
        self.cuerpos.append(cuerpo)


class LatidoFalso:
    def __init__(self):
        self.veces = 0

    def tocar(self):
        self.veces += 1


def crear_consumidor(procesador, tarea=lambda: None):
    return ConsumidorRabbitMQ("amqp://x", procesador, LatidoFalso(), claves=["diagnostico.guardado"], tarea_periodica=tarea)


@pytest.mark.parametrize(
    ("error", "ack", "nack"),
    [(None, [1], []), (EventoInvalido("x"), [], [(1, False)]), (RuntimeError("base caída"), [], [(1, False)])],
)
def test_atender_confirma_o_manda_a_fallidos(error, ack, nack):
    canal = MagicMock()
    crear_consumidor(ProcesadorFalso(error))._atender(canal, 1, evento())
    assert [c.args[0] for c in canal.basic_ack.call_args_list] == ack
    assert [(c.args[0], c.kwargs["requeue"]) for c in canal.basic_nack.call_args_list] == nack


def _conexion_falsa(mensajes):
    canal = MagicMock()
    canal.consume.return_value = iter(mensajes)
    conexion = MagicMock()
    conexion.channel.return_value = canal
    conexion.is_open = True
    return conexion, canal


@pytest.fixture
def sin_red(monkeypatch):
    monkeypatch.setattr(rabbitmq.pika, "URLParameters", lambda url: url)


def test_consumir_declara_la_topologia_atiende_y_corre_la_tarea_periodica(monkeypatch, sin_red):
    metodo = MagicMock(delivery_tag=7)
    conexion, canal = _conexion_falsa([(None, None, None), (metodo, None, evento())])
    monkeypatch.setattr(rabbitmq.pika, "BlockingConnection", lambda _p: conexion)
    procesador, tareas = ProcesadorFalso(), []

    crear_consumidor(procesador, lambda: tareas.append(1))._consumir()

    assert len(procesador.cuerpos) == 1
    assert len(tareas) == 2
    canal.basic_ack.assert_called_once_with(7)
    canal.queue_bind.assert_any_call(rabbitmq.COLA_RECALCULO, rabbitmq.EXCHANGE_EVENTOS, routing_key="diagnostico.guardado")
    canal.queue_declare.assert_any_call(
        rabbitmq.COLA_RECALCULO, durable=True, arguments={"x-dead-letter-exchange": rabbitmq.EXCHANGE_FALLIDOS}
    )
    conexion.close.assert_called_once()


def test_consumir_se_detiene_con_la_senal_de_apagado(monkeypatch, sin_red):
    conexion, canal = _conexion_falsa([(MagicMock(delivery_tag=1), None, evento())])
    monkeypatch.setattr(rabbitmq.pika, "BlockingConnection", lambda _p: conexion)
    consumidor = crear_consumidor(ProcesadorFalso())
    consumidor.detener()

    consumidor._consumir()
    consumidor.ejecutar()

    canal.basic_ack.assert_not_called()


def test_ejecutar_reintenta_cuando_se_cae_rabbitmq(monkeypatch):
    consumidor = crear_consumidor(ProcesadorFalso())
    intentos, esperas = [], []

    def consumir():
        intentos.append(1)
        if len(intentos) == 1:
            raise AMQPConnectionError("sin conexión")
        consumidor.detener()

    monkeypatch.setattr(consumidor, "_consumir", consumir)
    monkeypatch.setattr(rabbitmq.time, "sleep", esperas.append)

    consumidor.ejecutar()

    assert len(intentos) == 2
    assert esperas == [5]


# ---------- Recálculo diario ----------

def test_recalculo_diario_una_vez_por_dia_desde_la_hora_configurada():
    reloj = {"ahora": datetime(2026, 3, 15, 1, 59)}
    ejecuciones = []
    diario = RecalculoDiario(2, lambda: ejecuciones.append(1) or 3, reloj=lambda: reloj["ahora"])

    diario.revisar()
    assert ejecuciones == []

    reloj["ahora"] = datetime(2026, 3, 15, 2, 0)
    diario.revisar()
    diario.revisar()
    assert ejecuciones == [1]

    reloj["ahora"] = datetime(2026, 3, 16, 9, 30)
    diario.revisar()
    assert ejecuciones == [1, 1]


def test_un_fallo_del_recalculo_diario_no_detiene_el_worker():
    def fallar():
        raise RuntimeError("base caída")

    diario = RecalculoDiario(0, fallar, reloj=lambda: datetime(2026, 3, 15, 3, 0))
    diario.revisar()
    # Ya quedó marcado: no se reintenta cada pocos segundos
    diario.revisar()


# ---------- Arranque ----------

def test_latido_crea_la_carpeta_y_el_archivo(tmp_path):
    ruta = tmp_path / "carpeta" / "latido"
    Latido(str(ruta)).tocar()
    assert ruta.is_file()


def test_sin_rabbitmq_el_worker_no_arranca(monkeypatch):
    monkeypatch.setattr(worker.config, "RABBITMQ_URL", None)
    with pytest.raises(RuntimeError, match="RABBITMQ_URL"):
        worker.main()


def test_main_conecta_las_piezas_y_ejecuta_el_consumidor(monkeypatch):
    monkeypatch.setattr(worker.config, "RABBITMQ_URL", "amqp://x")
    consumidor = MagicMock()
    clase = MagicMock(return_value=consumidor)
    monkeypatch.setattr(worker, "ConsumidorRabbitMQ", clase)
    senales = {}
    monkeypatch.setattr(worker.signal, "signal", lambda senal, manejador: senales.update({senal: manejador}))

    worker.main()

    consumidor.ejecutar.assert_called_once()
    assert "observacion.registrada" in clase.call_args.kwargs["claves"]
    senales[worker.signal.SIGTERM](worker.signal.SIGTERM, None)
    consumidor.detener.assert_called_once()


def test_recalcular_todos_usa_una_sesion_propia(monkeypatch, session_factory, db):
    monkeypatch.setattr(worker, "SessionLocal", session_factory)
    assert worker.recalcular_todos() == 1
    assert worker.recalcular_todos() == 0
