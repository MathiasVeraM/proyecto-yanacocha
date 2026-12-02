from conftest import DispositivosFalso, EnviadorFalso, EnviosFalso, UsuariosFalso, crear_evento

from src.eventos.catalogo import Prioridad, Rol, TipoEvento
from src.servicio.procesar_evento import ProcesadorEventos
from src.servicio.puertos import EnvioPendiente, EstadoEnvio, ResultadoEnvio


def crear_procesador(usuarios, bandeja, envios=None, dispositivos=None, enviador=None):
    return ProcesadorEventos(
        usuarios=usuarios,
        bandeja=bandeja,
        envios=envios or EnviosFalso(),
        dispositivos=dispositivos or DispositivosFalso(),
        enviador=enviador or EnviadorFalso(),
    )


def test_consulta_los_usuarios_de_los_roles_del_evento(usuarios, bandeja):
    crear_procesador(usuarios, bandeja).procesar(crear_evento(TipoEvento.OBSERVACION_ALERTA))
    assert usuarios.roles_consultados == {Rol.VETERINARIA, Rol.MANEJO_ANIMAL}


def test_guarda_la_bandeja_con_la_prioridad_del_evento(usuarios, bandeja):
    evento = crear_evento(TipoEvento.ANIMAL_FALLECIDO)
    crear_procesador(usuarios, bandeja).procesar(evento)
    assert bandeja.guardados == [(evento, Prioridad.ALTA, [10, 11])]


def test_sin_destinatarios_no_guarda_ni_envia(bandeja):
    enviador = EnviadorFalso()
    envios = EnviosFalso([EnvioPendiente(1, 1, "tok")])
    crear_procesador(UsuariosFalso([]), bandeja, envios=envios, enviador=enviador).procesar(crear_evento())
    assert bandeja.guardados == []
    assert enviador.mensajes == []


def test_envia_el_push_a_cada_dispositivo_pendiente_y_lo_registra(usuarios, bandeja):
    envios = EnviosFalso([EnvioPendiente(1, 100, "tok-a"), EnvioPendiente(2, 200, "tok-b")])
    enviador = EnviadorFalso()
    evento = crear_evento(TipoEvento.ANIMAL_INGRESADO, datos={"id_animal": 5})

    crear_procesador(usuarios, bandeja, envios=envios, enviador=enviador).procesar(evento)

    assert [m.token for m in enviador.mensajes] == ["tok-a", "tok-b"]
    primero = enviador.mensajes[0]
    assert primero.titulo == evento.titulo
    assert primero.cuerpo == evento.cuerpo
    assert primero.prioridad is Prioridad.ALTA
    # FCM solo acepta texto en los datos
    assert primero.datos == {
        "id_animal": "5",
        "tipo": "animal.ingresado",
        "prioridad": "alta",
        "id_notificacion": "1",
    }
    assert [(n, d, r.estado) for n, d, r in envios.registrados] == [
        (1, 100, EstadoEnvio.ENVIADA),
        (2, 200, EstadoEnvio.ENVIADA),
    ]


def test_un_token_invalido_desactiva_el_dispositivo(usuarios, bandeja, dispositivos):
    envios = EnviosFalso([EnvioPendiente(1, 100, "tok-malo"), EnvioPendiente(2, 200, "tok-bueno")])
    enviador = EnviadorFalso({"tok-malo": ResultadoEnvio(EstadoEnvio.TOKEN_INVALIDO, "UNREGISTERED")})

    crear_procesador(usuarios, bandeja, envios=envios, dispositivos=dispositivos, enviador=enviador).procesar(
        crear_evento()
    )

    assert dispositivos.desactivados == [100]
    # El otro dispositivo igual recibe su push
    assert len(enviador.mensajes) == 2


def test_un_fallo_de_envio_se_registra_y_no_desactiva_el_dispositivo(usuarios, bandeja, dispositivos):
    envios = EnviosFalso([EnvioPendiente(1, 100, "tok")])
    enviador = EnviadorFalso({"tok": ResultadoEnvio(EstadoEnvio.FALLIDA, "UNAVAILABLE")})

    crear_procesador(usuarios, bandeja, envios=envios, dispositivos=dispositivos, enviador=enviador).procesar(
        crear_evento()
    )

    assert dispositivos.desactivados == []
    assert envios.registrados[0][2] == ResultadoEnvio(EstadoEnvio.FALLIDA, "UNAVAILABLE")
