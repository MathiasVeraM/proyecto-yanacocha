"""Asume /api/notificaciones: bandeja de cada usuario y registro de sus dispositivos FCM."""

from uuid import uuid4

import pytest

from src.logica_negocio.auth import create_access_token
from src.modelos.notificacion_model import DispositivoTokenModel, NotificacionModel

URL = "/api/notificaciones"
ID_USUARIO = 10
ID_OTRO_USUARIO = 11


def _headers(id_usuario=ID_USUARIO, **cambios):
    datos = {"sub": "persona@test.com", "id_usuario": id_usuario, "id_rol": 2, **cambios}
    datos = {k: v for k, v in datos.items() if v is not None}
    return {"Authorization": f"Bearer {create_access_token(datos)}"}


@pytest.fixture
def h():
    return _headers()


@pytest.fixture
def crear_notificacion_db(db):
    """Fábrica de notificaciones; una por usuario y evento, como las deja el worker."""

    def _crear(id_usuario=ID_USUARIO, titulo="Ingreso de un ejemplar", leida=False, **extra):
        notificacion = NotificacionModel(
            id_usuario=id_usuario,
            id_evento=uuid4(),
            tipo="animal.ingresado",
            titulo=titulo,
            cuerpo="Ingresó el ejemplar YC-2026-0001.",
            prioridad="alta",
            datos={"id_animal": 1},
            leida=leida,
            **extra,
        )
        db.add(notificacion)
        db.commit()
        db.refresh(notificacion)
        return notificacion

    return _crear


def _dispositivos(db, id_usuario=None):
    consulta = db.query(DispositivoTokenModel)
    if id_usuario is not None:
        consulta = consulta.filter(DispositivoTokenModel.id_usuario == id_usuario)
    return consulta.all()


# ---------- Acceso ----------

ENDPOINTS = [
    ("GET", URL, None),
    ("GET", f"{URL}/no-leidas/conteo", None),
    ("PATCH", f"{URL}/leidas", None),
    ("PATCH", f"{URL}/1/leida", None),
    ("POST", f"{URL}/dispositivos", {"token": "tok", "plataforma": "android"}),
    ("POST", f"{URL}/dispositivos/desactivar", {"token": "tok"}),
]


@pytest.mark.parametrize("metodo,url,cuerpo", ENDPOINTS)
def test_sin_token_401(client, metodo, url, cuerpo):
    assert client.request(metodo, url, json=cuerpo).status_code == 401


@pytest.mark.parametrize("metodo,url,cuerpo", ENDPOINTS)
def test_token_sin_id_usuario_401(client, metodo, url, cuerpo):
    assert client.request(metodo, url, json=cuerpo, headers=_headers(id_usuario=None)).status_code == 401


def test_cualquier_rol_puede_usar_su_bandeja(client, crear_notificacion_db):
    crear_notificacion_db()
    for id_rol in (1, 2, 3, 4):
        respuesta = client.get(URL, headers=_headers(id_rol=id_rol))
        assert respuesta.status_code == 200, id_rol


# ---------- Listado ----------

def test_lista_solo_las_notificaciones_del_usuario_mas_recientes_primero(client, h, crear_notificacion_db):
    primera = crear_notificacion_db(titulo="Primera")
    segunda = crear_notificacion_db(titulo="Segunda")
    crear_notificacion_db(id_usuario=ID_OTRO_USUARIO, titulo="De otra persona")

    respuesta = client.get(URL, headers=h)

    assert respuesta.status_code == 200
    assert [n["id_notificacion"] for n in respuesta.json()] == [segunda.id_notificacion, primera.id_notificacion]


def test_el_listado_trae_los_campos_para_la_bandeja(client, h, crear_notificacion_db):
    crear_notificacion_db()

    (notificacion,) = client.get(URL, headers=h).json()

    assert notificacion["tipo"] == "animal.ingresado"
    assert notificacion["titulo"] == "Ingreso de un ejemplar"
    assert notificacion["cuerpo"] == "Ingresó el ejemplar YC-2026-0001."
    assert notificacion["prioridad"] == "alta"
    assert notificacion["datos"] == {"id_animal": 1}
    assert notificacion["leida"] is False
    assert notificacion["fecha_creacion"]
    # El id del evento y del usuario son internos
    assert "id_evento" not in notificacion
    assert "id_usuario" not in notificacion


def test_filtra_solo_no_leidas(client, h, crear_notificacion_db):
    crear_notificacion_db(titulo="Leída", leida=True)
    pendiente = crear_notificacion_db(titulo="Pendiente")

    respuesta = client.get(URL, params={"solo_no_leidas": True}, headers=h)

    assert [n["id_notificacion"] for n in respuesta.json()] == [pendiente.id_notificacion]


def test_pagina_con_limite_y_desplazamiento(client, h, crear_notificacion_db):
    creadas = [crear_notificacion_db(titulo=f"N{i}") for i in range(5)]
    ids_recientes_primero = [n.id_notificacion for n in reversed(creadas)]

    pagina_1 = client.get(URL, params={"limite": 2}, headers=h).json()
    pagina_2 = client.get(URL, params={"limite": 2, "desplazamiento": 2}, headers=h).json()

    assert [n["id_notificacion"] for n in pagina_1] == ids_recientes_primero[:2]
    assert [n["id_notificacion"] for n in pagina_2] == ids_recientes_primero[2:4]


@pytest.mark.parametrize("params", [{"limite": 0}, {"limite": 101}, {"desplazamiento": -1}])
def test_paginacion_invalida_422(client, h, params):
    assert client.get(URL, params=params, headers=h).status_code == 422


def test_bandeja_vacia(client, h):
    assert client.get(URL, headers=h).json() == []


# ---------- Conteo ----------

def test_cuenta_solo_las_no_leidas_del_usuario(client, h, crear_notificacion_db):
    crear_notificacion_db()
    crear_notificacion_db()
    crear_notificacion_db(leida=True)
    crear_notificacion_db(id_usuario=ID_OTRO_USUARIO)

    respuesta = client.get(f"{URL}/no-leidas/conteo", headers=h)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"no_leidas": 2}


# ---------- Marcar como leída ----------

def test_marcar_una_notificacion_como_leida(client, h, crear_notificacion_db):
    notificacion = crear_notificacion_db()

    respuesta = client.patch(f"{URL}/{notificacion.id_notificacion}/leida", headers=h)

    assert respuesta.status_code == 200
    assert respuesta.json()["leida"] is True
    assert client.get(f"{URL}/no-leidas/conteo", headers=h).json() == {"no_leidas": 0}


def test_marcar_como_leida_es_idempotente(client, h, crear_notificacion_db):
    notificacion = crear_notificacion_db(leida=True)
    assert client.patch(f"{URL}/{notificacion.id_notificacion}/leida", headers=h).status_code == 200


def test_no_se_puede_marcar_la_notificacion_de_otro_usuario(client, h, db, crear_notificacion_db):
    ajena = crear_notificacion_db(id_usuario=ID_OTRO_USUARIO)

    respuesta = client.patch(f"{URL}/{ajena.id_notificacion}/leida", headers=h)

    assert respuesta.status_code == 404
    db.refresh(ajena)
    assert ajena.leida is False


def test_marcar_una_notificacion_inexistente_404(client, h):
    assert client.patch(f"{URL}/9999/leida", headers=h).status_code == 404


def test_marcar_todas_como_leidas_solo_afecta_al_usuario(client, h, db, crear_notificacion_db):
    crear_notificacion_db()
    crear_notificacion_db()
    crear_notificacion_db(leida=True)
    ajena = crear_notificacion_db(id_usuario=ID_OTRO_USUARIO)

    respuesta = client.patch(f"{URL}/leidas", headers=h)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"actualizadas": 2}
    assert client.get(f"{URL}/no-leidas/conteo", headers=h).json() == {"no_leidas": 0}
    db.refresh(ajena)
    assert ajena.leida is False


# ---------- Dispositivos ----------

def test_registra_un_dispositivo_android(client, h, db):
    respuesta = client.post(f"{URL}/dispositivos", json={"token": "token-fcm-1", "plataforma": "android"}, headers=h)

    assert respuesta.status_code == 201
    assert respuesta.json()["plataforma"] == "android"
    assert respuesta.json()["activo"] is True
    (dispositivo,) = _dispositivos(db)
    assert (dispositivo.id_usuario, dispositivo.token) == (ID_USUARIO, "token-fcm-1")
    # El token no se devuelve: solo lo necesita el dispositivo que ya lo tiene
    assert "token" not in respuesta.json()


def test_registrar_el_mismo_token_no_duplica_y_lo_reactiva(client, h, db):
    cuerpo = {"token": "token-fcm-1", "plataforma": "android"}
    client.post(f"{URL}/dispositivos", json=cuerpo, headers=h)
    client.post(f"{URL}/dispositivos/desactivar", json={"token": "token-fcm-1"}, headers=h)
    assert _dispositivos(db)[0].activo is False

    respuesta = client.post(f"{URL}/dispositivos", json=cuerpo, headers=h)

    assert respuesta.status_code == 201
    (dispositivo,) = _dispositivos(db)
    db.refresh(dispositivo)
    assert dispositivo.activo is True


def test_un_token_registrado_por_otro_usuario_pasa_al_usuario_actual(client, h, db):
    cuerpo = {"token": "token-fcm-1", "plataforma": "android"}
    client.post(f"{URL}/dispositivos", json=cuerpo, headers=_headers(id_usuario=ID_OTRO_USUARIO))

    client.post(f"{URL}/dispositivos", json=cuerpo, headers=h)

    (dispositivo,) = _dispositivos(db)
    db.refresh(dispositivo)
    assert dispositivo.id_usuario == ID_USUARIO


def test_un_usuario_puede_tener_varios_dispositivos(client, h, db):
    client.post(f"{URL}/dispositivos", json={"token": "token-a", "plataforma": "android"}, headers=h)
    client.post(f"{URL}/dispositivos", json={"token": "token-b", "plataforma": "android"}, headers=h)
    assert len(_dispositivos(db, ID_USUARIO)) == 2


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"token": "tok", "plataforma": "ios"},
        {"token": "tok"},
        {"plataforma": "android"},
        {"token": "   ", "plataforma": "android"},
        {"token": "x" * 513, "plataforma": "android"},
    ],
)
def test_registro_de_dispositivo_invalido_422(client, h, cuerpo):
    assert client.post(f"{URL}/dispositivos", json=cuerpo, headers=h).status_code == 422


def test_desactiva_el_dispositivo_del_usuario(client, h, db):
    client.post(f"{URL}/dispositivos", json={"token": "token-fcm-1", "plataforma": "android"}, headers=h)

    respuesta = client.post(f"{URL}/dispositivos/desactivar", json={"token": "token-fcm-1"}, headers=h)

    assert respuesta.status_code == 204
    (dispositivo,) = _dispositivos(db)
    db.refresh(dispositivo)
    assert dispositivo.activo is False


def test_no_se_puede_desactivar_el_dispositivo_de_otro_usuario(client, h, db):
    client.post(
        f"{URL}/dispositivos",
        json={"token": "token-ajeno", "plataforma": "android"},
        headers=_headers(id_usuario=ID_OTRO_USUARIO),
    )

    respuesta = client.post(f"{URL}/dispositivos/desactivar", json={"token": "token-ajeno"}, headers=h)

    assert respuesta.status_code == 204
    (dispositivo,) = _dispositivos(db)
    db.refresh(dispositivo)
    assert dispositivo.activo is True


def test_desactivar_un_token_desconocido_no_falla(client, h):
    assert client.post(f"{URL}/dispositivos/desactivar", json={"token": "no-existe"}, headers=h).status_code == 204
