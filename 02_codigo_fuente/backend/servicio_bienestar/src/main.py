from fastapi import Depends, FastAPI

from src.api.bienestar_routes import router as bienestar_router
from src.api.health_routes import router as health_router
from src.api.ponderaciones_routes import router as ponderaciones_router
from src.logica_negocio.auth import verificar_token_access

app = FastAPI(title="Servicio de Bienestar - Yanacocha", version="1.0.0")

app.include_router(health_router)
app.include_router(bienestar_router)
app.include_router(ponderaciones_router)


@app.get("/", dependencies=[Depends(verificar_token_access)])
def root():
    return {"message": "Servicio de Bienestar operativo"}
