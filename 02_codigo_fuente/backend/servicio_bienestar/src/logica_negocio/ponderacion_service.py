"""Ponderaciones del índice (CA-04): solo el administrador las cambia; cada cambio es una versión nueva."""
import logging

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.esquemas.bienestar_schema import PonderacionCreate
from src.logica_negocio.bienestar_service import ORIGEN_PONDERACION, BienestarService
from src.logica_negocio.calculo import DOMINIOS
from src.repositorios.ponderacion_repo import PonderacionRepository

logger = logging.getLogger(__name__)


def _respuesta(modelo, nombre_usuario: str | None, vigente: bool) -> dict:
    return {
        "id_ponderacion": modelo.id_ponderacion,
        "version": modelo.version,
        **{dominio: getattr(modelo, f"peso_{dominio}") for dominio in DOMINIOS},
        "id_usuario": modelo.id_usuario,
        "nombre_usuario": nombre_usuario or None,
        "fecha_registro": modelo.fecha_registro,
        "vigente": vigente,
    }


class PonderacionService:
    @staticmethod
    def listar(db: Session) -> list[dict]:
        filas = PonderacionRepository.historial(db)
        return [_respuesta(fila[0], fila.nombre_usuario, indice == 0) for indice, fila in enumerate(filas)]

    @staticmethod
    def crear(db: Session, datos: PonderacionCreate, id_usuario: int) -> dict:
        pesos = datos.model_dump()
        if sum(pesos.values()) != 100:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Las ponderaciones deben sumar 100",
            )
        vigente = PonderacionRepository.vigente(db)
        if vigente is not None and all(pesos[d] == getattr(vigente, f"peso_{d}") for d in DOMINIOS):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Las ponderaciones son iguales a las vigentes",
            )
        try:
            nueva = PonderacionRepository.crear(db, pesos, id_usuario)
            db.commit()
        except IntegrityError:
            # Otro administrador guardó una versión al mismo tiempo
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Las ponderaciones cambiaron mientras guardabas; vuelve a intentarlo",
            )
        db.refresh(nueva)
        logger.info("Ponderaciones versión %s registradas por el usuario %s", nueva.version, id_usuario)
        # Los índices se recalculan de inmediato con la versión nueva (los anteriores quedan en el historial)
        BienestarService.recalcular_en_centro(db, ORIGEN_PONDERACION, solo_si_cambia=False)
        return _respuesta(nueva, None, True)
