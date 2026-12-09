"""Contratos que el procesador necesita. Los repositorios y el enviador push los cumplen,
y las pruebas los reemplazan por objetos en memoria."""
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol
from uuid import UUID

from src.eventos.catalogo import Prioridad, Rol
from src.eventos.evento import Evento


class EstadoEnvio(str, Enum):
    ENVIADA = "enviada"
    FALLIDA = "fallida"
    # FCM informa que el token ya no sirve (app desinstalada, token rotado): hay que desactivarlo
    TOKEN_INVALIDO = "token_invalido"


@dataclass(frozen=True)
class ResultadoEnvio:
    estado: EstadoEnvio
    error: str | None = None


@dataclass(frozen=True)
class EnvioPendiente:
    id_notificacion: int
    id_dispositivo: int
    token: str


@dataclass(frozen=True)
class MensajePush:
    token: str
    titulo: str
    cuerpo: str
    prioridad: Prioridad
    # FCM solo acepta texto en los datos
    datos: dict[str, str] = field(default_factory=dict)


class RepositorioUsuarios(Protocol):
    def ids_activos_por_rol(self, roles: Collection[Rol]) -> list[int]: ...


class RepositorioBandeja(Protocol):
    def guardar(self, evento: Evento, prioridad: Prioridad, ids_usuarios: Sequence[int]) -> None:
        """Crea una notificación por usuario. Si ya existía para ese evento, no la repite."""


class RepositorioEnvios(Protocol):
    def pendientes(self, id_evento: UUID) -> list[EnvioPendiente]:
        """Pares notificación-dispositivo Android activo que aún no recibieron el push."""

    def registrar(self, id_notificacion: int, id_dispositivo: int, resultado: ResultadoEnvio) -> None: ...


class RepositorioDispositivos(Protocol):
    def desactivar(self, id_dispositivo: int) -> None: ...


class EnviadorPush(Protocol):
    def enviar(self, mensaje: MensajePush) -> ResultadoEnvio:
        """Nunca lanza excepciones: cualquier fallo se devuelve como resultado."""
