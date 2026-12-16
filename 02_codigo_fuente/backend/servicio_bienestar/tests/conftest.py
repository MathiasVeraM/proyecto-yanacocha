"""Base SQLite en memoria con las tablas de bienestar y las de otros servicios que el cálculo lee."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://localhost/test")
os.environ.setdefault("SECRET_KEY", "clave-solo-para-pruebas-con-longitud-suficiente")
os.environ.setdefault("ALGORITHM", "HS256")
# Las pruebas nunca se conectan a RabbitMQ (aunque haya un .env con RABBITMQ_URL)
os.environ["RABBITMQ_URL"] = ""

from datetime import datetime, time, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import src.modelos  # noqa: F401  (registra los modelos y las tablas externas en Base.metadata)
from src.config import ALGORITHM, SECRET_KEY
from src.database import Base, get_db
from src.logica_negocio import bienestar_service
from src.main import app
from src.modelos import PonderacionModel, externos

ID_ROL_ADMIN = 1
ID_ROL_VETERINARIA = 2
ID_ROL_MANEJO_ANIMAL = 3
ID_ROL_VOLUNTARIO = 4
ID_USUARIO_ADMIN = 1
ID_ANIMAL = 101
ID_RECINTO = 201
CODIGO_MODULO = "servicio-estadisticas"

# "Ahora" fijo: las ventanas de 7, 14 y 30 días no dependen del día en que se corran las pruebas
AHORA = datetime(2026, 3, 15, 10, 0)
HOY = AHORA.date()


def crear_token(id_rol=ID_ROL_VETERINARIA, id_usuario=7, modulos=None):
    payload = {
        "sub": "prueba@test.com",
        "id_usuario": id_usuario,
        "id_rol": id_rol,
        "modulos": modulos if modulos is not None else [CODIGO_MODULO],
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def encabezados(id_rol=ID_ROL_VETERINARIA, id_usuario=7):
    return {"Authorization": f"Bearer {crear_token(id_rol=id_rol, id_usuario=id_usuario)}"}


@pytest.fixture(autouse=True)
def ahora_fijo(monkeypatch):
    monkeypatch.setattr(bienestar_service, "ahora_local", lambda: AHORA)


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={
            "schema_translate_map": {"actividades": None, "gestion_animal": None, "public": None, "bienestar": None}
        },
    )

    @event.listens_for(engine, "connect")
    def _activar_fk(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield sessionmaker(autocommit=False, autoflush=False, bind=engine)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    """Usuario administrador, la versión 1 de las ponderaciones (la crea el SQL) y un animal en el centro."""
    session = session_factory()
    session.execute(externos.usuario.insert().values(id_usuario=ID_USUARIO_ADMIN, nombre="Ana", apellido="Admin"))
    session.add(
        PonderacionModel(
            version=1, peso_nutricion=25, peso_ambiente=15, peso_salud=35, peso_comportamiento=25, fecha_registro=AHORA
        )
    )
    session.execute(externos.taxonomia.insert().values(id_taxonomia=1, nombre_comun="Oso de anteojos", especie="Tremarctos ornatus"))
    session.execute(externos.recinto.insert().values(id_recinto=ID_RECINTO, nombre_recinto="Bosque alto"))
    crear_animal(session, ID_ANIMAL, nombre="Yaku")
    session.commit()
    yield session
    session.close()


def crear_animal(db, id_animal, nombre="Animal", estado="en_centro", id_recinto=ID_RECINTO, edad_anios=5, dias_en_centro=200):
    db.execute(
        externos.animal.insert().values(
            id_animal=id_animal,
            codigo_animal=f"YC-{id_animal}",
            nombre=nombre,
            id_taxonomia=1,
            id_recinto=id_recinto,
            estado_actual=estado,
            fecha_ingreso=HOY - timedelta(days=dias_en_centro),
            edad_anios=edad_anios,
            edad_meses=0,
        )
    )


_contador = {"diagnostico": 1000, "actividad": 5000, "observacion": 9000, "signos": 3000, "tratamiento": 4000}


def _siguiente(clave):
    _contador[clave] += 1
    return _contador[clave]


def crear_diagnostico(db, id_animal=ID_ANIMAL, dias_atras=1, es_critico=False, **signos):
    id_diagnostico = _siguiente("diagnostico")
    db.execute(
        externos.diagnostico.insert().values(
            id_diagnostico=id_diagnostico,
            id_animal=id_animal,
            es_critico=es_critico,
            fecha_registro=AHORA - timedelta(days=dias_atras),
        )
    )
    if signos:
        db.execute(
            externos.signos_vitales.insert().values(
                id_signos_vitales=_siguiente("signos"), id_diagnostico=id_diagnostico, **signos
            )
        )
    return id_diagnostico


def crear_tratamiento(db, id_diagnostico, estado="en_curso", inicio=None, fin=None):
    db.execute(
        externos.tratamiento.insert().values(
            id_tratamiento=_siguiente("tratamiento"),
            id_diagnostico=id_diagnostico,
            estado=estado,
            fecha_inicio=inicio or HOY - timedelta(days=2),
            fecha_fin=fin,
        )
    )


def crear_actividad(db, tipo, dias_atras=1, completada=True, id_animal=ID_ANIMAL, id_recinto=None, hora=time(8, 0)):
    id_actividad = _siguiente("actividad")
    db.execute(
        externos.actividad.insert().values(
            id_actividad=id_actividad,
            tipo_actividad=tipo,
            id_animal=None if tipo == "limpieza" else id_animal,
            id_recinto=(id_recinto or ID_RECINTO) if tipo == "limpieza" else None,
            fecha_programada=HOY - timedelta(days=dias_atras),
            hora_programada=hora,
            completada=completada,
        )
    )
    return id_actividad


def crear_observacion(db, id_actividad, categoria, severidad, dias_atras=1):
    db.execute(
        externos.observacion_actividad.insert().values(
            id_observacion=_siguiente("observacion"),
            id_actividad=id_actividad,
            categoria=categoria,
            severidad=severidad,
            fecha_registro=AHORA - timedelta(days=dias_atras),
        )
    )


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, headers=encabezados()) as cliente:
        yield cliente
    app.dependency_overrides.clear()

