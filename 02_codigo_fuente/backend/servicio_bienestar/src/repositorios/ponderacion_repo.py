"""Versiones de las ponderaciones. Un cambio agrega una versión nueva; las anteriores no se tocan (CA-06)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.modelos import PonderacionModel, externos

usuario = externos.usuario


class PonderacionRepository:
    @staticmethod
    def vigente(db: Session) -> PonderacionModel | None:
        consulta = select(PonderacionModel).order_by(PonderacionModel.version.desc()).limit(1)
        return db.scalars(consulta).first()

    @staticmethod
    def historial(db: Session):
        """Todas las versiones, de la más reciente a la más antigua, con el nombre de quien la creó."""
        nombre = func.trim(func.coalesce(usuario.c.nombre, "") + " " + func.coalesce(usuario.c.apellido, ""))
        consulta = (
            select(PonderacionModel, nombre.label("nombre_usuario"))
            .outerjoin(usuario, usuario.c.id_usuario == PonderacionModel.id_usuario)
            .order_by(PonderacionModel.version.desc())
        )
        return db.execute(consulta).all()

    @staticmethod
    def crear(db: Session, pesos: dict[str, int], id_usuario: int) -> PonderacionModel:
        version = (db.scalar(select(func.max(PonderacionModel.version))) or 0) + 1
        ponderacion = PonderacionModel(
            version=version,
            peso_nutricion=pesos["nutricion"],
            peso_ambiente=pesos["ambiente"],
            peso_salud=pesos["salud"],
            peso_comportamiento=pesos["comportamiento"],
            id_usuario=id_usuario,
        )
        db.add(ponderacion)
        db.flush()
        return ponderacion
