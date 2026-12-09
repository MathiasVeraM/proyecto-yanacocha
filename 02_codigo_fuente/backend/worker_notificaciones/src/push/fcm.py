import logging

import firebase_admin
from firebase_admin import credentials, exceptions, messaging

from src.eventos.catalogo import Prioridad
from src.servicio.puertos import EstadoEnvio, MensajePush, ResultadoEnvio

logger = logging.getLogger(__name__)

# Canales de notificación de Android. La app móvil debe crearlos con estos mismos id.
CANAL_ALTA = "canal_critico"
CANAL_NORMAL = "canal_general"

_LIMITE_ERROR = 500


class EnviadorFcm:
    """Envía el push por Firebase Cloud Messaging."""

    def __init__(self, app: firebase_admin.App | None):
        self._app = app

    def enviar(self, mensaje: MensajePush) -> ResultadoEnvio:
        try:
            messaging.send(self._construir(mensaje), app=self._app)
        except (messaging.UnregisteredError, messaging.SenderIdMismatchError) as error:
            return ResultadoEnvio(EstadoEnvio.TOKEN_INVALIDO, str(error)[:_LIMITE_ERROR])
        except (exceptions.FirebaseError, ValueError) as error:
            return ResultadoEnvio(EstadoEnvio.FALLIDA, str(error)[:_LIMITE_ERROR])
        return ResultadoEnvio(EstadoEnvio.ENVIADA)

    @staticmethod
    def _construir(mensaje: MensajePush) -> messaging.Message:
        es_alta = mensaje.prioridad is Prioridad.ALTA
        return messaging.Message(
            token=mensaje.token,
            notification=messaging.Notification(title=mensaje.titulo, body=mensaje.cuerpo),
            data=mensaje.datos,
            android=messaging.AndroidConfig(
                priority="high" if es_alta else "normal",
                notification=messaging.AndroidNotification(
                    channel_id=CANAL_ALTA if es_alta else CANAL_NORMAL,
                ),
            ),
        )


def crear_enviador_fcm(ruta_credenciales: str) -> EnviadorFcm:
    app = firebase_admin.initialize_app(credentials.Certificate(ruta_credenciales))
    logger.info("Push por FCM activado (proyecto %s)", app.project_id)
    return EnviadorFcm(app)
