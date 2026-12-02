from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Plataforma = Literal["android", "web"]
Prioridad = Literal["normal", "alta"]


class DispositivoRegistro(BaseModel):
    token: str = Field(max_length=512)
    plataforma: Plataforma

    @field_validator("token")
    @classmethod
    def token_no_vacio(cls, token: str) -> str:
        token = token.strip()
        if not token:
            raise ValueError("El token no puede estar vacío")
        return token


class DispositivoBaja(BaseModel):
    token: str = Field(min_length=1, max_length=512)


class DispositivoResponse(BaseModel):
    id_dispositivo: int
    plataforma: Plataforma
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class NotificacionResponse(BaseModel):
    id_notificacion: int
    tipo: str
    titulo: str
    cuerpo: str
    prioridad: Prioridad
    # Identificadores para navegar desde la notificación (ej. id_animal, id_actividad)
    datos: dict[str, Any]
    leida: bool
    fecha_creacion: datetime

    model_config = ConfigDict(from_attributes=True)


class ConteoNoLeidas(BaseModel):
    no_leidas: int


class ResultadoMarcadoMasivo(BaseModel):
    actualizadas: int
