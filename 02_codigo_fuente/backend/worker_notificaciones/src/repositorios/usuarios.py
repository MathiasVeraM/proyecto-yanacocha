from collections.abc import Collection

from sqlalchemy import Engine, text

from src.eventos.catalogo import Rol


class UsuariosSql:
    """Solo lectura sobre la tabla usuario del servicio de accesos."""

    def __init__(self, engine: Engine):
        self._engine = engine

    def ids_activos_por_rol(self, roles: Collection[Rol]) -> list[int]:
        consulta = text("SELECT id_usuario FROM public.usuario WHERE activo AND id_rol = ANY(:roles)")
        with self._engine.connect() as conexion:
            filas = conexion.execute(consulta, {"roles": [int(rol) for rol in roles]})
            return [fila.id_usuario for fila in filas]
