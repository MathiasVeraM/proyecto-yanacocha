"""Rutas del servicio: consulta del índice (CA-01, CA-02, CA-03, CA-07), ponderaciones (CA-04, CA-06) y CA-05."""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.main import app
from src.modelos import CalculoModel, PonderacionModel
from src.repositorios.ponderacion_repo import PonderacionRepository
from tests.conftest import (
    ID_ANIMAL,
    ID_ROL_ADMIN,
    ID_ROL_MANEJO_ANIMAL,
    ID_ROL_VOLUNTARIO,
    ID_USUARIO_ADMIN,
    crear_actividad,
    crear_animal,
    crear_diagnostico,
    crear_observacion,
    encabezados,
)

RUTA = "/api/bienestar/animales"
RUTA_PONDERACIONES = "/api/bienestar/ponderaciones"
NUEVAS = {"nutricion": 30, "ambiente": 10, "salud": 40, "comportamiento": 20}


def _cantidad_calculos(db):
    return db.scalar(select(func.count()).select_from(CalculoModel))


@pytest.fixture
def con_datos(db):
    """Yaku con un diagnóstico y algo de seguimiento: tiene índice."""
    crear_diagnostico(db, dias_atras=2, hidratacion="normal", mucosas="rosadas", condicion_corporal=3, actitud="alerta")
    crear_actividad(db, "alimentacion", dias_atras=1, completada=True)
    crear_actividad(db, "alimentacion", dias_atras=2, completada=False)
    db.commit()
    return db


# ---------- Autenticación y solo lectura ----------

def test_sin_token_responde_401(client):
    assert TestClient(app).get(RUTA).status_code == 401
    assert TestClient(app).get(RUTA_PONDERACIONES).status_code == 401


def test_raiz_requiere_token(client):
    assert TestClient(app).get("/").status_code == 401
    assert client.get("/").json() == {"message": "Servicio de Bienestar operativo"}


@pytest.mark.parametrize("metodo", ["put", "patch", "delete"])
def test_los_calculos_no_se_pueden_editar_ni_borrar(client, metodo):
    """CA-05: no existe ninguna ruta para cambiar o borrar un cálculo ni una versión de ponderaciones."""
    assert getattr(client, metodo)(f"{RUTA}/{ID_ANIMAL}").status_code == 405
    assert getattr(client, metodo)(RUTA_PONDERACIONES).status_code == 405


# ---------- Lista ----------

def test_lista_calcula_una_vez_y_luego_usa_lo_guardado(client, con_datos):
    crear_animal(con_datos, 102, nombre="Killa")
    crear_animal(con_datos, 103, nombre="Fuera", estado="liberado")
    con_datos.commit()

    respuesta = client.get(RUTA)

    assert respuesta.status_code == 200
    filas = {fila["id_animal"]: fila for fila in respuesta.json()}
    assert set(filas) == {ID_ANIMAL, 102}
    assert filas[ID_ANIMAL]["estado"] != "sin_datos"
    assert filas[ID_ANIMAL]["nombre_comun"] == "Oso de anteojos"
    assert filas[ID_ANIMAL]["nombre_recinto"] == "Bosque alto"
    # Killa no tiene diagnósticos: sin índice (CA-07)
    assert filas[102]["indice"] is None
    assert filas[102]["estado"] == "sin_datos"
    assert _cantidad_calculos(con_datos) == 2

    client.get(RUTA)
    assert _cantidad_calculos(con_datos) == 2


# ---------- Detalle ----------

def test_detalle_con_desglose_por_dominio(client, con_datos):
    respuesta = client.get(f"{RUTA}/{ID_ANIMAL}")

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert [d["dominio"] for d in cuerpo["dominios"]] == ["nutricion", "ambiente", "salud", "comportamiento"]
    assert [d["peso"] for d in cuerpo["dominios"]] == [25, 15, 35, 25]
    nutricion = cuerpo["dominios"][0]
    assert {i["clave"]: i["puntos"] for i in nutricion["indicadores"]} == {
        "condicion_corporal": 100,
        "tomas": 50,
        "peso": None,
    }
    assert nutricion["puntaje"] == 75.0
    assert cuerpo["version_ponderacion"] == 1
    assert cuerpo["origen"] == "consulta"
    assert cuerpo["variacion"] is None
    assert cuerpo["indicadores_total"] == 11
    # Causas: indicadores por debajo de 70, del peor al menos malo (sin enriquecimientos: 0; media toma: 50)
    assert [c["clave"] for c in cuerpo["causas"]] == ["enriquecimientos", "tomas"]
    assert cuerpo["confianza"] in ("alta", "media", "baja")


def test_detalle_muestra_la_variacion_con_el_calculo_anterior(client, con_datos):
    from src.logica_negocio.bienestar_service import BienestarService

    client.get(f"{RUTA}/{ID_ANIMAL}")
    actividad = crear_actividad(con_datos, "enriquecimiento", completada=True)
    crear_observacion(con_datos, actividad, "comportamiento", "alto")
    con_datos.commit()
    BienestarService.recalcular(con_datos, ID_ANIMAL, "evento:observacion.registrada")

    cuerpo = client.get(f"{RUTA}/{ID_ANIMAL}").json()

    assert cuerpo["origen"] == "evento:observacion.registrada"
    assert cuerpo["variacion"] is not None
    assert cuerpo["variacion"] != 0


def test_detalle_de_animal_inexistente_o_fuera_del_centro(client, db):
    crear_animal(db, 103, estado="liberado")
    db.commit()

    assert client.get(f"{RUTA}/999").status_code == 404
    assert client.get(f"{RUTA}/103").status_code == 404


def test_sin_ponderaciones_responde_503(client, db):
    db.query(PonderacionModel).delete()
    db.commit()

    respuesta = client.get(f"{RUTA}/{ID_ANIMAL}")

    assert respuesta.status_code == 503


# ---------- Historial ----------

def test_historial_de_la_tendencia(client, con_datos):
    from src.logica_negocio.bienestar_service import BienestarService

    BienestarService.recalcular(con_datos, ID_ANIMAL, "evento:diagnostico.guardado")
    BienestarService.recalcular(con_datos, ID_ANIMAL, "evento:diagnostico.guardado")

    respuesta = client.get(f"{RUTA}/{ID_ANIMAL}/historial", params={"dias": 30})

    assert respuesta.status_code == 200
    puntos = respuesta.json()
    assert len(puntos) == 2
    assert set(puntos[0]) >= {"fecha_calculo", "indice", "estado", "nutricion", "ambiente", "salud", "comportamiento"}


@pytest.mark.parametrize("dias", [0, 366])
def test_historial_valida_los_dias(client, dias):
    assert client.get(f"{RUTA}/{ID_ANIMAL}/historial", params={"dias": dias}).status_code == 422


# ---------- Ponderaciones ----------

def test_lista_de_ponderaciones_con_la_vigente_primero(client):
    respuesta = client.get(RUTA_PONDERACIONES)

    assert respuesta.status_code == 200
    (inicial,) = respuesta.json()
    assert inicial["version"] == 1
    assert inicial["vigente"] is True
    assert inicial["nombre_usuario"] is None
    assert (inicial["nutricion"], inicial["ambiente"], inicial["salud"], inicial["comportamiento"]) == (25, 15, 35, 25)


@pytest.mark.parametrize("id_rol", [2, ID_ROL_MANEJO_ANIMAL, ID_ROL_VOLUNTARIO])
def test_solo_el_administrador_cambia_las_ponderaciones(client, id_rol):
    respuesta = client.post(RUTA_PONDERACIONES, json=NUEVAS, headers=encabezados(id_rol=id_rol))
    assert respuesta.status_code == 403


def test_el_administrador_registra_una_version_nueva_y_se_recalcula(client, con_datos):
    client.get(RUTA)
    antes = _cantidad_calculos(con_datos)

    respuesta = client.post(
        RUTA_PONDERACIONES, json=NUEVAS, headers=encabezados(id_rol=ID_ROL_ADMIN, id_usuario=ID_USUARIO_ADMIN)
    )

    assert respuesta.status_code == 201
    assert respuesta.json()["version"] == 2
    assert respuesta.json()["vigente"] is True
    # CA-06: la versión anterior sigue igual y el índice se recalcula con la nueva
    assert _cantidad_calculos(con_datos) == antes + 1
    detalle = client.get(f"{RUTA}/{ID_ANIMAL}").json()
    assert detalle["version_ponderacion"] == 2
    assert detalle["origen"] == "ponderacion"
    assert [d["peso"] for d in detalle["dominios"]] == [30, 10, 40, 20]
    versiones = client.get(RUTA_PONDERACIONES).json()
    assert [(v["version"], v["vigente"]) for v in versiones] == [(2, True), (1, False)]
    assert versiones[0]["nombre_usuario"] == "Ana Admin"


@pytest.mark.parametrize(
    ("cuerpo", "codigo"),
    [
        ({"nutricion": 30, "ambiente": 10, "salud": 40, "comportamiento": 30}, 422),
        ({"nutricion": -10, "ambiente": 30, "salud": 50, "comportamiento": 30}, 422),
        ({**NUEVAS, "extra": 1}, 422),
        ({"nutricion": 25, "ambiente": 15, "salud": 35, "comportamiento": 25}, 409),
    ],
)
def test_validaciones_de_las_ponderaciones(client, cuerpo, codigo):
    respuesta = client.post(RUTA_PONDERACIONES, json=cuerpo, headers=encabezados(id_rol=ID_ROL_ADMIN, id_usuario=ID_USUARIO_ADMIN))
    assert respuesta.status_code == codigo


def test_dos_administradores_a_la_vez_responde_409(client, monkeypatch):
    def chocar(*_args, **_kwargs):
        raise IntegrityError("INSERT", {}, Exception("version duplicada"))

    monkeypatch.setattr(PonderacionRepository, "crear", chocar)

    respuesta = client.post(RUTA_PONDERACIONES, json=NUEVAS, headers=encabezados(id_rol=ID_ROL_ADMIN, id_usuario=ID_USUARIO_ADMIN))

    assert respuesta.status_code == 409


def test_token_con_rol_mal_formado_responde_403(client):
    from tests.conftest import crear_token

    token = crear_token(id_rol=[1])
    respuesta = client.post(RUTA_PONDERACIONES, json=NUEVAS, headers={"Authorization": f"Bearer {token}"})
    assert respuesta.status_code == 403


def test_token_sin_id_usuario_responde_401(client):
    import jwt

    from src.config import ALGORITHM, SECRET_KEY

    token = jwt.encode({"sub": "x", "exp": 9999999999}, SECRET_KEY, algorithm=ALGORITHM)
    assert client.get(RUTA, headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_indice_guardado_es_decimal_con_dos_decimales(client, con_datos):
    client.get(f"{RUTA}/{ID_ANIMAL}")
    calculo = con_datos.scalars(select(CalculoModel)).first()
    assert calculo.indice == Decimal(str(calculo.indice)).quantize(Decimal("0.01"))
