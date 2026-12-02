import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from src.eventos.catalogo import TipoEvento

VERSION_SOPORTADA = 1
# Largo de la columna notificacion.titulo
LIMITE_TITULO = 150


class EventoInvalido(ValueError):
    """El mensaje no cumple el contrato de eventos: no tiene sentido reintentarlo."""


@dataclass(frozen=True)
class Evento:
    id_evento: UUID
    tipo: TipoEvento
    titulo: str
    cuerpo: str
    datos: dict[str, Any]

    @classmethod
    def desde_bytes(cls, contenido: bytes) -> "Evento":
        try:
            bruto = json.loads(contenido)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise EventoInvalido("El mensaje no es un JSON válido") from error
        if not isinstance(bruto, dict):
            raise EventoInvalido("El mensaje debe ser un objeto JSON")

        if bruto.get("version") != VERSION_SOPORTADA:
            raise EventoInvalido(f"Versión no soportada: {bruto.get('version')!r}")

        datos = bruto.get("datos", {})
        if not isinstance(datos, dict):
            raise EventoInvalido("'datos' debe ser un objeto")

        return cls(
            id_evento=_leer_uuid(bruto.get("id_evento")),
            tipo=_leer_tipo(bruto.get("tipo")),
            # Un título largo no debe hacer perder una alerta crítica: se recorta
            titulo=_leer_texto(bruto, "titulo")[:LIMITE_TITULO],
            cuerpo=_leer_texto(bruto, "cuerpo"),
            datos=datos,
        )


def _leer_uuid(valor: Any) -> UUID:
    try:
        return UUID(str(valor))
    except ValueError as error:
        raise EventoInvalido(f"id_evento inválido: {valor!r}") from error


def _leer_tipo(valor: Any) -> TipoEvento:
    try:
        return TipoEvento(valor)
    except ValueError as error:
        raise EventoInvalido(f"Tipo de evento desconocido: {valor!r}") from error


def _leer_texto(bruto: dict[str, Any], campo: str) -> str:
    valor = bruto.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise EventoInvalido(f"'{campo}' es obligatorio y debe ser texto")
    return valor.strip()
