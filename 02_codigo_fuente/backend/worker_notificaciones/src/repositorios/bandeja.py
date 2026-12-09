import json
from collections.abc import Sequence
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import Engine, text

from src.eventos.catalogo import Prioridad
from src.eventos.evento import Evento

# La unicidad (id_evento, id_usuario) hace que un mensaje entregado dos veces no duplique nada
_INSERTAR = text(
    """
    INSERT INTO notificaciones.notificacion
        (id_usuario, id_evento, tipo, titulo, cuerpo, prioridad, datos, fecha_creacion)
    VALUES
        (:id_usuario, CAST(:id_evento AS uuid), :tipo, :titulo, :cuerpo, :prioridad, CAST(:datos AS jsonb), :fecha_creacion)
    ON CONFLICT (id_evento, id_usuario) DO NOTHING
    """
)


class BandejaSql:
    def __init__(self, engine: Engine, zona_horaria: ZoneInfo):
        self._engine = engine
        self._zona_horaria = zona_horaria

    def guardar(self, evento: Evento, prioridad: Prioridad, ids_usuarios: Sequence[int]) -> None:
        # Hora del centro sin zona, como el resto de fechas del sistema (NOW() de la base sería UTC)
        ahora = datetime.now(self._zona_horaria).replace(tzinfo=None)
        filas = [
            {
                "id_usuario": id_usuario,
                "id_evento": str(evento.id_evento),
                "tipo": evento.tipo.value,
                "titulo": evento.titulo,
                "cuerpo": evento.cuerpo,
                "prioridad": prioridad.value,
                "datos": json.dumps(evento.datos),
                "fecha_creacion": ahora,
            }
            for id_usuario in ids_usuarios
        ]
        with self._engine.begin() as conexion:
            conexion.execute(_INSERTAR, filas)
