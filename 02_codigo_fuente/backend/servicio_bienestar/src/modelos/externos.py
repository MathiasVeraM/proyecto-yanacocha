"""Tablas de otros servicios que el cálculo de bienestar LEE (nunca escribe).

Solo se declaran las columnas que se usan. Los dueños de estas tablas son gestión animal,
actividades y accesos: sus scripts SQL las crean; este servicio no crea ninguna tabla al arrancar.
"""
from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    Column,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Table,
    Time,
)

from src.database import Base

usuario = Table(
    "usuario",
    Base.metadata,
    Column("id_usuario", Integer, primary_key=True),
    Column("nombre", String(100)),
    Column("apellido", String(100)),
    schema="public",
)

taxonomia = Table(
    "taxonomia",
    Base.metadata,
    Column("id_taxonomia", Integer, primary_key=True),
    Column("nombre_comun", String(100)),
    Column("especie", String(150)),
    schema="gestion_animal",
)

recinto = Table(
    "recinto",
    Base.metadata,
    Column("id_recinto", Integer, primary_key=True),
    Column("nombre_recinto", String(100)),
    schema="gestion_animal",
)

animal = Table(
    "animal",
    Base.metadata,
    Column("id_animal", Integer, primary_key=True),
    Column("codigo_animal", String(30)),
    Column("nombre", String(100)),
    Column("id_taxonomia", Integer, ForeignKey("gestion_animal.taxonomia.id_taxonomia")),
    Column("id_recinto", Integer, ForeignKey("gestion_animal.recinto.id_recinto")),
    Column("estado_actual", String(30), nullable=False),
    Column("fecha_ingreso", Date, nullable=False),
    Column("edad_anios", SmallInteger),
    Column("edad_meses", SmallInteger),
    schema="gestion_animal",
)

diagnostico = Table(
    "diagnostico",
    Base.metadata,
    Column("id_diagnostico", Integer, primary_key=True),
    Column("id_animal", Integer, ForeignKey("gestion_animal.animal.id_animal"), nullable=False),
    Column("es_critico", Boolean, nullable=False),
    Column("fecha_registro", TIMESTAMP, nullable=False),
    schema="gestion_animal",
)

signos_vitales = Table(
    "signos_vitales",
    Base.metadata,
    Column("id_signos_vitales", Integer, primary_key=True),
    Column("id_diagnostico", Integer, ForeignKey("gestion_animal.diagnostico.id_diagnostico"), nullable=False),
    Column("peso_kg", Numeric(8, 3)),
    Column("tiempo_llenado_capilar_s", Numeric(4, 1)),
    Column("hidratacion", String(30)),
    Column("condicion_corporal", SmallInteger),
    Column("mucosas", String(20)),
    Column("actitud", String(20)),
    schema="gestion_animal",
)

tratamiento = Table(
    "tratamiento",
    Base.metadata,
    Column("id_tratamiento", Integer, primary_key=True),
    Column("id_diagnostico", Integer, ForeignKey("gestion_animal.diagnostico.id_diagnostico"), nullable=False),
    Column("estado", String(20), nullable=False),
    Column("fecha_inicio", Date, nullable=False),
    Column("fecha_fin", Date),
    schema="gestion_animal",
)

actividad = Table(
    "actividad",
    Base.metadata,
    Column("id_actividad", Integer, primary_key=True),
    Column("tipo_actividad", String(20), nullable=False),
    Column("id_animal", Integer, ForeignKey("gestion_animal.animal.id_animal")),
    Column("id_recinto", Integer, ForeignKey("gestion_animal.recinto.id_recinto")),
    Column("fecha_programada", Date, nullable=False),
    Column("hora_programada", Time),
    Column("completada", Boolean, nullable=False),
    schema="actividades",
)

observacion_actividad = Table(
    "observacion_actividad",
    Base.metadata,
    Column("id_observacion", Integer, primary_key=True),
    Column("id_actividad", Integer, ForeignKey("actividades.actividad.id_actividad"), nullable=False),
    Column("categoria", String(20), nullable=False),
    Column("severidad", String(10), nullable=False),
    Column("fecha_registro", TIMESTAMP, nullable=False),
    schema="actividades",
)
