"""Completar o reabrir una actividad publica los eventos que recalculan el índice de bienestar (HU-13)."""
import pytest

from src.eventos import bienestar


@pytest.fixture
def publicados(monkeypatch):
    """Reemplaza el publicador: guarda lo que se intentó publicar en vez de llamar a RabbitMQ."""
    eventos = []
    monkeypatch.setattr(bienestar, "publicar_evento", lambda **evento: eventos.append(evento))
    return eventos


def test_completar_publica_actividad_completada_con_el_animal(client, actividad_enriquecimiento, animal_prueba, publicados):
    respuesta = client.patch(f"/api/actividades/{actividad_enriquecimiento['id_actividad']}/completar", json={})

    assert respuesta.status_code == 200
    (evento,) = publicados
    assert evento["tipo"] == "actividad.completada"
    assert evento["datos"] == {
        "id_actividad": actividad_enriquecimiento["id_actividad"],
        "id_animal": animal_prueba["id_animal"],
    }


def test_una_limpieza_publica_solo_la_actividad(client, actividad_limpieza, publicados):
    client.patch(f"/api/actividades/{actividad_limpieza['id_actividad']}/completar", json={})

    (evento,) = publicados
    # Sin animal: el worker de bienestar recalcula los animales del recinto
    assert evento["datos"] == {"id_actividad": actividad_limpieza["id_actividad"]}


def test_reabrir_publica_actividad_reabierta(client, actividad_entrenamiento, publicados):
    url = f"/api/actividades/{actividad_entrenamiento['id_actividad']}"
    client.patch(f"{url}/completar", json={})
    publicados.clear()

    respuesta = client.post(f"{url}/reabrir")

    assert respuesta.status_code == 200
    assert [e["tipo"] for e in publicados] == ["actividad.reabierta"]


def test_completar_desde_la_sincronizacion_tambien_publica(client, actividad_limpieza, publicados):
    completada = {
        "id_actividad": actividad_limpieza["id_actividad"],
        "fecha_completada": f"{actividad_limpieza['fecha_programada']}T07:55:00",
    }
    client.post("/api/actividades/sincronizar", json={"completadas": [completada]})

    assert [e["tipo"] for e in publicados] == ["actividad.completada"]


def test_una_actividad_que_no_se_pudo_completar_no_publica(client, publicados):
    assert client.patch("/api/actividades/999999/completar", json={}).status_code == 404
    assert publicados == []


def test_un_error_al_preparar_el_evento_no_rompe_la_respuesta(client, actividad_entrenamiento, monkeypatch):
    def falla(**_evento):
        raise RuntimeError("RabbitMQ no disponible")

    monkeypatch.setattr(bienestar, "publicar_evento", falla)

    respuesta = client.patch(f"/api/actividades/{actividad_entrenamiento['id_actividad']}/completar", json={})

    assert respuesta.status_code == 200
