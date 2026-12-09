from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.repositorios.notificacion_repo import DispositivoRepository, NotificacionRepository


class NotificacionService:
    @staticmethod
    def listar(db: Session, id_usuario: int, solo_no_leidas: bool, limite: int, desplazamiento: int):
        return NotificacionRepository.listar(db, id_usuario, solo_no_leidas, limite, desplazamiento)

    @staticmethod
    def contar_no_leidas(db: Session, id_usuario: int) -> int:
        return NotificacionRepository.contar_no_leidas(db, id_usuario)

    @staticmethod
    def marcar_leida(db: Session, id_usuario: int, id_notificacion: int):
        # Una notificación de otro usuario se trata como inexistente
        notificacion = NotificacionRepository.obtener_de_usuario(db, id_notificacion, id_usuario)
        if notificacion is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notificación no encontrada")
        return NotificacionRepository.marcar_leida(db, notificacion)

    @staticmethod
    def marcar_todas_leidas(db: Session, id_usuario: int) -> int:
        return NotificacionRepository.marcar_todas_leidas(db, id_usuario)

    @staticmethod
    def registrar_dispositivo(db: Session, id_usuario: int, datos):
        """Guarda el token FCM del dispositivo. Si el token ya existe (por ejemplo, otra persona
        inició sesión en el mismo celular), pasa a ser de este usuario y se reactiva."""
        cambios = {"id_usuario": id_usuario, "plataforma": datos.plataforma, "activo": True}
        existente = DispositivoRepository.obtener_por_token(db, datos.token)
        if existente is None:
            try:
                return DispositivoRepository.crear(db, {"token": datos.token, **cambios})
            except IntegrityError:
                # Otro registro del mismo token se guardó justo antes
                db.rollback()
                existente = DispositivoRepository.obtener_por_token(db, datos.token)
        return DispositivoRepository.actualizar(db, existente, cambios)

    @staticmethod
    def desactivar_dispositivo(db: Session, id_usuario: int, token: str) -> None:
        # Solo afecta a los tokens del propio usuario; si no existe, no hace nada
        DispositivoRepository.desactivar(db, id_usuario, token)
