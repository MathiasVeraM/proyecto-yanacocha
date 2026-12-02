"""Catálogo de eventos y a quién le llega cada uno. Es el único lugar donde viven estas reglas."""
from dataclasses import dataclass
from enum import Enum, IntEnum


class TipoEvento(str, Enum):
    ANIMAL_INGRESADO = "animal.ingresado"
    ANIMAL_FALLECIDO = "animal.fallecido"
    DIAGNOSTICO_CRITICO = "diagnostico.critico"
    OBSERVACION_REGISTRADA = "observacion.registrada"
    OBSERVACION_ALERTA = "observacion.alerta"
    # Reservado: ningún servicio lo publica hasta que exista el módulo de donaciones
    DONACION_INGRESADA = "donacion.ingresada"


class Prioridad(str, Enum):
    NORMAL = "normal"
    ALTA = "alta"


# Deben coincidir con los id_rol de la tabla rol del servicio de accesos
class Rol(IntEnum):
    ADMIN = 1
    VETERINARIA = 2
    MANEJO_ANIMAL = 3
    VOLUNTARIO = 4


@dataclass(frozen=True)
class ReglaNotificacion:
    roles: frozenset[Rol]
    prioridad: Prioridad = Prioridad.NORMAL


REGLAS: dict[TipoEvento, ReglaNotificacion] = {
    TipoEvento.ANIMAL_INGRESADO: ReglaNotificacion(
        roles=frozenset({Rol.ADMIN, Rol.VETERINARIA, Rol.MANEJO_ANIMAL}),
        prioridad=Prioridad.ALTA,
    ),
    TipoEvento.ANIMAL_FALLECIDO: ReglaNotificacion(
        roles=frozenset({Rol.ADMIN, Rol.VETERINARIA, Rol.MANEJO_ANIMAL}),
        prioridad=Prioridad.ALTA,
    ),
    TipoEvento.DIAGNOSTICO_CRITICO: ReglaNotificacion(
        roles=frozenset({Rol.ADMIN, Rol.VETERINARIA}),
    ),
    TipoEvento.OBSERVACION_REGISTRADA: ReglaNotificacion(
        roles=frozenset({Rol.ADMIN, Rol.MANEJO_ANIMAL}),
    ),
    # HU-10: observación de Estado Físico o Comportamiento con severidad media o alta
    TipoEvento.OBSERVACION_ALERTA: ReglaNotificacion(
        roles=frozenset({Rol.VETERINARIA, Rol.MANEJO_ANIMAL}),
    ),
    TipoEvento.DONACION_INGRESADA: ReglaNotificacion(
        roles=frozenset({Rol.ADMIN}),
    ),
}
