import pytest

from src.eventos.catalogo import REGLAS, Prioridad, Rol, TipoEvento


def test_todos_los_tipos_tienen_regla():
    assert set(REGLAS) == set(TipoEvento)


@pytest.mark.parametrize(
    "tipo, roles",
    [
        (TipoEvento.ANIMAL_INGRESADO, {Rol.ADMIN, Rol.VETERINARIA, Rol.MANEJO_ANIMAL}),
        (TipoEvento.ANIMAL_FALLECIDO, {Rol.ADMIN, Rol.VETERINARIA, Rol.MANEJO_ANIMAL}),
        (TipoEvento.DIAGNOSTICO_CRITICO, {Rol.ADMIN, Rol.VETERINARIA}),
        (TipoEvento.OBSERVACION_REGISTRADA, {Rol.ADMIN, Rol.MANEJO_ANIMAL}),
        (TipoEvento.OBSERVACION_ALERTA, {Rol.VETERINARIA, Rol.MANEJO_ANIMAL}),
        (TipoEvento.DONACION_INGRESADA, {Rol.ADMIN}),
    ],
)
def test_cada_evento_llega_solo_a_sus_roles(tipo, roles):
    # CA-02: los roles que no son del área no reciben nada
    assert REGLAS[tipo].roles == roles


def test_la_alerta_de_observacion_llega_a_veterinaria_y_manejo_animal():
    # CA-05
    assert REGLAS[TipoEvento.OBSERVACION_ALERTA].roles == {Rol.VETERINARIA, Rol.MANEJO_ANIMAL}


def test_el_voluntario_no_recibe_ninguna_notificacion():
    assert all(Rol.VOLUNTARIO not in regla.roles for regla in REGLAS.values())


def test_solo_ingreso_y_deceso_tienen_prioridad_alta():
    # CA-04
    altas = {tipo for tipo, regla in REGLAS.items() if regla.prioridad is Prioridad.ALTA}
    assert altas == {TipoEvento.ANIMAL_INGRESADO, TipoEvento.ANIMAL_FALLECIDO}
