"""Cálculo del índice de bienestar (HU-13). Funciones puras: no consultan la base ni la hora.

Modelo de los Cinco Dominios: los dominios 1 a 4 (nutrición, ambiente, salud y comportamiento) se
puntúan de 0 a 100 con los datos del sistema; el dominio 5 (estado mental) no se mide directamente:
es el resultado, el índice y su Estado de Bienestar.

Reglas, en orden (se pueden comprobar a mano, CA-02):
1. Cada indicador vale de 0 a 100 puntos, redondeado a entero. Sin datos, no se cuenta.
2. Cada dominio es el promedio de sus indicadores con datos (2 decimales). Sin indicadores, no se cuenta.
3. El índice es el promedio de los dominios ponderado con la versión vigente de las ponderaciones;
   el peso de un dominio sin datos se reparte entre los demás (2 decimales).
4. Estado según el índice redondeado: 80-100 bueno, 60-79 aceptable, 40-59 en riesgo, 0-39 crítico.
5. Bandera roja: si un dominio queda por debajo de 40, el estado no pasa de «en riesgo».
6. Sin ningún diagnóstico veterinario registrado no hay índice: estado «sin datos».
"""
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

# ---- Dominios ----
NUTRICION = "nutricion"
AMBIENTE = "ambiente"
SALUD = "salud"
COMPORTAMIENTO = "comportamiento"
DOMINIOS = (NUTRICION, AMBIENTE, SALUD, COMPORTAMIENTO)

# ---- Estados ----
BUENO = "bueno"
ACEPTABLE = "aceptable"
EN_RIESGO = "en_riesgo"
CRITICO = "critico"
SIN_DATOS = "sin_datos"

# ---- Tablas de puntos ----
PUNTOS_CONDICION_CORPORAL = {3: 100, 2: 60, 4: 60, 1: 20, 5: 20}
PUNTOS_HIDRATACION = {
    "normal": 100,
    "deshidratacion_leve": 70,
    "deshidratacion_moderada": 40,
    "deshidratacion_severa": 0,
}
PUNTOS_MUCOSAS = {"rosadas": 100, "congestionadas": 50, "palidas": 30, "ictericas": 20, "cianoticas": 0}
PUNTOS_ACTITUD = {"alerta": 100, "agitado": 50, "deprimido": 40, "estuporoso": 0}
# Lo que resta cada observación (como máximo una por categoría y por día: la más severa)
PENALIZACION_SEVERIDAD = {"bajo": 5, "medio": 15, "alto": 30}
PENALIZACION_DIAGNOSTICO_CRITICO = 40
PENALIZACION_TRATAMIENTO_EN_CURSO = 20
# Enriquecimientos realizados en 14 días para tener 100 puntos
META_ENRIQUECIMIENTOS = 4
# Umbrales del estado (sobre el índice redondeado) y de la bandera roja (sobre cada dominio)
UMBRAL_BUENO = 80
UMBRAL_ACEPTABLE = 60
UMBRAL_EN_RIESGO = 40
UMBRAL_BANDERA_ROJA = 40

# ---- Textos ----
_TEXTO_HIDRATACION = {
    "normal": "hidratación normal",
    "deshidratacion_leve": "deshidratación leve",
    "deshidratacion_moderada": "deshidratación moderada",
    "deshidratacion_severa": "deshidratación severa",
}
_TEXTO_MUCOSAS = {
    "rosadas": "mucosas rosadas",
    "congestionadas": "mucosas congestionadas",
    "palidas": "mucosas pálidas",
    "ictericas": "mucosas ictéricas",
    "cianoticas": "mucosas cianóticas",
}
_TEXTO_SEVERIDAD = {"alto": ("alta", "altas"), "medio": ("media", "medias"), "bajo": ("baja", "bajas")}


@dataclass(frozen=True)
class Observacion:
    categoria: str
    severidad: str
    fecha: date


@dataclass(frozen=True)
class Cumplimiento:
    """Actividades que ya debían hacerse (o que se hicieron) y cuántas se completaron."""

    programadas: int = 0
    completadas: int = 0


@dataclass(frozen=True)
class Signos:
    """El último valor registrado de cada signo en la ventana de 30 días (None si no hay)."""

    hidratacion: str | None = None
    mucosas: str | None = None
    tiempo_llenado_capilar_s: Decimal | None = None
    condicion_corporal: int | None = None
    actitud: str | None = None


@dataclass(frozen=True)
class DatosBienestar:
    """Todo lo que el cálculo necesita de un animal. Lo arma DatosRepository."""

    total_diagnosticos: int = 0
    diagnosticos_criticos: int = 0
    tratamientos_en_curso: int = 0
    signos: Signos = field(default_factory=Signos)
    peso_actual: Decimal | None = None
    peso_anterior: Decimal | None = None
    juvenil: bool = False
    tomas: Cumplimiento = field(default_factory=Cumplimiento)
    limpiezas: Cumplimiento = field(default_factory=Cumplimiento)
    enriquecimientos: int = 0
    # False mientras el animal lleva menos de 14 días en el centro (y no tuvo ninguno)
    evalua_enriquecimientos: bool = True
    # Hubo actividades completadas u observaciones: alguien lo estuvo viendo
    hubo_seguimiento: bool = False
    observaciones: tuple[Observacion, ...] = ()


@dataclass(frozen=True)
class Ponderaciones:
    nutricion: int
    ambiente: int
    salud: int
    comportamiento: int

    def peso(self, dominio: str) -> int:
        return getattr(self, dominio)


@dataclass(frozen=True)
class Indicador:
    dominio: str
    clave: str
    nombre: str
    dato: str | None
    puntos: int | None

    @property
    def con_datos(self) -> bool:
        return self.puntos is not None


@dataclass(frozen=True)
class Resultado:
    indice: Decimal | None
    estado: str
    puntajes: dict[str, Decimal | None]
    bandera_roja: bool
    indicadores: tuple[Indicador, ...]

    @property
    def indicadores_con_datos(self) -> int:
        return sum(1 for indicador in self.indicadores if indicador.con_datos)

    @property
    def indicadores_total(self) -> int:
        return len(self.indicadores)


# ---------- Utilidades ----------

def redondear(valor, decimales: int = 0) -> Decimal:
    """Redondeo comercial (0,5 sube), el mismo que se usa al calcular a mano."""
    paso = Decimal(1).scaleb(-decimales)
    return Decimal(str(valor)).quantize(paso, rounding=ROUND_HALF_UP)


def _entero(valor) -> int:
    return int(redondear(valor))


def _decimal_es(valor: Decimal, decimales: int = 1) -> str:
    return f"{redondear(valor, decimales)}".replace(".", ",")


def _plural(cantidad: int, singular: str, plural: str) -> str:
    return f"{cantidad} {singular if cantidad == 1 else plural}"


def _porcentaje(cumplimiento: Cumplimiento) -> int | None:
    if cumplimiento.programadas == 0:
        return None
    return _entero(Decimal(cumplimiento.completadas) * 100 / Decimal(cumplimiento.programadas))


# ---------- Indicadores ----------

def puntos_observaciones(observaciones, categoria: str) -> tuple[int, dict[str, int]]:
    """100 menos la penalización de cada día (solo la observación más severa de ese día)."""
    peor_por_dia: dict[date, str] = {}
    for observacion in observaciones:
        if observacion.categoria != categoria:
            continue
        actual = peor_por_dia.get(observacion.fecha)
        if actual is None or PENALIZACION_SEVERIDAD[observacion.severidad] > PENALIZACION_SEVERIDAD[actual]:
            peor_por_dia[observacion.fecha] = observacion.severidad
    contadas = Counter(peor_por_dia.values())
    descuento = sum(PENALIZACION_SEVERIDAD[severidad] * cantidad for severidad, cantidad in contadas.items())
    return max(0, 100 - descuento), dict(contadas)


def _texto_observaciones(contadas: dict[str, int]) -> str:
    if not contadas:
        return "ninguna"
    partes = []
    for severidad in ("alto", "medio", "bajo"):
        cantidad = contadas.get(severidad, 0)
        if cantidad:
            singular, plural = _TEXTO_SEVERIDAD[severidad]
            partes.append(f"{cantidad} {singular if cantidad == 1 else plural}")
    return ", ".join(partes)


def _indicador_observaciones(datos: DatosBienestar, dominio: str, categoria: str, nombre: str) -> Indicador:
    hay = datos.hubo_seguimiento or any(o.categoria == categoria for o in datos.observaciones)
    if not hay:
        return Indicador(dominio, f"observaciones_{categoria}", nombre, None, None)
    puntos, contadas = puntos_observaciones(datos.observaciones, categoria)
    return Indicador(dominio, f"observaciones_{categoria}", nombre, _texto_observaciones(contadas), puntos)


def _indicador_cumplimiento(dominio: str, clave: str, nombre: str, cumplimiento: Cumplimiento) -> Indicador:
    puntos = _porcentaje(cumplimiento)
    dato = None if puntos is None else f"{cumplimiento.completadas} de {cumplimiento.programadas} cumplidas"
    return Indicador(dominio, clave, nombre, dato, puntos)


def puntos_peso(actual: Decimal, anterior: Decimal, juvenil: bool) -> tuple[int, Decimal]:
    """Compara los dos últimos pesos del mismo animal. Devuelve (puntos, variación en %)."""
    variacion = (Decimal(str(actual)) - Decimal(str(anterior))) * 100 / Decimal(str(anterior))
    if variacion < -10:
        puntos = 20
    elif variacion < -5:
        puntos = 60
    elif variacion > 10 and not juvenil:
        # Un adulto que sube mucho de peso también es una señal; en un juvenil es lo esperado
        puntos = 70
    else:
        puntos = 100
    return puntos, variacion


def _indicador_peso(datos: DatosBienestar) -> Indicador:
    nombre = "Tendencia de peso"
    if datos.peso_actual is None or datos.peso_anterior is None or Decimal(str(datos.peso_anterior)) <= 0:
        return Indicador(NUTRICION, "peso", nombre, None, None)
    puntos, variacion = puntos_peso(datos.peso_actual, datos.peso_anterior, datos.juvenil)
    signo = "+" if variacion > 0 else ""
    dato = (
        f"{signo}{_decimal_es(variacion)} % "
        f"({_decimal_es(Decimal(str(datos.peso_anterior)), 2)} → {_decimal_es(Decimal(str(datos.peso_actual)), 2)} kg)"
    )
    return Indicador(NUTRICION, "peso", nombre, dato, puntos)


def _indicador_condicion(datos: DatosBienestar) -> Indicador:
    valor = datos.signos.condicion_corporal
    puntos = PUNTOS_CONDICION_CORPORAL.get(valor) if valor is not None else None
    dato = f"{valor} de 5" if puntos is not None else None
    return Indicador(NUTRICION, "condicion_corporal", "Condición corporal", dato, puntos)


def puntos_llenado_capilar(segundos: Decimal) -> int:
    segundos = Decimal(str(segundos))
    if segundos <= 2:
        return 100
    if segundos <= 3:
        return 60
    return 20


def _indicador_signos(datos: DatosBienestar) -> Indicador:
    signos = datos.signos
    puntos, textos = [], []
    if signos.hidratacion in PUNTOS_HIDRATACION:
        puntos.append(PUNTOS_HIDRATACION[signos.hidratacion])
        textos.append(_TEXTO_HIDRATACION[signos.hidratacion])
    if signos.mucosas in PUNTOS_MUCOSAS:
        puntos.append(PUNTOS_MUCOSAS[signos.mucosas])
        textos.append(_TEXTO_MUCOSAS[signos.mucosas])
    if signos.tiempo_llenado_capilar_s is not None:
        puntos.append(puntos_llenado_capilar(signos.tiempo_llenado_capilar_s))
        textos.append(f"llenado capilar {_decimal_es(Decimal(str(signos.tiempo_llenado_capilar_s)))} s")
    if not puntos:
        return Indicador(SALUD, "signos", "Signos clínicos", None, None)
    return Indicador(SALUD, "signos", "Signos clínicos", ", ".join(textos), _entero(Decimal(sum(puntos)) / len(puntos)))


def _indicador_estado_clinico(datos: DatosBienestar) -> Indicador:
    nombre = "Estado clínico"
    if datos.total_diagnosticos == 0:
        return Indicador(SALUD, "estado_clinico", nombre, None, None)
    puntos = max(
        0,
        100
        - PENALIZACION_DIAGNOSTICO_CRITICO * datos.diagnosticos_criticos
        - PENALIZACION_TRATAMIENTO_EN_CURSO * datos.tratamientos_en_curso,
    )
    dato = (
        f"{_plural(datos.diagnosticos_criticos, 'diagnóstico crítico', 'diagnósticos críticos')}, "
        f"{_plural(datos.tratamientos_en_curso, 'tratamiento en curso', 'tratamientos en curso')}"
    )
    return Indicador(SALUD, "estado_clinico", nombre, dato, puntos)


def _indicador_actitud(datos: DatosBienestar) -> Indicador:
    valor = datos.signos.actitud
    puntos = PUNTOS_ACTITUD.get(valor) if valor is not None else None
    return Indicador(COMPORTAMIENTO, "actitud", "Actitud", valor if puntos is not None else None, puntos)


def _indicador_enriquecimientos(datos: DatosBienestar) -> Indicador:
    nombre = "Enriquecimientos (14 días)"
    if not datos.evalua_enriquecimientos and datos.enriquecimientos == 0:
        return Indicador(COMPORTAMIENTO, "enriquecimientos", nombre, None, None)
    puntos = min(100, _entero(Decimal(datos.enriquecimientos) * 100 / META_ENRIQUECIMIENTOS))
    return Indicador(
        COMPORTAMIENTO, "enriquecimientos", nombre, f"{datos.enriquecimientos} de {META_ENRIQUECIMIENTOS}", puntos
    )


def indicadores(datos: DatosBienestar) -> tuple[Indicador, ...]:
    return (
        # Nutrición
        _indicador_condicion(datos),
        _indicador_cumplimiento(NUTRICION, "tomas", "Tomas de alimentación (7 días)", datos.tomas),
        _indicador_peso(datos),
        # Ambiente físico
        _indicador_observaciones(datos, AMBIENTE, "recinto", "Observaciones de recinto (30 días)"),
        _indicador_cumplimiento(AMBIENTE, "limpiezas", "Limpiezas del recinto (14 días)", datos.limpiezas),
        # Salud
        _indicador_estado_clinico(datos),
        _indicador_signos(datos),
        _indicador_observaciones(datos, SALUD, "estado_fisico", "Observaciones de estado físico (30 días)"),
        # Comportamiento
        _indicador_actitud(datos),
        _indicador_observaciones(datos, COMPORTAMIENTO, "comportamiento", "Observaciones de comportamiento (30 días)"),
        _indicador_enriquecimientos(datos),
    )


# ---------- Dominios, índice y estado ----------

def puntaje_dominio(lista: tuple[Indicador, ...], dominio: str) -> Decimal | None:
    puntos = [i.puntos for i in lista if i.dominio == dominio and i.puntos is not None]
    if not puntos:
        return None
    return redondear(Decimal(sum(puntos)) / len(puntos), 2)


def indice_ponderado(puntajes: dict[str, Decimal | None], ponderaciones: Ponderaciones) -> Decimal | None:
    pesos = {d: ponderaciones.peso(d) for d in DOMINIOS if puntajes[d] is not None and ponderaciones.peso(d) > 0}
    total = sum(pesos.values())
    if total == 0:
        return None
    suma = sum(Decimal(peso) * puntajes[dominio] for dominio, peso in pesos.items())
    return redondear(suma / total, 2)


def estado_por_indice(indice: Decimal) -> str:
    entero = _entero(indice)
    if entero >= UMBRAL_BUENO:
        return BUENO
    if entero >= UMBRAL_ACEPTABLE:
        return ACEPTABLE
    if entero >= UMBRAL_EN_RIESGO:
        return EN_RIESGO
    return CRITICO


def calcular(datos: DatosBienestar, ponderaciones: Ponderaciones) -> Resultado:
    lista = indicadores(datos)
    puntajes = {dominio: puntaje_dominio(lista, dominio) for dominio in DOMINIOS}
    bandera_roja = any(p is not None and p < UMBRAL_BANDERA_ROJA for p in puntajes.values())

    estado_clinico = next(i for i in lista if i.clave == "estado_clinico")
    indice = indice_ponderado(puntajes, ponderaciones) if estado_clinico.con_datos else None
    if indice is None:
        return Resultado(None, SIN_DATOS, puntajes, bandera_roja, lista)

    estado = estado_por_indice(indice)
    if bandera_roja and estado in (BUENO, ACEPTABLE):
        estado = EN_RIESGO
    return Resultado(indice, estado, puntajes, bandera_roja, lista)
