"""Eventos de notificaciones que genera el servicio de actividades. Los llaman los servicios después del commit."""
import uuid

from src.eventos.publicador import publicar_evento, sin_interrumpir

TIPO_OBSERVACION_REGISTRADA = "observacion.registrada"
TIPO_OBSERVACION_ALERTA = "observacion.alerta"

_CATEGORIAS = {
    "recinto": "recinto",
    "comportamiento": "comportamiento",
    "estado_fisico": "estado físico",
}


def _id_evento(tipo: str, id_observacion: int) -> uuid.UUID:
    """Siempre el mismo id para la misma observación: si el evento se publica dos veces
    (por ejemplo, dos sincronizaciones offline simultáneas), el worker no duplica la notificación."""
    return uuid.uuid5(uuid.NAMESPACE_OID, f"yanacocha:{tipo}:{id_observacion}")


@sin_interrumpir
def observacion_registrada(observacion, actividad) -> None:
    categoria = _CATEGORIAS.get(observacion.categoria, observacion.categoria)
    resumen = f"observación de {categoria} con severidad {observacion.severidad}"
    datos = {"id_actividad": observacion.id_actividad, "id_observacion": observacion.id_observacion}
    if actividad.id_animal is not None:
        datos["id_animal"] = actividad.id_animal

    # El detalle escrito por el usuario no se incluye: la notificación puede verse en la pantalla bloqueada
    publicar_evento(
        tipo=TIPO_OBSERVACION_REGISTRADA,
        titulo="Nueva observación registrada",
        cuerpo=f"Se registró una {resumen} en la actividad #{observacion.id_actividad}.",
        datos=datos,
        id_evento=_id_evento(TIPO_OBSERVACION_REGISTRADA, observacion.id_observacion),
    )
    # HU-10: además del aviso general, la alerta va a veterinaria y manejo animal
    if observacion.genera_alerta:
        publicar_evento(
            tipo=TIPO_OBSERVACION_ALERTA,
            titulo="Alerta de observación",
            cuerpo=f"Alerta: {resumen} en la actividad #{observacion.id_actividad}.",
            datos=datos,
            id_evento=_id_evento(TIPO_OBSERVACION_ALERTA, observacion.id_observacion),
        )
