"""Eventos para recalcular el índice de bienestar (HU-13). Los escucha el worker de servicio_bienestar.

No generan notificaciones: worker_notificaciones no los escucha. Se publican después del commit.
Una limpieza no tiene animal: el worker recalcula los animales de su recinto con id_actividad.
"""
from src.eventos.publicador import publicar_evento, sin_interrumpir

TIPO_ACTIVIDAD_COMPLETADA = "actividad.completada"
TIPO_ACTIVIDAD_REABIERTA = "actividad.reabierta"


def _datos(actividad) -> dict:
    datos = {"id_actividad": actividad.id_actividad}
    if actividad.id_animal is not None:
        datos["id_animal"] = actividad.id_animal
    return datos


@sin_interrumpir
def actividad_completada(actividad) -> None:
    publicar_evento(
        tipo=TIPO_ACTIVIDAD_COMPLETADA,
        titulo="Actividad completada",
        cuerpo=f"Se completó la actividad #{actividad.id_actividad}: se recalcula el bienestar.",
        datos=_datos(actividad),
    )


@sin_interrumpir
def actividad_reabierta(actividad) -> None:
    publicar_evento(
        tipo=TIPO_ACTIVIDAD_REABIERTA,
        titulo="Actividad reabierta",
        cuerpo=f"Se reabrió la actividad #{actividad.id_actividad}: se recalcula el bienestar.",
        datos=_datos(actividad),
    )
