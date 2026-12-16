"""Proxy de /api/bienestar/* (HU-13): módulo «Bienestar animal y Estadísticas», solo lectura salvo ponderaciones."""
import pytest
from fastapi.testclient import TestClient

from src.config import BIENESTAR_SERVICE_URL
from src.main import app
from src.mapa_rutas import NIVEL_MODULO, resolver_regla
from src.modulos import MODULO_ESTADISTICAS, MODULO_PLANIFICACION
from src.permisos_rol import (
    ID_ROL_ADMIN,
    ID_ROL_MANEJO_ANIMAL,
    ID_ROL_VETERINARIA,
    ID_ROL_VOLUNTARIO,
    rol_autorizado,
)
from src.rutas.bienestar_router import URL_DESTINO

TODOS_LOS_ROLES = [ID_ROL_ADMIN, ID_ROL_VETERINARIA, ID_ROL_MANEJO_ANIMAL, ID_ROL_VOLUNTARIO]


@pytest.fixture
def client_veterinaria(mock_http, crear_token, cabeceras):
    token = crear_token(id_rol=ID_ROL_VETERINARIA, modulos=[MODULO_ESTADISTICAS])
    return TestClient(app, headers=cabeceras(token))


def test_url_destino_apunta_al_servicio_de_bienestar():
    assert URL_DESTINO == f"{BIENESTAR_SERVICE_URL}/api/bienestar"


def test_las_rutas_de_bienestar_exigen_el_modulo_de_estadisticas():
    regla = resolver_regla("GET", "/api/bienestar/animales/5")
    assert regla.nivel == NIVEL_MODULO
    assert regla.codigo_servicio == MODULO_ESTADISTICAS


def test_reenvia_las_consultas(client_veterinaria, servicio):
    respuesta = client_veterinaria.get("/api/bienestar/animales/5/historial?dias=30")

    assert respuesta.status_code == 200
    assert str(servicio.ultima.url) == f"{URL_DESTINO}/animales/5/historial?dias=30"


def test_sin_el_modulo_responde_403(mock_http, crear_token, cabeceras):
    token = crear_token(id_rol=ID_ROL_MANEJO_ANIMAL, modulos=[MODULO_PLANIFICACION])
    respuesta = TestClient(app, headers=cabeceras(token)).get("/api/bienestar/animales")
    assert respuesta.status_code == 403


@pytest.mark.parametrize("id_rol", TODOS_LOS_ROLES)
def test_solo_el_administrador_cambia_las_ponderaciones(id_rol):
    assert rol_autorizado("POST", "/api/bienestar/ponderaciones", id_rol) is (id_rol == ID_ROL_ADMIN)


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        ("POST", "/api/bienestar/animales"),
        ("PUT", "/api/bienestar/animales/5"),
        ("DELETE", "/api/bienestar/animales/5"),
        ("PATCH", "/api/bienestar/ponderaciones/1"),
        ("DELETE", "/api/bienestar/ponderaciones/1"),
    ],
)
@pytest.mark.parametrize("id_rol", TODOS_LOS_ROLES)
def test_nadie_edita_ni_borra_calculos(metodo, ruta, id_rol):
    """CA-05: ni el administrador puede escribir en los cálculos."""
    assert not rol_autorizado(metodo, ruta, id_rol)


@pytest.mark.parametrize("id_rol", TODOS_LOS_ROLES)
def test_todos_los_roles_consultan(id_rol):
    assert rol_autorizado("GET", "/api/bienestar/animales/5", id_rol)
    assert rol_autorizado("GET", "/api/bienestar/ponderaciones", id_rol)


def test_el_gateway_bloquea_escrituras_antes_de_reenviar(client_veterinaria, servicio, headers_admin):
    assert client_veterinaria.post("/api/bienestar/ponderaciones", json={}).status_code == 403
    assert client_veterinaria.delete("/api/bienestar/animales/5", headers=headers_admin).status_code == 403
    assert client_veterinaria.post("/api/bienestar/ponderaciones", json={}, headers=headers_admin).status_code == 200
