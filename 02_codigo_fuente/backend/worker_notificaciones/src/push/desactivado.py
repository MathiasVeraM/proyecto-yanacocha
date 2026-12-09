from src.servicio.puertos import EstadoEnvio, MensajePush, ResultadoEnvio


class EnviadorDesactivado:
    """Se usa cuando no hay credenciales de Firebase: la bandeja funciona, pero no sale ningún push."""

    def enviar(self, _mensaje: MensajePush) -> ResultadoEnvio:
        return ResultadoEnvio(EstadoEnvio.FALLIDA, "Push desactivado: falta FIREBASE_CREDENTIALS_FILE")
