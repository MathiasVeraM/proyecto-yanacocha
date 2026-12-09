"""Asume que crear/actualizar animales y diagnósticos publican eventos de notificaciones después del commit."""

import pytest

from src.eventos import notificaciones

URL = "/api/animales"


@pytest.fixture
def publicados(monkeypatch):
    """Reemplaza el publicador: guarda lo que se intentó publicar en vez de llamar a RabbitMQ."""
    eventos = []
    monkeypatch.setattr(notificaciones, "publicar_evento", lambda **evento: eventos.append(evento))
    return eventos


@pytest.fixture
def h(headers_con_permiso):
    return headers_con_permiso


@pytest.fixture
def nuevo_animal(crear_taxonomia_db, crear_recinto_db):
    especie = crear_taxonomia_db(nombre_comun="Oso de anteojos", especie="Tremarctos ornatus")
    recinto = crear_recinto_db(nombre_recinto="Sector de osos")
    return {"id_taxonomia": especie.id_taxonomia, "id_recinto": recinto.id_recinto, "edad_anios": 1}


def _crear_animal(client, h, nuevo_animal, **extra):
    respuesta = client.post(URL, json={**nuevo_animal, **extra}, headers=h)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _tipos(publicados):
    return [evento["tipo"] for evento in publicados]


# ---------- Ingreso ----------

def test_crear_un_animal_publica_su_ingreso(client, h, nuevo_animal, publicados):
    animal = _crear_animal(client, h, nuevo_animal, nombre="Yaku")

    (evento,) = publicados
    assert evento["tipo"] == "animal.ingresado"
    assert evento["datos"] == {"id_animal": animal["id_animal"]}
    assert animal["codigo_animal"] in evento["cuerpo"]
    assert "Yaku" in evento["cuerpo"]
    assert "Oso de anteojos" in evento["cuerpo"]
    assert "Sector de osos" in evento["cuerpo"]


def test_un_animal_que_no_se_pudo_crear_no_publica(client, h, nuevo_animal, publicados):
    respuesta = client.post(URL, json={**nuevo_animal, "id_recinto": 9999}, headers=h)
    assert respuesta.status_code == 400
    assert publicados == []


# ---------- Deceso ----------

def test_pasar_a_fallecido_publica_el_deceso(client, h, nuevo_animal, publicados):
    animal = _crear_animal(client, h, nuevo_animal)
    publicados.clear()

    respuesta = client.put(f"{URL}/{animal['id_animal']}", json={"estado_actual": "fallecido"}, headers=h)

    assert respuesta.status_code == 200
    (evento,) = publicados
    assert evento["tipo"] == "animal.fallecido"
    assert evento["datos"] == {"id_animal": animal["id_animal"]}


def test_guardar_otra_vez_un_animal_fallecido_no_vuelve_a_notificar(client, h, nuevo_animal, publicados):
    animal = _crear_animal(client, h, nuevo_animal)
    client.put(f"{URL}/{animal['id_animal']}", json={"estado_actual": "fallecido"}, headers=h)
    publicados.clear()

    client.put(f"{URL}/{animal['id_animal']}", json={"estado_actual": "fallecido", "nombre": "Yaku"}, headers=h)

    assert publicados == []


@pytest.mark.parametrize("cambio", [{"estado_actual": "liberado"}, {"estado_actual": "en_tratamiento"}, {"nombre": "Yaku"}])
def test_otros_cambios_no_publican_deceso(client, h, nuevo_animal, publicados, cambio):
    animal = _crear_animal(client, h, nuevo_animal)
    publicados.clear()

    client.put(f"{URL}/{animal['id_animal']}", json=cambio, headers=h)

    assert publicados == []


# ---------- Diagnóstico crítico ----------

def test_un_diagnostico_critico_publica_el_evento_sin_el_texto_clinico(client, h, nuevo_animal, publicados):
    animal = _crear_animal(client, h, nuevo_animal)
    publicados.clear()

    respuesta = client.post(
        f"{URL}/{animal['id_animal']}/diagnosticos",
        json={"diagnostico": "Fractura expuesta en la pata", "es_critico": True},
        headers=h,
    )

    assert respuesta.status_code == 201
    (evento,) = publicados
    assert evento["tipo"] == "diagnostico.critico"
    assert evento["datos"] == {
        "id_animal": animal["id_animal"],
        "id_diagnostico": respuesta.json()["id_diagnostico"],
    }
    assert "Fractura" not in evento["cuerpo"]
    assert animal["codigo_animal"] in evento["cuerpo"]


def test_un_diagnostico_no_critico_no_publica(client, h, nuevo_animal, publicados):
    animal = _crear_animal(client, h, nuevo_animal)
    publicados.clear()

    client.post(f"{URL}/{animal['id_animal']}/diagnosticos", json={"diagnostico": "Control de rutina"}, headers=h)

    assert publicados == []


def test_marcar_un_diagnostico_como_critico_publica_el_evento(client, h, nuevo_animal, publicados):
    animal = _crear_animal(client, h, nuevo_animal)
    diagnostico = client.post(
        f"{URL}/{animal['id_animal']}/diagnosticos", json={"diagnostico": "Cojera"}, headers=h
    ).json()
    publicados.clear()

    client.put(f"{URL}/diagnosticos/{diagnostico['id_diagnostico']}", json={"es_critico": True}, headers=h)

    assert _tipos(publicados) == ["diagnostico.critico"]


def test_editar_un_diagnostico_que_ya_era_critico_no_vuelve_a_notificar(client, h, nuevo_animal, publicados):
    animal = _crear_animal(client, h, nuevo_animal)
    diagnostico = client.post(
        f"{URL}/{animal['id_animal']}/diagnosticos",
        json={"diagnostico": "Cojera", "es_critico": True},
        headers=h,
    ).json()
    publicados.clear()

    client.put(
        f"{URL}/diagnosticos/{diagnostico['id_diagnostico']}",
        json={"observaciones": "Se mantiene en observación"},
        headers=h,
    )

    assert publicados == []


# ---------- Un fallo al publicar no afecta la operación ----------

def test_un_error_al_preparar_el_evento_no_rompe_la_respuesta(client, h, nuevo_animal, monkeypatch):
    def falla(**_evento):
        raise RuntimeError("RabbitMQ no disponible")

    monkeypatch.setattr(notificaciones, "publicar_evento", falla)

    respuesta = client.post(URL, json=nuevo_animal, headers=h)

    assert respuesta.status_code == 201
