from uuid import UUID

from sqlalchemy import Engine, text

from src.servicio.puertos import EnvioPendiente, EstadoEnvio, ResultadoEnvio

# Solo dispositivos Android activos: la web no recibe push, solo ve la bandeja.
# Un par ya enviado no se vuelve a enviar; uno fallido sí se reintenta si el mensaje se reentrega.
_PENDIENTES = text(
    """
    SELECT n.id_notificacion, d.id_dispositivo, d.token
    FROM notificaciones.notificacion n
    JOIN notificaciones.dispositivo_token d
      ON d.id_usuario = n.id_usuario AND d.activo AND d.plataforma = 'android'
    WHERE n.id_evento = CAST(:id_evento AS uuid)
      AND NOT EXISTS (
          SELECT 1
          FROM notificaciones.envio_notificacion e
          WHERE e.id_notificacion = n.id_notificacion
            AND e.id_dispositivo = d.id_dispositivo
            AND e.estado = 'enviada'
      )
    """
)

_REGISTRAR = text(
    """
    INSERT INTO notificaciones.envio_notificacion (id_notificacion, id_dispositivo, estado, error)
    VALUES (:id_notificacion, :id_dispositivo, :estado, :error)
    """
)


class EnviosSql:
    def __init__(self, engine: Engine):
        self._engine = engine

    def pendientes(self, id_evento: UUID) -> list[EnvioPendiente]:
        with self._engine.connect() as conexion:
            filas = conexion.execute(_PENDIENTES, {"id_evento": str(id_evento)})
            return [EnvioPendiente(fila.id_notificacion, fila.id_dispositivo, fila.token) for fila in filas]

    def registrar(self, id_notificacion: int, id_dispositivo: int, resultado: ResultadoEnvio) -> None:
        # En la tabla, un token inválido queda como envío fallido
        estado = EstadoEnvio.ENVIADA if resultado.estado is EstadoEnvio.ENVIADA else EstadoEnvio.FALLIDA
        with self._engine.begin() as conexion:
            conexion.execute(
                _REGISTRAR,
                {
                    "id_notificacion": id_notificacion,
                    "id_dispositivo": id_dispositivo,
                    "estado": estado.value,
                    "error": resultado.error,
                },
            )
