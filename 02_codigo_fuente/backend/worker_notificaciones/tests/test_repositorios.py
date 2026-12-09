import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4
from zoneinfo import ZoneInfo

from src.eventos.catalogo import Prioridad, Rol
from src.repositorios import conexion
from src.repositorios.bandeja import BandejaSql
from src.repositorios.dispositivos import DispositivosSql
from src.repositorios.envios import EnviosSql
from src.repositorios.usuarios import UsuariosSql
from src.servicio.puertos import EnvioPendiente, EstadoEnvio, ResultadoEnvio
from tests.conftest import crear_evento


def engine_falso(filas=None):
    """Engine de SQLAlchemy falso: devuelve `filas` al consultar y guarda cada ejecución en `conexion.execute`."""
    conexion_falsa = MagicMock()
    conexion_falsa.execute.return_value = filas or []
    contexto = MagicMock()
    contexto.__enter__.return_value = conexion_falsa
    engine = MagicMock()
    engine.connect.return_value = contexto
    engine.begin.return_value = contexto
    return engine, conexion_falsa


def test_crear_engine_configura_el_pool_y_los_keepalives(monkeypatch):
    llamadas = {}
    monkeypatch.setattr(conexion, "create_engine", lambda url, **opciones: llamadas.update(url=url, **opciones) or "engine")
    assert conexion.crear_engine("postgresql+psycopg://x") == "engine"
    assert llamadas["url"] == "postgresql+psycopg://x"
    assert llamadas["pool_pre_ping"] is True
    assert llamadas["pool_recycle"] == 280
    assert llamadas["connect_args"]["keepalives"] == 1


def test_usuarios_devuelve_los_ids_de_los_usuarios_activos_de_los_roles():
    engine, cnx = engine_falso([SimpleNamespace(id_usuario=4), SimpleNamespace(id_usuario=9)])
    ids = UsuariosSql(engine).ids_activos_por_rol([Rol.ADMIN])
    assert ids == [4, 9]
    assert cnx.execute.call_args.args[1] == {"roles": [int(Rol.ADMIN)]}


def test_bandeja_inserta_una_fila_por_usuario_con_hora_local_sin_zona():
    engine, cnx = engine_falso()
    zona = ZoneInfo("America/Guayaquil")
    evento = crear_evento(datos={"id_animal": 7})
    BandejaSql(engine, zona).guardar(evento, Prioridad.ALTA, [10, 11])
    filas = cnx.execute.call_args.args[1]
    assert [fila["id_usuario"] for fila in filas] == [10, 11]
    assert filas[0]["id_evento"] == str(evento.id_evento)
    assert filas[0]["tipo"] == evento.tipo.value
    assert filas[0]["prioridad"] == Prioridad.ALTA.value
    assert json.loads(filas[0]["datos"]) == {"id_animal": 7}
    assert isinstance(filas[0]["fecha_creacion"], datetime)
    assert filas[0]["fecha_creacion"].tzinfo is None


def test_envios_lista_los_pendientes():
    filas = [SimpleNamespace(id_notificacion=1, id_dispositivo=2, token="tok")]
    engine, cnx = engine_falso(filas)
    id_evento = uuid4()
    assert EnviosSql(engine).pendientes(id_evento) == [EnvioPendiente(1, 2, "tok")]
    assert cnx.execute.call_args.args[1] == {"id_evento": str(id_evento)}


def test_envios_registra_el_envio_exitoso():
    engine, cnx = engine_falso()
    EnviosSql(engine).registrar(1, 2, ResultadoEnvio(EstadoEnvio.ENVIADA))
    assert cnx.execute.call_args.args[1] == {
        "id_notificacion": 1,
        "id_dispositivo": 2,
        "estado": "enviada",
        "error": None,
    }


def test_envios_registra_un_token_invalido_como_fallido():
    engine, cnx = engine_falso()
    EnviosSql(engine).registrar(1, 2, ResultadoEnvio(EstadoEnvio.TOKEN_INVALIDO, "no registrado"))
    parametros = cnx.execute.call_args.args[1]
    assert parametros["estado"] == EstadoEnvio.FALLIDA.value
    assert parametros["error"] == "no registrado"


def test_dispositivos_desactiva_el_dispositivo_indicado():
    engine, cnx = engine_falso()
    DispositivosSql(engine).desactivar(5)
    assert cnx.execute.call_args.args[1] == {"id": 5}
