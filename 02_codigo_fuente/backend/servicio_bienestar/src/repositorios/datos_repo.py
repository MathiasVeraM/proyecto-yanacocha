"""Reúne los datos de un animal que necesita el cálculo. Solo lee tablas de otros servicios."""
from datetime import datetime, timedelta

from sqlalchemy import and_, case, func, or_, select, true
from sqlalchemy.orm import Session

from src.logica_negocio.calculo import Cumplimiento, DatosBienestar, Observacion, Signos
from src.modelos import externos

# Estados del animal que significan que sigue en el centro (mismo criterio que gestión animal)
ESTADOS_EN_CENTRO = ("en_centro", "en_tratamiento")

# Ventanas de tiempo, en días, contando hoy
VENTANA_SALUD_DIAS = 30  # diagnósticos críticos, signos vitales y observaciones
VENTANA_TOMAS_DIAS = 7
VENTANA_LIMPIEZAS_DIAS = 14
VENTANA_ENRIQUECIMIENTOS_DIAS = 14

_CAMPOS_SIGNOS = ("hidratacion", "mucosas", "tiempo_llenado_capilar_s", "condicion_corporal", "actitud")

animal = externos.animal
actividad = externos.actividad
diagnostico = externos.diagnostico
signos_vitales = externos.signos_vitales
tratamiento = externos.tratamiento
observacion = externos.observacion_actividad


def _desde(ahora: datetime, dias: int):
    """Primer día de una ventana de `dias` días que termina hoy."""
    return ahora.date() - timedelta(days=dias - 1)


def _inicio_ventana(ahora: datetime, dias: int) -> datetime:
    return datetime.combine(_desde(ahora, dias), datetime.min.time())


class DatosRepository:
    @staticmethod
    def obtener_animal(db: Session, id_animal: int):
        return db.execute(select(animal).where(animal.c.id_animal == id_animal)).first()

    @staticmethod
    def esta_en_centro(fila_animal) -> bool:
        return fila_animal is not None and fila_animal.estado_actual in ESTADOS_EN_CENTRO

    @staticmethod
    def ids_en_centro(db: Session) -> list[int]:
        consulta = (
            select(animal.c.id_animal)
            .where(animal.c.estado_actual.in_(ESTADOS_EN_CENTRO))
            .order_by(animal.c.id_animal)
        )
        return list(db.scalars(consulta))

    @staticmethod
    def ids_afectados_por_actividad(db: Session, id_actividad: int) -> list[int]:
        """El animal de la actividad; si es una limpieza, los animales de ese recinto que siguen en el centro."""
        fila = db.execute(
            select(actividad.c.id_animal, actividad.c.id_recinto).where(actividad.c.id_actividad == id_actividad)
        ).first()
        if fila is None:
            return []
        if fila.id_animal is not None:
            return [fila.id_animal]
        if fila.id_recinto is None:
            return []
        consulta = (
            select(animal.c.id_animal)
            .where(animal.c.id_recinto == fila.id_recinto, animal.c.estado_actual.in_(ESTADOS_EN_CENTRO))
            .order_by(animal.c.id_animal)
        )
        return list(db.scalars(consulta))

    # ---------- Datos del cálculo ----------

    @staticmethod
    def datos_bienestar(db: Session, fila_animal, ahora: datetime) -> DatosBienestar:
        id_animal = fila_animal.id_animal
        observaciones = DatosRepository._observaciones(db, fila_animal, ahora)
        peso_actual, peso_anterior = DatosRepository._pesos(db, id_animal, ahora)
        enriquecimientos = DatosRepository._enriquecimientos(db, id_animal, ahora)
        return DatosBienestar(
            total_diagnosticos=DatosRepository._total_diagnosticos(db, id_animal),
            diagnosticos_criticos=DatosRepository._diagnosticos_criticos(db, id_animal, ahora),
            tratamientos_en_curso=DatosRepository._tratamientos_en_curso(db, id_animal, ahora),
            signos=DatosRepository._signos(db, id_animal, ahora),
            peso_actual=peso_actual,
            peso_anterior=peso_anterior,
            # La edad se registra en años y meses: con 0 años es juvenil
            juvenil=fila_animal.edad_anios == 0,
            tomas=DatosRepository._cumplimiento(
                db,
                and_(actividad.c.id_animal == id_animal, actividad.c.tipo_actividad == "alimentacion"),
                ahora,
                VENTANA_TOMAS_DIAS,
            ),
            limpiezas=DatosRepository._cumplimiento(
                db,
                and_(actividad.c.id_recinto == fila_animal.id_recinto, actividad.c.tipo_actividad == "limpieza"),
                ahora,
                VENTANA_LIMPIEZAS_DIAS,
            ),
            enriquecimientos=enriquecimientos,
            evalua_enriquecimientos=fila_animal.fecha_ingreso <= _desde(ahora, VENTANA_ENRIQUECIMIENTOS_DIAS),
            hubo_seguimiento=bool(observaciones) or DatosRepository._hubo_actividades(db, fila_animal, ahora),
            observaciones=observaciones,
        )

    @staticmethod
    def _total_diagnosticos(db: Session, id_animal: int) -> int:
        return db.scalar(select(func.count()).where(diagnostico.c.id_animal == id_animal)) or 0

    @staticmethod
    def _diagnosticos_criticos(db: Session, id_animal: int, ahora: datetime) -> int:
        consulta = select(func.count()).where(
            diagnostico.c.id_animal == id_animal,
            diagnostico.c.es_critico == true(),
            diagnostico.c.fecha_registro >= _inicio_ventana(ahora, VENTANA_SALUD_DIAS),
        )
        return db.scalar(consulta) or 0

    @staticmethod
    def _tratamientos_en_curso(db: Session, id_animal: int, ahora: datetime) -> int:
        """Mismo criterio que gestión animal: estado en curso y hoy dentro de sus fechas."""
        hoy = ahora.date()
        consulta = (
            select(func.count())
            .select_from(tratamiento.join(diagnostico, diagnostico.c.id_diagnostico == tratamiento.c.id_diagnostico))
            .where(
                diagnostico.c.id_animal == id_animal,
                tratamiento.c.estado == "en_curso",
                tratamiento.c.fecha_inicio <= hoy,
                or_(tratamiento.c.fecha_fin.is_(None), tratamiento.c.fecha_fin >= hoy),
            )
        )
        return db.scalar(consulta) or 0

    @staticmethod
    def _signos(db: Session, id_animal: int, ahora: datetime) -> Signos:
        """El último valor de cada signo registrado en los últimos 30 días."""
        consulta = (
            select(*(signos_vitales.c[campo] for campo in _CAMPOS_SIGNOS))
            .select_from(signos_vitales.join(diagnostico, diagnostico.c.id_diagnostico == signos_vitales.c.id_diagnostico))
            .where(
                diagnostico.c.id_animal == id_animal,
                diagnostico.c.fecha_registro >= _inicio_ventana(ahora, VENTANA_SALUD_DIAS),
            )
            .order_by(diagnostico.c.fecha_registro.desc(), signos_vitales.c.id_signos_vitales.desc())
        )
        valores: dict = {}
        for fila in db.execute(consulta):
            for campo in _CAMPOS_SIGNOS:
                if campo not in valores and getattr(fila, campo) is not None:
                    valores[campo] = getattr(fila, campo)
        return Signos(**valores)

    @staticmethod
    def _pesos(db: Session, id_animal: int, ahora: datetime):
        """Los dos últimos pesos. Solo cuentan si el más reciente es de los últimos 30 días."""
        consulta = (
            select(signos_vitales.c.peso_kg, diagnostico.c.fecha_registro)
            .select_from(signos_vitales.join(diagnostico, diagnostico.c.id_diagnostico == signos_vitales.c.id_diagnostico))
            .where(diagnostico.c.id_animal == id_animal, signos_vitales.c.peso_kg.is_not(None))
            .order_by(diagnostico.c.fecha_registro.desc(), signos_vitales.c.id_signos_vitales.desc())
            .limit(2)
        )
        filas = db.execute(consulta).all()
        if len(filas) < 2 or filas[0].fecha_registro < _inicio_ventana(ahora, VENTANA_SALUD_DIAS):
            return None, None
        return filas[0].peso_kg, filas[1].peso_kg

    @staticmethod
    def _cumplimiento(db: Session, condicion, ahora: datetime, dias: int) -> Cumplimiento:
        """Actividades de la ventana que ya debían hacerse (o que ya se hicieron) y cuántas se completaron."""
        hoy = ahora.date()
        vencida = or_(
            actividad.c.fecha_programada < hoy,
            and_(
                actividad.c.fecha_programada == hoy,
                actividad.c.hora_programada.is_not(None),
                actividad.c.hora_programada <= ahora.time(),
            ),
        )
        completada = actividad.c.completada == true()
        consulta = select(func.count(), func.sum(case((completada, 1), else_=0))).where(
            condicion,
            actividad.c.fecha_programada >= _desde(ahora, dias),
            actividad.c.fecha_programada <= hoy,
            or_(vencida, completada),
        )
        programadas, completadas = db.execute(consulta).one()
        return Cumplimiento(programadas=programadas or 0, completadas=int(completadas or 0))

    @staticmethod
    def _enriquecimientos(db: Session, id_animal: int, ahora: datetime) -> int:
        consulta = select(func.count()).where(
            actividad.c.id_animal == id_animal,
            actividad.c.tipo_actividad == "enriquecimiento",
            actividad.c.completada == true(),
            actividad.c.fecha_programada >= _desde(ahora, VENTANA_ENRIQUECIMIENTOS_DIAS),
            actividad.c.fecha_programada <= ahora.date(),
        )
        return db.scalar(consulta) or 0

    @staticmethod
    def _hubo_actividades(db: Session, fila_animal, ahora: datetime) -> bool:
        """Alguna actividad del animal (o limpieza de su recinto) completada en los últimos 30 días."""
        consulta = select(func.count()).where(
            actividad.c.completada == true(),
            actividad.c.fecha_programada >= _desde(ahora, VENTANA_SALUD_DIAS),
            or_(
                actividad.c.id_animal == fila_animal.id_animal,
                and_(actividad.c.id_recinto == fila_animal.id_recinto, actividad.c.tipo_actividad == "limpieza"),
            ),
        )
        return (db.scalar(consulta) or 0) > 0

    @staticmethod
    def _observaciones(db: Session, fila_animal, ahora: datetime) -> tuple[Observacion, ...]:
        """Las del animal y las de categoría «recinto» hechas en su recinto (por ejemplo, en una limpieza)."""
        consulta = (
            select(observacion.c.categoria, observacion.c.severidad, observacion.c.fecha_registro)
            .select_from(observacion.join(actividad, actividad.c.id_actividad == observacion.c.id_actividad))
            .where(
                observacion.c.fecha_registro >= _inicio_ventana(ahora, VENTANA_SALUD_DIAS),
                or_(
                    actividad.c.id_animal == fila_animal.id_animal,
                    and_(actividad.c.id_recinto == fila_animal.id_recinto, observacion.c.categoria == "recinto"),
                ),
            )
        )
        return tuple(
            Observacion(categoria=fila.categoria, severidad=fila.severidad, fecha=fila.fecha_registro.date())
            for fila in db.execute(consulta)
        )
