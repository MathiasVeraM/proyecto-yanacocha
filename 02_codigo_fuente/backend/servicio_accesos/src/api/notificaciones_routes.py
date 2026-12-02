from typing import List

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from src.database import get_db
from src.esquemas.notificacion_schema import (
    ConteoNoLeidas,
    DispositivoBaja,
    DispositivoRegistro,
    DispositivoResponse,
    NotificacionResponse,
    ResultadoMarcadoMasivo,
)
from src.logica_negocio.auth import obtener_id_usuario
from src.logica_negocio.notificacion_service import NotificacionService

# Cada usuario solo ve y modifica lo suyo: el id sale del token, nunca de la petición.
# Todos los roles tienen bandeja, por eso no se exige permiso sobre ningún módulo (solo token válido).
router = APIRouter(prefix="/api/notificaciones", tags=["Notificaciones"])


@router.get("", response_model=List[NotificacionResponse])
def listar_notificaciones(
    solo_no_leidas: bool = False,
    limite: int = Query(20, ge=1, le=100),
    desplazamiento: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    id_usuario: int = Depends(obtener_id_usuario),
):
    return NotificacionService.listar(db, id_usuario, solo_no_leidas, limite, desplazamiento)


@router.get("/no-leidas/conteo", response_model=ConteoNoLeidas)
def contar_no_leidas(db: Session = Depends(get_db), id_usuario: int = Depends(obtener_id_usuario)):
    return {"no_leidas": NotificacionService.contar_no_leidas(db, id_usuario)}


@router.patch("/leidas", response_model=ResultadoMarcadoMasivo)
def marcar_todas_leidas(db: Session = Depends(get_db), id_usuario: int = Depends(obtener_id_usuario)):
    return {"actualizadas": NotificacionService.marcar_todas_leidas(db, id_usuario)}


@router.patch("/{id_notificacion}/leida", response_model=NotificacionResponse)
def marcar_leida(id_notificacion: int, db: Session = Depends(get_db), id_usuario: int = Depends(obtener_id_usuario)):
    return NotificacionService.marcar_leida(db, id_usuario, id_notificacion)


@router.post("/dispositivos", response_model=DispositivoResponse, status_code=status.HTTP_201_CREATED)
def registrar_dispositivo(
    datos: DispositivoRegistro,
    db: Session = Depends(get_db),
    id_usuario: int = Depends(obtener_id_usuario),
):
    return NotificacionService.registrar_dispositivo(db, id_usuario, datos)


# Es un POST y no un DELETE con el token en la URL: así el token no queda en los registros de acceso
@router.post("/dispositivos/desactivar", status_code=status.HTTP_204_NO_CONTENT)
def desactivar_dispositivo(
    datos: DispositivoBaja,
    db: Session = Depends(get_db),
    id_usuario: int = Depends(obtener_id_usuario),
):
    NotificacionService.desactivar_dispositivo(db, id_usuario, datos.token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
