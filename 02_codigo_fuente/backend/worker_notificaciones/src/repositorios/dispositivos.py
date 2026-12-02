from sqlalchemy import Engine, text


class DispositivosSql:
    def __init__(self, engine: Engine):
        self._engine = engine

    def desactivar(self, id_dispositivo: int) -> None:
        with self._engine.begin() as conexion:
            conexion.execute(
                text("UPDATE notificaciones.dispositivo_token SET activo = FALSE WHERE id_dispositivo = :id"),
                {"id": id_dispositivo},
            )
