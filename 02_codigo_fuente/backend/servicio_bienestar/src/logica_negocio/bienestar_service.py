"""Calcula, guarda y arma la respuesta del índice de bienestar de cada animal."""
import logging
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from src.logica_negocio import calculo as motor
from src.modelos import CalculoModel, PonderacionModel
from src.modelos.fechas import ahora_local
from src.repositorios.calculo_repo import CalculoRepository, detalle_json
from src.repositorios.datos_repo import ESTADOS_EN_CENTRO, DatosRepository
from src.repositorios.ponderacion_repo import PonderacionRepository

logger = logging.getLogger(__name__)

NOMBRES_DOMINIO = {
    motor.NUTRICION: "Nutrición",
    motor.AMBIENTE: "Ambiente físico",
    motor.SALUD: "Salud",
    motor.COMPORTAMIENTO: "Comportamiento",
}
# Origen de cada cálculo: queda guardado para saber por qué se recalculó
ORIGEN_CONSULTA = "consulta"
ORIGEN_PROGRAMADO = "programado"
ORIGEN_PONDERACION = "ponderacion"
# Indicadores por debajo de este puntaje se muestran como causas principales
UMBRAL_CAUSA = 70
MAX_CAUSAS = 3
# Parte de los indicadores con datos para cada nivel de confianza
CONFIANZA_ALTA = Decimal("0.75")
CONFIANZA_MEDIA = Decimal("0.5")
DIAS_HISTORIAL_MAX = 365


def ponderaciones_de(modelo: PonderacionModel) -> motor.Ponderaciones:
    return motor.Ponderaciones(
        nutricion=modelo.peso_nutricion,
        ambiente=modelo.peso_ambiente,
        salud=modelo.peso_salud,
        comportamiento=modelo.peso_comportamiento,
    )


def confianza(con_datos: int, total: int) -> str:
    if total == 0:
        return "baja"
    parte = Decimal(con_datos) / Decimal(total)
    if parte >= CONFIANZA_ALTA:
        return "alta"
    if parte >= CONFIANZA_MEDIA:
        return "media"
    return "baja"


def _numero(valor) -> float | None:
    return None if valor is None else float(valor)


class BienestarService:
    # ---------- Recalcular ----------

    @staticmethod
    def _ponderacion_vigente(db: Session) -> PonderacionModel:
        ponderacion = PonderacionRepository.vigente(db)
        if ponderacion is None:
            # La versión 1 la crea sql/01_esquema_bienestar.sql: si falta, la base no está inicializada
            logger.error("No hay ponderaciones registradas en bienestar.ponderacion")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="El índice de bienestar no está configurado",
            )
        return ponderacion

    @staticmethod
    def _calcular_y_guardar(
        db: Session, fila_animal, ponderacion: PonderacionModel, origen: str, solo_si_cambia: bool, ahora: datetime
    ) -> CalculoModel | None:
        datos = DatosRepository.datos_bienestar(db, fila_animal, ahora)
        resultado = motor.calcular(datos, ponderaciones_de(ponderacion))
        if solo_si_cambia:
            ultimo = CalculoRepository.ultimo(db, fila_animal.id_animal)
            if (
                ultimo is not None
                and ultimo.id_ponderacion == ponderacion.id_ponderacion
                and ultimo.detalle == detalle_json(resultado, ponderacion)
            ):
                return None
        return CalculoRepository.guardar(db, fila_animal.id_animal, ponderacion, resultado, origen, ahora)

    @staticmethod
    def recalcular(db: Session, id_animal: int, origen: str) -> CalculoModel | None:
        """Nuevo cálculo de un animal que sigue en el centro. Hace commit. None si no corresponde."""
        fila_animal = DatosRepository.obtener_animal(db, id_animal)
        if not DatosRepository.esta_en_centro(fila_animal):
            return None
        ponderacion = BienestarService._ponderacion_vigente(db)
        calculo = BienestarService._calcular_y_guardar(db, fila_animal, ponderacion, origen, False, ahora_local())
        db.commit()
        return calculo

    @staticmethod
    def recalcular_en_centro(db: Session, origen: str, solo_si_cambia: bool) -> int:
        """Recalcula todos los animales en el centro (recálculo diario o cambio de ponderaciones).

        Un commit por animal: si uno falla, los demás quedan guardados. Devuelve cuántos cálculos guardó.
        """
        ponderacion = BienestarService._ponderacion_vigente(db)
        ahora = ahora_local()
        guardados = 0
        for id_animal in DatosRepository.ids_en_centro(db):
            try:
                fila_animal = DatosRepository.obtener_animal(db, id_animal)
                if BienestarService._calcular_y_guardar(db, fila_animal, ponderacion, origen, solo_si_cambia, ahora):
                    guardados += 1
                db.commit()
            except Exception:  # noqa: BLE001 - un animal con datos raros no debe frenar a los demás
                db.rollback()
                logger.exception("No se pudo recalcular el bienestar del animal %s", id_animal)
        return guardados

    # ---------- Consultas ----------

    @staticmethod
    def _obtener_o_calcular(db: Session, id_animal: int) -> CalculoModel:
        """Último cálculo; si el animal aún no tiene ninguno, se calcula ahora (sin worker también funciona)."""
        calculo = CalculoRepository.ultimo(db, id_animal)
        if calculo is not None:
            return calculo
        fila_animal = DatosRepository.obtener_animal(db, id_animal)
        if fila_animal is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Animal no encontrado")
        if not DatosRepository.esta_en_centro(fila_animal):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El animal no está en el centro y no tiene índice de bienestar",
            )
        ponderacion = BienestarService._ponderacion_vigente(db)
        calculo = BienestarService._calcular_y_guardar(
            db, fila_animal, ponderacion, ORIGEN_CONSULTA, False, ahora_local()
        )
        db.commit()
        return calculo

    @staticmethod
    def listar(db: Session) -> list[dict]:
        filas = CalculoRepository.animales_en_centro(db, ESTADOS_EN_CENTRO)
        ultimos = CalculoRepository.ultimos_por_animal(db, [fila.id_animal for fila in filas])
        faltan = [fila.id_animal for fila in filas if fila.id_animal not in ultimos]
        if faltan:
            ponderacion = BienestarService._ponderacion_vigente(db)
            ahora = ahora_local()
            for id_animal in faltan:
                fila_animal = DatosRepository.obtener_animal(db, id_animal)
                ultimos[id_animal] = BienestarService._calcular_y_guardar(
                    db, fila_animal, ponderacion, ORIGEN_CONSULTA, False, ahora
                )
            db.commit()
        return [
            {
                "id_animal": fila.id_animal,
                "codigo_animal": fila.codigo_animal,
                "nombre": fila.nombre,
                "nombre_comun": fila.nombre_comun,
                "especie": fila.especie,
                "nombre_recinto": fila.nombre_recinto,
                "indice": _numero(ultimos[fila.id_animal].indice),
                "estado": ultimos[fila.id_animal].estado,
                "bandera_roja": ultimos[fila.id_animal].bandera_roja,
                "confianza": confianza(
                    ultimos[fila.id_animal].indicadores_con_datos, ultimos[fila.id_animal].indicadores_total
                ),
                "fecha_calculo": ultimos[fila.id_animal].fecha_calculo,
            }
            for fila in filas
        ]

    @staticmethod
    def detalle(db: Session, id_animal: int) -> dict:
        calculo = BienestarService._obtener_o_calcular(db, id_animal)
        anterior = CalculoRepository.anterior_con_indice(db, id_animal, calculo.id_calculo)
        variacion = None
        if calculo.indice is not None and anterior is not None:
            variacion = float(Decimal(calculo.indice) - Decimal(anterior.indice))
        ponderacion = db.get(PonderacionModel, calculo.id_ponderacion)
        pesos = calculo.detalle["pesos"]
        indicadores = calculo.detalle["indicadores"]
        dominios = [
            {
                "dominio": dominio,
                "nombre": NOMBRES_DOMINIO[dominio],
                "peso": pesos[dominio],
                "puntaje": _numero(getattr(calculo, f"puntaje_{dominio}")),
                "indicadores": [
                    {k: indicador[k] for k in ("clave", "nombre", "dato", "puntos")}
                    for indicador in indicadores
                    if indicador["dominio"] == dominio
                ],
            }
            for dominio in motor.DOMINIOS
        ]
        causas = sorted(
            (i for i in indicadores if i["puntos"] is not None and i["puntos"] < UMBRAL_CAUSA),
            key=lambda i: i["puntos"],
        )[:MAX_CAUSAS]
        return {
            "id_animal": id_animal,
            "id_calculo": calculo.id_calculo,
            "indice": _numero(calculo.indice),
            "estado": calculo.estado,
            "bandera_roja": calculo.bandera_roja,
            "confianza": confianza(calculo.indicadores_con_datos, calculo.indicadores_total),
            "indicadores_con_datos": calculo.indicadores_con_datos,
            "indicadores_total": calculo.indicadores_total,
            "variacion": variacion,
            "version_ponderacion": ponderacion.version,
            "origen": calculo.origen,
            "fecha_calculo": calculo.fecha_calculo,
            "dominios": dominios,
            "causas": [
                {k: causa[k] for k in ("dominio", "clave", "nombre", "dato", "puntos")} for causa in causas
            ],
        }

    @staticmethod
    def historial(db: Session, id_animal: int, dias: int) -> list[dict]:
        # Asegura que exista al menos el cálculo actual (y que el animal exista)
        BienestarService._obtener_o_calcular(db, id_animal)
        desde = ahora_local() - timedelta(days=min(dias, DIAS_HISTORIAL_MAX))
        return [
            {
                "id_calculo": calculo.id_calculo,
                "fecha_calculo": calculo.fecha_calculo,
                "indice": _numero(calculo.indice),
                "estado": calculo.estado,
                "bandera_roja": calculo.bandera_roja,
                **{dominio: _numero(getattr(calculo, f"puntaje_{dominio}")) for dominio in motor.DOMINIOS},
            }
            for calculo in CalculoRepository.historial(db, id_animal, desde)
        ]
