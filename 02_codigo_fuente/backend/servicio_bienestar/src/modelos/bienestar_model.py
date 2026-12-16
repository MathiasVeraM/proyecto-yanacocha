from sqlalchemy import (
    JSON,
    TIMESTAMP,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    false,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from src.config import DB_SCHEMA
from src.database import Base
from src.modelos.fechas import ahora_local

ESTADOS = ("bueno", "aceptable", "en_riesgo", "critico", "sin_datos")


class PonderacionModel(Base):
    """Una versión de las ponderaciones. Se agrega una fila por cambio; nunca se edita (ver sql/)."""

    __tablename__ = "ponderacion"
    __table_args__ = (
        CheckConstraint(
            "peso_nutricion + peso_ambiente + peso_salud + peso_comportamiento = 100",
            name="ck_ponderacion_suma",
        ),
        {"schema": DB_SCHEMA},
    )

    id_ponderacion = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(Integer, nullable=False, unique=True)
    peso_nutricion = Column(SmallInteger, nullable=False)
    peso_ambiente = Column(SmallInteger, nullable=False)
    peso_salud = Column(SmallInteger, nullable=False)
    peso_comportamiento = Column(SmallInteger, nullable=False)
    id_usuario = Column(Integer, ForeignKey("public.usuario.id_usuario", ondelete="RESTRICT"))
    fecha_registro = Column(TIMESTAMP, nullable=False, default=ahora_local, server_default=func.now())


class CalculoModel(Base):
    """Un cálculo del índice de un animal. Nunca se edita: es el historial de la tendencia."""

    __tablename__ = "calculo"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('bueno', 'aceptable', 'en_riesgo', 'critico', 'sin_datos')",
            name="ck_calculo_estado",
        ),
        {"schema": DB_SCHEMA},
    )

    # BigInteger en PostgreSQL; en SQLite (pruebas) el autoincremento solo funciona con INTEGER
    id_calculo = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    id_animal = Column(
        Integer,
        ForeignKey("gestion_animal.animal.id_animal", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    id_ponderacion = Column(
        Integer,
        ForeignKey(f"{DB_SCHEMA}.ponderacion.id_ponderacion", ondelete="RESTRICT"),
        nullable=False,
    )
    indice = Column(Numeric(5, 2))
    estado = Column(String(12), nullable=False)
    puntaje_nutricion = Column(Numeric(5, 2))
    puntaje_ambiente = Column(Numeric(5, 2))
    puntaje_salud = Column(Numeric(5, 2))
    puntaje_comportamiento = Column(Numeric(5, 2))
    bandera_roja = Column(Boolean, nullable=False, default=False, server_default=false())
    indicadores_con_datos = Column(SmallInteger, nullable=False)
    indicadores_total = Column(SmallInteger, nullable=False)
    detalle = Column(JSON().with_variant(JSONB, "postgresql"), nullable=False)
    origen = Column(String(40), nullable=False)
    fecha_calculo = Column(TIMESTAMP, nullable=False, default=ahora_local, server_default=func.now())
