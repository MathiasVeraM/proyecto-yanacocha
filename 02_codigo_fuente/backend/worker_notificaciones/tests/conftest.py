import os
from uuid import uuid4

# Datos de configuración momentáneos para que se pueda importar src.config sin un .env
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/test")
os.environ.setdefault("RABBITMQ_URL", "amqp://test:test@localhost:5672/")

import pytest

from src.eventos.catalogo import Prioridad, TipoEvento
from src.eventos.evento import Evento
from src.servicio.puertos import EnvioPendiente, EstadoEnvio, MensajePush, ResultadoEnvio


def crear_evento(tipo: TipoEvento = TipoEvento.ANIMAL_INGRESADO, **cambios) -> Evento:
    datos = {
        "id_evento": uuid4(),
        "tipo": tipo,
        "titulo": "Ingreso de un ejemplar",
        "cuerpo": "Ingresó el ejemplar YC-2026-0001.",
        "datos": {"id_animal": 1},
    }
    datos.update(cambios)
    return Evento(**datos)


class UsuariosFalso:
    def __init__(self, ids: list[int] | None = None):
        self.ids = ids if ids is not None else []
        self.roles_consultados = None

    def ids_activos_por_rol(self, roles):
        self.roles_consultados = set(roles)
        return list(self.ids)


class BandejaFalsa:
    def __init__(self):
        self.guardados: list[tuple[Evento, Prioridad, list[int]]] = []

    def guardar(self, evento, prioridad, ids_usuarios):
        self.guardados.append((evento, prioridad, list(ids_usuarios)))


class EnviosFalso:
    def __init__(self, pendientes: list[EnvioPendiente] | None = None):
        self._pendientes = pendientes or []
        self.registrados: list[tuple[int, int, ResultadoEnvio]] = []

    def pendientes(self, id_evento):
        return list(self._pendientes)

    def registrar(self, id_notificacion, id_dispositivo, resultado):
        self.registrados.append((id_notificacion, id_dispositivo, resultado))


class DispositivosFalso:
    def __init__(self):
        self.desactivados: list[int] = []

    def desactivar(self, id_dispositivo):
        self.desactivados.append(id_dispositivo)


class EnviadorFalso:
    """Devuelve un resultado por token; los que no se indican se envían bien."""

    def __init__(self, resultados: dict[str, ResultadoEnvio] | None = None):
        self._resultados = resultados or {}
        self.mensajes: list[MensajePush] = []

    def enviar(self, mensaje):
        self.mensajes.append(mensaje)
        return self._resultados.get(mensaje.token, ResultadoEnvio(EstadoEnvio.ENVIADA))


@pytest.fixture
def usuarios():
    return UsuariosFalso(ids=[10, 11])


@pytest.fixture
def bandeja():
    return BandejaFalsa()


@pytest.fixture
def dispositivos():
    return DispositivosFalso()
