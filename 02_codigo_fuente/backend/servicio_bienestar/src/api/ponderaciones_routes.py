from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from src.database import get_db
from src.esquemas.bienestar_schema import PonderacionCreate, PonderacionResponse
from src.logica_negocio.auth import solo_admin, verificar_token_access
from src.logica_negocio.ponderacion_service import PonderacionService

router = APIRouter(
    prefix="/api/bienestar/ponderaciones",
    tags=["Ponderaciones del índice"],
    dependencies=[Depends(verificar_token_access)],
)


@router.get("", response_model=list[PonderacionResponse])
def listar_ponderaciones(db: Session = Depends(get_db)):
    """Todas las versiones; la primera es la vigente (CA-06)."""
    return PonderacionService.listar(db)


@router.post("", response_model=PonderacionResponse, status_code=status.HTTP_201_CREATED)
def registrar_ponderaciones(
    datos: PonderacionCreate,
    db: Session = Depends(get_db),
    usuario: dict = Depends(solo_admin),
):
    """Nueva versión de las ponderaciones (solo administrador, CA-04). Recalcula los índices."""
    return PonderacionService.crear(db, datos, usuario["id_usuario"])
