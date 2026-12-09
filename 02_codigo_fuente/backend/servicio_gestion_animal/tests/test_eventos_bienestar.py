"""Guardar diagnósticos y tratamientos publica los eventos que recalculan el índice de bienestar (HU-13)."""
import pytest

from src.eventos import bienestar

URL = "/api/animales"


@pytest.fixture
def publicados(monkeypatch):
    """Reemplaza el publicador: guarda lo que se intentó publicar en vez de llamar a RabbitMQ."""
    eventos = []
    monkeypatch.setattr(bienestar, "publicar_evento", lambda **evento: eventos.append(evento))
    return eventos


@pytest.fixture
def h(headers_con_permiso):
    return headers_con_permiso


@pytest.fixture
def animal(client, h, crear_taxonomia_db, crear_recinto_db):
    especie = crear_taxonomia_db()
    recinto = crear_recinto_db()
    respuesta = client.post(
        URL, json={"id_taxonomia": especie.id_taxonomia, "id_recinto": recinto.id_recinto, "edad_anios": 2}, headers=h
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _crear_diagnostico(client, h, id_animal, **datos):
    respuesta = client.post(f"{URL}/{id_animal}/diagnosticos", json={"diagnostico": "Control", **datos}, headers=h)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _crear_tratamiento(client, h, id_diagnostico):
    cuerpo = {
        "descripcion": "Administrar suero oral",
        "frecuencia_valor": 8,
        "frecuencia_unidad": "horas",
        "hora_inicio": "08:00:00",
        "medicamentos": [],
    }
    respuesta = client.post(f"{URL}/diagnosticos/{id_diagnostico}/tratamientos", json=cuerpo, headers=h)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def test_crear_y_editar_un_diagnostico_publica_diagnostico_guardado(client, h, animal, publicados):
    diagnostico = _crear_diagnostico(client, h, animal["id_animal"], es_critico=True)
    client.put(f"{URL}/diagnosticos/{diagnostico['id_diagnostico']}", json={"observaciones": "Mejora"}, headers=h)

    assert [e["tipo"] for e in publicados] == ["diagnostico.guardado", "diagnostico.guardado"]
    assert publicados[0]["datos"] == {"id_animal": animal["id_animal"], "id_diagnostico": diagnostico["id_diagnostico"]}
    # Sin texto clínico: el evento solo dice qué animal recalcular
    assert "Control" not in publicados[0]["cuerpo"]


def test_crear_y_editar_un_tratamiento_publica_tratamiento_guardado(client, h, animal, publicados):
    diagnostico = _crear_diagnostico(client, h, animal["id_animal"])
    tratamiento = _crear_tratamiento(client, h, diagnostico["id_diagnostico"])
    publicados.clear()

    respuesta = client.put(f"{URL}/tratamientos/{tratamiento['id_tratamiento']}", json={"estado": "finalizado"}, headers=h)

    assert respuesta.status_code == 200, respuesta.text
    (evento,) = publicados
    assert evento["tipo"] == "tratamiento.guardado"
    assert evento["datos"] == {"id_animal": animal["id_animal"], "id_tratamiento": tratamiento["id_tratamiento"]}


def test_crear_un_tratamiento_publica_con_el_animal_del_diagnostico(client, h, animal, publicados):
    diagnostico = _crear_diagnostico(client, h, animal["id_animal"])
    publicados.clear()

    tratamiento = _crear_tratamiento(client, h, diagnostico["id_diagnostico"])

    (evento,) = publicados
    assert evento["datos"] == {"id_animal": animal["id_animal"], "id_tratamiento": tratamiento["id_tratamiento"]}


def test_un_diagnostico_que_no_se_pudo_guardar_no_publica(client, h, publicados):
    respuesta = client.post(f"{URL}/9999/diagnosticos", json={"diagnostico": "Control"}, headers=h)
    assert respuesta.status_code == 404
    assert publicados == []


def test_un_error_al_preparar_el_evento_no_rompe_la_respuesta(client, h, animal, monkeypatch):
    def falla(**_evento):
        raise RuntimeError("RabbitMQ no disponible")

    monkeypatch.setattr(bienestar, "publicar_evento", falla)

    _crear_diagnostico(client, h, animal["id_animal"])
