"""Punto de entrada del worker: es el único lugar que conoce las clases concretas y las conecta."""
import logging
import signal

from src import config
from src.consumidor.latido import Latido
from src.consumidor.rabbitmq import ConsumidorRabbitMQ
from src.eventos.catalogo import TipoEvento
from src.push.desactivado import EnviadorDesactivado
from src.push.fcm import crear_enviador_fcm
from src.repositorios.bandeja import BandejaSql
from src.repositorios.conexion import crear_engine
from src.repositorios.dispositivos import DispositivosSql
from src.repositorios.envios import EnviosSql
from src.repositorios.usuarios import UsuariosSql
from src.servicio.procesar_evento import ProcesadorEventos
from src.servicio.puertos import EnviadorPush

logger = logging.getLogger(__name__)


def crear_enviador() -> EnviadorPush:
    if config.FIREBASE_CREDENTIALS_FILE:
        return crear_enviador_fcm(config.FIREBASE_CREDENTIALS_FILE)
    logger.warning("FIREBASE_CREDENTIALS_FILE no está definido: solo se guardará la bandeja, sin push")
    return EnviadorDesactivado()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    engine = crear_engine(config.DATABASE_URL)
    procesador = ProcesadorEventos(
        usuarios=UsuariosSql(engine),
        bandeja=BandejaSql(engine, config.ZONA_HORARIA),
        envios=EnviosSql(engine),
        dispositivos=DispositivosSql(engine),
        enviador=crear_enviador(),
    )
    consumidor = ConsumidorRabbitMQ(
        url=config.RABBITMQ_URL,
        procesador=procesador,
        latido=Latido(config.RUTA_LATIDO),
        claves=[tipo.value for tipo in TipoEvento],
        prefetch=config.PREFETCH,
        segundos_reintento=config.SEGUNDOS_REINTENTO,
    )

    # docker stop envía SIGTERM: se termina el mensaje en curso y se cierra la conexión
    for senal in (signal.SIGINT, signal.SIGTERM):
        signal.signal(senal, lambda *_: consumidor.detener())

    consumidor.ejecutar()
    logger.info("Worker detenido")


if __name__ == "__main__":
    main()
