from sqlalchemy import JSON, TIMESTAMP, Boolean, Column, ForeignKey, Integer, String, Text, Uuid, false, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from src.database import Base

# Esquema de la base de datos donde viven las tablas de notificaciones.
# Las crea worker_notificaciones/sql/01_esquema_notificaciones.sql y las escribe el worker;
# este servicio solo expone la bandeja de cada usuario y el registro de sus dispositivos.
DB_SCHEMA_NOTIFICACIONES = "notificaciones"


class DispositivoTokenModel(Base):
    __tablename__ = "dispositivo_token"
    __table_args__ = {"schema": DB_SCHEMA_NOTIFICACIONES}

    id_dispositivo = Column(Integer, primary_key=True, autoincrement=True)
    id_usuario = Column(Integer, ForeignKey("usuario.id_usuario", ondelete="CASCADE"), nullable=False)
    token = Column(String(512), nullable=False, unique=True)
    plataforma = Column(String(10), nullable=False)
    activo = Column(Boolean, nullable=False, default=True, server_default=true())
    fecha_registro = Column(TIMESTAMP, nullable=False, server_default=func.now())


class NotificacionModel(Base):
    __tablename__ = "notificacion"
    __table_args__ = {"schema": DB_SCHEMA_NOTIFICACIONES}

    id_notificacion = Column(Integer, primary_key=True, autoincrement=True)
    id_usuario = Column(Integer, ForeignKey("usuario.id_usuario", ondelete="CASCADE"), nullable=False)
    id_evento = Column(Uuid, nullable=False)
    tipo = Column(String(40), nullable=False)
    titulo = Column(String(150), nullable=False)
    cuerpo = Column(Text, nullable=False)
    prioridad = Column(String(10), nullable=False, default="normal", server_default="normal")
    datos = Column(JSON().with_variant(JSONB(), "postgresql"), nullable=False, default=dict)
    leida = Column(Boolean, nullable=False, default=False, server_default=false())
    fecha_creacion = Column(TIMESTAMP, nullable=False, server_default=func.now())
