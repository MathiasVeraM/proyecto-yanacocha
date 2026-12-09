"""Asume que registrar una observación publica eventos de notificaciones después del commit."""

import uuid

import pytest

from src.eventos import notificaciones

DETALLE = "El animal se mostró inquieto durante la actividad."


@pytest.fixture
def publicados(monkeypatch):
    """Reemplaza el publicador: guarda lo que se intentó publicar en vez de llamar a RabbitMQ."""
    eventos = []
    monkeypatch.setattr(notificaciones, "publicar_evento", lambda **evento: eventos.append(evento))
    return eventos


def _observar(client, actividad, categoria, severidad):
    respuesta = client.post(
        f"/api/actividades/{actividad['id_actividad']}/observaciones",
        json={"categoria": categoria, "severidad": severidad, "detalle": DETALLE},
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _tipos(publicados):
    return [evento["tipo"] for evento in publicados]


def test_una_observacion_sin_alerta_solo_publica_el_aviso_general(client, actividad_limpieza, publicados):
    observacion = _observar(client, actividad_limpieza, "recinto", "alto")

    (evento,) = publicados
    assert evento["tipo"] == "observacion.registrada"
    assert evento["datos"]["id_observacion"] == observacion["id_observacion"]
    assert evento["datos"]["id_actividad"] == actividad_limpieza["id_actividad"]


@pytest.mark.parametrize("categoria,severidad", [("comportamiento", "medio"), ("estado_fisico", "alto")])
def test_una_observacion_con_alerta_publica_el_aviso_y_la_alerta(
    client, actividad_limpieza, publicados, categoria, severidad
):
    _observar(client, actividad_limpieza, categoria, severidad)

    assert _tipos(publicados) == ["observacion.registrada", "observacion.alerta"]
    registrada, alerta = publicados
    assert registrada["datos"] == alerta["datos"]
    assert registrada["id_evento"] != alerta["id_evento"]


def test_baja_severidad_no_genera_alerta(client, actividad_limpieza, publicados):
    _observar(client, actividad_limpieza, "estado_fisico", "bajo")
    assert _tipos(publicados) == ["observacion.registrada"]


def test_el_texto_escrito_por_el_usuario_no_viaja_en_el_evento(client, actividad_limpieza, publicados):
    _observar(client, actividad_limpieza, "comportamiento", "alto")
    assert all(DETALLE not in evento["cuerpo"] for evento in publicados)


def test_el_id_del_evento_es_estable_para_la_misma_observacion():
    # Si el evento se publica dos veces (sincronizaciones simultáneas), el worker no duplica la notificación
    assert notificaciones._id_evento("observacion.alerta", 5) == notificaciones._id_evento("observacion.alerta", 5)
    assert notificaciones._id_evento("observacion.alerta", 5) != notificaciones._id_evento("observacion.alerta", 6)
    assert notificaciones._id_evento("observacion.alerta", 5) != notificaciones._id_evento("observacion.registrada", 5)
    assert isinstance(notificaciones._id_evento("observacion.alerta", 5), uuid.UUID)


def test_reenviar_una_observacion_sincronizada_no_vuelve_a_publicar(client, actividad_limpieza, publicados):
    lote = {
        "observaciones": [
            {
                "id_cliente": "uuid-cliente-0001",
                "id_actividad": actividad_limpieza["id_actividad"],
                "categoria": "comportamiento",
                "severidad": "alto",
                "detalle": DETALLE,
                "fecha_registro": f"{actividad_limpieza['fecha_programada']}T07:56:00",
            }
        ]
    }

    client.post("/api/actividades/sincronizar", json=lote)
    assert _tipos(publicados) == ["observacion.registrada", "observacion.alerta"]
    publicados.clear()

    client.post("/api/actividades/sincronizar", json=lote)

    assert publicados == []


def test_un_error_al_preparar_el_evento_no_rompe_la_respuesta(client, actividad_limpieza, monkeypatch):
    def falla(**_evento):
        raise RuntimeError("RabbitMQ no disponible")

    monkeypatch.setattr(notificaciones, "publicar_evento", falla)

    respuesta = client.post(
        f"/api/actividades/{actividad_limpieza['id_actividad']}/observaciones",
        json={"categoria": "comportamiento", "severidad": "alto", "detalle": DETALLE},
    )

    assert respuesta.status_code == 201
