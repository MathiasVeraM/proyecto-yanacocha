"""Motor del índice (src/logica_negocio/calculo.py): reglas comprobables a mano (CA-02)."""
from datetime import date
from decimal import Decimal

import pytest

from src.logica_negocio import calculo as m
from src.logica_negocio.calculo import Cumplimiento, DatosBienestar, Observacion, Ponderaciones, Signos

PESOS_INICIALES = Ponderaciones(nutricion=25, ambiente=15, salud=35, comportamiento=25)
DIA = date(2026, 3, 10)


def _obs(categoria, severidad, dia=1):
    return Observacion(categoria, severidad, date(2026, 3, dia))


def datos_ejemplo(**cambios) -> DatosBienestar:
    """El ejemplo del criterio CA-02: cada número se puede seguir en una hoja de cálculo."""
    base = dict(
        total_diagnosticos=3,
        diagnosticos_criticos=1,
        tratamientos_en_curso=1,
        signos=Signos(
            hidratacion="deshidratacion_leve",
            mucosas="rosadas",
            tiempo_llenado_capilar_s=Decimal("3.0"),
            condicion_corporal=3,
            actitud="alerta",
        ),
        peso_actual=Decimal("113.3"),
        peso_anterior=Decimal("120.5"),
        tomas=Cumplimiento(programadas=21, completadas=17),
        limpiezas=Cumplimiento(programadas=14, completadas=12),
        enriquecimientos=2,
        hubo_seguimiento=True,
        observaciones=(
            _obs("recinto", "bajo", 2),
            _obs("estado_fisico", "alto", 3),
            _obs("estado_fisico", "medio", 4),
            _obs("estado_fisico", "bajo", 5),
            _obs("comportamiento", "medio", 6),
            _obs("comportamiento", "bajo", 7),
        ),
    )
    base.update(cambios)
    return DatosBienestar(**base)


def _puntos(resultado):
    return {i.clave: i.puntos for i in resultado.indicadores}


def test_ejemplo_del_criterio_ca_02():
    resultado = m.calcular(datos_ejemplo(), PESOS_INICIALES)

    assert _puntos(resultado) == {
        "condicion_corporal": 100,
        "tomas": 81,
        "peso": 60,
        "observaciones_recinto": 95,
        "limpiezas": 86,
        "estado_clinico": 40,
        "signos": 77,
        "observaciones_estado_fisico": 50,
        "actitud": 100,
        "observaciones_comportamiento": 80,
        "enriquecimientos": 50,
    }
    assert resultado.puntajes == {
        "nutricion": Decimal("80.33"),
        "ambiente": Decimal("90.50"),
        "salud": Decimal("55.67"),
        "comportamiento": Decimal("76.67"),
    }
    # (25×80,33 + 15×90,50 + 35×55,67 + 25×76,67) / 100 = 72,3095 → 72,31
    assert resultado.indice == Decimal("72.31")
    assert resultado.estado == m.ACEPTABLE
    assert resultado.bandera_roja is False
    assert resultado.indicadores_con_datos == 11
    assert resultado.indicadores_total == 11


def test_textos_del_desglose_en_espanol():
    datos = {i.clave: i.dato for i in m.calcular(datos_ejemplo(), PESOS_INICIALES).indicadores}

    assert datos["tomas"] == "17 de 21 cumplidas"
    assert datos["peso"] == "-6,0 % (120,50 → 113,30 kg)"
    assert datos["observaciones_estado_fisico"] == "1 alta, 1 media, 1 baja"
    assert datos["observaciones_comportamiento"] == "1 media, 1 baja"
    assert datos["estado_clinico"] == "1 diagnóstico crítico, 1 tratamiento en curso"
    assert datos["signos"] == "deshidratación leve, mucosas rosadas, llenado capilar 3,0 s"
    assert datos["enriquecimientos"] == "2 de 4"
    assert datos["condicion_corporal"] == "3 de 5"


def test_sin_diagnosticos_no_hay_indice():
    resultado = m.calcular(datos_ejemplo(total_diagnosticos=0, diagnosticos_criticos=0), PESOS_INICIALES)

    assert resultado.indice is None
    assert resultado.estado == m.SIN_DATOS


def test_el_peso_de_un_dominio_sin_datos_se_reparte():
    datos = DatosBienestar(
        total_diagnosticos=1,
        signos=Signos(condicion_corporal=3, actitud="alerta"),
        tomas=Cumplimiento(10, 5),
        evalua_enriquecimientos=False,
    )
    resultado = m.calcular(datos, PESOS_INICIALES)

    # Ambiente no tiene ningún indicador: su 15 % se reparte entre los otros tres
    assert resultado.puntajes["ambiente"] is None
    assert resultado.puntajes == {"nutricion": Decimal("75.00"), "ambiente": None, "salud": Decimal("100.00"), "comportamiento": Decimal("100.00")}
    # (25×75 + 35×100 + 25×100) / 85 = 92,647 → 92,65
    assert resultado.indice == Decimal("92.65")
    assert resultado.estado == m.BUENO
    assert resultado.indicadores_con_datos == 4


def test_bandera_roja_limita_el_estado_a_en_riesgo():
    datos = datos_ejemplo(
        diagnosticos_criticos=0,
        tratamientos_en_curso=0,
        tomas=Cumplimiento(21, 21),
        limpiezas=Cumplimiento(14, 14),
        observaciones=(),
        enriquecimientos=4,
        signos=Signos(condicion_corporal=3, actitud="estuporoso"),
        peso_actual=None,
    )
    resultado = m.calcular(datos, Ponderaciones(nutricion=40, ambiente=30, salud=20, comportamiento=10))

    # Comportamiento = (0 + 100 + 100) / 3 = 66,67: no hay bandera. Con dos indicadores en 0 sí la hay.
    assert resultado.bandera_roja is False
    datos_malos = datos_ejemplo(
        diagnosticos_criticos=0,
        tratamientos_en_curso=0,
        tomas=Cumplimiento(21, 21),
        limpiezas=Cumplimiento(14, 14),
        enriquecimientos=0,
        observaciones=(),
        signos=Signos(condicion_corporal=3, actitud="estuporoso"),
        peso_actual=None,
    )
    malo = m.calcular(datos_malos, Ponderaciones(nutricion=40, ambiente=30, salud=20, comportamiento=10))
    assert malo.puntajes["comportamiento"] == Decimal("33.33")
    assert malo.bandera_roja is True
    assert malo.indice >= 80
    assert malo.estado == m.EN_RIESGO


@pytest.mark.parametrize(
    ("indice", "estado"),
    [("100", m.BUENO), ("79.5", m.BUENO), ("79.49", m.ACEPTABLE), ("60", m.ACEPTABLE), ("59.49", m.EN_RIESGO),
     ("40", m.EN_RIESGO), ("39.49", m.CRITICO), ("0", m.CRITICO)],
)
def test_estado_por_indice_redondeado(indice, estado):
    assert m.estado_por_indice(Decimal(indice)) == estado


def test_una_observacion_por_categoria_y_dia_la_mas_severa():
    observaciones = (
        Observacion("recinto", "bajo", DIA),
        Observacion("recinto", "alto", DIA),
        Observacion("recinto", "medio", DIA),
        Observacion("comportamiento", "alto", DIA),
    )
    assert m.puntos_observaciones(observaciones, "recinto") == (70, {"alto": 1})


def test_las_observaciones_no_bajan_de_cero():
    observaciones = tuple(Observacion("recinto", "alto", date(2026, 3, d)) for d in range(1, 6))
    assert m.puntos_observaciones(observaciones, "recinto")[0] == 0


def test_sin_seguimiento_ni_observaciones_el_indicador_no_cuenta():
    resultado = m.calcular(DatosBienestar(total_diagnosticos=1), PESOS_INICIALES)
    assert _puntos(resultado)["observaciones_recinto"] is None
    assert next(i for i in resultado.indicadores if i.clave == "observaciones_recinto").dato is None


def test_con_seguimiento_y_sin_observaciones_vale_100():
    resultado = m.calcular(DatosBienestar(total_diagnosticos=1, hubo_seguimiento=True), PESOS_INICIALES)
    indicador = next(i for i in resultado.indicadores if i.clave == "observaciones_recinto")
    assert (indicador.puntos, indicador.dato) == (100, "ninguna")


@pytest.mark.parametrize(
    ("actual", "anterior", "juvenil", "puntos"),
    [
        ("100", "100", False, 100),
        ("95", "100", False, 100),
        ("94", "100", False, 60),
        ("90", "100", False, 60),
        ("89", "100", False, 20),
        ("110", "100", False, 100),
        ("111", "100", False, 70),
        ("130", "100", True, 100),
    ],
)
def test_puntos_peso(actual, anterior, juvenil, puntos):
    assert m.puntos_peso(Decimal(actual), Decimal(anterior), juvenil)[0] == puntos


def test_peso_anterior_cero_no_cuenta():
    resultado = m.calcular(
        DatosBienestar(total_diagnosticos=1, peso_actual=Decimal(5), peso_anterior=Decimal(0)), PESOS_INICIALES
    )
    assert _puntos(resultado)["peso"] is None


def test_subida_de_peso_con_signo_mas():
    resultado = m.calcular(
        DatosBienestar(total_diagnosticos=1, peso_actual=Decimal("10.5"), peso_anterior=Decimal(10)), PESOS_INICIALES
    )
    assert next(i for i in resultado.indicadores if i.clave == "peso").dato == "+5,0 % (10,00 → 10,50 kg)"


@pytest.mark.parametrize(("segundos", "puntos"), [("1.5", 100), ("2", 100), ("2.5", 60), ("3", 60), ("3.1", 20)])
def test_puntos_llenado_capilar(segundos, puntos):
    assert m.puntos_llenado_capilar(Decimal(segundos)) == puntos


def test_estado_clinico_no_baja_de_cero_y_usa_plural():
    resultado = m.calcular(
        DatosBienestar(total_diagnosticos=4, diagnosticos_criticos=2, tratamientos_en_curso=2), PESOS_INICIALES
    )
    indicador = next(i for i in resultado.indicadores if i.clave == "estado_clinico")
    assert indicador.puntos == 0
    assert indicador.dato == "2 diagnósticos críticos, 2 tratamientos en curso"


def test_enriquecimientos_de_un_animal_recien_llegado():
    sin_evaluar = DatosBienestar(total_diagnosticos=1, evalua_enriquecimientos=False)
    con_uno = DatosBienestar(total_diagnosticos=1, evalua_enriquecimientos=False, enriquecimientos=1)
    muchos = DatosBienestar(total_diagnosticos=1, enriquecimientos=9)

    assert _puntos(m.calcular(sin_evaluar, PESOS_INICIALES))["enriquecimientos"] is None
    assert _puntos(m.calcular(con_uno, PESOS_INICIALES))["enriquecimientos"] == 25
    assert _puntos(m.calcular(muchos, PESOS_INICIALES))["enriquecimientos"] == 100


def test_signos_con_valores_desconocidos_no_cuentan():
    resultado = m.calcular(
        DatosBienestar(total_diagnosticos=1, signos=Signos(hidratacion="otra", mucosas="raras", condicion_corporal=9, actitud="x")),
        PESOS_INICIALES,
    )
    puntos = _puntos(resultado)
    assert puntos["signos"] is None
    assert puntos["condicion_corporal"] is None
    assert puntos["actitud"] is None


def test_redondeo_comercial():
    assert m.redondear(Decimal("72.305"), 2) == Decimal("72.31")
    assert m.redondear(Decimal("80.5")) == Decimal("81")


def test_todas_las_ponderaciones_en_cero_para_los_dominios_con_datos():
    datos = DatosBienestar(total_diagnosticos=1)
    resultado = m.calcular(datos, Ponderaciones(nutricion=50, ambiente=50, salud=0, comportamiento=0))
    assert resultado.indice is None
    assert resultado.estado == m.SIN_DATOS
