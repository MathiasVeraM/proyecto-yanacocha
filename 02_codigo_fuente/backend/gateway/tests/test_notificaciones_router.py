"""Pruebas del proxy de /api/notificaciones/*: cualquier usuario con token válido, sin permiso de módulo."""

import pytest
from fastapi.testclient import TestClient

from src import mapa_rutas
from src.config import ACCESSOS_SERVICE_URL
from src.main import app
from src.mapa_rutas import NIVEL_TOKEN, resolver_regla
from src.permisos_rol import ID_ROL_ADMIN, ID_ROL_MANEJO_ANIMAL, ID_ROL_VETERINARIA, ID_ROL_VOLUNTARIO
from src.rutas.notificaciones_router import URL_DESTINO


@pytest.fixture
def client(mock_http, crear_token, cabeceras):
    # Sin ningún módulo en el token: la bandeja no depende de los módulos del rol
    return TestClient(app, headers=cabeceras(crear_token(id_rol=ID_ROL_VOLUNTARIO, modulos=[])))


def test_url_destino_apunta_al_servicio_de_accesos():
    assert URL_DESTINO == f"{ACCESSOS_SERVICE_URL}/api/notificaciones"


@pytest.mark.parametrize(
    "metodo,ruta",
    [
        ("GET", "/api/notificaciones"),
        ("GET", "/api/notificaciones/no-leidas/conteo"),
        ("PATCH", "/api/notificaciones/leidas"),
        ("PATCH", "/api/notificaciones/3/leida"),
        ("POST", "/api/notificaciones/dispositivos"),
        ("POST", "/api/notificaciones/dispositivos/desactivar"),
    ],
)
def test_las_rutas_de_notificaciones_solo_exigen_token(metodo, ruta):
    assert resolver_regla(metodo, ruta).nivel == NIVEL_TOKEN


def test_el_prefijo_se_compara_por_segmentos_completos():
    assert resolver_regla("GET", "/api/notificacionesx") is None


@pytest.mark.parametrize("id_rol", [ID_ROL_ADMIN, ID_ROL_VETERINARIA, ID_ROL_MANEJO_ANIMAL, ID_ROL_VOLUNTARIO])
def test_todos_los_roles_acceden_sin_modulos_en_el_token(mock_http, servicio, crear_token, cabeceras, id_rol):
    cliente = TestClient(app, headers=cabeceras(crear_token(id_rol=id_rol, modulos=[])))

    assert cliente.get("/api/notificaciones").status_code == 200
    assert cliente.post("/api/notificaciones/dispositivos", json={"token": "t", "plataforma": "android"}).status_code == 200


def test_sin_token_401(mock_http):
    assert TestClient(app).get("/api/notificaciones").status_code == 401


def test_token_invalido_401(mock_http):
    cliente = TestClient(app, headers={"Authorization": "Bearer token-falso"})
    assert cliente.get("/api/notificaciones").status_code == 401


def test_raiz_del_prefijo_se_reenvia_sin_barra_final(client, servicio):
    client.get("/api/notificaciones?solo_no_leidas=true")

    assert str(servicio.ultima.url) == f"{ACCESSOS_SERVICE_URL}/api/notificaciones?solo_no_leidas=true"


@pytest.mark.parametrize("metodo,ruta", [("PATCH", "/3/leida"), ("GET", "/no-leidas/conteo"), ("POST", "/dispositivos")])
def test_reenvia_a_accesos_con_el_prefijo_de_notificaciones(client, servicio, metodo, ruta):
    client.request(metodo, f"/api/notificaciones{ruta}")

    assert servicio.ultima.method == metodo
    assert str(servicio.ultima.url) == f"{URL_DESTINO}{ruta}"


def test_reenvia_el_token_de_autorizacion(client, servicio):
    client.get("/api/notificaciones")

    assert servicio.ultima.headers["authorization"] == client.headers["Authorization"]


def test_las_rutas_de_notificaciones_figuran_como_solo_token():
    assert "/api/notificaciones" in mapa_rutas.PREFIJOS_SOLO_TOKEN
