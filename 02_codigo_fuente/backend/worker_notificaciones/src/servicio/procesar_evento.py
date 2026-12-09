import logging

from src.eventos.catalogo import REGLAS, Prioridad, ReglaNotificacion, TipoEvento
from src.eventos.evento import Evento
from src.servicio.puertos import (
    EnviadorPush,
    EnvioPendiente,
    EstadoEnvio,
    MensajePush,
    RepositorioBandeja,
    RepositorioDispositivos,
    RepositorioEnvios,
    RepositorioUsuarios,
)

logger = logging.getLogger(__name__)


class ProcesadorEventos:
    """Convierte un evento en notificaciones de bandeja y en pushes a los dispositivos."""

    def __init__(
        self,
        usuarios: RepositorioUsuarios,
        bandeja: RepositorioBandeja,
        envios: RepositorioEnvios,
        dispositivos: RepositorioDispositivos,
        enviador: EnviadorPush,
        reglas: dict[TipoEvento, ReglaNotificacion] = REGLAS,
    ):
        self._usuarios = usuarios
        self._bandeja = bandeja
        self._envios = envios
        self._dispositivos = dispositivos
        self._enviador = enviador
        self._reglas = reglas

    def procesar(self, evento: Evento) -> None:
        regla = self._reglas[evento.tipo]
        ids_usuarios = self._usuarios.ids_activos_por_rol(regla.roles)
        if not ids_usuarios:
            logger.warning("Evento %s (%s) sin destinatarios activos", evento.id_evento, evento.tipo.value)
            return

        # Primero la bandeja: aunque falle el push, el usuario ve la notificación en su panel
        self._bandeja.guardar(evento, regla.prioridad, ids_usuarios)
        for pendiente in self._envios.pendientes(evento.id_evento):
            self._enviar(evento, regla.prioridad, pendiente)

    def _enviar(self, evento: Evento, prioridad: Prioridad, pendiente: EnvioPendiente) -> None:
        resultado = self._enviador.enviar(
            MensajePush(
                token=pendiente.token,
                titulo=evento.titulo,
                cuerpo=evento.cuerpo,
                prioridad=prioridad,
                datos=_datos_push(evento, prioridad, pendiente),
            )
        )
        self._envios.registrar(pendiente.id_notificacion, pendiente.id_dispositivo, resultado)
        if resultado.estado is EstadoEnvio.TOKEN_INVALIDO:
            self._dispositivos.desactivar(pendiente.id_dispositivo)


def _datos_push(evento: Evento, prioridad: Prioridad, pendiente: EnvioPendiente) -> dict[str, str]:
    datos = {clave: str(valor) for clave, valor in evento.datos.items()}
    datos.update(
        tipo=evento.tipo.value,
        prioridad=prioridad.value,
        id_notificacion=str(pendiente.id_notificacion),
    )
    return datos
