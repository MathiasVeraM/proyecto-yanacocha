import json
from uuid import uuid4

import pytest

from src.eventos.catalogo import TipoEvento
from src.eventos.evento import LIMITE_TITULO, Evento, EventoInvalido


def mensaje(**cambios) -> bytes:
    datos = {
        "id_evento": str(uuid4()),
        "tipo": "animal.fallecido",
        "version": 1,
        "ocurrido_en": "2026-12-02T14:30:00-05:00",
        "titulo": "Deceso de un ejemplar",
        "cuerpo": "Falleció el ejemplar YC-2026-0007.",
        "datos": {"id_animal": 7},
    }
    datos.update(cambios)
    return json.dumps({k: v for k, v in datos.items() if v is not None}).encode()


def test_lee_un_evento_valido():
    id_evento = uuid4()
    evento = Evento.desde_bytes(mensaje(id_evento=str(id_evento)))
    assert evento.id_evento == id_evento
    assert evento.tipo is TipoEvento.ANIMAL_FALLECIDO
    assert evento.titulo == "Deceso de un ejemplar"
    assert evento.datos == {"id_animal": 7}


def test_datos_es_opcional():
    assert Evento.desde_bytes(mensaje(datos=None)).datos == {}


def test_recorta_un_titulo_demasiado_largo():
    evento = Evento.desde_bytes(mensaje(titulo="x" * 400))
    assert len(evento.titulo) == LIMITE_TITULO


@pytest.mark.parametrize(
    "contenido",
    [
        b"esto no es json",
        b"\xff\xfe",
        b"[1, 2]",
        mensaje(id_evento="no-es-uuid"),
        mensaje(id_evento=None),
        mensaje(tipo="animal.volador"),
        mensaje(tipo=None),
        mensaje(version=2),
        mensaje(version=None),
        mensaje(titulo="   "),
        mensaje(titulo=None),
        mensaje(cuerpo=None),
        mensaje(cuerpo=123),
        mensaje(datos=[1]),
    ],
)
def test_rechaza_mensajes_que_no_cumplen_el_contrato(contenido):
    with pytest.raises(EventoInvalido):
        Evento.desde_bytes(contenido)
