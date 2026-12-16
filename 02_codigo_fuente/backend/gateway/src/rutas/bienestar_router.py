import httpx
from fastapi import APIRouter, Depends, Request

from src.config import BIENESTAR_SERVICE_URL
from src.proxy import METODOS_PERMITIDOS, get_http_client, reenviar
from src.seguridad import verificar_acceso

PREFIJO = "/api/bienestar"

router = APIRouter(
    prefix=PREFIJO,
    tags=["Gateway - Bienestar"],
    dependencies=[Depends(verificar_acceso)],
)

URL_DESTINO = f"{BIENESTAR_SERVICE_URL}{PREFIJO}"


@router.api_route("", methods=METODOS_PERMITIDOS)
async def proxy_bienestar_raiz(
    request: Request,
    cliente: httpx.AsyncClient = Depends(get_http_client),
):
    return await reenviar(
        request,
        cliente,
        BIENESTAR_SERVICE_URL,
        PREFIJO.lstrip("/"),
        "bienestar",
    )


@router.api_route("/{path:path}", methods=METODOS_PERMITIDOS)
async def proxy_bienestar(
    path: str,
    request: Request,
    cliente: httpx.AsyncClient = Depends(get_http_client),
):
    return await reenviar(
        request,
        cliente,
        URL_DESTINO,
        path,
        "bienestar",
    )
