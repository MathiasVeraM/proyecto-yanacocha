"""DatosRepository: qué datos de gestión animal y actividades entran al cálculo y en qué ventanas."""
from datetime import time, timedelta
from decimal import Decimal

from src.repositorios.datos_repo import DatosRepository
from tests.conftest import (
    AHORA,
    HOY,
    ID_ANIMAL,
    crear_actividad,
    crear_animal,
    crear_diagnostico,
    crear_observacion,
    crear_tratamiento,
)


def _datos(db, id_animal=ID_ANIMAL):
    return DatosRepository.datos_bienestar(db, DatosRepository.obtener_animal(db, id_animal), AHORA)


def test_sin_registros_no_hay_datos(db):
    datos = _datos(db)
    assert datos.total_diagnosticos == 0
    assert datos.tomas.programadas == 0
    assert datos.limpiezas.programadas == 0
    assert datos.peso_actual is None
    assert datos.hubo_seguimiento is False
    assert datos.observaciones == ()
    assert datos.evalua_enriquecimientos is True
    assert datos.juvenil is False


def test_signos_toma_el_ultimo_valor_de_cada_campo(db):
    crear_diagnostico(db, dias_atras=10, hidratacion="normal", mucosas="palidas", condicion_corporal=2, peso_kg=Decimal("20"))
    crear_diagnostico(db, dias_atras=2, hidratacion="deshidratacion_leve", actitud="alerta", peso_kg=Decimal("19"))

    datos = _datos(db)

    assert datos.signos.hidratacion == "deshidratacion_leve"
    assert datos.signos.mucosas == "palidas"
    assert datos.signos.condicion_corporal == 2
    assert datos.signos.actitud == "alerta"
    assert (datos.peso_actual, datos.peso_anterior) == (Decimal("19"), Decimal("20"))
    assert datos.total_diagnosticos == 2


def test_signos_y_criticos_fuera_de_los_30_dias_no_cuentan(db):
    crear_diagnostico(db, dias_atras=40, es_critico=True, mucosas="cianoticas", peso_kg=Decimal("20"))
    crear_diagnostico(db, dias_atras=35, peso_kg=Decimal("21"))

    datos = _datos(db)

    assert datos.total_diagnosticos == 2
    assert datos.diagnosticos_criticos == 0
    assert datos.signos.mucosas is None
    # El peso más reciente tiene más de 30 días: no se compara
    assert datos.peso_actual is None


def test_tratamientos_vigentes(db):
    id_diagnostico = crear_diagnostico(db, dias_atras=3, es_critico=True)
    crear_tratamiento(db, id_diagnostico)
    crear_tratamiento(db, id_diagnostico, fin=HOY - timedelta(days=1))
    crear_tratamiento(db, id_diagnostico, estado="finalizado")
    crear_tratamiento(db, id_diagnostico, inicio=HOY + timedelta(days=2))

    datos = _datos(db)

    assert datos.diagnosticos_criticos == 1
    assert datos.tratamientos_en_curso == 1


def test_cumplimiento_cuenta_solo_las_que_ya_debian_hacerse(db):
    crear_actividad(db, "alimentacion", dias_atras=1, completada=True)
    crear_actividad(db, "alimentacion", dias_atras=2, completada=False)
    # Hoy: a las 8:00 ya debía hacerse (ahora son las 10:00); a las 16:00 todavía no
    crear_actividad(db, "alimentacion", dias_atras=0, completada=False, hora=time(8, 0))
    crear_actividad(db, "alimentacion", dias_atras=0, completada=False, hora=time(16, 0))
    # Completada antes de su hora: sí cuenta
    crear_actividad(db, "alimentacion", dias_atras=0, completada=True, hora=time(18, 0))
    # Fuera de la ventana de 7 días
    crear_actividad(db, "alimentacion", dias_atras=7, completada=False)

    tomas = _datos(db).tomas

    assert (tomas.programadas, tomas.completadas) == (4, 2)


def test_limpiezas_del_recinto_y_enriquecimientos(db):
    crear_actividad(db, "limpieza", dias_atras=1, completada=True)
    crear_actividad(db, "limpieza", dias_atras=13, completada=False)
    crear_actividad(db, "limpieza", dias_atras=14, completada=False)
    crear_actividad(db, "enriquecimiento", dias_atras=3, completada=True)
    crear_actividad(db, "enriquecimiento", dias_atras=4, completada=False)

    datos = _datos(db)

    assert (datos.limpiezas.programadas, datos.limpiezas.completadas) == (2, 1)
    assert datos.enriquecimientos == 1
    assert datos.hubo_seguimiento is True


def test_observaciones_del_animal_y_de_recinto_en_su_recinto(db):
    propia = crear_actividad(db, "enriquecimiento", completada=False)
    limpieza = crear_actividad(db, "limpieza", completada=False)
    crear_observacion(db, propia, "comportamiento", "medio")
    crear_observacion(db, limpieza, "recinto", "alto")
    # En una limpieza solo cuentan las de recinto
    crear_observacion(db, limpieza, "estado_fisico", "alto")
    crear_observacion(db, propia, "estado_fisico", "bajo", dias_atras=31)

    datos = _datos(db)

    assert sorted((o.categoria, o.severidad) for o in datos.observaciones) == [("comportamiento", "medio"), ("recinto", "alto")]
    assert datos.hubo_seguimiento is True


def test_juvenil_y_recien_llegado(db):
    crear_animal(db, 102, edad_anios=0, dias_en_centro=5)

    datos = _datos(db, 102)

    assert datos.juvenil is True
    assert datos.evalua_enriquecimientos is False


def test_animales_en_centro_y_afectados(db):
    crear_animal(db, 102, estado="en_tratamiento")
    crear_animal(db, 103, estado="liberado")
    crear_animal(db, 104, id_recinto=None)
    limpieza = crear_actividad(db, "limpieza")
    propia = crear_actividad(db, "alimentacion", id_animal=104)

    assert DatosRepository.ids_en_centro(db) == [ID_ANIMAL, 102, 104]
    assert DatosRepository.ids_afectados_por_actividad(db, limpieza) == [ID_ANIMAL, 102]
    assert DatosRepository.ids_afectados_por_actividad(db, propia) == [104]
    assert DatosRepository.ids_afectados_por_actividad(db, 999999) == []
    assert DatosRepository.esta_en_centro(None) is False
