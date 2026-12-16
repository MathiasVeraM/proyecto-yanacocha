"""Eventos para recalcular el índice de bienestar (HU-13). Los escucha el worker de servicio_bienestar.

No generan notificaciones: worker_notificaciones no los escucha. Se publican después del commit.
"""
from src.eventos.publicador import publicar_evento, sin_interrumpir

TIPO_DIAGNOSTICO_GUARDADO = "diagnostico.guardado"
TIPO_TRATAMIENTO_GUARDADO = "tratamiento.guardado"


@sin_interrumpir
def diagnostico_guardado(diagnostico) -> None:
    publicar_evento(
        tipo=TIPO_DIAGNOSTICO_GUARDADO,
        titulo="Diagnóstico guardado",
        cuerpo="Se guardó un diagnóstico: se recalcula el bienestar del ejemplar.",
        datos={"id_animal": diagnostico.id_animal, "id_diagnostico": diagnostico.id_diagnostico},
    )


@sin_interrumpir
def tratamiento_guardado(tratamiento, id_animal: int) -> None:
    publicar_evento(
        tipo=TIPO_TRATAMIENTO_GUARDADO,
        titulo="Tratamiento guardado",
        cuerpo="Se guardó un tratamiento: se recalcula el bienestar del ejemplar.",
        datos={"id_animal": id_animal, "id_tratamiento": tratamiento.id_tratamiento},
    )
