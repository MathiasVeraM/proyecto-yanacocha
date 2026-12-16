"""Punto de entrada del worker de bienestar: recalcula el índice cuando llegan eventos y una vez al día."""
import logging
import signal

from src import config
from src.consumidor.eventos import TIPOS, ProcesadorRecalculo
from src.consumidor.latido import Latido
from src.consumidor.rabbitmq import ConsumidorRabbitMQ
from src.consumidor.recalculo_diario import RecalculoDiario
from src.database import SessionLocal
from src.logica_negocio.bienestar_service import ORIGEN_PROGRAMADO, BienestarService

logger = logging.getLogger(__name__)


def recalcular_todos() -> int:
    with SessionLocal() as db:
        return BienestarService.recalcular_en_centro(db, ORIGEN_PROGRAMADO, solo_si_cambia=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not config.RABBITMQ_URL:
        raise RuntimeError("Falta la variable de entorno RABBITMQ_URL")

    recalculo_diario = RecalculoDiario(config.HORA_RECALCULO_DIARIO, recalcular_todos)
    consumidor = ConsumidorRabbitMQ(
        url=config.RABBITMQ_URL,
        procesador=ProcesadorRecalculo(SessionLocal),
        latido=Latido(config.RUTA_LATIDO),
        claves=TIPOS,
        tarea_periodica=recalculo_diario.revisar,
        prefetch=config.PREFETCH,
        segundos_reintento=config.SEGUNDOS_REINTENTO,
    )

    # docker stop envía SIGTERM: se termina el mensaje en curso y se cierra la conexión
    for senal in (signal.SIGINT, signal.SIGTERM):
        signal.signal(senal, lambda *_: consumidor.detener())

    consumidor.ejecutar()
    logger.info("Worker de bienestar detenido")


if __name__ == "__main__":
    main()
