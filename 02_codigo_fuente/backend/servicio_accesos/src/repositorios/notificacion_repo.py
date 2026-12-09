from sqlalchemy.orm import Session

from src.modelos.notificacion_model import DispositivoTokenModel, NotificacionModel


class NotificacionRepository:
    @staticmethod
    def listar(db: Session, id_usuario: int, solo_no_leidas: bool, limite: int, desplazamiento: int):
        consulta = db.query(NotificacionModel).filter(NotificacionModel.id_usuario == id_usuario)
        if solo_no_leidas:
            consulta = consulta.filter(NotificacionModel.leida.is_(False))
        # Las más recientes primero; el id desempata las que se crearon en el mismo instante
        return (
            consulta.order_by(NotificacionModel.fecha_creacion.desc(), NotificacionModel.id_notificacion.desc())
            .offset(desplazamiento)
            .limit(limite)
            .all()
        )

    @staticmethod
    def contar_no_leidas(db: Session, id_usuario: int) -> int:
        return (
            db.query(NotificacionModel)
            .filter(NotificacionModel.id_usuario == id_usuario, NotificacionModel.leida.is_(False))
            .count()
        )

    @staticmethod
    def obtener_de_usuario(db: Session, id_notificacion: int, id_usuario: int):
        return (
            db.query(NotificacionModel)
            .filter(NotificacionModel.id_notificacion == id_notificacion, NotificacionModel.id_usuario == id_usuario)
            .first()
        )

    @staticmethod
    def marcar_leida(db: Session, notificacion: NotificacionModel):
        notificacion.leida = True
        db.commit()
        db.refresh(notificacion)
        return notificacion

    @staticmethod
    def marcar_todas_leidas(db: Session, id_usuario: int) -> int:
        actualizadas = (
            db.query(NotificacionModel)
            .filter(NotificacionModel.id_usuario == id_usuario, NotificacionModel.leida.is_(False))
            .update({NotificacionModel.leida: True}, synchronize_session=False)
        )
        db.commit()
        return actualizadas


class DispositivoRepository:
    @staticmethod
    def obtener_por_token(db: Session, token: str):
        return db.query(DispositivoTokenModel).filter(DispositivoTokenModel.token == token).first()

    @staticmethod
    def crear(db: Session, datos: dict):
        dispositivo = DispositivoTokenModel(**datos)
        db.add(dispositivo)
        db.commit()
        db.refresh(dispositivo)
        return dispositivo

    @staticmethod
    def actualizar(db: Session, dispositivo: DispositivoTokenModel, datos: dict):
        for campo, valor in datos.items():
            setattr(dispositivo, campo, valor)
        db.commit()
        db.refresh(dispositivo)
        return dispositivo

    @staticmethod
    def desactivar(db: Session, id_usuario: int, token: str) -> None:
        db.query(DispositivoTokenModel).filter(
            DispositivoTokenModel.id_usuario == id_usuario,
            DispositivoTokenModel.token == token,
        ).update({DispositivoTokenModel.activo: False}, synchronize_session=False)
        db.commit()
