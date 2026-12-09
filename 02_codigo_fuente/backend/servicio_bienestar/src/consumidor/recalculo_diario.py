"""Recálculo de todos los animales una vez al día: las ventanas de 7, 14 y 30 días avanzan aunque nadie registre nada."""
import logging
from collections.abc import Callable
from datetime import date, datetime

from src.modelos.fechas import ahora_local

logger = logging.getLogger(__name__)


class RecalculoDiario:
    def __init__(self, hora: int, ejecutar: Callable[[], int], reloj: Callable[[], datetime] = ahora_local):
        self._hora = hora
        self._ejecutar = ejecutar
        self._reloj = reloj
        self._ultimo_dia: date | None = None

    def revisar(self) -> None:
        """Lo llama el consumidor cada pocos segundos. Corre una vez por día, desde la hora configurada."""
        ahora = self._reloj()
        if ahora.hour < self._hora or self._ultimo_dia == ahora.date():
            return
        # Se marca antes de correr: si falla, se reintenta al día siguiente y no cada 5 segundos
        self._ultimo_dia = ahora.date()
        try:
            guardados = self._ejecutar()
        except Exception:  # noqa: BLE001 - el worker debe seguir atendiendo eventos
            logger.exception("Falló el recálculo diario del bienestar")
            return
        logger.info("Recálculo diario del bienestar: %s cálculos nuevos", guardados)
