"""Cálculos guardados del índice. Solo se insertan y se leen: nunca se editan ni se borran (CA-05)."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.logica_negocio.calculo import DOMINIOS, Resultado
from src.modelos import CalculoModel, PonderacionModel, externos

animal = externos.animal
taxonomia = externos.taxonomia
recinto = externos.recinto


def detalle_json(resultado: Resultado, ponderacion: PonderacionModel) -> dict:
    """Lo necesario para comprobar el cálculo a mano: cada indicador y los pesos usados."""
    return {
        "pesos": {dominio: getattr(ponderacion, f"peso_{dominio}") for dominio in DOMINIOS},
        "indicadores": [
            {
                "dominio": indicador.dominio,
                "clave": indicador.clave,
                "nombre": indicador.nombre,
                "dato": indicador.dato,
                "puntos": indicador.puntos,
            }
            for indicador in resultado.indicadores
        ],
    }


class CalculoRepository:
    @staticmethod
    def guardar(
        db: Session,
        id_animal: int,
        ponderacion: PonderacionModel,
        resultado: Resultado,
        origen: str,
        fecha_calculo: datetime,
    ) -> CalculoModel:
        calculo = CalculoModel(
            id_animal=id_animal,
            id_ponderacion=ponderacion.id_ponderacion,
            indice=resultado.indice,
            estado=resultado.estado,
            puntaje_nutricion=resultado.puntajes["nutricion"],
            puntaje_ambiente=resultado.puntajes["ambiente"],
            puntaje_salud=resultado.puntajes["salud"],
            puntaje_comportamiento=resultado.puntajes["comportamiento"],
            bandera_roja=resultado.bandera_roja,
            indicadores_con_datos=resultado.indicadores_con_datos,
            indicadores_total=resultado.indicadores_total,
            detalle=detalle_json(resultado, ponderacion),
            origen=origen[:40],
            fecha_calculo=fecha_calculo,
        )
        db.add(calculo)
        db.flush()
        return calculo

    @staticmethod
    def ultimo(db: Session, id_animal: int) -> CalculoModel | None:
        consulta = (
            select(CalculoModel)
            .where(CalculoModel.id_animal == id_animal)
            .order_by(CalculoModel.id_calculo.desc())
            .limit(1)
        )
        return db.scalars(consulta).first()

    @staticmethod
    def anterior_con_indice(db: Session, id_animal: int, id_calculo: int) -> CalculoModel | None:
        """El cálculo previo (con índice) para mostrar cuánto cambió."""
        consulta = (
            select(CalculoModel)
            .where(
                CalculoModel.id_animal == id_animal,
                CalculoModel.id_calculo < id_calculo,
                CalculoModel.indice.is_not(None),
            )
            .order_by(CalculoModel.id_calculo.desc())
            .limit(1)
        )
        return db.scalars(consulta).first()

    @staticmethod
    def historial(db: Session, id_animal: int, desde: datetime) -> list[CalculoModel]:
        consulta = (
            select(CalculoModel)
            .where(CalculoModel.id_animal == id_animal, CalculoModel.fecha_calculo >= desde)
            .order_by(CalculoModel.fecha_calculo, CalculoModel.id_calculo)
        )
        return list(db.scalars(consulta))

    @staticmethod
    def ultimos_por_animal(db: Session, ids: list[int]) -> dict[int, CalculoModel]:
        if not ids:
            return {}
        ultimos = (
            select(func.max(CalculoModel.id_calculo))
            .where(CalculoModel.id_animal.in_(ids))
            .group_by(CalculoModel.id_animal)
        )
        consulta = select(CalculoModel).where(CalculoModel.id_calculo.in_(ultimos))
        return {calculo.id_animal: calculo for calculo in db.scalars(consulta)}

    @staticmethod
    def animales_en_centro(db: Session, estados: tuple[str, ...]):
        """Datos para la lista: código, nombre, especie y recinto de cada animal en el centro."""
        consulta = (
            select(
                animal.c.id_animal,
                animal.c.codigo_animal,
                animal.c.nombre,
                taxonomia.c.nombre_comun,
                taxonomia.c.especie,
                recinto.c.nombre_recinto,
            )
            .select_from(
                animal.outerjoin(taxonomia, taxonomia.c.id_taxonomia == animal.c.id_taxonomia).outerjoin(
                    recinto, recinto.c.id_recinto == animal.c.id_recinto
                )
            )
            .where(animal.c.estado_actual.in_(estados))
            .order_by(animal.c.nombre, animal.c.id_animal)
        )
        return db.execute(consulta).all()
