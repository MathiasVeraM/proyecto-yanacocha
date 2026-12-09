"""Eventos de notificaciones que genera la gestión animal. Los llaman los servicios después del commit."""
from src.eventos.publicador import publicar_evento, sin_interrumpir

TIPO_ANIMAL_INGRESADO = "animal.ingresado"
TIPO_ANIMAL_FALLECIDO = "animal.fallecido"
TIPO_DIAGNOSTICO_CRITICO = "diagnostico.critico"


def _describir(animal) -> str:
    """Ej.: 'YC-2026-0007 (Yaku), Oso de anteojos'. No incluye datos personales."""
    descripcion = animal.codigo_animal
    if animal.nombre:
        descripcion += f" ({animal.nombre})"
    return f"{descripcion}, {animal.taxonomia.nombre_comun}"


@sin_interrumpir
def animal_ingresado(animal) -> None:
    publicar_evento(
        tipo=TIPO_ANIMAL_INGRESADO,
        titulo="Ingreso de un ejemplar",
        cuerpo=f"Ingresó el ejemplar {_describir(animal)} al recinto {animal.recinto.nombre_recinto}.",
        datos={"id_animal": animal.id_animal},
    )


@sin_interrumpir
def animal_fallecido(animal) -> None:
    publicar_evento(
        tipo=TIPO_ANIMAL_FALLECIDO,
        titulo="Deceso de un ejemplar",
        cuerpo=f"Falleció el ejemplar {_describir(animal)}.",
        datos={"id_animal": animal.id_animal},
    )


@sin_interrumpir
def diagnostico_critico(diagnostico, animal) -> None:
    # El texto del diagnóstico no se incluye: la notificación puede verse en la pantalla bloqueada
    publicar_evento(
        tipo=TIPO_DIAGNOSTICO_CRITICO,
        titulo="Diagnóstico crítico",
        cuerpo=f"Se registró un diagnóstico crítico para el ejemplar {_describir(animal)}.",
        datos={"id_animal": animal.id_animal, "id_diagnostico": diagnostico.id_diagnostico},
    )
