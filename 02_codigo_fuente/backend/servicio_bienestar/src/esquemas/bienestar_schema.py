from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Estado = Literal["bueno", "aceptable", "en_riesgo", "critico", "sin_datos"]
Confianza = Literal["alta", "media", "baja"]
Dominio = Literal["nutricion", "ambiente", "salud", "comportamiento"]


class ResumenAnimal(BaseModel):
    """Una fila de la lista de bienestar."""

    id_animal: int
    codigo_animal: str | None = None
    nombre: str | None = None
    nombre_comun: str | None = None
    especie: str | None = None
    nombre_recinto: str | None = None
    indice: float | None
    estado: Estado
    bandera_roja: bool
    confianza: Confianza
    fecha_calculo: datetime


class IndicadorResponse(BaseModel):
    clave: str
    nombre: str
    dato: str | None
    puntos: int | None


class DominioResponse(BaseModel):
    dominio: Dominio
    nombre: str
    peso: int
    puntaje: float | None
    indicadores: list[IndicadorResponse]


class CausaResponse(BaseModel):
    dominio: Dominio
    clave: str
    nombre: str
    dato: str | None
    puntos: int


class DetalleBienestar(BaseModel):
    id_animal: int
    id_calculo: int
    indice: float | None
    estado: Estado
    bandera_roja: bool
    confianza: Confianza
    indicadores_con_datos: int
    indicadores_total: int
    # Diferencia con el cálculo anterior que tuvo índice (None si no hay)
    variacion: float | None
    version_ponderacion: int
    origen: str
    fecha_calculo: datetime
    dominios: list[DominioResponse]
    causas: list[CausaResponse]


class PuntoHistorial(BaseModel):
    id_calculo: int
    fecha_calculo: datetime
    indice: float | None
    estado: Estado
    bandera_roja: bool
    nutricion: float | None
    ambiente: float | None
    salud: float | None
    comportamiento: float | None


class PonderacionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nutricion: int = Field(ge=0, le=100)
    ambiente: int = Field(ge=0, le=100)
    salud: int = Field(ge=0, le=100)
    comportamiento: int = Field(ge=0, le=100)


class PonderacionResponse(BaseModel):
    id_ponderacion: int
    version: int
    nutricion: int
    ambiente: int
    salud: int
    comportamiento: int
    id_usuario: int | None
    nombre_usuario: str | None
    fecha_registro: datetime
    vigente: bool
