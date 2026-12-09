import importlib
from unittest.mock import MagicMock

import pytest

from src import config, main
from src.consumidor.latido import Latido
from src.push.desactivado import EnviadorDesactivado
from src.servicio.puertos import EstadoEnvio, MensajePush
from src.eventos.catalogo import Prioridad


def test_latido_crea_la_carpeta_y_el_archivo(tmp_path):
    ruta = tmp_path / "carpeta" / "latido"
    Latido(str(ruta)).tocar()
    assert ruta.is_file()


def test_enviador_desactivado_informa_que_no_hay_credenciales():
    mensaje = MensajePush(token="t", titulo="a", cuerpo="b", datos={}, prioridad=Prioridad.NORMAL)
    resultado = EnviadorDesactivado().enviar(mensaje)
    assert resultado.estado is EstadoEnvio.FALLIDA
    assert "FIREBASE_CREDENTIALS_FILE" in resultado.error


def test_sin_credenciales_se_usa_el_enviador_desactivado(monkeypatch):
    monkeypatch.setattr(main.config, "FIREBASE_CREDENTIALS_FILE", None)
    assert isinstance(main.crear_enviador(), EnviadorDesactivado)


def test_con_credenciales_se_crea_el_enviador_fcm(monkeypatch):
    monkeypatch.setattr(main.config, "FIREBASE_CREDENTIALS_FILE", "/run/secretos/firebase.json")
    crear = MagicMock(return_value="fcm")
    monkeypatch.setattr(main, "crear_enviador_fcm", crear)
    assert main.crear_enviador() == "fcm"
    crear.assert_called_once_with("/run/secretos/firebase.json")


def test_main_conecta_las_piezas_y_ejecuta_el_consumidor(monkeypatch):
    monkeypatch.setattr(main, "crear_engine", MagicMock())
    monkeypatch.setattr(main, "crear_enviador", MagicMock())
    consumidor = MagicMock()
    clase = MagicMock(return_value=consumidor)
    monkeypatch.setattr(main, "ConsumidorRabbitMQ", clase)
    senales = {}
    monkeypatch.setattr(main.signal, "signal", lambda senal, manejador: senales.update({senal: manejador}))

    main.main()

    consumidor.ejecutar.assert_called_once()
    assert clase.call_args.kwargs["url"] == config.RABBITMQ_URL
    # Las señales de apagado detienen el consumidor
    senales[main.signal.SIGTERM](main.signal.SIGTERM, None)
    consumidor.detener.assert_called_once()


def test_config_exige_las_variables_obligatorias(monkeypatch):
    monkeypatch.delenv("DATABASE_URL")
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_a, **_k: False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        importlib.reload(config)
    monkeypatch.undo()
    importlib.reload(config)


def test_config_lee_los_valores_opcionales(monkeypatch):
    monkeypatch.setenv("WORKER_PREFETCH", "3")
    monkeypatch.setenv("FIREBASE_CREDENTIALS_FILE", "")
    recargada = importlib.reload(config)
    assert recargada.PREFETCH == 3
    assert recargada.FIREBASE_CREDENTIALS_FILE is None
    assert recargada.RUTA_LATIDO == "/run/worker/latido"
    monkeypatch.undo()
    importlib.reload(config)
