"""Eventos que hacen recalcular el índice de un animal (contrato: worker_notificaciones/README.md)."""
import json
import logging
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from src.logica_negocio.bienestar_service import BienestarService
from src.repositorios.datos_repo import DatosRepository

logger = logging.getLogger(__name__)

VERSION_SOPORTADA = 1

# Los publican gestión animal y actividades. Los cuatro primeros son solo para este worker:
# worker_notificaciones no los escucha y no generan ninguna notificación.
DIAGNOSTICO_GUARDADO = "diagnostico.guardado"
TRATAMIENTO_GUARDADO = "tratamiento.guardado"
ACTIVIDAD_COMPLETADA = "actividad.completada"
ACTIVIDAD_REABIERTA = "actividad.reabierta"
OBSERVACION_REGISTRADA = "observacion.registrada"
ANIMAL_INGRESADO = "animal.ingresado"
TIPOS = (
    DIAGNOSTICO_GUARDADO,
    TRATAMIENTO_GUARDADO,
    ACTIVIDAD_COMPLETADA,
    ACTIVIDAD_REABIERTA,
    OBSERVACION_REGISTRADA,
    ANIMAL_INGRESADO,
)


class EventoInvalido(ValueError):
    """El mensaje no cumple el contrato: no tiene sentido reintentarlo."""


def _entero(valor: Any) -> int | None:
    # bool es un int en Python: un true en el JSON no es un id
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


def leer_evento(cuerpo: bytes) -> tuple[str, dict]:
    try:
        bruto = json.loads(cuerpo)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise EventoInvalido("El mensaje no es un JSON válido") from error
    if not isinstance(bruto, dict):
        raise EventoInvalido("El mensaje debe ser un objeto JSON")
    if bruto.get("version") != VERSION_SOPORTADA:
        raise EventoInvalido(f"Versión no soportada: {bruto.get('version')!r}")
    tipo = bruto.get("tipo")
    if tipo not in TIPOS:
        raise EventoInvalido(f"Tipo de evento desconocido: {tipo!r}")
    datos = bruto.get("datos")
    if not isinstance(datos, dict):
        raise EventoInvalido("'datos' debe ser un objeto")
    return tipo, datos


def animales_afectados(db: Session, datos: dict) -> list[int]:
    """El animal del evento; sin animal, los afectados por la actividad (por ejemplo, una limpieza de recinto)."""
    id_animal = _entero(datos.get("id_animal"))
    if id_animal is not None:
        return [id_animal]
    id_actividad = _entero(datos.get("id_actividad"))
    if id_actividad is not None:
        return DatosRepository.ids_afectados_por_actividad(db, id_actividad)
    raise EventoInvalido("El evento no trae id_animal ni id_actividad")


class ProcesadorRecalculo:
    def __init__(self, crear_sesion: Callable[[], Session]):
        self._crear_sesion = crear_sesion

    def procesar(self, cuerpo: bytes) -> None:
        tipo, datos = leer_evento(cuerpo)
        with self._crear_sesion() as db:
            for id_animal in animales_afectados(db, datos):
                BienestarService.recalcular(db, id_animal, f"evento:{tipo}")
