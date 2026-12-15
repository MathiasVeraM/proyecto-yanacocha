from types import SimpleNamespace

import pytest
from firebase_admin import exceptions, messaging

from src.eventos.catalogo import Prioridad
from src.push import fcm
from src.push.fcm import CANAL_ALTA, CANAL_NORMAL, EnviadorFcm
from src.servicio.puertos import EstadoEnvio, MensajePush


def mensaje(prioridad=Prioridad.NORMAL) -> MensajePush:
    return MensajePush("tok", "Título", "Cuerpo", prioridad, {"id_animal": "1"})


def test_prioridad_alta_usa_prioridad_high_y_canal_critico():
    construido = EnviadorFcm._construir(mensaje(Prioridad.ALTA))
    assert construido.android.priority == "high"
    assert construido.android.notification.channel_id == CANAL_ALTA


def test_prioridad_normal_usa_canal_general():
    construido = EnviadorFcm._construir(mensaje(Prioridad.NORMAL))
    assert construido.android.priority == "normal"
    assert construido.android.notification.channel_id == CANAL_NORMAL


def test_el_mensaje_lleva_titulo_cuerpo_token_y_datos():
    construido = EnviadorFcm._construir(mensaje())
    assert construido.token == "tok"
    assert construido.notification.title == "Título"
    assert construido.notification.body == "Cuerpo"
    assert construido.data == {"id_animal": "1"}


def test_envio_correcto(monkeypatch):
    monkeypatch.setattr(fcm.messaging, "send", lambda *_args, **_kwargs: "projects/x/messages/1")
    assert EnviadorFcm(app=None).enviar(mensaje()).estado is EstadoEnvio.ENVIADA


@pytest.mark.parametrize("excepcion", [messaging.UnregisteredError, messaging.SenderIdMismatchError])
def test_token_que_fcm_rechaza_se_marca_invalido(monkeypatch, excepcion):
    def falla(*_args, **_kwargs):
        raise excepcion("token no registrado")

    monkeypatch.setattr(fcm.messaging, "send", falla)
    resultado = EnviadorFcm(app=None).enviar(mensaje())
    assert resultado.estado is EstadoEnvio.TOKEN_INVALIDO
    assert "token no registrado" in resultado.error


@pytest.mark.parametrize("excepcion", [exceptions.UnavailableError("sin servicio"), ValueError("argumento inválido")])
def test_otros_errores_son_envio_fallido_sin_lanzar_excepcion(monkeypatch, excepcion):
    def falla(*_args, **_kwargs):
        raise excepcion

    monkeypatch.setattr(fcm.messaging, "send", falla)
    resultado = EnviadorFcm(app=None).enviar(mensaje())
    assert resultado.estado is EstadoEnvio.FALLIDA
    assert resultado.error


def test_crear_enviador_fcm_inicializa_firebase_con_la_credencial(monkeypatch):
    credencial = object()
    app = SimpleNamespace(project_id="proyecto-test")
    credenciales_inicializadas = []

    monkeypatch.setattr(fcm.credentials, "Certificate", lambda ruta: credencial if ruta == "firebase.json" else None)

    def inicializar_app(cred):
        credenciales_inicializadas.append(cred)
        return app

    monkeypatch.setattr(fcm.firebase_admin, "initialize_app", inicializar_app)

    enviador = fcm.crear_enviador_fcm("firebase.json")

    assert credenciales_inicializadas == [credencial]
    assert enviador._app is app
