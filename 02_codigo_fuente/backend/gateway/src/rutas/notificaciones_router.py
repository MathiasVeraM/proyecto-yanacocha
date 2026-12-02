import httpx
from fastapi import APIRouter, Depends, Request
from src.config import ACCESSOS_SERVICE_URL
from src.proxy import METODOS_PERMITIDOS, get_http_client, reenviar
from src.seguridad import verificar_acceso

PREFIJO = "/api/notificaciones"

# Las notificaciones las sirve el servicio de accesos, pero no son parte de su módulo:
# basta con un token válido (ver PREFIJOS_SOLO_TOKEN en mapa_rutas.py)
router = APIRouter(
    prefix=PREFIJO,
    tags=["Gateway - Notificaciones"],
    dependencies=[Depends(verificar_acceso)],
)

URL_DESTINO = f"{ACCESSOS_SERVICE_URL}{PREFIJO}"


# El listado está en la raíz del prefijo, sin barra final (como en actividades y animales)
@router.api_route("", methods=METODOS_PERMITIDOS)
async def proxy_notificaciones_raiz(
    request: Request,
    cliente: httpx.AsyncClient = Depends(get_http_client),
):
    return await reenviar(request, cliente, ACCESSOS_SERVICE_URL, PREFIJO.lstrip("/"), "notificaciones")


@router.api_route("/{path:path}", methods=METODOS_PERMITIDOS)
async def proxy_notificaciones(
    path: str,
    request: Request,
    cliente: httpx.AsyncClient = Depends(get_http_client),
):
    return await reenviar(request, cliente, URL_DESTINO, path, "notificaciones")
