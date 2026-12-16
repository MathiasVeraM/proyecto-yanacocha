from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.database import get_db
from src.esquemas.bienestar_schema import DetalleBienestar, PuntoHistorial, ResumenAnimal
from src.logica_negocio.auth import verificar_token_access
from src.logica_negocio.bienestar_service import DIAS_HISTORIAL_MAX, BienestarService

# Solo lectura: no hay rutas para editar ni borrar cálculos (CA-05)
router = APIRouter(
    prefix="/api/bienestar/animales",
    tags=["Bienestar animal"],
    dependencies=[Depends(verificar_token_access)],
)


@router.get("", response_model=list[ResumenAnimal])
def listar_bienestar(db: Session = Depends(get_db)):
    """Último índice de cada animal que está en el centro."""
    return BienestarService.listar(db)


@router.get("/{id_animal}", response_model=DetalleBienestar)
def detalle_bienestar(id_animal: int, db: Session = Depends(get_db)):
    """Último índice del animal con el desglose por dominio e indicador (CA-02)."""
    return BienestarService.detalle(db, id_animal)


@router.get("/{id_animal}/historial", response_model=list[PuntoHistorial])
def historial_bienestar(
    id_animal: int,
    dias: int = Query(default=90, ge=1, le=DIAS_HISTORIAL_MAX),
    db: Session = Depends(get_db),
):
    """Cálculos de los últimos `dias` días, del más antiguo al más reciente (gráfica de tendencia)."""
    return BienestarService.historial(db, id_animal, dias)
